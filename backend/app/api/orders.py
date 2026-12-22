from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.api.deps import current_user, admin_user
from app.models.user import User
from app.models.order import Order
from app.schemas.order import OrderCreate, OrderOut
from app.services.orders import create_order
router = APIRouter(prefix="/orders", tags=["orders"])
@router.post("", response_model=OrderOut, status_code=201)
def place_order(data: OrderCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return create_order(db, user.id, data)
@router.get("/mine", response_model=list[OrderOut])
def my_orders(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(Order).filter_by(user_id=user.id).order_by(Order.created_at.desc()).all()
@router.get("", response_model=list[OrderOut])
def all_orders(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    return db.query(Order).order_by(Order.created_at.desc()).all()
@router.patch("/{order_id}/status")
def update_status(order_id: int, status: str, _: User = Depends(admin_user), db: Session = Depends(get_db)):
    allowed = {"confirmed", "processing", "shipped", "delivered", "cancelled"}
    if status not in allowed: raise HTTPException(400, "Invalid order status")
    order = db.get(Order, order_id)
    if not order: raise HTTPException(404, "Order not found")
    order.status = status; db.commit()
    return {"message": "Order status updated", "status": status}
