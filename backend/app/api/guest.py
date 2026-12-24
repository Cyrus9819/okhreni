"""One opaque, high-entropy capability per reservation, never in a URL."""

import hashlib
import hmac
import secrets
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.accounts import Database
from app.api.cart import GuestLine
from app.api.deps import bearer
from app.core.config import settings
from app.models import HeldItem, Order, Product, Reservation
from app.schemas.auth import AddressIn, Email
from app.services import availability, cart, orders, operations
from app.schemas.operations import Action
from app.services.admin_access import throttle

router = APIRouter(prefix="/guest", tags=["guest checkout"])
Token = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]


class Delivery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    address: AddressIn
    email: Email | None = None
    payment_method: Literal["cod"]


class Review(Delivery):
    items: list[GuestLine] = Field(min_length=1, max_length=100)


class Receipt(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version: int
    disputed: bool
    request_status: str | None
    order_number: str
    status: str
    payment_status: str
    total_npr: int
    delivery_pending: bool


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def fingerprint(data):
    delivery = Delivery(**data.model_dump(exclude={"items"}))
    return hmac.digest(
        settings.secret_key.encode(), delivery.model_dump_json().encode(), "sha256"
    ).hex()


def owned(db, token, lock=True):
    key = token.credentials if token else ""
    if len(key) == 43 and key.isascii():
        stmt = select(Reservation).filter_by(guest_digest=digest(key), user_id=None)
        hold = db.scalar(stmt.with_for_update() if lock else stmt)
        if hold:
            return hold
    raise HTTPException(404, "Guest checkout not found")


def locked(db, lines):
    items = {i.product_id: i for i in lines}
    products = db.scalars(
        select(Product)
        .where(Product.id.in_(items))
        .order_by(Product.id)
        .with_for_update()
    ).all()
    if len(items) != len(lines) or len(products) != len(items):
        raise HTTPException(409, "Review unavailable or duplicate cart lines")
    return [(items[p.id], p) for p in products]


@router.post("/review")
def review(data: Review, request: Request, db: Database):
    peer = request.client.host if request.client else "unknown"
    throttle(db, "guest:" + peer, "guest-review:" + peer)
    rows = locked(db, data.items)
    total = cart.validate(db, rows)
    code = secrets.token_urlsafe(32)
    hold = Reservation(
        guest_digest=digest(code),
        review_digest=fingerprint(data),
        state="active",
        expires=availability.now() + settings.reservation_seconds,
    )
    db.add(hold)
    db.flush()
    items = []
    for line, p in rows:
        db.add(
            HeldItem(
                reservation_id=hold.id,
                product_id=p.id,
                quantity=line.quantity,
                price_npr=p.price_npr,
                revision=p.revision,
            )
        )
        items.append(dict(name=p.name, quantity=line.quantity, price_npr=p.price_npr))
    result = dict(
        code=code,
        items=items,
        address=data.address,
        email=data.email,
        total_npr=total,
        expires=hold.expires,
    )
    db.commit()
    return result


@router.post("/confirm", response_model=Receipt)
def confirm(data: Delivery, token: Token, db: Database):
    hold = owned(db, token)
    if hold.state == "converted":
        return db.get(Order, hold.order_id)
    if hold.state != "active" or not hmac.compare_digest(
        hold.review_digest, fingerprint(data)
    ):
        raise HTTPException(409, "Review delivery details again")
    lines = db.scalars(select(HeldItem).filter_by(reservation_id=hold.id)).all()
    rows = locked(db, lines)
    total = cart.validate(db, rows, hold)
    if hold.expires <= availability.now():
        raise HTTPException(409, "Reservation expired. Review your cart again.")
    order = orders.allocate(
        db,
        None,
        data.address.model_dump(),
        rows,
        total,
        hold,
        data.payment_method,
        data.email,
    )
    db.commit()
    return order


@router.delete("/review", status_code=204)
def release(token: Token, db: Database):
    hold = owned(db, token)
    if hold.state == "converted":
        raise HTTPException(409, "Order already placed. Look up the receipt.")
    hold.state = "released"
    db.commit()


@router.get("/receipt", response_model=Receipt)
def receipt(token: Token, db: Database):
    hold = owned(db, token, False)
    if hold.state != "converted":
        raise HTTPException(404, "Guest checkout not found")
    return db.get(Order, hold.order_id)


@router.post("/actions", response_model=Receipt)
def guest_action(data: Action, token: Token, db: Database):
    hold = owned(db, token)
    if hold.state != "converted":
        raise HTTPException(404, "Guest checkout not found")
    return operations.apply(db, hold.order_id, None, data, guest_hold=hold)
