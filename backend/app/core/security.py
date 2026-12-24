from time import time
from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
ALGORITHM = "HS256"
ADMIN_IDLE_SECONDS = 10 * 60


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(password, hashed)
    except ValueError:
        # A legacy unusable password must fail closed like an invalid login.
        return False


def create_access_token(subject: str, *, admin: bool = False, version: int = 0) -> str:
    exp = (
        time() + ADMIN_IDLE_SECONDS
        if admin
        else datetime.now(timezone.utc)
        + timedelta(minutes=settings.access_token_expire_minutes)
    )
    return jwt.encode(
        {
            "sub": subject,
            "exp": exp,
            "jti": token_urlsafe(24),
            "admin_session": admin,
            "version": version,
        },
        settings.secret_key,
        algorithm=ALGORITHM,
    )


def decode_token(token: str) -> str | None:
    session = decode_session(token)
    return session[0] if session else None


def decode_session(token: str) -> tuple[str, bool, int] | None:
    try:
        claims = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[ALGORITHM],
            options={"require_exp": True, "require_sub": True},
        )
        if claims["exp"] <= time():
            return None
        subject = claims["sub"]
        admin = claims.get("admin_session", False)
        if type(admin) is not bool:
            return None
        if (
            subject.isascii()
            and subject.isdecimal()
            and len(subject) <= 10
            and 0 < int(subject) <= 2147483647
        ):
            version = claims.get("version")
            if admin or (type(version) is int and version >= 0):
                return subject, admin, version if not admin else 0
    except (JWTError, ValueError, TypeError):
        pass
    return None
