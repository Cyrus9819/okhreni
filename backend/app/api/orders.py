from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, selectinload

from app.api.deps import admin_user, customer_user
from app.db.session import get_db
from app.models.order import Order
from app.models.user import User
from app.schemas.order import OrderCreate, OrderOut
from app.services.orders import create_order

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderOut, status_code=201)
def place_order(
    data: OrderCreate,
    user: User = Depends(customer_user),
    db: Session = Depends(get_db),
):
    return create_order(db, user.id, data)


@router.get("/mine", response_model=list[OrderOut])
def my_orders(
    offset: int = Query(0, ge=0, le=2147483647),
    limit: int | None = Query(None, ge=1, le=100),
    user: User = Depends(customer_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Order)
        .filter_by(user_id=user.id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("", response_model=list[OrderOut])
def all_orders(_: User = Depends(admin_user), db: Session = Depends(get_db)):
    return db.query(Order).order_by(Order.created_at.desc()).all()
