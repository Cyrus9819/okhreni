from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CartItem(Base):
    __tablename__ = "cart_items"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(CheckConstraint("quantity BETWEEN 1 AND 30"))


class Reservation(Base):
    __tablename__ = "reservations"
    id: Mapped[int] = mapped_column(primary_key=True)
    guest_digest: Mapped[str | None] = mapped_column(String(64), unique=True)
    review_digest: Mapped[str | None] = mapped_column(String(64))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    expires: Mapped[int] = mapped_column(BigInteger)
    grace_until: Mapped[int | None] = mapped_column(BigInteger)
    state: Mapped[str] = mapped_column(String(12))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), unique=True)
    __table_args__ = (
        Index(
            "uq_active_checkout",
            "user_id",
            unique=True,
            postgresql_where=text("state='active'"),
            sqlite_where=text("state='active'"),
        ),
        CheckConstraint(
            "(state='converted' AND order_id IS NOT NULL) OR (state IN ('active','expired','released') AND order_id IS NULL)"
        ),
    )


class HeldItem(Base):
    __tablename__ = "held_items"
    reservation_id: Mapped[int] = mapped_column(
        ForeignKey("reservations.id"), primary_key=True
    )
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id"), primary_key=True, index=True
    )
    quantity: Mapped[int] = mapped_column(CheckConstraint("quantity BETWEEN 1 AND 30"))
    price_npr: Mapped[int] = mapped_column(CheckConstraint("price_npr>0"))
    revision: Mapped[int]


class CartMerge(Base):
    """Receipt for one browser snapshot. Replays cannot append it again."""

    __tablename__ = "cart_merges"
    merge_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    skipped: Mapped[int]
