from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import AddressIn


class OrderCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    payment_method: Literal["cod"] = "cod"
    reviewed_address: AddressIn | None = None
    reservation_id: int = Field(strict=True, gt=0, le=2147483647)
    address_id: int = Field(strict=True, gt=0, le=2147483647)


class OrderItemOut(BaseModel):
    product_id: int
    product_name: str
    unit_price_npr: int
    quantity: int
    line_total_npr: int
    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: int
    created_at: datetime
    version: int
    request_status: str | None
    decision: str | None
    disputed: bool
    dispatched_at: datetime | None
    received_at: datetime | None
    updated_at: datetime | None
    order_number: str
    status: str
    payment_method: str
    payment_status: str
    subtotal_npr: int
    delivery_pending: bool
    delivery_fee_npr: int
    total_npr: int
    delivery_address: str
    customer_phone: str
    items: list[OrderItemOut]
    model_config = {"from_attributes": True}
