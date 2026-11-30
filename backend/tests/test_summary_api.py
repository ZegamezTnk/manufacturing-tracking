"""The summary above the board: how many Orders in each state, how many late, how many finished lately."""

from datetime import timedelta

import pytest
from django.utils import timezone

GUIDE = "Surgical Guide"


@pytest.fixture
def guide(api, master_data):
    return next(p for p in api.get("/api/products/").json() if p["name"] == GUIDE)


def create(api, product, release=False, due_date=None):
    body = {"product": product["id"], "quantity": 1, "release": release}
    if due_date is not None:
        body["due_date"] = due_date.isoformat()
    return api.post("/api/orders/", body, format="json").json()


def act(api, order, command, body=None):
    res = api.post(f"/api/orders/{order['id']}/{command}/", body or {}, format="json")
    assert res.status_code == 200, res.json()


def finish(api, order):
    for _ in range(4):
        act(api, order, "start")
        rows = api.get(f"/api/orders/{order['id']}/").json()["current_step_standard"]
        act(api, order, "complete", {"actuals": [{"resource": r["resource"]["id"], "quantity": r["quantity"]} for r in rows]})


def summary(api):
    res = api.get("/api/summary/")
    assert res.status_code == 200
    return res.json()


def yesterday():
    return timezone.localdate() - timedelta(days=1)


def test_empty_line_has_all_zeros(api, master_data):
    assert summary(api) == {
        "counts": {"Pending": 0, "In Production": 0, "On Hold": 0, "Completed": 0, "Cancelled": 0},
        "overdue": 0,
        "completed_last_7_days": 0,
    }


def test_counts_every_order_status(api, guide):
    create(api, guide)
    create(api, guide, release=True)
    held = create(api, guide, release=True)
    act(api, held, "hold")
    cancelled = create(api, guide)
    act(api, cancelled, "cancel", {"reason": "Other"})
    finish(api, create(api, guide, release=True))

    body = summary(api)

    assert body["counts"] == {"Pending": 1, "In Production": 1, "On Hold": 1, "Completed": 1, "Cancelled": 1}
    assert body["completed_last_7_days"] == 1


def test_overdue_counts_only_open_orders_past_their_due_date(api, guide):
    create(api, guide, due_date=yesterday())  # Pending, late
    held = create(api, guide, release=True, due_date=yesterday())  # On Hold, late
    act(api, held, "hold")
    create(api, guide, release=True, due_date=timezone.localdate())  # due today: not late
    create(api, guide, release=True)  # no due date
    finish(api, create(api, guide, release=True, due_date=yesterday()))  # finished: not late
    cancelled = create(api, guide, due_date=yesterday())
    act(api, cancelled, "cancel", {"reason": "Other"})

    assert summary(api)["overdue"] == 2


def test_completed_last_7_days_leaves_out_older_completions(api, guide):
    from manufacturing.models import Order

    old, recent = create(api, guide, release=True), create(api, guide, release=True)
    finish(api, old)
    finish(api, recent)
    Order.objects.filter(pk=old["id"]).update(status_changed_at=timezone.now() - timedelta(days=8))

    body = summary(api)

    assert body["counts"]["Completed"] == 2
    assert body["completed_last_7_days"] == 1
