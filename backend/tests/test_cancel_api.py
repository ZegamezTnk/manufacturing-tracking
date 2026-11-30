"""Cancelling takes an Order off the line, records what it already used, and frees what it held."""

import pytest

IMPLANT = "Patient-Specific Implant"


@pytest.fixture
def implant(api, master_data):
    return next(p for p in api.get("/api/products/").json() if p["name"] == IMPLANT)


def pending(api, product):
    return api.post("/api/orders/", {"product": product["id"], "quantity": 1}, format="json").json()


def released(api, product):
    return api.post("/api/orders/", {"product": product["id"], "quantity": 1, "release": True}, format="json").json()


def act(api, order, command, body=None):
    return api.post(f"/api/orders/{order['id']}/{command}/", body or {}, format="json")


def cancel(api, order, **body):
    return act(api, order, "cancel", {"reason": "Customer request", **body})


def detail(api, order):
    return api.get(f"/api/orders/{order['id']}/").json()


def standard_actuals(api, order, **overrides):
    rows = detail(api, order)["current_step_standard"]
    return [
        {"resource": r["resource"]["id"], "quantity": overrides.get(r["resource"]["name"], r["quantity"])}
        for r in rows
    ]


def material(api, name):
    return next(m for m in api.get("/api/resources/").json()["materials"] if m["name"] == name)


@pytest.fixture
def printing(api, implant):
    """An Order In Progress at 3D Printing, holding a 0.45 kg Titanium reservation."""
    order = released(api, implant)
    act(api, order, "start")
    act(api, order, "complete", {"actuals": standard_actuals(api, order)})
    act(api, order, "start")
    return order


# --- Allowed ----------------------------------------------------------------


def test_cancel_a_pending_order_records_the_reason(api, implant):
    order = pending(api, implant)

    res = cancel(api, order, note="Surgery postponed")

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "Cancelled"
    assert body["current_step"] is None
    assert body["step_status"] is None
    event = body["events"][0]
    assert (event["type"], event["reason"], event["note"]) == ("Cancelled", "Customer request", "Surgery postponed")
    assert event["step"] is None


def test_cancel_a_queued_order_takes_it_off_the_board(api, implant):
    order = released(api, implant)

    res = cancel(api, order, reason="Design change")

    assert res.status_code == 200
    assert res.json()["events"][0]["step"]["name"] == "Design Review"
    steps = api.get("/api/board/", {"product": implant["id"]}).json()["steps"]
    assert all(s["queued"] == [] for s in steps)


def test_cancel_an_order_on_hold(api, implant):
    order = released(api, implant)
    act(api, order, "hold")

    assert cancel(api, order).json()["status"] == "Cancelled"


def test_cancel_in_progress_records_partial_use_and_releases_the_rest(api, printing):
    actuals = standard_actuals(api, printing, **{"Titanium Powder": "0.2", "Argon Gas": "1", "3D Printer": "2.5"})

    res = cancel(api, printing, reason="Quality issue", actuals=actuals)

    assert res.status_code == 200
    assert res.json()["events"][0]["step"]["name"] == "3D Printing"
    ti = material(api, "Titanium Powder")
    assert (ti["on_hand"], ti["reserved"], ti["available"]) == ("1.000", "0.000", "1.000")
    printed = {c["resource"]["name"]: c for c in detail(api, printing)["consumption"] if c["step"]["name"] == "3D Printing"}
    assert printed["Titanium Powder"]["actual_quantity"] == "0.200"
    assert printed["Titanium Powder"]["standard_quantity"] == "0.450"
    assert printed["3D Printer"]["actual_quantity"] == "2.500"
    assert detail(api, printing)["reservations"] == []


def test_cancel_in_progress_frees_capacity(api, implant):
    from manufacturing.models import Step

    Step.objects.filter(route__name=IMPLANT, position=1).update(capacity=1)
    running, waiting = released(api, implant), released(api, implant)
    act(api, running, "start")
    assert act(api, waiting, "start").status_code == 409

    cancel(api, running, actuals=standard_actuals(api, running, Engineer="0.5"))

    assert act(api, waiting, "start").status_code == 200


# --- Input ------------------------------------------------------------------


def test_a_reason_is_required(api, implant):
    order = pending(api, implant)

    res = act(api, order, "cancel", {})

    assert res.status_code == 400
    assert "reason" in res.json()
    assert detail(api, order)["status"] == "Pending"


def test_the_reason_must_be_one_of_the_known_reasons(api, implant):
    res = cancel(api, pending(api, implant), reason="Bored")

    assert res.status_code == 400
    assert "reason" in res.json()


def test_in_progress_needs_actuals(api, printing):
    res = cancel(api, printing)

    assert res.status_code == 400
    assert "actuals" in res.json()
    assert detail(api, printing)["step_status"] == "In Progress"
    assert material(api, "Titanium Powder")["reserved"] == "0.450"


def test_in_progress_needs_an_actual_for_every_resource(api, printing):
    res = cancel(api, printing, actuals=standard_actuals(api, printing)[1:])

    assert res.status_code == 400


def test_actuals_are_only_for_an_order_in_progress(api, implant):
    order = released(api, implant)

    res = cancel(api, order, actuals=[])

    assert res.status_code == 400
    assert "actuals" in res.json()


def test_used_material_cannot_exceed_stock(api, printing):
    res = cancel(api, printing, actuals=standard_actuals(api, printing, **{"Titanium Powder": "5"}))

    assert res.status_code == 409
    assert res.json()["code"] == "insufficient_stock"
    assert detail(api, printing)["status"] == "In Production"


# --- Final states -----------------------------------------------------------


def test_a_completed_order_cannot_be_cancelled(api, master_data):
    guide = next(p for p in api.get("/api/products/").json() if p["name"] == "Surgical Guide")
    order = released(api, guide)
    for _ in range(4):
        act(api, order, "start")
        act(api, order, "complete", {"actuals": standard_actuals(api, order)})
    assert detail(api, order)["status"] == "Completed"

    res = cancel(api, order)

    assert res.status_code == 409
    assert res.json()["code"] == "invalid_transition"


@pytest.mark.parametrize("command", ["release", "start", "hold", "resume", "cancel", "complete"])
def test_a_cancelled_order_accepts_no_further_actions(api, implant, command):
    order = released(api, implant)
    cancel(api, order)

    body = {"reason": "Other"} if command == "cancel" else {"actuals": []} if command == "complete" else None
    res = act(api, order, command, body)

    assert res.status_code == 409
    assert res.json()["code"] == "invalid_transition"
    assert [e["type"] for e in detail(api, order)["events"]].count("Cancelled") == 1


def test_counts_include_cancelled_orders(api, implant):
    cancel(api, pending(api, implant))

    assert api.get("/api/orders/").json()["counts"]["Cancelled"] == 1
