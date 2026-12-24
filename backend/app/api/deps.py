from hmac import compare_digest

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_session
from app.db.session import get_db
from app.models import AdminAccess, User
from app.services.admin_access import fingerprint

bearer = HTTPBearer(auto_error=False)


COOKIE = "okhreni_admin"
CUSTOMER_COOKIE = "okhreni_customer"


def browser_request(request: Request, customer=False):
    # Require a preflight for cross-origin cookie requests, even for uploads.
    origin = request.headers.get("origin")
    if request.headers.get(
        "x-customer-session" if customer else "x-admin-session"
    ) != "1" or (origin and origin not in settings.cors_origin_list):
        raise HTTPException(403, "Untrusted browser request")


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
    request: Request = None,
):
    denied = HTTPException(
        401, "Authentication required", headers={"WWW-Authenticate": "Bearer"}
    )
    token = credentials.credentials if credentials else None
    customer = False
    if not token and request:
        customer = "x-customer-session" in request.headers
        if customer or "x-admin-session" in request.headers:
            if customer and "x-admin-session" in request.headers:
                raise denied
            browser_request(request, customer)
            token = request.cookies.get(CUSTOMER_COOKIE if customer else COOKIE)
    if not token or len(token) > 4096:
        raise denied
    session = decode_session(token)
    if not session:
        raise denied
    subject, admin_session, version = session
    if not credentials and admin_session == customer:
        raise denied
    # Serialize address/default and session changes on the owner. For inventory
    # writes retain the user and grant until the movement commits.
    lock = (
        request is not None
        and request.method not in ("GET", "HEAD")
        and (
            not admin_session
            or request.url.path.startswith(
                ("/api/admin/inventory/", "/api/admin/orders/")
            )
        )
    )
    user = db.get(User, int(subject), populate_existing=True, with_for_update=lock)
    if not user or not user.is_active or admin_session != (user.role == "admin"):
        raise denied
    if not admin_session and (
        user.role != "customer" or user.session_version != version
    ):
        raise denied
    if user.role == "admin":
        grant = db.get(
            AdminAccess, user.id, populate_existing=True, with_for_update=lock
        )
        if (
            not grant
            or not grant.token_digest
            or not compare_digest(grant.token_digest, fingerprint(token))
        ):
            raise denied
    return user


def admin_user(user: User = Depends(current_user)):
    if user.role != "admin":
        raise HTTPException(403, "Administrator access required")
    return user


def customer_user(user: User = Depends(current_user)):
    if user.role != "customer":
        raise HTTPException(403, "Customer access required")
    return user
