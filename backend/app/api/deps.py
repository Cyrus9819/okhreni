from hmac import compare_digest

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_session
from app.db.session import get_db
from app.models import AdminAccess, User
from app.services.admin_access import fingerprint

bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
    request: Request = None,
):
    denied = HTTPException(
        401, "Authentication required", headers={"WWW-Authenticate": "Bearer"}
    )
    if not credentials or len(credentials.credentials) > 4096:
        raise denied
    token = credentials.credentials
    session = decode_session(token)
    if not session:
        raise denied
    subject, admin_session, version = session
    # Serialize address/default and session changes on the owner. For inventory
    # writes retain the user and grant until the movement commits.
    lock = (
        request is not None
        and request.method not in ("GET", "HEAD")
        and (not admin_session or request.url.path.startswith("/api/admin/inventory/"))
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
