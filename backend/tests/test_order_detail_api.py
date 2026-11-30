"""The Order detail: where it is on its Route, and whether it is late."""

from datetime import timedelta

import pytest
from django.utils import timezone

IMPLANT = "Patient-Specific Implant"
GUIDE = "Surgical Guide"


@pytest.fixture
def products(api, master_data):
    return {p["name"]: p for p in api.get("/api/products/").json()}


def create(api, product, release=True, due_date=None):
    body = {"product": product["id"], "quantity": 1, "release": release}
    if due_date is not None:
        body["due_date"] = due_date.isoformat()
    return api.post("/api/orders/", body, format="json").json()


def act(api, order, command, body=None):
    res = api.post(f"/api/orders/{order['id']}/{command}/", body or {}, format="json")
    assert res.status_code == 200, res.json()
    return res.json()


def detail(api, order):
    return api.get(f"/api/orders/{order['id']}/").json()


def standard_actuals(api, order):
    return [
        {"resource": r["resource"]["id"], "quantity": r["quantity"]}
        for r in detail(api, order)["current_step_standard"]
    ]


def run_step(api, order):
    act(api, order, "start")
    act(api, order, "complete", {"actuals": standard_actuals(api, order)})


def states(body):
    return [(p["step"]["name"], p["state"]) for p in body["route_progress"]]


def today():
    return timezone.localdate()


# --- Route progress ---------------------------------------------------------


def test_progress_marks_done_current_and_not_reached_steps(api, products):
    order = create(api, products[IMPLANT])
    run_step(api, order)
    run_step(api, order)

    body = detail(api, order)

    assert states(body) == [
        ("Design Review", "done"),
        ("3D Printing", "done"),
        ("Heat Treatment", "current"),
        ("CNC Finishing", "not_reached"),
        ("Cleaning & Sterilization", "not_reached"),
        ("Quality Inspection", "not_reached"),
    ]
    first = body["route_progress"][0]
    assert first["started_at"] and first["completed_at"]
    assert first["started_at"] <= first["completed_at"]
    current = body["route_progress"][2]
    assert current["step_status"] == "Queued"
    assert current["started_at"] is None


def test_running_step_shows_when_it_started(api, products):
    order = create(api, products[IMPLANT])
    act(api, order, "start")

    current = detail(api, order)["route_progress"][0]

    assert current["state"] == "current"
    assert current["step_status"] == "In Progress"
    assert current["started_at"] is not None
    assert current["completed_at"] is None


def test_a_pending_order_has_reached_no_step(api, products):
    order = create(api, products[GUIDE], release=False)

    assert {state for _, state in states(detail(api, order))} == {"not_reached"}


def test_a_completed_order_has_done_every_step(api, products):
    order = create(api, products[GUIDE])
    for _ in range(4):
        run_step(api, order)

    assert {state for _, state in states(detail(api, order))} == {"done"}


def test_a_cancelled_order_marks_the_step_it_stopped_at(api, products):
    order = create(api, products[GUIDE])
    run_step(api, order)
    act(api, order, "cancel", {"reason": "Other"})

    assert states(detail(api, order)) == [
        ("Design Review", "done"),
        ("3D Printing", "cancelled"),
        ("Post-processing", "not_reached"),
        ("Quality Inspection", "not_reached"),
    ]


def test_an_order_on_hold_shows_its_step_as_current(api, products):
    order = create(api, products[GUIDE])
    act(api, order, "hold")

    current = detail(api, order)["route_progress"][0]

    assert (current["state"], current["step_status"]) == ("current", "Queued")


# --- Overdue ----------------------------------------------------------------


def test_an_order_past_its_due_date_is_overdue_by_whole_days(api, products):
    order = create(api, products[IMPLANT], due_date=today() - timedelta(days=2))

    body = detail(api, order)

    assert body["overdue"] is True
    assert body["days_overdue"] == 2


def test_due_today_is_not_overdue(api, products):
    body = detail(api, create(api, products[IMPLANT], due_date=today()))

    assert (body["overdue"], body["days_overdue"]) == (False, 0)


def test_no_due_date_is_never_overdue(api, products):
    body = detail(api, create(api, products[IMPLANT]))

    assert (body["overdue"], body["days_overdue"]) == (False, 0)


@pytest.mark.parametrize("finish", ["complete", "cancel"])
def test_finished_orders_are_not_overdue(api, products, finish):
    order = create(api, products[GUIDE], due_date=today() - timedelta(days=5))
    if finish == "cancel":
        act(api, order, "cancel", {"reason": "Other"})
    else:
        for _ in range(4):
            run_step(api, order)

    assert detail(api, order)["overdue"] is False


def test_list_and_board_carry_the_overdue_flag(api, products):
    late = create(api, products[IMPLANT], due_date=today() - timedelta(days=1))

    listed = api.get("/api/orders/").json()["orders"][0]
    card = api.get("/api/board/", {"product": products[IMPLANT]["id"]}).json()["steps"][0]["queued"][0]

    assert listed["code"] == card["code"] == late["code"]
    assert listed["overdue"] is True and card["overdue"] is True
