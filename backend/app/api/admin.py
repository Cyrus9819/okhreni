from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.api.catalog import CategorySlug, Offset, Search
from app.api.deps import admin_user
from app.db.session import get_db
from app.models import User
from app.schemas.product import AdminProduct, ProductCreate, ProductPatch, Status
from app.services import catalog

router = APIRouter(
    prefix="/admin/products",
    tags=["administration"],
    dependencies=[Depends(admin_user)],
)
Admin = Annotated[User, Depends(admin_user)]
ProductId = Annotated[int, Path(ge=-2147483648, le=2147483647)]
Revision = Annotated[int, Query(gt=0, le=2147483647)]
Database = Annotated[Session, Depends(get_db)]


@router.get("", response_model=list[AdminProduct])
def products(
    db: Database,
    q: Search = None,
    category: CategorySlug = None,
    status: Status | None = None,
    offset: Offset = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    return catalog.list_products(
        db, status=status, q=q, category=category, offset=offset, limit=limit
    )


@router.get("/{product_id}", response_model=AdminProduct)
def detail(product_id: ProductId, db: Database):
    return catalog.admin_view(catalog.get_product(db, product_id, public=False))


@router.post("", response_model=AdminProduct, status_code=201)
def create(data: ProductCreate, actor: Admin, db: Database):
    return catalog.create_product(db, actor.id, data)


@router.patch("/{product_id}", response_model=AdminProduct)
def edit(
    product_id: ProductId,
    expected_revision: Revision,
    data: ProductPatch,
    actor: Admin,
    db: Database,
):
    return catalog.update_product(db, actor.id, product_id, expected_revision, data)


@router.put("/{product_id}", response_model=AdminProduct)
def replace(
    product_id: ProductId,
    expected_revision: Revision,
    data: ProductCreate,
    actor: Admin,
    db: Database,
):
    return catalog.update_product(db, actor.id, product_id, expected_revision, data)


@router.post("/{product_id}/publish", response_model=AdminProduct)
def publish(
    product_id: ProductId, expected_revision: Revision, actor: Admin, db: Database
):
    return catalog.transition(db, actor.id, product_id, expected_revision, "publish")


@router.post("/{product_id}/unpublish", response_model=AdminProduct)
def unpublish(
    product_id: ProductId, expected_revision: Revision, actor: Admin, db: Database
):
    return catalog.transition(db, actor.id, product_id, expected_revision, "unpublish")


@router.post("/{product_id}/archive")
@router.delete("/{product_id}")
def archive(
    product_id: ProductId, expected_revision: Revision, actor: Admin, db: Database
):
    catalog.transition(db, actor.id, product_id, expected_revision, "archive")
    return {"message": "Product archived"}
