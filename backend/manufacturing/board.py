"""Read model for the Production Board: per Step, what is running and what waits."""

from collections import defaultdict

from django.db.models import Prefetch

from . import stock
from .models import Order, OrderEvent, Product, Resource
from .orders import capacity_block, stock_block
from .serializers import OrderSerializer


def board_for(product: Product) -> dict:
    steps = list(product.route.steps.order_by("position"))
    orders = (
        Order.objects.filter(
            product=product, status__in=[Order.Status.IN_PRODUCTION, Order.Status.ON_HOLD]
        )
        .select_related("product", "current_step")
        .prefetch_related(Prefetch("events", queryset=OrderEvent.objects.select_related("step")))
        .order_by("status_changed_at", "id")  # oldest first: first come, first served
    )

    running, waiting = defaultdict(list), defaultdict(list)
    for order in orders:
        lane = running if order.step_status == Order.StepStatus.IN_PROGRESS else waiting
        lane[order.current_step_id].append(order)

    reserved = stock.reserved_by_resource(
        Resource.objects.filter(type=Resource.Type.MATERIAL).values_list("id", flat=True)
    )

    columns = []
    for step in steps:
        in_use = len(running[step.id])
        full = capacity_block(step, in_use)
        queued = []
        for order in waiting[step.id]:
            card = OrderSerializer(order).data
            if order.status == Order.Status.ON_HOLD:
                # Held Orders stay visible in their queue but must be resumed first.
                card["can_start"] = False
                card["blocked_reason"] = None
                queued.append(card)
                continue
            # Each card answers "could this Order start right now?" on its own.
            blocked = full or stock_block(stock.material_needs(step, order), reserved)
            card["can_start"] = blocked is None
            card["blocked_reason"] = (
                {"code": blocked.code, "detail": blocked.detail, **blocked.extra}
                if blocked
                else None
            )
            queued.append(card)

        columns.append(
            {
                "id": step.id,
                "position": step.position,
                "name": step.name,
                "capacity": step.capacity,
                "in_progress_count": in_use,
                "in_progress": OrderSerializer(running[step.id], many=True).data,
                "queued": queued,
            }
        )

    return {"product": {"id": product.id, "name": product.name}, "steps": columns}
