import time

from app.models import HeldItem, Reservation
from sqlalchemy import func, select


def now():
    return int(time.time())


def reserved(exclude=None):
    at = now()
    query = (
        select(HeldItem.product_id, func.sum(HeldItem.quantity))
        .join(Reservation)
        .where(
            Reservation.state == "active",
            Reservation.expires > at,
            Reservation.grace_until.is_(None) | (Reservation.grace_until > at),
        )
    )
    if exclude is not None:
        query = query.where(Reservation.id != exclude)
    return query.group_by(HeldItem.product_id)


def counts(db, ids, exclude=None):
    return (
        dict(db.execute(reserved(exclude).where(HeldItem.product_id.in_(ids))).all())
        if ids
        else {}
    )
