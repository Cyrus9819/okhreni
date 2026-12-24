from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    JSON,
    UniqueConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        Index("ix_orders_owner_date", "user_id", "created_at", "id"),
        Index("ix_orders_state_date", "status", "created_at"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    guest_name: Mapped[str | None] = mapped_column(String(120))
    guest_email: Mapped[str | None] = mapped_column(String(255))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    order_number: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(30), default="pending_confirmation")
    payment_method: Mapped[str] = mapped_column(String(30))
    payment_status: Mapped[str] = mapped_column(String(30), default="unpaid")
    subtotal_npr: Mapped[int] = mapped_column(Integer)
    delivery_pending: Mapped[bool] = mapped_column(
        default=False, server_default=false()
    )
    delivery_fee_npr: Mapped[int] = mapped_column(Integer, default=0)
    total_npr: Mapped[int] = mapped_column(Integer)
    delivery_address: Mapped[str] = mapped_column(Text)
    customer_phone: Mapped[str] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    version: Mapped[int] = mapped_column(server_default="0")
    request_status: Mapped[str | None] = mapped_column(String(30))
    decision: Mapped[str | None] = mapped_column(String(500))
    disputed: Mapped[bool] = mapped_column(server_default=false())
    dispatch_eligible_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    items = relationship(
        "OrderItem", back_populates="order", cascade="all, delete-orphan"
    )


class OrderItem(Base):
    __tablename__ = "order_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(160))
    unit_price_npr: Mapped[int] = mapped_column(Integer)
    quantity: Mapped[int] = mapped_column(Integer)
    line_total_npr: Mapped[int] = mapped_column(Integer)
    order = relationship("Order", back_populates="items")


_once = text("action IN ('verify','receive','dispatch','reconcile','approve')")
_settled = text("action='refund_sent'")


class OrderEvent(Base):
    """Append-only operations ledger. related_id links a settlement to its source."""

    __tablename__ = "order_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    version: Mapped[int]
    action: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(30))
    payment_status: Mapped[str] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(String(500))
    reference: Mapped[str | None] = mapped_column(String(100))
    amount: Mapped[int | None]
    related_id: Mapped[int | None] = mapped_column(ForeignKey("order_events.id"))
    details: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        Index(
            "uq_order_once",
            "order_id",
            "action",
            unique=True,
            postgresql_where=_once,
            sqlite_where=_once,
        ),
        Index(
            "uq_refund_sent",
            "related_id",
            unique=True,
            postgresql_where=_settled,
            sqlite_where=_settled,
        ),
        Index(
            "uq_refund_reference",
            "order_id",
            "reference",
            unique=True,
            postgresql_where=_settled,
            sqlite_where=_settled,
        ),
        UniqueConstraint("order_id", "version", name="uq_order_version"),
        CheckConstraint(
            "actor_id IS NOT NULL OR action IN ('request','receive','dispute')",
            name="ck_guest_event",
        ),
        CheckConstraint("amount IS NULL OR amount >= 0", name="ck_event_amount"),
        CheckConstraint("version > 0", name="ck_event_version"),
    )
