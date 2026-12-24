from datetime import date, datetime
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.order import OrderOut

Note = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=500,
        pattern=r"^[^\x00-\x1f\x7f]+$",
    ),
]
Short = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        pattern=r"^[^\x00-\x1f\x7f]+$",
    ),
]


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(strict=True, ge=0, le=2147483647)
    note: Note | None = None
    action: Literal["receive", "request", "dispute"]


class Inspection(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    restock: int = Field(ge=0)
    outcome: Note


class Operation(Action):
    verification_method: Short | None = None
    inspection: list[Inspection] | None = Field(
        default=None, min_length=1, max_length=100
    )

    action: Literal[
        "prepare",
        "early",
        "dispatch",
        "attempt",
        "fail",
        "receive",
        "resolve",
        "note",
        "approve",
        "reject",
        "guest_request",
        "return_complete",
        "inspect",
        "refund_reconcile",
        "report",
        "verify",
        "reconcile",
        "payment_failed",
        "refund",
        "refund_sent",
        "refund_cancel",
    ]
    amount: int | None = Field(default=None, strict=True, ge=0, le=2147483647)
    courier: Short | None = None
    contact: Short | None = None
    reference: Short | None = None
    eta: date | None = None


class Event(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    actor_id: int | None
    action: str
    status: str
    payment_status: str
    amount: int | None
    reference: str | None
    note: str | None
    details: dict
    related_id: int | None
    created_at: datetime


class CustomerInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    full_name: str
    email: str
    phone: str | None


class Detail(OrderOut):
    customer: CustomerInfo | None
    guest_name: str | None
    guest_email: str | None
    dispatch_eligible_at: datetime | None
    events: list[Event]
    actions: list[str]
    financials: dict[str, int | None]
