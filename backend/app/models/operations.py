from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"))
    before_qty: Mapped[int]
    delta: Mapped[int]
    after_qty: Mapped[int]
    kind: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    product = relationship("Product")
    actor = relationship("User")
    order = relationship("Order")
    __table_args__ = (
        Index("ix_movements_product_date", "product_id", "created_at", "id"),
        Index("ix_movements_date", "created_at", "id"),
        CheckConstraint(
            "after_qty >= 0 AND delta <> 0 AND after_qty = before_qty + delta AND length(trim(reason)) > 0",
            name="ck_movement_amount",
        ),
        CheckConstraint(
            "(kind = 'order' AND actor_id IS NULL AND order_id IS NOT NULL AND delta < 0) OR (actor_id IS NOT NULL AND order_id IS NULL AND (kind = 'set' OR (kind = 'increase' AND delta > 0) OR (kind = 'decrease' AND delta < 0)))",
            name="ck_movement_source",
        ),
    )


class Address(Base):
    __tablename__ = "customer_addresses"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    recipient: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str] = mapped_column(String(20))
    province: Mapped[str] = mapped_column(String(120))
    district: Mapped[str] = mapped_column(String(120))
    municipality: Mapped[str] = mapped_column(String(120))
    ward: Mapped[int]
    locality: Mapped[str] = mapped_column(String(200))
    instructions: Mapped[str] = mapped_column(String(500))
    is_default: Mapped[bool]
    owner = relationship("User")
    __table_args__ = (
        CheckConstraint("ward BETWEEN 1 AND 99", name="ck_address_ward"),
        Index(
            "uq_address_default",
            "user_id",
            unique=True,
            sqlite_where=text("is_default"),
            postgresql_where=text("is_default"),
        ),
    )
