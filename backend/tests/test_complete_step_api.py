"""Completing a Step records Actual Consumption, settles stock and moves the Order on."""

import pytest

IMPLANT = "Patient-Specific Implant"
GUIDE = "Surgical Guide"


@pytest.fixture
def products(api, master_data):
    return {p["name"]: p for p in api.get("/api/products/").json()}


def released(api, product, quantity=1):
    res = api.post(
        "/api/orders/", {"product": product["id"], "quantity": quantity, "release": True}, format="json"
    )
    assert res.status_code == 201
    return res.json()


def start(api, order):
    res = api.post(f"/api/orders/{order['id']}/start/")
    assert res.status_code == 200, res.json()
    return res.json()


def detail(api, order):
    return api.get(f"/api/orders/{order['id']}/").json()


def standard_actuals(api, order, **overrides):
    """Actuals equal to the standard, with some resources overridden by name."""
    rows = detail(api, order)["current_step_standard"]
    return [
        {"resource": r["resource"]["id"], "quantity": overrides.get(r["resource"]["name"], r["quantity"])}
        for r in rows
    ]


def complete(api, order, actuals=None):
    if actuals is None:
        actuals = standard_actuals(api, order)
    return api.post(f"/api/orders/{order['id']}/complete/", {"actuals": actuals}, format="json")


def run_step(api, order, **overrides):
    start(api, order)
    res = complete(api, order, standard_actuals(api, order, **overrides))
    assert res.status_code == 200, res.json()
    return res.json()


def material(api, name):
    return next(m for m in api.get("/api/resources/").json()["materials"] if m["name"] == name)


# --- Moving on --------------------------------------------------------------


def test_complete_queues_the_order_at_the_next_step(api, products):
    order = released(api, products[IMPLANT])
    start(api, order)

    res = complete(api, order)

    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "In Production"
    assert body["step_status"] == "Queued"
    assert body["current_step"]["name"] == "3D Printing"
    assert body["events"][0]["type"] == "Completed"
    assert body["events"][0]["step"]["name"] == "Design Review"


def test_completing_the_last_step_completes_the_order(api, products):
    order = released(api, products[GUIDE])
    for _ in range(4):
        body = run_step(api, order)

    assert body["status"] == "Completed"
    assert body["current_step"] is None
    assert body["step_status"] is None
    assert [e["type"] for e in body["events"]].count("Completed") == 4


def test_detail_shows_the_standard_for_the_running_step_and_the_next_step(api, products):
    order = released(api, products[IMPLANT], quantity=2)
    run_step(api, order)  # Design Review
    start(api, order)  # 3D Printing

    body = detail(api, order)

    standard = {r["resource"]["name"]: r for r in body["current_step_standard"]}
    assert standard["Titanium Powder"]["quantity"] == "0.900"
    assert standard["Titanium Powder"]["resource"]["type"] == "Material"
    assert standard["3D Printer"]["quantity"] == "12.000"
    assert body["next_step"]["name"] == "Heat Treatment"


def test_last_step_has_no_next_step(api, products):
    order = released(api, products[GUIDE])
    for _ in range(3):
        run_step(api, order)
    start(api, order)

    assert detail(api, order)["next_step"] is None


# --- Actual Consumption -----------------------------------------------------


def test_actual_consumption_is_recorded_with_its_standard(api, products):
    order = released(api, products[IMPLANT])
    run_step(api, order, Engineer="1.25")

    consumption = detail(api, order)["consumption"]

    assert consumption == [
        {
            "step": {"id": consumption[0]["step"]["id"], "position": 1, "name": "Design Review"},
            "resource": {"name": "Engineer", "type": "Labour", "unit": "h"},
            "standard_quantity": "1.000",
            "actual_quantity": "1.250",
            "variance": "0.250",
            "recorded_at": consumption[0]["recorded_at"],
        }
    ]


def test_zero_is_a_valid_actual(api, products):
    order = released(api, products[IMPLANT])
    run_step(api, order, Engineer="0")

    assert detail(api, order)["consumption"][0]["variance"] == "-1.000"


# --- Stock ------------------------------------------------------------------


def test_complete_deducts_the_actual_and_releases_the_reservation(api, products):
    order = released(api, products[IMPLANT])
    run_step(api, order)
    start(api, order)  # 3D Printing reserves 0.45 kg of 1.2 kg
    assert material(api, "Titanium Powder")["reserved"] == "0.450"

    complete(api, order, standard_actuals(api, order, **{"Titanium Powder": "0.5"}))

    ti = material(api, "Titanium Powder")
    assert ti == {**ti, "on_hand": "0.700", "reserved": "0.000", "available": "0.700"}
    assert detail(api, order)["reservations"] == []


def test_actual_above_the_reservation_is_allowed_when_stock_covers_it(api, products):
    order = released(api, products[IMPLANT])
    run_step(api, order)
    start(api, order)

    res = complete(api, order, standard_actuals(api, order, **{"Titanium Powder": "1.1"}))

    assert res.status_code == 200
    assert material(api, "Titanium Powder")["on_hand"] == "0.100"


def test_actual_that_would_make_stock_negative_is_refused(api, products):
    order = released(api, products[IMPLANT])
    run_step(api, order)
    start(api, order)

    res = complete(api, order, standard_actuals(api, order, **{"Titanium Powder": "1.3"}))

    assert res.status_code == 409
    assert res.json()["code"] == "insufficient_stock"
    assert "Titanium Powder" in res.json()["detail"]
    after = detail(api, order)
    assert after["step_status"] == "In Progress"
    assert after["consumption"] == [c for c in after["consumption"] if c["step"]["position"] == 1]
    assert material(api, "Titanium Powder")["on_hand"] == "1.200"
    assert material(api, "Titanium Powder")["reserved"] == "0.450"


def test_machine_and_labour_do_not_change_stock(api, products):
    order = released(api, products[IMPLANT])
    run_step(api, order)

    names = {m["name"] for m in api.get("/api/resources/").json()["materials"]}
    assert "Engineer" not in names and "3D Printer" not in names


def test_completing_frees_capacity(api, products):
    from manufacturing.models import Step

    Step.objects.filter(route__name=IMPLANT, position=1).update(capacity=1)
    a, b = released(api, products[IMPLANT]), released(api, products[IMPLANT])
    start(api, a)
    assert api.post(f"/api/orders/{b['id']}/start/").status_code == 409

    complete(api, a)

    assert api.post(f"/api/orders/{b['id']}/start/").status_code == 200


# --- Refusals ---------------------------------------------------------------


def test_complete_is_refused_unless_in_progress(api, products):
    queued = released(api, products[IMPLANT])
    pending = api.post("/api/orders/", {"product": products[IMPLANT]["id"], "quantity": 1}, format="json").json()

    for order in (queued, pending):
        res = complete(api, order, [])
        assert res.status_code == 409
        assert res.json()["code"] == "invalid_transition"


@pytest.fixture
def printing(api, products):
    """An Order In Progress at 3D Printing (4 Resources: Titanium, Argon, Printer, Technician)."""
    order = released(api, products[IMPLANT])
    run_step(api, order)
    start(api, order)
    return order


def test_every_resource_of_the_step_needs_an_actual(api, printing):
    actuals = standard_actuals(api, printing)[1:]

    res = complete(api, printing, actuals)

    assert res.status_code == 400
    assert "actuals" in res.json()


def test_actuals_cannot_be_negative(api, printing):
    actuals = standard_actuals(api, printing)
    actuals[0]["quantity"] = "-0.1"

    assert complete(api, printing, actuals).status_code == 400


def test_actuals_must_be_numbers(api, printing):
    actuals = standard_actuals(api, printing)
    actuals[0]["quantity"] = "lots"

    assert complete(api, printing, actuals).status_code == 400


def test_actuals_only_for_resources_of_the_step(api, printing):
    from manufacturing.models import Resource

    resin = Resource.objects.get(name="Resin").id
    actuals = standard_actuals(api, printing) + [{"resource": resin, "quantity": "0.1"}]

    assert complete(api, printing, actuals).status_code == 400


def test_each_resource_only_once(api, printing):
    actuals = standard_actuals(api, printing)
    actuals.append(dict(actuals[0]))

    assert complete(api, printing, actuals).status_code == 400


def test_actuals_are_required(api, printing):
    res = api.post(f"/api/orders/{printing['id']}/complete/", {}, format="json")

    assert res.status_code == 400
    assert detail(api, printing)["step_status"] == "In Progress"
