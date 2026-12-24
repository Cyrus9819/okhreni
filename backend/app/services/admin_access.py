import hmac
from jose import jwt, JWTError
import time
from hashlib import sha256
from secrets import token_urlsafe

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import AdminAccess, LoginBucket, User
from app.services import cart
from fastapi import HTTPException
from sqlalchemy import case, delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Pay the same bcrypt cost even for an unknown identity.
DUMMY_HASH = hash_password(token_urlsafe(32))


def fingerprint(token: str) -> str:
    # Renewals retain the signed session ID. This is only a digest lookup,
    # never authentication: current_user verifies signature and expiry first.
    try:
        sid = jwt.get_unverified_claims(token).get("jti")
    except JWTError:
        sid = None
    return sha256((sid or token).encode()).hexdigest()


WINDOW_SECONDS = 60


def login_window() -> int:
    return int(time.time()) // WINDOW_SECONDS


def bucket_key(subject: str) -> str:
    return hmac.digest(settings.secret_key.encode(), subject.encode(), "sha256").hex()


def throttle(db: Session, address: str, email: str) -> tuple[int, list[str]]:
    """Reserve both budgets before bcrypt. Only successful issuance refunds them."""
    window = login_window()
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    keys = []
    with db.begin():
        db.execute(delete(LoginBucket).where(LoginBucket.window < window - 1))
        # Always acquire IP before email, including on refund. IP-blocked clients
        # cannot charge further accounts. Email-blocked attempts still cost IP.
        for subject, maximum in [(f"ip:{address}", 30), (f"email:{email}", 8)]:
            key = bucket_key(subject)
            statement = insert(LoginBucket).values(key=key, window=window, attempts=1)
            statement = statement.on_conflict_do_update(
                index_elements=[LoginBucket.key],
                set_={
                    "window": window,
                    "attempts": case(
                        (LoginBucket.window == window, LoginBucket.attempts + 1),
                        else_=1,
                    ),
                },
                where=(LoginBucket.window < window)
                | ((LoginBucket.window == window) & (LoginBucket.attempts < maximum)),
            ).returning(LoginBucket.attempts)
            if db.scalar(statement) is None:
                break
            keys.append(key)
    if len(keys) != 2:
        raise HTTPException(
            429,
            "Too many login attempts",
            headers={
                "Retry-After": str(WINDOW_SECONDS - int(time.time()) % WINDOW_SECONDS)
            },
        )
    return window, keys


def login(
    db: Session, address: str, email: str, password: str, audience: str | None = None
):
    window, keys = throttle(db, address, email)
    with db.begin():
        snapshot = db.execute(
            select(User.id, User.hashed_password, User.role, User.is_active).where(
                User.email == email
            )
        ).one_or_none()
    denied = HTTPException(401, "Incorrect email or password")
    if "\x00" in password or len(password.encode()) > 72:
        raise denied
    matches = verify_password(
        password, snapshot.hashed_password if snapshot else DUMMY_HASH
    )
    if (
        not matches
        or not snapshot
        or not snapshot.is_active
        or snapshot.role not in ("customer", "admin")
        or (audience and snapshot.role != audience)
    ):
        raise denied

    with db.begin():
        user = db.get(User, snapshot.id, with_for_update=True, populate_existing=True)
        if (
            not user
            or user.email != email
            or not user.is_active
            or user.role != snapshot.role
            or user.hashed_password != snapshot.hashed_password
        ):
            raise denied
        admin = user.role == "admin"
        if admin:
            access = db.get(
                AdminAccess, user.id, with_for_update=True, populate_existing=True
            )
            if not access:
                raise denied
        token = create_access_token(
            str(user.id), admin=admin, version=user.session_version
        )
        if admin:
            access.token_digest = fingerprint(token)
        else:
            cart.resume(db, user.id)
        for key in keys:
            db.execute(
                update(LoginBucket)
                .where(
                    LoginBucket.key == key,
                    LoginBucket.window == window,
                    LoginBucket.attempts > 0,
                )
                .values(attempts=LoginBucket.attempts - 1)
            )
    return {"access_token": token, "user": user}


def logout(db: Session, user: User, token: str) -> None:
    # A concurrent new login must not be revoked by an earlier request.
    db.execute(
        update(AdminAccess)
        .where(
            AdminAccess.user_id == user.id,
            AdminAccess.token_digest == fingerprint(token),
        )
        .values(token_digest=None)
    )
    db.commit()


def provision(db: Session, email: str, password: str, *, rotate: bool = False):
    if (
        "\x00" in password
        or len(password) < 15
        or len(password.encode()) > 72
        or not password.strip()
    ):
        raise ValueError("Use at least 15 characters and at most 72 UTF-8 bytes")
    hashed = hash_password(password)
    try:
        with db.begin():
            user = db.scalar(select(User).where(User.email == email).with_for_update())
            if rotate:
                if not user or user.role != "admin" or not user.is_active:
                    raise ValueError(
                        "Rotation requires an existing active administrator"
                    )
            elif user:
                raise ValueError("Address already in use")
            else:
                user = User(
                    email=email, full_name="OKHRENI Administrator", role="admin"
                )
                db.add(user)
            user.hashed_password = hashed
            db.flush()
            access = db.get(AdminAccess, user.id, with_for_update=True)
            if access:
                access.token_digest = None
            else:
                db.add(AdminAccess(user_id=user.id))
    except IntegrityError:
        raise ValueError("Address already in use") from None
