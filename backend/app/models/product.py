from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

from app.db.base import Base


class _PostgresProductTimestamp(TypeDecorator):
    """Project ISO strings before psycopg attempts datetime conversion.

    PostgreSQL to_json preserves infinities and extended years. Only the
    result projection changes, so writes, sorting and predicates stay native.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def column_expression(self, column):
        return func.to_json(column, type_=self)

    def process_result_value(self, value, dialect):
        if not isinstance(value, str):
            return value
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return value


_product_timestamp = DateTime(timezone=True).with_variant(
    _PostgresProductTimestamp(), "postgresql"
)


class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True)
    slug: Mapped[str] = mapped_column(String(90), unique=True)
    products = relationship("Product", back_populates="category")


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("categories.id"), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160))
    slug: Mapped[str] = mapped_column(String(180), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    price_npr: Mapped[int] = mapped_column(Integer)
    stock: Mapped[int] = mapped_column(Integer, default=0)
    low_stock_threshold: Mapped[int] = mapped_column(
        Integer,
        CheckConstraint("low_stock_threshold >= 0", name="ck_threshold"),
        server_default="5",
    )
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime | str] = mapped_column(
        _product_timestamp, nullable=False, server_default=func.now()
    )
    revision: Mapped[int] = mapped_column(Integer, server_default="1", nullable=False)
    archived_at: Mapped[datetime | str | None] = mapped_column(
        _product_timestamp,
        CheckConstraint(
            "archived_at IS NULL OR NOT is_active", name="ck_product_archive"
        ),
    )
    category = relationship("Category", back_populates="products")
