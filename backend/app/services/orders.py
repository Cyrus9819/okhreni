import json
import secrets
from datetime import datetime, timedelta, timezone

from app.models import CartItem, Order, OrderItem, Reservation, User
from app.schemas.order import OrderCreate
from app.services import accounts, availability, cart
from app.core.config import settings
from app.services.inventory import record_locked
from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.orm import Session


def create_order(db: Session, user_id: int, data: OrderCreate):
    try:
        # Serialize retries on the customer before taking product locks in ID order.
        db.get(User, user_id, with_for_update=True, populate_existing=True)
        hold = db.get(Reservation, data.reservation_id, populate_existing=True)
        if not hold or hold.user_id != user_id:
            raise HTTPException(404, "Checkout not found")
        if hold.state == "converted":
            return db.get(Order, hold.order_id)
        address = accounts.owned(db, user_id, data.address_id)
        rows = cart.lines(db, user_id, True)
        subtotal = cart.validate(db, rows, hold)
        if hold.state != "active" or hold.expires <= availability.now():
            raise HTTPException(
                409, "Reservation expired or released. Start checkout again."
            )
        delivery = {
            k: getattr(address, k)
            for k in (
                "recipient",
                "phone",
                "province",
                "district",
                "municipality",
                "ward",
                "locality",
                "instructions",
            )
        }
        if data.reviewed_address and data.reviewed_address.model_dump() != delivery:
            raise HTTPException(
                409, "Address changed. Refresh your cart and review delivery details."
            )
        order = allocate(
            db, user_id, delivery, rows, subtotal, hold, data.payment_method
        )
        db.execute(delete(CartItem).where(CartItem.user_id == user_id))
        db.commit()
        db.refresh(order)
        return order
    except Exception:
        db.rollback()
        raise


def allocate(db, user_id, delivery, rows, subtotal, hold, method, guest_email=None):
    """Caller holds the owner or guest reservation and sorted product locks."""
    now = datetime.now(timezone.utc)
    order = Order(
        created_at=now,
        updated_at=now,
        dispatch_eligible_at=now + timedelta(hours=settings.dispatch_hold_hours),
        user_id=user_id,
        guest_name=delivery["recipient"] if user_id is None else None,
        guest_email=guest_email,
        order_number="OKH-" + secrets.token_hex(10).upper(),
        status="placed",
        payment_method=method,
        payment_status="unpaid",
        subtotal_npr=subtotal,
        delivery_fee_npr=0,
        delivery_pending=True,
        total_npr=subtotal,
        delivery_address=json.dumps(delivery, ensure_ascii=False),
        customer_phone=delivery["phone"],
    )
    db.add(order)
    db.flush()
    for row, product in rows:
        qty = row.quantity
        line_total = qty * product.price_npr
        record_locked(db, product, -qty, "order", "Order allocation", order_id=order.id)
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                product_name=product.name,
                unit_price_npr=product.price_npr,
                quantity=qty,
                line_total_npr=line_total,
            )
        )
    hold.state = "converted"
    hold.order_id = order.id
    return order
