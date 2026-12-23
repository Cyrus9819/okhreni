from datetime import datetime

from pydantic import BaseModel, Field


class OrderLineIn(BaseModel):
    product_id: int = Field(strict=True, gt=0, le=2147483647)
    quantity: int = Field(strict=True, gt=0, le=30)


class OrderCreate(BaseModel):
    items: list[OrderLineIn] = Field(min_length=1)
    payment_method: str
    delivery_address: str = Field(min_length=8, max_length=500)
    customer_phone: str = Field(min_length=7, max_length=30)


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
    order_number: str
    status: str
    payment_method: str
    payment_status: str
    subtotal_npr: int
    delivery_fee_npr: int
    total_npr: int
    delivery_address: str
    customer_phone: str
    items: list[OrderItemOut]
    model_config = {"from_attributes": True}
