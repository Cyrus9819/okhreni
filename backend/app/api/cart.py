from fastapi import APIRouter, Query
from pydantic import UUID4, BaseModel, ConfigDict, Field

from app.api.accounts import Customer, Database
from app.api.catalog import ProductId
from app.services import cart

router = APIRouter(prefix="/cart", tags=["cart"])


class Quantity(BaseModel):
    model_config = ConfigDict(extra="forbid")
    quantity: int = Field(strict=True, ge=1, le=30)


class Line(BaseModel):
    rehearsal: bool
    product_id: int
    name: str
    image_url: str | None
    price_npr: int
    quantity: int
    available: int
    line_total_npr: int


class Cart(BaseModel):
    items: list[Line]
    subtotal_npr: int
    reservation_id: int | None
    expires: int | None
    server_time: int


@router.get("")
def view(db: Database, user: Customer) -> Cart:
    return cart.snapshot(db, user.id)


@router.post("/items/{product_id}")
def add(product_id: ProductId, data: Quantity, db: Database, user: Customer) -> Cart:
    return cart.change(db, user.id, product_id, data.quantity, True)


@router.put("/items/{product_id}")
def update(product_id: ProductId, data: Quantity, db: Database, user: Customer) -> Cart:
    return cart.change(db, user.id, product_id, data.quantity)


@router.delete("/items/{product_id}")
def remove(product_id: ProductId, db: Database, user: Customer) -> Cart:
    return cart.change(db, user.id, product_id)


@router.delete("")
def clear(db: Database, user: Customer) -> Cart:
    return cart.change(db, user.id)


@router.post("/checkout")
def checkout(db: Database, user: Customer) -> Cart:
    return cart.begin(db, user.id)


@router.delete("/checkout")
def cancel(
    db: Database, user: Customer, reservation_id: int = Query(gt=0, le=2147483647)
) -> Cart:
    uid = user.id
    cart.release(db, uid, reservation_id)
    result = cart.snapshot(db, uid)
    db.commit()
    return result


class Renewal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reservation_id: int = Field(strict=True, gt=0, le=2147483647)
    expected_expires: int = Field(strict=True, gt=0, le=9223372036854775807)


@router.post("/checkout/extend")
def extend(db: Database, user: Customer, data: Renewal) -> Cart:
    return cart.extend(db, user.id, data.reservation_id, data.expected_expires)


class GuestLine(Quantity):
    product_id: int = Field(strict=True, gt=0, le=2147483647)


class GuestCart(BaseModel):
    model_config = ConfigDict(extra="forbid")
    merge_id: UUID4
    items: list[GuestLine] = Field(min_length=1, max_length=100)


class Receipt(BaseModel):
    merge_id: str
    skipped: int


@router.post("/merge")
def merge(db: Database, user: Customer, data: GuestCart) -> Receipt:
    return cart.merge(db, user.id, str(data.merge_id), data.items)
