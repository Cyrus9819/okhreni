from typing import Literal

from fastapi import APIRouter, Depends, Request, Response, HTTPException
from jose import jwt
from fastapi.responses import JSONResponse
from app.core import security
from app.core.security import ALGORITHM
from app.core.config import settings
from app.api.deps import COOKIE, CUSTOMER_COOKIE, browser_request, customer_user
from sqlalchemy.orm import Session

from app.api.deps import admin_user, bearer, current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut
from app.services import accounts, admin_access

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/register", response_model=TokenOut, status_code=201)
def register(data: RegisterIn, request: Request, db: Session = Depends(get_db)):
    browser = "x-customer-session" in request.headers
    if browser:
        browser_request(request, True)
    result = accounts.register(
        db, data, request.client.host if request.client else "unknown"
    )

    return customer_reply(result, 201) if browser else result


def customer_reply(result, status=200):
    token = result["access_token"]
    response = JSONResponse(
        status_code=status,
        content={
            "remaining": jwt.get_unverified_claims(token)["exp"] - security.time()
        },
    )
    set_session(response, token, CUSTOMER_COOKIE)
    return response


@router.get("/customer-session")
def customer_session(request: Request, user: User = Depends(customer_user)):
    # The dependency validated the signature, role, expiry and session version.
    if request.headers.get("authorization") or CUSTOMER_COOKIE not in request.cookies:
        raise HTTPException(401, "Customer cookie required")
    return {
        "remaining": jwt.get_unverified_claims(request.cookies[CUSTOMER_COOKIE])["exp"]
        - security.time()
    }


def set_session(response, token, name=COOKIE):
    response.set_cookie(
        name,
        token,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="strict",
        path="/api",
    )


@router.post("/login", response_model=TokenOut)
def login(
    data: LoginIn,
    request: Request,
    audience: Literal["admin", "customer"] | None = None,
    db: Session = Depends(get_db),
):
    address = request.client.host if request.client else "unknown"
    if audience == "admin":
        browser_request(request)
    customer_browser = (
        audience == "customer" and "x-customer-session" in request.headers
    )
    if customer_browser:
        browser_request(request, True)
    result = admin_access.login(
        db, address, data.email.lower(), data.password.get_secret_value(), audience
    )

    if customer_browser:
        return customer_reply(result)
    if audience == "admin":
        reply = JSONResponse({"remaining": security.ADMIN_IDLE_SECONDS})
        set_session(reply, result["access_token"])
        return reply
    return result


@router.get("/admin-session")
@router.post("/admin-session")
def session(request: Request, response: Response, user: User = Depends(admin_user)):
    browser_request(request)
    if request.headers.get("authorization") or COOKIE not in request.cookies:
        raise HTTPException(401, "Admin cookie required")
    # The dependency verified this cookie and checked its current grant.
    claims = jwt.get_unverified_claims(request.cookies[COOKIE])
    now = security.time()
    if now >= claims["exp"]:
        raise HTTPException(401, "Session expired")
    if request.method == "POST":
        claims["exp"] = now + security.ADMIN_IDLE_SECONDS
        set_session(
            response, jwt.encode(claims, settings.secret_key, algorithm=ALGORITHM)
        )
    return {"remaining": claims["exp"] - now}


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    user: User = Depends(admin_user),
    credentials=Depends(bearer),
    db: Session = Depends(get_db),
):
    admin_access.logout(
        db, user, credentials.credentials if credentials else request.cookies[COOKIE]
    )
    if not credentials:
        response.delete_cookie(
            COOKIE,
            path="/api",
            httponly=True,
            secure=settings.app_env == "production",
            samesite="strict",
        )


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
