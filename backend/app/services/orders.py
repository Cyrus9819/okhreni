import secrets

from app.models.order import Order, OrderItem
from app.models.product import Product
from app.schemas.order import OrderCreate
from app.services.catalog import public_view
from app.services.inventory import record_locked
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session


def create_order(db: Session, user_id: int, data: OrderCreate):
    if data.payment_method not in {"cod", "esewa", "khalti"}:
        raise HTTPException(400, "Unsupported payment method")
    if len({line.product_id for line in data.items}) != len(data.items):
        raise HTTPException(400, "Duplicate product lines are not allowed")
    try:
        subtotal = 0
        lines = []
        # Lock in a consistent order and refresh any cached objects before
        # checking visibility, price and stock in this same transaction.
        locked = db.scalars(
            select(Product)
            .where(Product.id.in_([line.product_id for line in data.items]))
            .order_by(Product.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        products = {product.id: product for product in locked}
        for line in data.items:
            product = products.get(line.product_id)
            if product is None or public_view(product) is None:
                raise HTTPException(404, f"Product {line.product_id} not found")
            if product.stock < line.quantity:
                raise HTTPException(409, f"Insufficient stock for {product.name}")
            total = product.price_npr * line.quantity
            subtotal += total
            lines.append((product, line.quantity, total))
        delivery_fee = 0 if subtotal >= 5000 else 150
        order = Order(
            user_id=user_id,
            order_number="OKH-" + secrets.token_hex(4).upper(),
            status="pending_confirmation"
            if data.payment_method == "cod"
            else "pending_payment",
            payment_method=data.payment_method,
            payment_status="unpaid",
            subtotal_npr=subtotal,
            delivery_fee_npr=delivery_fee,
            total_npr=subtotal + delivery_fee,
            delivery_address=data.delivery_address,
            customer_phone=data.customer_phone,
        )
        db.add(order)
        db.flush()
        for product, qty, line_total in lines:
            record_locked(
                db, product, -qty, "order", "Order allocation", order_id=order.id
            )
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
        db.commit()
        db.refresh(order)
        return order
    except Exception:
        db.rollback()
        raise
