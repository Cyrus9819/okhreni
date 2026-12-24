"""Order commands serialize on the order, then lock inventory in product ID order."""

from datetime import datetime, timedelta, timezone
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import InventoryMovement, Order, Product, User
from app.models.order import OrderEvent
from app.schemas.order import OrderOut
from app.core.config import settings
from app.services.inventory import record_locked

NEPAL = timezone(timedelta(hours=5, minutes=45))
PRE = ("placed", "pending_confirmation", "confirmed", "preparing", "processing")
TRANSIT = ("dispatched", "shipped")
RECEIVED = ("received", "delivered")
LIVE = (*PRE, *TRANSIT, "delivery_failed")


def now():
    return datetime.now(timezone.utc)


def utc(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def eligible(order):
    return order.dispatch_eligible_at or utc(order.created_at) + timedelta(
        hours=settings.dispatch_hold_hours
    )


def ledger(db, order):
    return db.scalars(
        select(OrderEvent).filter_by(order_id=order.id).order_by(OrderEvent.version)
    ).all()


def latest(events, action):
    return next((e for e in reversed(events) if e.action == action), None)


def financials(order, events):
    def amount(action):
        event = latest(events, action)
        return event.amount if event else None

    return dict(
        expected=None
        if order.delivery_pending or order.payment_method != "cod"
        else order.total_npr,
        reported=amount("report"),
        verified=amount("verify"),
        reconciled=amount("reconcile"),
        refund_reconciled=sum(
            e.amount for e in events if e.action == "refund_reconcile"
        ),
        refunded=sum(e.amount for e in events if e.action == "refund_sent"),
    )


def options(order, events):
    actions = ["note"]
    state = order.status
    pending = order.request_status == "pending"
    if (
        order.user_id is None
        and state != "cancelled"
        and order.request_status not in ("pending", "return_approved", "returned")
    ):
        actions.append("guest_request")
    if order.request_status == "returned" and not latest(events, "inspect"):
        actions.append("inspect")
    if pending:
        actions += ["approve", "reject"]
    if order.request_status == "return_approved":
        actions.append("return_complete")
    if order.disputed:
        actions.append("resolve")
    if state in PRE and not pending:
        if (
            state in ("placed", "pending_confirmation", "confirmed")
            or order.delivery_pending
        ):
            actions.append("prepare")
        elif state in ("preparing", "processing") and order.payment_method == "cod":
            if utc(eligible(order)) > now() and not latest(events, "early"):
                actions.append("early")
            else:
                actions.append("dispatch")
    if state in TRANSIT:
        actions += ["attempt", "fail", "receive"]
    if state == "delivery_failed" and order.request_status != "returned":
        actions += ["attempt", "receive"]
    if (
        order.payment_method == "cod"
        and not order.delivery_pending
        and state in (*TRANSIT, *RECEIVED, "delivery_failed")
    ):
        amounts = financials(order, events)
        if amounts["verified"] is None and order.payment_status in ("unpaid", "failed"):
            actions.append("report")
            if order.payment_status != "failed":
                actions.append("payment_failed")
            if (
                amounts["reported"] == order.total_npr
                and order.payment_status == "unpaid"
                and order.total_npr > 0
            ):
                actions.append("verify")
        elif amounts["verified"] is not None:
            if amounts["reconciled"] is None:
                actions.append("reconcile")
            if amounts["refund_reconciled"] < amounts["refunded"]:
                actions.append("refund_reconcile")
            if order.payment_status == "refund_pending":
                actions += ["refund_sent", "refund_cancel"]
            elif amounts["refunded"] < amounts["verified"] and (
                order.request_status not in ("pending", "return_approved", "returned")
                or latest(events, "inspect")
            ):
                actions.append("refund")
    return actions


def detail(db, order):
    events = ledger(db, order)
    return dict(
        **OrderOut.model_validate(order).model_dump(),
        customer=db.get(User, order.user_id) if order.user_id is not None else None,
        guest_name=order.guest_name,
        guest_email=order.guest_email,
        dispatch_eligible_at=eligible(order),
        events=events,
        actions=options(order, events),
        financials=financials(order, events),
    )


def require(ok, message):
    if not ok:
        raise HTTPException(409, message)


def restore(db, order, actor):
    # Historical orders without proven inventory debits need manual investigation.
    debits = db.scalars(
        select(InventoryMovement).filter_by(order_id=order.id, kind="order")
    ).all()
    quantities = {line.product_id: line.quantity for line in order.items}
    require(
        quantities
        and len(quantities) == len(order.items) == len(debits)
        and quantities == {m.product_id: -m.delta for m in debits},
        "Verify original stock debits before cancellation",
    )
    movements = []
    for pid, qty in sorted(quantities.items()):
        product = db.get(Product, pid, with_for_update=True, populate_existing=True)
        movements.append(
            record_locked(
                db,
                product,
                qty,
                "increase",
                f"Cancellation · {order.order_number}",
                actor_id=actor.id,
            )
        )
    db.flush()
    return [m.id for m in movements]


def customer_action(order, data):
    if data.action == "request":
        require(
            order.status != "cancelled"
            and order.request_status not in ("pending", "return_approved", "returned"),
            "Request already recorded",
        )
        order.request_status = "pending"
        order.decision = None
    elif data.action == "dispute":
        require(
            order.status in (*TRANSIT, *RECEIVED, "delivery_failed")
            and not order.disputed,
            "Cannot open this dispute",
        )
        order.disputed = True


def inspect_return(db, order, actor, data, event, events):
    lines = data.inspection or []
    bought = {i.product_id: i.quantity for i in order.items}
    require(
        lines and len({i.product_id for i in lines}) == len(lines),
        "List each returned product once",
    )
    movements = []
    for line in sorted(lines, key=lambda i: i.product_id):
        require(
            line.restock <= line.quantity <= bought.get(line.product_id, 0),
            "Check returned and restock quantities",
        )
        if line.restock:
            product = db.get(
                Product, line.product_id, with_for_update=True, populate_existing=True
            )
            movements.append(
                record_locked(
                    db,
                    product,
                    line.restock,
                    "increase",
                    f"Inspected return · {order.order_number}",
                    actor_id=actor.id,
                )
            )
    db.flush()
    event.related_id = latest(events, "return_complete").id
    event.details["inspection"] = [i.model_dump() for i in lines]
    event.details["restored_movements"] = [m.id for m in movements]


def fulfil(db, order, actor, data, event, events):
    action = data.action
    if action == "guest_request":
        require(data.verification_method, "Record how guest identity was verified")
        event.action = "request"
        order.request_status = "pending"
        order.decision = None
    elif action == "inspect":
        inspect_return(db, order, actor, data, event, events)
    elif action == "prepare":
        require(
            data.amount is not None and order.subtotal_npr + data.amount <= 2147483647,
            "Check the agreed delivery fee",
        )
        require(
            order.payment_method in ("cod", "undecided")
            and order.payment_status == "unpaid"
            and order.total_npr > 0,
            "Review historical payment first",
        )
        order.payment_method = "cod"
        order.delivery_fee_npr = data.amount
        order.total_npr = order.subtotal_npr + data.amount
        order.delivery_pending = False
        order.status = "preparing"
    elif action == "dispatch":
        require(data.courier and data.reference, "Enter courier and tracking reference")
        if data.eta:
            require(
                data.eta >= event.created_at.astimezone(NEPAL).date(),
                "Check estimated delivery date",
            )
        order.dispatched_at = event.created_at
        order.status = "dispatched"
    elif action == "fail":
        order.status = "delivery_failed"
    elif action == "resolve":
        order.disputed = False
    elif action in ("approve", "reject"):
        event.related_id = latest(events, "request").id
        order.decision = data.note
        if action == "reject":
            order.request_status = "rejected"
        elif order.status in PRE:
            require(
                order.payment_status in ("unpaid", "failed"),
                "Review payment before cancellation",
            )
            event.details["restored_movements"] = restore(db, order, actor)
            order.status = "cancelled"
            order.request_status = "approved"
        else:
            order.request_status = "return_approved"
    elif action == "return_complete":
        event.related_id = latest(events, "approve").id
        order.request_status = "returned"
        if order.status in TRANSIT:
            order.status = "delivery_failed"


def cash(order, data, event, events):
    amounts = financials(order, events)
    action = data.action
    if action in ("report", "verify", "reconcile", "refund_sent", "refund_reconcile"):
        require(data.reference, "Enter a confirmation reference")
    if action == "report":
        previous = latest(events, "report")
        require(
            not previous
            or previous.reference != data.reference
            or previous.amount != data.amount
            or order.payment_status == "failed",
            "Report already recorded",
        )
        require(data.amount is not None, "Enter the reported amount")
        event.details["difference_npr"] = data.amount - order.total_npr
        order.payment_status = "unpaid"
    elif action == "payment_failed":
        order.payment_status = "failed"
    elif action == "verify":
        require(data.amount == order.total_npr, "Verified amount must match COD due")
        event.related_id = latest(events, "report").id
        order.payment_status = "paid"
    elif action == "reconcile":
        require(
            data.amount == amounts["verified"],
            "Match the gross cash received by the business",
        )
        event.related_id = latest(events, "verify").id
    elif action == "refund_reconcile":
        sent = next(
            (
                e
                for e in events
                if e.action == "refund_sent" and e.reference == data.reference
            ),
            None,
        )
        require(
            sent
            and sent.amount == data.amount
            and not any(
                e.action == "refund_reconcile" and e.related_id == sent.id
                for e in events
            ),
            "Match an unreconciled repayment reference and amount",
        )
        event.related_id = sent.id
    elif action == "refund":
        inspection = latest(events, "inspect")
        if inspection:
            event.details["inspection_event"] = inspection.id
        require(
            data.amount and data.amount <= amounts["verified"] - amounts["refunded"],
            "Refund exceeds remaining verified payment or is zero",
        )
        event.related_id = latest(events, "verify").id
        order.payment_status = "refund_pending"
    elif action in ("refund_sent", "refund_cancel"):
        pending = latest(events, "refund")
        event.related_id = pending.id
        total = amounts["refunded"]
        if action == "refund_sent":
            require(data.amount == pending.amount, "Confirm the exact pending amount")
            total += pending.amount
        order.payment_status = (
            "refunded"
            if total == amounts["verified"]
            else "partially_refunded"
            if total
            else "paid"
        )


def apply(db, oid, actor, data, *, guest_hold=None):
    try:
        order = db.get(Order, oid, with_for_update=True, populate_existing=True)
        admin = actor is not None and actor.role == "admin"
        if actor is None:
            if not (
                guest_hold
                and guest_hold.order_id == oid
                and guest_hold.user_id is None
                and guest_hold.state == "converted"
                and order
                and order.user_id is None
            ):
                raise HTTPException(404, "Order not found")
        if not order or (actor and not admin and order.user_id != actor.id):
            raise HTTPException(404, "Order not found")
        action = data.action
        if action == "receive" and order.status in RECEIVED:
            return order
        require(
            data.version == order.version, "Order changed. Reload before continuing."
        )
        events = ledger(db, order)
        if admin:
            require(
                action in options(order, events),
                "Action unavailable. Check status, cancellation and dispatch eligibility.",
            )
        if action != "receive" or admin:
            require(data.note, "Enter a reason or confirmation note")
        stamp = now()
        event = OrderEvent(
            actor_id=actor.id if actor else None,
            order_id=oid,
            version=order.version + 1,
            action=action,
            created_at=stamp,
            note=data.note,
            details={"actor": actor.role if actor else "guest"},
        )
        if action == "receive":
            event.details["method"] = (
                "admin attestation"
                if admin
                else "account"
                if actor
                else "private guest receipt"
            )
        if admin:
            require(
                action == "inspect" or data.inspection is None, "Unexpected inspection"
            )
            require(
                action == "guest_request" or not data.verification_method,
                "Unexpected identity evidence",
            )
            require(
                action == "dispatch" or not (data.eta or data.courier or data.contact),
                "Courier details belong to dispatch",
            )
            require(
                action
                in (
                    "dispatch",
                    "report",
                    "verify",
                    "reconcile",
                    "refund_sent",
                    "refund_reconcile",
                )
                or not data.reference,
                "Unexpected reference",
            )
            if data.amount is not None:
                require(
                    action
                    in (
                        "prepare",
                        "report",
                        "verify",
                        "reconcile",
                        "refund",
                        "refund_sent",
                        "refund_reconcile",
                    ),
                    "Unexpected amount",
                )
            event.amount = data.amount
            event.reference = data.reference
            event.details.update(
                data.model_dump(
                    mode="json",
                    include={"courier", "contact", "eta", "verification_method"},
                    exclude_none=True,
                )
            )
            fulfil(db, order, actor, data, event, events)
            cash(order, data, event, events)
        else:
            customer_action(order, data)
        if action == "receive":
            require(
                order.status in (*TRANSIT, "delivery_failed")
                and order.request_status != "returned",
                "Delivery not in transit",
            )
            order.status = "received"
            order.received_at = stamp
        order.version = event.version
        order.updated_at = stamp
        event.status = order.status
        event.payment_status = order.payment_status
        db.add(event)
        db.commit()
        return order
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            409, "Duplicate action or settlement reference. Refresh the order."
        ) from None
    except Exception:
        db.rollback()
        raise
