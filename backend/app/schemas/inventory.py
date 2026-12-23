from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.schemas.product import visible_name

Quantity = Annotated[int, Field(strict=True, ge=0, le=2147483647)]
State = Literal["in", "low", "out"]
Kind = Literal["increase", "decrease", "set", "order"]


class Adjustment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["increase", "decrease", "set"]
    quantity: Quantity
    expected_stock: (
        Annotated[int, Field(strict=True, ge=-2147483648, le=2147483647)] | None
    ) = None
    reason: Annotated[
        str,
        Field(min_length=1, max_length=500, pattern=r"^[^\x00-\x1f\x7f]+$"),
        AfterValidator(visible_name),
    ]


class Threshold(BaseModel):
    model_config = ConfigDict(extra="forbid")
    low_stock_threshold: Quantity


class Balance(Threshold):
    available: int
    id: int
    name: str
    image_url: str | None
    stock: int
    status: State
    publication: Literal["published", "draft", "archived"]
    last_adjusted: datetime | None


class Movement(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: int
    before_qty: int
    after_qty: int
    delta: int
    kind: Kind
    reason: str
    actor_id: int | None
    order_id: int | None
    created_at: datetime
