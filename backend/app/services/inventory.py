from app.models import Category, Product
from app.models import InventoryMovement as Move
from app.schemas.inventory import Adjustment, Movement
from app.services.availability import counts
from app.services.catalog import get_product
from fastapi import HTTPException
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session


def overview(db, q, category, status, offset, limit):
    state = case(
        (Product.stock <= 0, "out"),
        (Product.stock <= Product.low_stock_threshold, "low"),
        else_="in",
    )
    publication = case(
        (Product.archived_at.is_not(None), "archived"),
        (Product.is_active, "published"),
        else_="draft",
    )
    latest = (
        select(func.max(Move.created_at))
        .where(Move.product_id == Product.id)
        .scalar_subquery()
    )
    stmt = select(
        Product.id,
        Product.name,
        Product.image_url,
        Product.stock,
        Product.low_stock_threshold,
        state.label("status"),
        publication.label("publication"),
        latest.label("last_adjusted"),
    )
    if category:
        stmt = stmt.join(Category).where(Category.slug == category)
    if q:
        stmt = stmt.where(Product.name.icontains(q, autoescape=True))
    if status:
        stmt = stmt.where(state == status)
    rows = (
        db.execute(stmt.order_by(Product.id).offset(offset).limit(limit))
        .mappings()
        .all()
    )

    held = counts(db, [r.id for r in rows])
    return [dict(r, available=max(0, r.stock - held.get(r.id, 0))) for r in rows]


def movements(db, product_id, kind, sort, offset, limit):
    stmt = select(Move)
    if product_id is not None:
        stmt = stmt.where(Move.product_id == product_id)
    if kind:
        stmt = stmt.where(Move.kind == kind)
    keys = (Move.created_at, Move.id)
    if sort == "desc":
        keys = tuple(k.desc() for k in keys)
    return db.scalars(stmt.order_by(*keys).offset(offset).limit(limit)).all()


def record_locked(
    db: Session,
    product: Product,
    delta: int,
    kind: str,
    reason: str,
    *,
    actor_id=None,
    order_id=None,
):
    """Caller holds the product FOR UPDATE lock and owns the transaction."""
    after = product.stock + delta
    if not delta or not 0 <= after <= 2147483647 or abs(delta) > 2147483647:
        raise HTTPException(422, "Stock must change and stay between 0 and 2147483647")
    # PostgreSQL now() is the transaction start, possibly before a lock wait.
    stamp = (
        func.statement_timestamp()
        if db.get_bind().dialect.name == "postgresql"
        else func.now()
    )
    if actor_id is not None and after < counts(db, [product.id]).get(product.id, 0):
        raise HTTPException(409, "Active reservations exceed proposed stock")
    movement = Move(
        created_at=stamp,
        product_id=product.id,
        before_qty=product.stock,
        delta=delta,
        after_qty=after,
        kind=kind,
        reason=reason,
        actor_id=actor_id,
        order_id=order_id,
    )
    product.stock = after
    db.add(movement)
    return movement


def editable(db, product_id):
    item = get_product(db, product_id, public=False, lock=True)
    if item.archived_at is not None:
        raise HTTPException(409, "Archived products are read-only")
    return item


def adjust(db: Session, product_id: int, data: Adjustment, actor_id: int):
    try:
        item = editable(db, product_id)
        if data.expected_stock is not None and data.expected_stock != item.stock:
            raise HTTPException(409, "Stock changed. Refresh and review again.")
        if data.kind == "set":
            if data.expected_stock is None:
                raise HTTPException(422, "Provide the stock reviewed before correction")
            delta = data.quantity - item.stock
        else:
            delta = data.quantity if data.kind == "increase" else -data.quantity
        row = record_locked(db, item, delta, data.kind, data.reason, actor_id=actor_id)
        db.flush()
        result = Movement.model_validate(row)
        db.commit()
        return result
    except Exception:
        db.rollback()
        raise


def threshold(db, product_id, data):
    editable(db, product_id).low_stock_threshold = data.low_stock_threshold
    db.commit()
    return data
