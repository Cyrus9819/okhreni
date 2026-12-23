from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.deps import admin_user, bearer, current_user
from app.core.security import create_access_token, hash_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut
from app.services import admin_access

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "Email already registered")
    user = User(
        email=email,
        full_name=data.full_name,
        phone=data.phone,
        hashed_password=hash_password(data.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"access_token": create_access_token(str(user.id)), "user": user}


@router.post("/login", response_model=TokenOut)
def login(data: LoginIn, request: Request, db: Session = Depends(get_db)):
    address = request.client.host if request.client else "unknown"
    return admin_access.login(
        db, address, data.email.lower(), data.password.get_secret_value()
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
