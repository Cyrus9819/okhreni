from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models import Category
from app.schemas.product import CategoryOut, ProductOut
from app.services import availability, catalog

router = APIRouter(tags=["catalog"])
ProductId = Annotated[int, Path(gt=0, le=2147483647)]
Search = Annotated[str | None, Query(max_length=160, pattern=r"^[^\x00]*$")]
CategorySlug = Annotated[str | None, Query(max_length=90, pattern=r"^[^\x00]*$")]
Offset = Annotated[int, Query(ge=0, le=2147483647)]


@router.get("/products", response_model=list[ProductOut])
def products(
    q: Search = None,
    category: CategorySlug = None,
    offset: Offset = 0,
    limit: Annotated[int | None, Query(ge=1, le=100)] = None,
    db: Session = Depends(get_db),
):
    result = catalog.list_products(
        db,
        public=True,
        status="published",
        q=q,
        category=category,
        offset=offset,
        limit=limit,
    )
    held = availability.counts(db, [p.id for p in result])
    return [
        p.model_copy(update={"stock": max(0, p.stock - held.get(p.id, 0))})
        for p in result
    ]


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.name)).all()


@router.get("/products/{product_id}", response_model=ProductOut)
def product_detail(product_id: ProductId, db: Session = Depends(get_db)):
    product = catalog.get_product(db, product_id, public=True)
    held = availability.counts(db, [product_id])
    return product.model_copy(
        update={"stock": max(0, product.stock - held.get(product_id, 0))}
    )
