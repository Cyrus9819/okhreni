import secrets
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models.product import Product
from app.models.order import Order, OrderItem
from app.schemas.order import OrderCreate
def create_order(db: Session, user_id: int, data: OrderCreate):
    if data.payment_method not in {"cod", "esewa", "khalti"}:
        raise HTTPException(400, "Unsupported payment method")
    if len({line.product_id for line in data.items}) != len(data.items):
        raise HTTPException(400, "Duplicate product lines are not allowed")
    try:
        subtotal = 0
        lines = []
        for line in data.items:
            product = db.query(Product).filter(Product.id == line.product_id, Product.is_active.is_(True)).with_for_update().first()
            if not product: raise HTTPException(404, f"Product {line.product_id} not found")
            if product.stock < line.quantity: raise HTTPException(409, f"Insufficient stock for {product.name}")
            total = product.price_npr * line.quantity
            subtotal += total
            lines.append((product, line.quantity, total))
        delivery_fee = 0 if subtotal >= 5000 else 150
        order = Order(user_id=user_id, order_number="OKH-" + secrets.token_hex(4).upper(),
                      status="pending_confirmation" if data.payment_method == "cod" else "pending_payment",
                      payment_method=data.payment_method, payment_status="unpaid",
                      subtotal_npr=subtotal, delivery_fee_npr=delivery_fee, total_npr=subtotal+delivery_fee,
                      delivery_address=data.delivery_address, customer_phone=data.customer_phone)
        db.add(order); db.flush()
        for product, qty, line_total in lines:
            product.stock -= qty
            db.add(OrderItem(order_id=order.id, product_id=product.id, product_name=product.name,
                             unit_price_npr=product.price_npr, quantity=qty, line_total_npr=line_total))
        db.commit(); db.refresh(order)
        return order
    except Exception:
        db.rollback()
        raise
