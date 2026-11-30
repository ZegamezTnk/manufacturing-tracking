"""A Queued Order can be put On Hold and resumed at the same Step."""

import pytest

IMPLANT = "Patient-Specific Implant"


@pytest.fixture
def implant(api, master_data):
    return next(p for p in api.get("/api/products/").json() if p["name"] == IMPLANT)


def released(api, product):
    res = api.post("/api/orders/", {"product": product["id"], "quantity": 1, "release": True}, format="json")
    assert res.status_code == 201
    return res.json()


def act(api, order, command):
    return api.post(f"/api/orders/{order['id']}/{command}/")


def queued_lane(api, product, position=1):
    steps = api.get("/api/board/", {"product": product["id"]}).json()["steps"]
    return steps[position - 1]["queued"]


def test_hold_parks_a_queued_order_at_its_step(api, implant):
    order = released(api, implant)

    res = act(api, order, "hold")

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "On Hold"
    assert body["current_step"]["name"] == "Design Review"
    assert body["step_status"] == "Queued"
    assert body["events"][0]["type"] == "Held"
    assert body["events"][0]["step"]["name"] == "Design Review"


def test_resume_returns_it_to_queued_at_the_same_step(api, implant):
    order = released(api, implant)
    act(api, order, "hold")

    res = act(api, order, "resume")

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "In Production"
    assert body["step_status"] == "Queued"
    assert body["current_step"]["name"] == "Design Review"
    assert [e["type"] for e in body["events"][:2]] == ["Resumed", "Held"]


def test_an_order_on_hold_cannot_start(api, implant):
    order = released(api, implant)
    act(api, order, "hold")

    res = act(api, order, "start")

    assert res.status_code == 409
    assert res.json()["code"] == "invalid_transition"


@pytest.mark.parametrize("state", ["pending", "in_progress", "on_hold"])
def test_hold_is_only_for_queued_orders(api, implant, state):
    if state == "pending":
        order = api.post("/api/orders/", {"product": implant["id"], "quantity": 1}, format="json").json()
    else:
        order = released(api, implant)
        act(api, order, "start" if state == "in_progress" else "hold")

    res = act(api, order, "hold")

    assert res.status_code == 409
    assert res.json()["code"] == "invalid_transition"


@pytest.mark.parametrize("state", ["pending", "queued", "in_progress"])
def test_resume_is_only_for_orders_on_hold(api, implant, state):
    if state == "pending":
        order = api.post("/api/orders/", {"product": implant["id"], "quantity": 1}, format="json").json()
    else:
        order = released(api, implant)
        if state == "in_progress":
            act(api, order, "start")

    res = act(api, order, "resume")

    assert res.status_code == 409
    assert res.json()["code"] == "invalid_transition"


def test_unknown_order_is_not_found(api, master_data):
    assert api.post("/api/orders/999999/hold/").status_code == 404
    assert api.post("/api/orders/999999/resume/").status_code == 404


def test_board_keeps_held_orders_in_their_queue(api, implant):
    order = released(api, implant)
    act(api, order, "hold")

    queued = queued_lane(api, implant)

    assert [o["code"] for o in queued] == [order["code"]]
    assert queued[0]["status"] == "On Hold"
    assert queued[0]["can_start"] is False


def test_resuming_keeps_the_place_in_the_queue(api, implant):
    first, second = released(api, implant), released(api, implant)
    act(api, first, "hold")
    act(api, first, "resume")

    assert [o["code"] for o in queued_lane(api, implant)] == [first["code"], second["code"]]


def test_counts_show_orders_on_hold(api, implant):
    act(api, released(api, implant), "hold")
    released(api, implant)

    counts = api.get("/api/orders/").json()["counts"]

    assert counts["On Hold"] == 1
    assert counts["In Production"] == 1
