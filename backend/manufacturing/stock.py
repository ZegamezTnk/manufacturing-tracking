"""Material stock: what is Available, and what a Step needs for an Order."""

from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from .models import ActualConsumption, Order, Reservation, Resource, StandardConsumption, Step

QUANT = Decimal("0.001")


def fmt(value: Decimal) -> str:
    """Decimal as the API writes it: three places, e.g. "0.450"."""
    return str(value.quantize(QUANT))


def plain(value: Decimal) -> str:
    """Decimal for people: "0.45", "1.2", "2"."""
    text = format(value.quantize(QUANT), "f").rstrip("0").rstrip(".")
    return text or "0"


def standard_for(step: Step, order: Order) -> dict[Resource, Decimal]:
    """Every Resource this Order should use at this Step: Standard Consumption x quantity."""
    usage = StandardConsumption.objects.filter(step=step).select_related("resource")
    return {u.resource: u.quantity_per_unit * order.quantity for u in usage}


def material_needs(step: Step, order: Order) -> dict[Resource, Decimal]:
    """The Material part of `standard_for`: what Start must reserve."""
    return {
        resource: qty
        for resource, qty in standard_for(step, order).items()
        if resource.type == Resource.Type.MATERIAL
    }


def lock_materials(resource_ids) -> dict[int, Resource]:
    """Lock Material rows in id order (a fixed order, so concurrent commands cannot deadlock)."""
    return {
        r.id: r
        for r in Resource.objects.select_for_update()
        .filter(id__in=list(resource_ids), type=Resource.Type.MATERIAL)
        .order_by("id")
    }


LOW_SHARE = Decimal("0.3")  # Low when Available is under 30% of On Hand


def _blocked_by_material(available: dict[int, Decimal]) -> dict[int, list[dict]]:
    """For each Material, the Queued Orders that cannot start because of it."""
    blocked: dict[int, list[dict]] = {}
    queued = (
        Order.objects.filter(status=Order.Status.IN_PRODUCTION, step_status=Order.StepStatus.QUEUED)
        .select_related("current_step")
        .order_by("status_changed_at", "id")
    )
    for order in queued:
        for resource, needed in material_needs(order.current_step, order).items():
            if needed > available.get(resource.id, Decimal("0")):
                blocked.setdefault(resource.id, []).append({"id": order.id, "code": order.code})
    return blocked


def material_summary() -> list[dict]:
    """Every Material with On Hand, Reserved, Available, a Low flag and the Orders it blocks."""
    materials = list(Resource.objects.filter(type=Resource.Type.MATERIAL).order_by("name"))
    reserved = reserved_by_resource([m.id for m in materials])
    available = {m.id: m.on_hand - reserved.get(m.id, Decimal("0")) for m in materials}
    blocked = _blocked_by_material(available)
    rows = []
    for m in materials:
        free = available[m.id]
        rows.append(
            {
                "id": m.id,
                "name": m.name,
                "unit": m.unit,
                "on_hand": fmt(m.on_hand),
                "reserved": fmt(m.on_hand - free),
                "available": fmt(free),
                "low": m.on_hand <= 0 or free < m.on_hand * LOW_SHARE,
                "blocked_orders": blocked.get(m.id, []),
            }
        )
    return rows


def consumption_totals(days: int, resource_type: str | None = None) -> list[dict]:
    """Standard vs Actual per Resource over the last `days`, from Complete and Cancel."""
    since = timezone.now() - timedelta(days=days)
    rows = ActualConsumption.objects.filter(recorded_at__gte=since)
    if resource_type:
        rows = rows.filter(resource__type=resource_type)
    totals = (
        rows.values("resource__name", "resource__type", "resource__unit")
        .annotate(standard=Sum("standard_quantity"), actual=Sum("actual_quantity"))
        .order_by("resource__type", "resource__name")
    )
    result = []
    for t in totals:
        variance = t["actual"] - t["standard"]
        result.append(
            {
                "resource": {"name": t["resource__name"], "type": t["resource__type"], "unit": t["resource__unit"]},
                "standard": fmt(t["standard"]),
                "actual": fmt(t["actual"]),
                "variance": fmt(variance),
                "variance_pct": round(variance / t["standard"] * 100) if t["standard"] else None,
            }
        )
    return result


def reserved_by_resource(resource_ids) -> dict[int, Decimal]:
    rows = (
        Reservation.objects.filter(resource_id__in=resource_ids, released_at__isnull=True)
        .values("resource_id")
        .annotate(total=Sum("quantity"))
    )
    return {r["resource_id"]: r["total"] for r in rows}


def shortages(needs: dict[Resource, Decimal], reserved: dict[int, Decimal]) -> list[dict]:
    """Each Material whose Available stock is below what is needed."""
    short = []
    for resource, needed in sorted(needs.items(), key=lambda item: item[0].name):
        available = resource.on_hand - reserved.get(resource.id, Decimal("0"))
        if available < needed:
            short.append(
                {
                    "resource": resource.name,
                    "unit": resource.unit,
                    "needed": fmt(needed),
                    "available": fmt(max(available, Decimal("0"))),
                }
            )
    return short


def shortage_detail(short: list[dict]) -> str:
    parts = [
        f"{s['resource']}: needs {plain(Decimal(s['needed']))} {s['unit']}, "
        f"{plain(Decimal(s['available']))} {s['unit']} available"
        for s in short
    ]
    return "Not enough " + "; ".join(parts) + "."
