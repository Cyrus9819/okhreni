from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.models import CartItem, HeldItem, Product, Reservation, User
from app.models.cart import CartMerge
from app.services import availability
from app.services.catalog import get_product, public_view


def active(db, uid):
    return db.scalar(select(Reservation).filter_by(user_id=uid, state="active"))


def logout(db, uid):
    # Caller has locked the account. A grace deadline can only shorten a hold.
    hold = active(db, uid)
    if hold:
        hold.grace_until = availability.now() + 300


def resume(db, uid):
    hold = active(db, uid)
    if hold and hold.grace_until is not None:
        # The grace period can expire while waiting on a competing checkout.
        # Recheck only once no other transaction can reallocate these products.
        lines(db, uid, True)
        if min(hold.expires, hold.grace_until) <= availability.now():
            hold.state = "expired"
        hold.grace_until = None


def release(db, uid, expected_id=None):
    hold = active(db, uid)
    if expected_id is not None and (not hold or hold.id != expected_id):
        raise HTTPException(409, "Checkout changed. Refresh your cart.")
    if hold:
        hold.state = "expired" if hold.expires <= availability.now() else "released"
        db.flush()


def lines(db, uid, lock=False):
    query = (
        select(CartItem, Product)
        .join(Product)
        .where(CartItem.user_id == uid)
        .order_by(Product.id)
    )
    if lock:
        query = query.with_for_update(of=Product).execution_options(
            populate_existing=True
        )
    return db.execute(query).all()


def snapshot(db, uid):
    hold = active(db, uid)
    now = availability.now()
    rows = lines(db, uid)
    held = availability.counts(db, [p.id for _, p in rows], hold.id if hold else None)
    items = []
    for row, p in rows:
        valid = public_view(p) is not None
        items.append(
            dict(
                product_id=p.id,
                rehearsal=valid and p.slug.startswith("demo05-"),
                quantity=row.quantity,
                name=p.name if valid else "Unavailable product",
                image_url=p.image_url if valid else None,
                price_npr=p.price_npr if valid else 0,
                line_total_npr=row.quantity * p.price_npr if valid else 0,
                available=max(0, p.stock - held.get(p.id, 0)) if valid else 0,
            )
        )
    return dict(
        items=items,
        subtotal_npr=sum(i["line_total_npr"] for i in items),
        reservation_id=hold.id if hold and hold.expires > now else None,
        expires=hold.expires if hold else None,
        server_time=now,
    )


def change(db, uid, pid=None, quantity=None, add=False):
    # customer_user locks the owner for every write. Release only on success.
    if pid is None:
        db.execute(delete(CartItem).where(CartItem.user_id == uid))
    else:
        row = db.get(CartItem, (uid, pid))
        if quantity is None:
            if row:
                db.delete(row)
        else:
            p = get_product(db, pid, public=False, lock=True)
            if public_view(p) is None:
                raise HTTPException(404, "Product unavailable")
            if add and row:
                quantity += row.quantity
            hold = active(db, uid)
            taken = availability.counts(db, [pid], hold.id if hold else None)
            if quantity > 30 or quantity > p.stock - taken.get(pid, 0):
                raise HTTPException(409, "Insufficient stock or quantity above 30")
            if not row:
                row = CartItem(user_id=uid, product_id=pid)
                db.add(row)
            row.quantity = quantity
    release(db, uid)
    db.flush()
    result = snapshot(db, uid)
    db.commit()
    return result


def validate(db, rows, hold=None):
    if not rows:
        raise HTTPException(409, "Cart is empty")
    held = availability.counts(db, [p.id for _, p in rows], hold.id if hold else None)
    quoted = {}
    if hold:
        quoted = {
            x.product_id: (x.quantity, x.price_npr, x.revision)
            for x in db.scalars(select(HeldItem).filter_by(reservation_id=hold.id))
        }
    total = 0
    for row, p in rows:
        if public_view(p) is None:
            raise HTTPException(409, "Product unavailable. Update your cart.")
        if row.quantity > p.stock - held.get(p.id, 0):
            raise HTTPException(409, "Insufficient stock. Update your cart.")
        if hold and quoted.pop(p.id, None) != (row.quantity, p.price_npr, p.revision):
            raise HTTPException(
                409, "Product changed. Release and review checkout again."
            )
        total += row.quantity * p.price_npr
    if quoted or total > 2147483647:
        raise HTTPException(409, "Review cart quantities")
    return total


def begin(db, uid):
    db.get(User, uid, with_for_update=True, populate_existing=True)
    rows = lines(db, uid, True)
    hold = active(db, uid)
    if hold and hold.expires <= availability.now():
        release(db, uid)
        hold = None
    validate(db, rows, hold)
    if not hold:
        hold = Reservation(
            user_id=uid,
            state="active",
            expires=availability.now() + settings.reservation_seconds,
        )
        db.add(hold)
        db.flush()
        for row, p in rows:
            db.add(
                HeldItem(
                    reservation_id=hold.id,
                    product_id=p.id,
                    quantity=row.quantity,
                    price_npr=p.price_npr,
                    revision=p.revision,
                )
            )
        db.flush()
    result = snapshot(db, uid)
    db.commit()
    return result


def extend(db, uid, reservation_id, expected_expires):
    """One explicit confirmation per observed deadline, after acquiring locks."""
    rows = lines(db, uid, True)
    hold = active(db, uid)
    if not hold or hold.id != reservation_id or hold.expires != expected_expires:
        raise HTTPException(409, "Checkout changed. Refresh your cart.")
    validate(db, rows, hold)
    if not 0 < hold.expires - availability.now() <= 60:
        raise HTTPException(
            409, "Only an active reservation in its final minute can be extended."
        )
    hold.expires += 600
    db.flush()
    result = snapshot(db, uid)
    db.commit()
    return result


def merge(db, uid, merge_id, items):
    """The customer write dependency holds the owner lock throughout import."""
    wanted = {}
    for item in items:
        wanted[item.product_id] = wanted.get(item.product_id, 0) + item.quantity
    previous = db.get(CartMerge, merge_id)
    if previous:
        if previous.user_id != uid:
            raise HTTPException(409, "Cart already imported into another account")
        return dict(merge_id=merge_id, skipped=previous.skipped)
    receipt = CartMerge(merge_id=merge_id, user_id=uid, skipped=sum(wanted.values()))
    db.add(receipt)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Cart import conflict. Refresh and retry.") from None
    products = db.scalars(
        select(Product)
        .where(Product.id.in_(wanted))
        .order_by(Product.id)
        .with_for_update()
    ).all()
    existing = {
        row.product_id: row
        for row in db.scalars(select(CartItem).where(CartItem.user_id == uid))
    }
    hold = active(db, uid)
    taken = availability.counts(db, list(wanted), hold.id if hold else None)
    for product in products:
        if public_view(product) is None:
            continue
        pid = product.id
        row = existing.get(pid)
        current = row.quantity if row else 0
        added = min(
            wanted[pid], 30 - current, product.stock - taken.get(pid, 0) - current
        )
        if added <= 0:
            continue
        if not row:
            row = CartItem(user_id=uid, product_id=pid)
            db.add(row)
        row.quantity = current + added
        receipt.skipped -= added
    if receipt.skipped < sum(wanted.values()):
        release(db, uid)
    result = dict(merge_id=merge_id, skipped=receipt.skipped)
    db.commit()
    return result
