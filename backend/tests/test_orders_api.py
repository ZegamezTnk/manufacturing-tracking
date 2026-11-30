import re

import pytest

STATUSES = ["Pending", "In Production", "On Hold", "Completed", "Cancelled"]


@pytest.fixture
def products(api, master_data):
    return {p["name"]: p for p in api.get("/api/products/").json()}


@pytest.fixture
def implant(products):
    return products["Patient-Specific Implant"]


@pytest.fixture
def guide(products):
    return products["Surgical Guide"]


def create(api, product, **body):
    return api.post("/api/orders/", {"product": product["id"], "quantity": 1, **body}, format="json")


def event_types(api, order_id):
    return [e["type"] for e in api.get(f"/api/orders/{order_id}/").json()["events"]]


# --- Create -----------------------------------------------------------------


def test_create_order_starts_pending_with_a_sequential_code(api, implant):
    res = create(api, implant, quantity=2, due_date="2026-12-10")

    assert res.status_code == 201
    order = res.json()
    assert re.fullmatch(r"ORD-\d{4}", order["code"])
    assert order["product"]["name"] == "Patient-Specific Implant"
    assert order["quantity"] == 2
    assert order["due_date"] == "2026-12-10"
    assert order["status"] == "Pending"
    assert order["current_step"] is None
    assert order["step_status"] is None


def test_codes_increase_by_one(api, implant):
    first = create(api, implant).json()["code"]
    second = create(api, implant).json()["code"]

    assert int(second[4:]) == int(first[4:]) + 1


def test_due_date_is_optional(api, implant):
    res = create(api, implant)

    assert res.status_code == 201
    assert res.json()["due_date"] is None


def test_create_and_release_queues_the_order_at_the_first_step(api, guide):
    order = create(api, guide, release=True).json()

    assert order["status"] == "In Production"
    assert order["step_status"] == "Queued"
    assert order["current_step"]["position"] == 1
    assert order["current_step"]["name"] == "Design Review"
    assert event_types(api, order["id"]) == ["Released", "Created"]


@pytest.mark.parametrize(
    "body",
    [
        {"quantity": 0},
        {"quantity": -1},
        {"quantity": 1.5},
        {"quantity": "two"},
        {"due_date": "not-a-date"},
    ],
)
def test_invalid_order_is_rejected(api, implant, body):
    res = create(api, implant, **body)

    assert res.status_code == 400
    assert set(body) <= set(res.json())


def test_product_is_required(api, master_data):
    res = api.post("/api/orders/", {"quantity": 1}, format="json")

    assert res.status_code == 400
    assert "product" in res.json()


def test_unknown_product_is_rejected(api, master_data):
    res = api.post("/api/orders/", {"product": 999999, "quantity": 1}, format="json")

    assert res.status_code == 400
    assert "product" in res.json()


# --- Release ----------------------------------------------------------------


def test_release_moves_a_pending_order_to_queued_at_step_one(api, implant):
    order = create(api, implant).json()

    res = api.post(f"/api/orders/{order['id']}/release/")

    assert res.status_code == 200
    released = res.json()
    assert released["status"] == "In Production"
    assert released["step_status"] == "Queued"
    assert released["current_step"]["name"] == "Design Review"


def test_release_is_refused_unless_pending(api, implant):
    order = create(api, implant, release=True).json()

    res = api.post(f"/api/orders/{order['id']}/release/")

    assert res.status_code == 409
    assert res.json()["code"] == "invalid_transition"
    assert api.get(f"/api/orders/{order['id']}/").json()["step_status"] == "Queued"


def test_release_unknown_order_is_not_found(api, master_data):
    assert api.post("/api/orders/999999/release/").status_code == 404


# --- Order Events -----------------------------------------------------------


def test_each_successful_action_writes_one_event_newest_first(api, implant):
    order = create(api, implant).json()
    assert event_types(api, order["id"]) == ["Created"]

    api.post(f"/api/orders/{order['id']}/release/")
    api.post(f"/api/orders/{order['id']}/release/")  # refused: no event

    events = api.get(f"/api/orders/{order['id']}/").json()["events"]
    assert [e["type"] for e in events] == ["Released", "Created"]
    assert events[0]["step"]["name"] == "Design Review"
    assert events[1]["step"] is None
    assert all(e["at"] for e in events)


# --- List -------------------------------------------------------------------


def test_list_shows_newest_first_with_the_last_event(api, implant, guide):
    a = create(api, implant).json()
    b = create(api, guide, release=True).json()

    body = api.get("/api/orders/").json()

    assert [o["code"] for o in body["orders"]] == [b["code"], a["code"]]
    assert body["orders"][0]["last_event"]["type"] == "Released"
    assert body["orders"][1]["last_event"]["type"] == "Created"


def test_list_filters_by_status_and_counts_every_status(api, implant):
    create(api, implant)
    create(api, implant)
    create(api, implant, release=True)

    body = api.get("/api/orders/", {"status": "Pending"}).json()

    assert [o["status"] for o in body["orders"]] == ["Pending", "Pending"]
    assert body["counts"] == {
        "All": 3,
        "Pending": 2,
        "In Production": 1,
        "On Hold": 0,
        "Completed": 0,
        "Cancelled": 0,
    }


def test_list_rejects_an_unknown_status(api, master_data):
    res = api.get("/api/orders/", {"status": "Lost"})

    assert res.status_code == 400


def test_get_unknown_order_is_not_found(api, master_data):
    assert api.get("/api/orders/999999/").status_code == 404
