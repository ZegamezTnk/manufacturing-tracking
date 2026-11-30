"""Commands that change an Order's state.

Every rule about which transition is allowed lives here, and every successful
command writes exactly one Order Event. Views only translate HTTP to calls.
"""

from django.db import transaction
from django.utils import timezone

from decimal import Decimal

from . import stock
from .models import (
    ActualConsumption,
    Order,
    OrderEvent,
    Product,
    Reservation,
    Resource,
    Step,
)


class TransitionError(Exception):
    """A command is not allowed in the Order's current state (HTTP 409)."""

    def __init__(self, code, detail, **extra):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.extra = extra


class InvalidInput(Exception):
    """The command's input does not fit the Order (HTTP 400), e.g. missing actuals."""

    def __init__(self, errors: dict):
        super().__init__(str(errors))
        self.errors = errors


def _record(order, event_type, step=None, **fields):
    OrderEvent.objects.create(order=order, type=event_type, step=step, **fields)


@transaction.atomic
def create_order(product: Product, quantity: int, due_date=None, release=False) -> Order:
    order = Order.objects.create(product=product, quantity=quantity, due_date=due_date)
    _record(order, OrderEvent.Type.CREATED)
    if release:
        order = release_order(order)
    return order


@transaction.atomic
def release_order(order: Order) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.PENDING:
        raise TransitionError(
            "invalid_transition",
            f"Only a Pending Order can be released; {order.code} is {order.status}.",
        )

    first_step = order.product.route.steps.order_by("position").first()
    if first_step is None:
        raise TransitionError(
            "invalid_transition", f"The Route of {order.product} has no Steps."
        )

    order.status = Order.Status.IN_PRODUCTION
    order.current_step = first_step
    order.step_status = Order.StepStatus.QUEUED
    order.status_changed_at = timezone.now()
    order.save(update_fields=["status", "current_step", "step_status", "status_changed_at"])
    _record(order, OrderEvent.Type.RELEASED, step=first_step)
    return order


def in_progress_count(step: Step) -> int:
    return Order.objects.filter(
        current_step=step,
        status=Order.Status.IN_PRODUCTION,
        step_status=Order.StepStatus.IN_PROGRESS,
    ).count()


def capacity_block(step: Step, in_use: int):
    """Why a Queued Order cannot start at `step` because of Capacity, or None."""
    if in_use < step.capacity:
        return None
    return TransitionError(
        "capacity_full",
        f"{step.name} is at capacity ({in_use} of {step.capacity}).",
        capacity=step.capacity,
        in_progress=in_use,
    )


def stock_block(needs, reserved=None):
    """Why an Order cannot start because Material is short, or None."""
    if reserved is None:
        reserved = stock.reserved_by_resource([r.id for r in needs])
    short = stock.shortages(needs, reserved)
    if not short:
        return None
    return TransitionError("insufficient_material", stock.shortage_detail(short), shortages=short)


@transaction.atomic
def start_order(order: Order) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if not (order.status == Order.Status.IN_PRODUCTION and order.step_status == Order.StepStatus.QUEUED):
        raise TransitionError(
            "invalid_transition",
            f"Only a Queued Order can be started; {order.code} is "
            f"{order.step_status or order.status}.",
        )

    # Locking the Step serialises every Start at this Step, so two requests
    # cannot both see the last free slot.
    step = Step.objects.select_for_update().get(pk=order.current_step_id)
    blocked = capacity_block(step, in_progress_count(step))
    if blocked:
        raise blocked

    # Lock the Material rows before reading what is still Available.
    needs = stock.material_needs(step, order)
    locked = stock.lock_materials(r.id for r in needs)
    needs = {locked[r.id]: qty for r, qty in needs.items()}
    blocked = stock_block(needs)
    if blocked:
        raise blocked

    for resource, quantity in needs.items():
        Reservation.objects.create(order=order, step=step, resource=resource, quantity=quantity)

    order.step_status = Order.StepStatus.IN_PROGRESS
    order.status_changed_at = timezone.now()
    order.save(update_fields=["step_status", "status_changed_at"])
    _record(order, OrderEvent.Type.STARTED, step=step)
    return order


@transaction.atomic
def hold_order(order: Order) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if not (order.status == Order.Status.IN_PRODUCTION and order.step_status == Order.StepStatus.QUEUED):
        raise TransitionError(
            "invalid_transition",
            f"Only a Queued Order can be put On Hold; {order.code} is "
            f"{order.step_status if order.status == Order.Status.IN_PRODUCTION else order.status}.",
        )
    # Keeps its Step, its Queued step status and its place in the queue
    # (status_changed_at is left alone), so Resume puts it back where it was.
    order.status = Order.Status.ON_HOLD
    order.save(update_fields=["status"])
    _record(order, OrderEvent.Type.HELD, step=order.current_step)
    return order


@transaction.atomic
def resume_order(order: Order) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.ON_HOLD:
        raise TransitionError(
            "invalid_transition", f"Only an Order On Hold can be resumed; {order.code} is {order.status}."
        )
    order.status = Order.Status.IN_PRODUCTION
    order.save(update_fields=["status"])
    _record(order, OrderEvent.Type.RESUMED, step=order.current_step)
    return order


def next_step(step: Step):
    return Step.objects.filter(route_id=step.route_id, position__gt=step.position).order_by("position").first()


def _settle_consumption(order: Order, step: Step, actuals: dict[int, Decimal]) -> None:
    """Record actuals for every Resource of the Step, take Material out of stock,
    and release the Order's Reservations at this Step.

    `actuals` maps Resource id to the quantity used and must name exactly the
    Resources the Step uses.
    """
    standard = stock.standard_for(step, order)
    expected = {r.id: r for r in standard}
    missing = sorted(r.name for rid, r in expected.items() if rid not in actuals)
    unknown = sorted(set(actuals) - set(expected))
    if missing or unknown:
        errors = []
        if missing:
            errors.append(f"Missing actuals for: {', '.join(missing)}.")
        if unknown:
            errors.append(f"{step.name} does not use resource ids: {unknown}.")
        raise InvalidInput({"actuals": errors})

    locked = stock.lock_materials(actuals)
    over = [
        (locked[rid], qty) for rid, qty in actuals.items() if rid in locked and qty > locked[rid].on_hand
    ]
    if over:
        parts = [
            f"{r.name}: {stock.plain(qty)} {r.unit} entered, {stock.plain(r.on_hand)} {r.unit} on hand"
            for r, qty in over
        ]
        raise TransitionError("insufficient_stock", "Not enough stock. " + "; ".join(parts) + ".")

    for rid, qty in actuals.items():
        if rid in locked:
            resource = locked[rid]
            resource.on_hand -= qty
            resource.save(update_fields=["on_hand"])
        ActualConsumption.objects.create(
            order=order,
            step=step,
            resource=expected[rid],
            standard_quantity=standard[expected[rid]],
            actual_quantity=qty,
        )

    Reservation.objects.filter(order=order, step=step, released_at__isnull=True).update(
        released_at=timezone.now()
    )


CANCEL_REASONS = ["Customer request", "Design change", "Quality issue", "Other"]
CANCELLABLE = {Order.Status.PENDING, Order.Status.IN_PRODUCTION, Order.Status.ON_HOLD}


@transaction.atomic
def cancel_order(order: Order, reason: str, note: str = "", actuals: dict | None = None) -> Order:
    """Take an Order off the line for good.

    An Order In Progress must say what it already used (`actuals`, one per
    Resource of the Step, 0 allowed); that is recorded and taken from stock
    like a Complete, and the rest of its Reservation is released.
    """
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status not in CANCELLABLE:
        raise TransitionError(
            "invalid_transition", f"{order.code} is {order.status} and can no longer be cancelled."
        )

    in_progress = order.step_status == Order.StepStatus.IN_PROGRESS
    if in_progress and actuals is None:
        raise InvalidInput(
            {"actuals": ["This Order is In Progress: say how much of each Resource it used."]}
        )
    if not in_progress and actuals is not None:
        raise InvalidInput({"actuals": ["Only an In Progress Order has consumption to record."]})

    step = order.current_step
    if in_progress:
        _settle_consumption(order, step, actuals)

    order.status = Order.Status.CANCELLED
    order.current_step = None
    order.step_status = None
    order.status_changed_at = timezone.now()
    order.save(update_fields=["status", "current_step", "step_status", "status_changed_at"])
    _record(order, OrderEvent.Type.CANCELLED, step=step, reason=reason, note=note)
    return order


@transaction.atomic
def complete_order(order: Order, actuals: dict[int, Decimal]) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)
    if not (
        order.status == Order.Status.IN_PRODUCTION
        and order.step_status == Order.StepStatus.IN_PROGRESS
    ):
        raise TransitionError(
            "invalid_transition",
            f"Only an In Progress Order can complete a Step; {order.code} is "
            f"{order.step_status or order.status}.",
        )

    step = order.current_step
    _settle_consumption(order, step, actuals)

    following = next_step(step)
    if following:
        order.current_step = following
        order.step_status = Order.StepStatus.QUEUED
    else:
        order.status = Order.Status.COMPLETED
        order.current_step = None
        order.step_status = None
    order.status_changed_at = timezone.now()
    order.save(update_fields=["status", "current_step", "step_status", "status_changed_at"])
    _record(order, OrderEvent.Type.COMPLETED, step=step)
    return order
