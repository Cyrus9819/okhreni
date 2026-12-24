from datetime import date, datetime, time, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select, or_
from sqlalchemy.orm import selectinload
from app.api.accounts import Customer
from app.api.admin import Admin, Database, ProductId
from app.api.catalog import Offset, Search
from app.models import User, Order, Product
from app.models.order import OrderEvent
from app.schemas.operations import Action, Operation, Detail, CustomerInfo
from app.schemas.order import OrderOut
from app.services import operations as ops

router = APIRouter(tags=["operations"])


def midnight(day):
    if not 1900 <= day.year <= 9998:
        raise HTTPException(422, "Check date")
    return datetime.combine(day, time.min, ops.NEPAL).astimezone(timezone.utc)


def live():
    return Order.status.in_(ops.LIVE) & Order.request_status.is_distinct_from(
        "returned"
    )


def needs_inspection():
    return (Order.request_status == "returned") & ~select(OrderEvent.id).where(
        OrderEvent.order_id == Order.id, OrderEvent.action == "inspect"
    ).exists()


def outstanding_cash():
    # A courier report needs verification, then the business must reconcile it.
    def has(action):
        return (
            select(OrderEvent.id)
            .where(OrderEvent.order_id == Order.id, OrderEvent.action == action)
            .exists()
        )

    return has("report") & ~has("reconcile")


@router.get("/admin/summary")
def summary(db: Database, admin: Admin):
    today = midnight(ops.now().astimezone(ops.NEPAL).date())

    def num(*where):
        return func.count().filter(*where)

    result = (
        db.execute(
            select(
                num(live()).label("live"),
                num(
                    Order.status.in_(("placed", "pending_confirmation", "confirmed"))
                ).label("placed"),
                num(Order.status.in_(("preparing", "processing"))).label("preparing"),
                num(Order.status.in_(ops.TRANSIT)).label("dispatched"),
                num(Order.status.in_(ops.TRANSIT), Order.received_at.is_(None)).label(
                    "awaiting_confirmation"
                ),
                num(
                    Order.received_at >= today,
                    Order.received_at < today + timedelta(days=1),
                ).label("received_today"),
                num(
                    Order.payment_method == "cod",
                    Order.payment_status == "unpaid",
                    Order.status != "cancelled",
                    Order.request_status.is_distinct_from("returned")
                    | Order.status.in_(ops.RECEIVED),
                ).label("pending_cod"),
                num(Order.request_status == "pending").label("requests"),
                num(Order.disputed).label("disputes"),
                num(Order.status == "delivery_failed").label("failed_deliveries"),
                num(outstanding_cash()).label("unreconciled"),
            )
        )
        .mappings()
        .one()
    )
    verified = db.scalar(
        select(func.count())
        .select_from(OrderEvent)
        .where(OrderEvent.action == "verify")
    )
    low = db.scalar(
        select(func.count())
        .select_from(Product)
        .where(
            Product.archived_at.is_(None),
            Product.stock > 0,
            Product.stock <= Product.low_stock_threshold,
        )
    )
    return dict(result, verified=verified, low_stock=low)


@router.get("/admin/customers", response_model=list[CustomerInfo])
def customers(db: Database, admin: Admin, q: Search = None, offset: Offset = 0):
    query = select(User).where(User.role == "customer")
    if q:
        query = query.where(
            or_(
                *(
                    f.icontains(q, autoescape=True)
                    for f in (User.full_name, User.phone, User.email)
                )
            )
        )
    return db.scalars(query.order_by(User.id.desc()).offset(offset).limit(21)).all()


@router.get("/admin/orders", response_model=list[OrderOut])
def orders(
    db: Database,
    admin: Admin,
    q: Search = None,
    scope: Literal["live", "history", "attention", "all"] = "live",
    status: Search = None,
    payment_status: Search = None,
    day: date | None = None,
    customer_id: int | None = Query(None, gt=0, le=2147483647),
    offset: Offset = 0,
):
    query = select(Order).outerjoin(User).options(selectinload(Order.items))
    if scope == "live":
        query = query.where(live())
    if scope == "history":
        query = query.where(~live())
    if scope == "attention":
        query = query.where(
            or_(
                Order.request_status.in_(("pending", "return_approved")),
                Order.disputed,
                needs_inspection(),
                live() & (Order.status == "delivery_failed"),
                outstanding_cash(),
                Order.payment_status.in_(("failed", "refund_pending")),
                (Order.status.in_(ops.RECEIVED) & (Order.payment_status == "unpaid")),
            )
        )
    if q:
        query = query.where(
            or_(
                *(
                    f.icontains(q, autoescape=True)
                    for f in (
                        Order.order_number,
                        Order.guest_name,
                        User.full_name,
                        User.phone,
                        Order.customer_phone,
                    )
                )
            )
        )
    if payment_status:
        query = query.where(Order.payment_status == payment_status)
    if customer_id:
        query = query.where(Order.user_id == customer_id)
    if status:
        query = query.where(Order.status == status)
    if day:
        start = midnight(day)
        query = query.where(
            Order.created_at >= start, Order.created_at < start + timedelta(days=1)
        )
    return db.scalars(
        query.order_by(Order.created_at.desc(), Order.id.desc())
        .offset(offset)
        .limit(21)
    ).all()


@router.get("/admin/orders/{order_id}", response_model=Detail)
def inspect_order(order_id: ProductId, db: Database, admin: Admin):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    return ops.detail(db, order)


@router.post("/admin/orders/{order_id}/actions", response_model=OrderOut)
def manage(order_id: ProductId, data: Operation, db: Database, admin: Admin):
    return ops.apply(db, order_id, admin, data)


@router.post("/orders/{order_id}/actions", response_model=OrderOut)
def customer_action(order_id: ProductId, data: Action, db: Database, user: Customer):
    return ops.apply(db, order_id, user, data)
