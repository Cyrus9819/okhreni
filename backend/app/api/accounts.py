from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import customer_user, CUSTOMER_COOKIE
from app.core.config import settings
from app.db.session import get_db
from app.models import User
from app.schemas.auth import AddressIn, AddressOut, ChangePassword, Profile, UserOut
from app.services import accounts, cart

router = APIRouter(prefix="/customer", tags=["customer"])
Customer = Annotated[User, Depends(customer_user)]
Database = Annotated[Session, Depends(get_db)]
AddressId = Annotated[int, Path(gt=0, le=2147483647)]


@router.get("/profile", response_model=UserOut)
def profile(user: Customer):
    return user


@router.patch("/profile", response_model=UserOut)
def update_profile(user: Customer, db: Database, data: Profile):
    user.full_name = data.full_name
    db.commit()
    return user


def forget(request: Request, response: Response):
    if not request.headers.get("authorization"):
        response.delete_cookie(
            CUSTOMER_COOKIE,
            path="/api",
            httponly=True,
            secure=settings.app_env == "production",
            samesite="strict",
        )


@router.post("/password", status_code=204)
def password(
    user: Customer,
    db: Database,
    data: ChangePassword,
    request: Request,
    response: Response,
):
    accounts.change_password(
        db, user, data, request.client.host if request.client else "unknown"
    )
    forget(request, response)


@router.post("/logout", status_code=204)
def logout(user: Customer, db: Database, request: Request, response: Response):
    cart.logout(db, user.id)
    user.session_version += 1
    db.commit()
    forget(request, response)


@router.get("/addresses", response_model=list[AddressOut])
def addresses(user: Customer, db: Database):
    return accounts.addresses(db, user.id)


@router.post("/addresses", response_model=AddressOut, status_code=201)
def create(user: Customer, db: Database, data: AddressIn):
    return accounts.save_address(db, user.id, data)


@router.put("/addresses/{address_id}", response_model=AddressOut)
def edit(address_id: AddressId, user: Customer, db: Database, data: AddressIn):
    return accounts.save_address(db, user.id, data, address_id)


@router.put("/addresses/{address_id}/default", response_model=AddressOut)
def default(address_id: AddressId, user: Customer, db: Database):
    return accounts.make_default(db, user.id, address_id)


@router.delete("/addresses/{address_id}", status_code=204)
def delete(address_id: AddressId, user: Customer, db: Database):
    accounts.remove(db, user.id, address_id)
