"""The demo data an assessor sees on first start: every state, and every rule visible."""

import pytest
from django.core.management import call_command


@pytest.fixture
def demo(api, master_data):
    call_command("seed_demo_orders", verbosity=0)
    return {p["name"]: p for p in api.get("/api/products/").json()}


def board(api, product):
    return {s["name"]: s for s in api.get("/api/board/", {"product": product["id"]}).json()["steps"]}


def test_every_order_status_appears(api, demo):
    counts = api.get("/api/orders/").json()["counts"]

    assert 8 <= counts["All"] <= 10
    for status in ["Pending", "In Production", "On Hold", "Completed", "Cancelled"]:
        assert counts[status] >= 1, status


def test_every_step_status_appears(api, demo):
    orders = api.get("/api/orders/").json()["orders"]

    assert {o["step_status"] for o in orders} >= {"Queued", "In Progress"}


def test_at_least_two_orders_are_overdue(api, demo):
    assert api.get("/api/summary/").json()["overdue"] >= 2


def test_a_full_step_has_an_order_waiting(api, demo):
    cnc = board(api, demo["Patient-Specific Implant"])["CNC Finishing"]

    assert cnc["in_progress_count"] == cnc["capacity"]
    assert cnc["queued"][0]["blocked_reason"]["code"] == "capacity_full"


def test_low_titanium_blocks_an_order_at_3d_printing(api, demo):
    printing = board(api, demo["Patient-Specific Implant"])["3D Printing"]
    blocked = [o for o in printing["queued"] if o["blocked_reason"]]

    assert blocked[0]["blocked_reason"]["code"] == "insufficient_material"
    ti = next(m for m in api.get("/api/resources/").json()["materials"] if m["name"] == "Titanium Powder")
    assert ti["low"] is True
    assert ti["blocked_orders"] == [{"id": blocked[0]["id"], "code": blocked[0]["code"]}]


def test_history_is_consistent_with_state(api, demo):
    """Each Order's events, progress and consumption agree with where it is."""
    for listed in api.get("/api/orders/").json()["orders"]:
        order = api.get(f"/api/orders/{listed['id']}/").json()
        types = [e["type"] for e in reversed(order["events"])]
        done = [p for p in order["route_progress"] if p["state"] == "done"]

        assert types[0] == "Created"
        assert types.count("Completed") == len(done)
        recorded_steps = {c["step"]["id"] for c in order["consumption"]}
        assert {p["step"]["id"] for p in done} <= recorded_steps
        if order["status"] == "Completed":
            assert len(done) == len(order["route_progress"])
        if order["step_status"] == "In Progress":
            materials = [r for r in order["current_step_standard"] if r["resource"]["type"] == "Material"]
            assert len(order["reservations"]) == len(materials)
        else:
            assert order["reservations"] == []


def test_history_is_spread_over_the_past_week(api, demo):
    from datetime import datetime, timedelta

    from django.utils import timezone

    spans = []
    for listed in api.get("/api/orders/").json()["orders"]:
        events = api.get(f"/api/orders/{listed['id']}/").json()["events"]
        first, last = (datetime.fromisoformat(events[i]["at"]) for i in (-1, 0))
        spans.append((first, last))

    assert min(first for first, _ in spans) < timezone.now() - timedelta(days=5)
    assert max(last - first for first, last in spans) > timedelta(days=2)
    assert all(last <= timezone.now() for _, last in spans)


def test_seeding_again_changes_nothing(api, demo):
    before = api.get("/api/orders/").json()["counts"]["All"]

    call_command("seed_demo_orders", verbosity=0)

    assert api.get("/api/orders/").json()["counts"]["All"] == before
