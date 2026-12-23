from typing import Literal

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import admin_user, bearer, current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut
from app.services import accounts, admin_access

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    return accounts.register(
        db, data, request.client.host if request.client else "unknown"
    )


@router.post("/login", response_model=TokenOut)
def login(
    data: LoginIn,
    request: Request,
    audience: Literal["admin", "customer"] | None = None,
    db: Session = Depends(get_db),
):
    address = request.client.host if request.client else "unknown"
    return admin_access.login(
        db, address, data.email.lower(), data.password.get_secret_value(), audience
    )


@router.post("/logout", status_code=204)
def logout(
    user: User = Depends(admin_user),
    credentials=Depends(bearer),
    db: Session = Depends(get_db),
):
    admin_access.logout(db, user, credentials.credentials)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
