from app.core.security import create_access_token, hash_password, verify_password
from app.models import Address, User
from app.services.admin_access import throttle
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError


def register(db, data, peer):
    throttle(db, "registration:" + peer, data.email + ":registration")
    user = User(
        email=data.email,
        full_name=data.full_name,
        phone=data.phone,
        role="customer",
        hashed_password=hash_password(data.password.get_secret_value()),
    )
    # New registrations always store the normalized key. Preserve older
    # mixed-case identities without allowing a second account over them.
    if (
        db.scalar(select(User.id).where(func.lower(User.email) == data.email))
        is not None
    ):
        raise HTTPException(409, "Email already registered")
    db.add(user)
    try:
        db.flush()
        token = create_access_token(str(user.id), version=user.session_version)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Email already registered") from None
    return {"access_token": token, "user": user}


def change_password(db, user, data, peer):
    # Release the authentication transaction before both expensive bcrypt calls.
    uid, version, encoded, email = (
        user.id,
        user.session_version,
        user.hashed_password,
        user.email,
    )
    db.rollback()
    throttle(db, "password:" + peer, email + ":password")
    current = data.current_password.get_secret_value()
    if (
        "\x00" in current
        or len(current.encode()) > 72
        or not verify_password(current, encoded)
    ):
        raise HTTPException(400, "Incorrect current password")
    replacement = hash_password(data.new_password.get_secret_value())
    with db.begin():
        locked = db.get(User, uid, with_for_update=True, populate_existing=True)
        if (
            not locked
            or locked.role != "customer"
            or not locked.is_active
            or locked.session_version != version
            or locked.hashed_password != encoded
        ):
            raise HTTPException(401, "Sign in again")
        # The database trigger advances the session version on hash changes.
        locked.hashed_password = replacement


def addresses(db, uid):
    return db.scalars(
        select(Address)
        .where(Address.user_id == uid)
        .order_by(Address.is_default.desc(), Address.id)
    ).all()


def owned(db, uid, address_id):
    row = db.scalar(
        select(Address).where(Address.id == address_id, Address.user_id == uid)
    )
    if row is None:
        raise HTTPException(404, "Address not found")
    return row


def save_address(db, uid, data, address_id=None):
    # All address writes hold the same owner lock from current_user.
    if address_id is None:
        first = (
            db.scalar(select(Address.id).where(Address.user_id == uid).limit(1)) is None
        )
        row = Address(user_id=uid, is_default=first)
        db.add(row)
    else:
        row = owned(db, uid, address_id)
    for name, value in data.model_dump().items():
        setattr(row, name, value)
    db.commit()
    return row


def make_default(db, uid, address_id):
    row = owned(db, uid, address_id)
    if not row.is_default:
        previous = db.scalar(
            select(Address).where(Address.user_id == uid, Address.is_default)
        )
        if previous:
            previous.is_default = False
            db.flush()
        row.is_default = True
    db.commit()
    return row


def remove(db, uid, address_id):
    row = owned(db, uid, address_id)
    promote = row.is_default
    db.delete(row)
    db.flush()
    if promote:
        next_row = db.scalar(
            select(Address).where(Address.user_id == uid).order_by(Address.id).limit(1)
        )
        if next_row:
            next_row.is_default = True
    db.commit()
