import threading

import pytest
from django.db import connection
from rest_framework.test import APIClient


@pytest.fixture
def products(api, master_data):
    return {p["name"]: p for p in api.get("/api/products/").json()}


@pytest.fixture
def implant(products):
    return products["Patient-Specific Implant"]


@pytest.fixture
def guide(products):
    return products["Surgical Guide"]


def released(api, product, quantity=1):
    res = api.post(
        "/api/orders/", {"product": product["id"], "quantity": quantity, "release": True}, format="json"
    )
    assert res.status_code == 201
    return res.json()


def start(api, order):
    return api.post(f"/api/orders/{order['id']}/start/")


def board(api, product):
    res = api.get("/api/board/", {"product": product["id"]})
    assert res.status_code == 200
    return res.json()


def set_capacity(product, position, capacity):
    """Test setup only: capacities are master data, edited in Django Admin."""
    from manufacturing.models import Step

    Step.objects.filter(route__products__id=product["id"], position=position).update(capacity=capacity)


# --- Start ------------------------------------------------------------------


def test_start_moves_a_queued_order_in_progress(api, implant):
    order = released(api, implant)

    res = start(api, order)

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "In Production"
    assert body["step_status"] == "In Progress"
    assert body["current_step"]["name"] == "Design Review"
    assert body["events"][0]["type"] == "Started"
    assert body["events"][0]["step"]["name"] == "Design Review"


def test_start_is_refused_when_the_step_is_at_capacity(api, implant):
    set_capacity(implant, 1, 2)
    first, second, third = (released(api, implant) for _ in range(3))
    start(api, first)
    start(api, second)

    res = start(api, third)

    assert res.status_code == 409
    assert res.json()["code"] == "capacity_full"
    assert res.json()["capacity"] == 2
    detail = api.get(f"/api/orders/{third['id']}/").json()
    assert detail["step_status"] == "Queued"
    assert [e["type"] for e in detail["events"]] == ["Released", "Created"]


def test_start_is_refused_for_a_pending_order(api, implant):
    order = api.post("/api/orders/", {"product": implant["id"], "quantity": 1}, format="json").json()

    res = start(api, order)

    assert res.status_code == 409
    assert res.json()["code"] == "invalid_transition"


def test_start_is_refused_when_already_in_progress(api, implant):
    order = released(api, implant)
    start(api, order)

    res = start(api, order)

    assert res.status_code == 409
    assert res.json()["code"] == "invalid_transition"


def test_start_unknown_order_is_not_found(api, master_data):
    assert api.post("/api/orders/999999/start/").status_code == 404


def test_capacity_is_counted_per_step_not_per_route(api, implant, guide):
    set_capacity(implant, 1, 1)
    start(api, released(api, implant))

    other_route = released(api, guide)

    assert start(api, other_route).status_code == 200


# --- Board ------------------------------------------------------------------


def test_board_lists_every_step_of_the_route_in_order(api, implant):
    body = board(api, implant)

    assert body["product"]["name"] == "Patient-Specific Implant"
    assert [s["position"] for s in body["steps"]] == [1, 2, 3, 4, 5, 6]
    first = body["steps"][0]
    assert first["name"] == "Design Review"
    assert first["capacity"] == 3
    assert first["in_progress_count"] == 0
    assert first["in_progress"] == []
    assert first["queued"] == []


def test_board_splits_in_progress_and_queued_oldest_first(api, implant):
    running = released(api, implant)
    waiting_1 = released(api, implant, quantity=2)
    waiting_2 = released(api, implant)
    start(api, running)

    step = board(api, implant)["steps"][0]

    assert step["in_progress_count"] == 1
    assert [o["code"] for o in step["in_progress"]] == [running["code"]]
    assert [o["code"] for o in step["queued"]] == [waiting_1["code"], waiting_2["code"]]
    assert step["queued"][0]["quantity"] == 2
    assert step["queued"][0]["can_start"] is True
    assert step["queued"][0]["blocked_reason"] is None
    assert step["in_progress"][0]["status_changed_at"]


def test_board_explains_why_a_queued_order_cannot_start(api, implant):
    set_capacity(implant, 1, 1)
    start(api, released(api, implant))
    waiting = released(api, implant)

    queued = board(api, implant)["steps"][0]["queued"]

    assert queued[0]["code"] == waiting["code"]
    assert queued[0]["can_start"] is False
    assert queued[0]["blocked_reason"]["code"] == "capacity_full"
    assert "1 of 1" in queued[0]["blocked_reason"]["detail"]


def test_board_shows_only_orders_of_the_chosen_product(api, implant, guide):
    released(api, implant)

    steps = board(api, guide)["steps"]

    assert all(s["queued"] == [] and s["in_progress"] == [] for s in steps)


def test_board_leaves_out_pending_orders(api, implant):
    api.post("/api/orders/", {"product": implant["id"], "quantity": 1}, format="json")

    steps = board(api, implant)["steps"]

    assert all(s["queued"] == [] for s in steps)


def test_board_requires_a_product(api, master_data):
    assert api.get("/api/board/").status_code == 400
    assert api.get("/api/board/", {"product": "abc"}).status_code == 400


def test_board_unknown_product_is_not_found(api, master_data):
    assert api.get("/api/board/", {"product": 999999}).status_code == 404


# --- Concurrency ------------------------------------------------------------


@pytest.mark.django_db(transaction=True)
def test_parallel_starts_for_the_last_slot_let_exactly_one_through():
    from django.core.management import call_command

    call_command("seed_master_data", verbosity=0)
    client = APIClient()
    implant = next(p for p in client.get("/api/products/").json() if p["name"] == "Patient-Specific Implant")
    set_capacity(implant, 1, 1)
    a, b = released(client, implant), released(client, implant)

    barrier = threading.Barrier(2)
    results = {}

    def attempt(order):
        try:
            barrier.wait()
            results[order["code"]] = APIClient().post(f"/api/orders/{order['id']}/start/").status_code
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(o,)) for o in (a, b)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results.values()) == [200, 409]
    step = board(client, implant)["steps"][0]
    assert step["in_progress_count"] == 1
