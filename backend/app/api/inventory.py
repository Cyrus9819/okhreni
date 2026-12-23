from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.api.admin import Admin, Database, ProductId
from app.api.catalog import CategorySlug, Offset, Search
from app.api.deps import admin_user
from app.schemas.inventory import Adjustment, Balance, Kind, Movement, State, Threshold
from app.services import inventory

router = APIRouter(
    prefix="/admin/inventory", tags=["inventory"], dependencies=[Depends(admin_user)]
)
Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("", response_model=list[Balance])
def overview(
    db: Database,
    q: Search = None,
    category: CategorySlug = None,
    status: State | None = None,
    offset: Offset = 0,
    limit: Limit = 50,
):
    return inventory.overview(db, q, category, status, offset, limit)


@router.get("/movements", response_model=list[Movement])
def history(
    db: Database,
    product_id: Annotated[int | None, Query(ge=-2147483648, le=2147483647)] = None,
    kind: Kind | None = None,
    sort: Literal["asc", "desc"] = "desc",
    offset: Offset = 0,
    limit: Limit = 50,
):
    return inventory.movements(db, product_id, kind, sort, offset, limit)


@router.post("/{product_id}/adjustments", response_model=Movement, status_code=201)
def adjust(product_id: ProductId, data: Adjustment, db: Database, admin: Admin):
    return inventory.adjust(db, product_id, data, admin.id)


@router.put("/{product_id}/threshold", response_model=Threshold)
def threshold(product_id: ProductId, data: Threshold, db: Database):
    return inventory.threshold(db, product_id, data)
