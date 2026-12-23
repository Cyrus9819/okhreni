from datetime import datetime, timezone
from itertools import islice

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import CatalogueEvent, Category, Product
from app.schemas.product import (
    AdminProduct,
    ProductCreate,
    ProductOut,
    ProductPatch,
    Status,
)
from app.taxonomy import CANONICAL_CATEGORIES

CANONICAL = {slug: name for name, slug in CANONICAL_CATEGORIES}


def list_products(
    db: Session,
    *,
    status: Status | None,
    q: str | None,
    category: str | None,
    offset: int,
    limit: int | None,
    public: bool = False,
):
    query = select(Product)
    if public:
        status = "published"
    if status == "archived":
        query = query.where(Product.archived_at.is_not(None))
    elif status:
        query = query.where(
            Product.archived_at.is_(None), Product.is_active.is_(status == "published")
        )
    if q:
        query = query.where(Product.name.ilike(f"%{q}%"))
    if category:
        query = query.join(Category).where(Category.slug == category)
    query = query.order_by(Product.created_at.desc(), Product.id.desc())
    if public:
        # Filter before paging so damaged rows never occupy page slots.
        rows = db.scalars(query.execution_options(yield_per=128))
        try:
            valid = (item for row in rows if (item := public_view(row)) is not None)
            return list(
                islice(valid, offset, None if limit is None else offset + limit)
            )
        finally:
            rows.close()
    rows = db.scalars(
        query.options(selectinload(Product.category)).offset(offset).limit(limit)
    )
    return [admin_view(row) for row in rows]


def public_view(product: Product) -> ProductOut | None:
    """Shared eligibility for storefront reads and locked order lines."""
    if (
        not product.is_active
        or product.archived_at is not None
        or not isinstance(product.created_at, datetime)
    ):
        return None
    try:
        return ProductOut.model_validate(product)
    except ValidationError:
        return None


def get_product(db: Session, product_id: int, *, public: bool, lock: bool = False):
    query = select(Product).where(Product.id == product_id)
    if public:
        query = query.where(Product.is_active.is_(True), Product.archived_at.is_(None))
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    row = db.scalar(query)
    if public and row is not None:
        row = public_view(row)
    if row is None:
        raise HTTPException(404, "Product not found")
    return row


def validate_category(db: Session, category_id: int | None):
    if category_id is None:
        return
    category = db.get(Category, category_id)
    if category is None or CANONICAL.get(category.slug) != category.name:
        raise HTTPException(422, "Select an existing canonical category")


def publication_issues(
    product: Product, category: Category | None, changes: dict | None = None
) -> list[str]:
    values = {field: getattr(product, field) for field in ProductOut.model_fields}
    values.update(changes or {})
    issues = set()
    if not isinstance(product.created_at, datetime):
        issues.add("created_at")
    if isinstance(product.archived_at, str):
        issues.add("archived_at")
    try:
        ProductOut.model_validate(values)
    except ValidationError as exc:
        issues.update(str(error["loc"][0]) for error in exc.errors(include_input=False))
    description = values["description"]
    if not description or description != description.strip():
        issues.add("description")
    if category is None or CANONICAL.get(category.slug) != category.name:
        issues.add("category_id")
    return sorted(issues)


def admin_view(product: Product):
    result = AdminProduct.model_validate(product)
    result.publication_issues = publication_issues(product, product.category)
    return result


def validate_publication(db: Session, product: Product, changes: dict | None = None):
    category_id = (changes or {}).get("category_id", product.category_id)
    category = db.get(Category, category_id) if category_id is not None else None
    issues = publication_issues(product, category, changes)
    if issues:
        raise HTTPException(422, "Correct before publication: " + ", ".join(issues))


def save(db: Session, product: Product, actor_id: int, action: str):
    try:
        db.add(product)
        db.flush()
        db.add(CatalogueEvent(actor_id=actor_id, product_id=product.id, action=action))
        db.expire(product, ["category"])
        result = admin_view(product)
        db.commit()
        return result
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "Product identifier or record conflicts with existing data"
        ) from None
    except Exception:
        db.rollback()
        raise


def create_product(db: Session, actor_id: int, data: ProductCreate):
    validate_category(db, data.category_id)
    product = Product(**data.model_dump(), is_active=False, stock=0)
    return save(db, product, actor_id, "create")


def current_revision(db: Session, product_id: int, expected_revision: int):
    product = get_product(db, product_id, public=False, lock=True)
    if product.revision != expected_revision:
        raise HTTPException(409, "Product changed. Reload before retrying")
    return product


def update_product(
    db: Session,
    actor_id: int,
    product_id: int,
    expected_revision: int,
    data: ProductPatch | ProductCreate,
):
    product = current_revision(db, product_id, expected_revision)
    if product.archived_at:
        raise HTTPException(409, "Archived products cannot be edited")
    changes = data.model_dump(exclude_unset=True)
    if product.is_active:
        validate_publication(db, product, changes)
    elif "category_id" in changes:
        validate_category(db, changes["category_id"])
    if all(getattr(product, k) == v for k, v in changes.items()):
        return admin_view(product)
    product.revision += 1
    for key, value in changes.items():
        setattr(product, key, value)
    return save(db, product, actor_id, "edit")


def transition(
    db: Session, actor_id: int, product_id: int, expected_revision: int, action: str
):
    product = current_revision(db, product_id, expected_revision)
    if product.archived_at:
        if action == "archive":
            return admin_view(product)
        raise HTTPException(409, "Archived products cannot change publication state")
    if action == "publish":
        validate_publication(db, product)
        if product.is_active:
            return admin_view(product)
        product.is_active = True
    elif action == "unpublish":
        if not product.is_active:
            return admin_view(product)
        product.is_active = False
    elif action == "archive":
        product.is_active = False
        product.archived_at = datetime.now(timezone.utc)
    else:
        raise ValueError("Unknown transition")
    product.revision += 1
    return save(db, product, actor_id, action)
