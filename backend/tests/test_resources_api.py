"""Resources: Material stock right now, and consumption against standard over a period."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

IMPLANT = "Patient-Specific Implant"


@pytest.fixture
def implant(api, master_data):
    return next(p for p in api.get("/api/products/").json() if p["name"] == IMPLANT)


def released(api, product, quantity=1):
    return api.post(
        "/api/orders/", {"product": product["id"], "quantity": quantity, "release": True}, format="json"
    ).json()


def act(api, order, command, body=None):
    res = api.post(f"/api/orders/{order['id']}/{command}/", body or {}, format="json")
    assert res.status_code == 200, res.json()
    return res.json()


def actuals(api, order, **overrides):
    rows = api.get(f"/api/orders/{order['id']}/").json()["current_step_standard"]
    return [
        {"resource": r["resource"]["id"], "quantity": overrides.get(r["resource"]["name"], r["quantity"])}
        for r in rows
    ]


def resources(api, **params):
    res = api.get("/api/resources/", params)
    assert res.status_code == 200, res.json()
    return res.json()


def material(body, name):
    return next(m for m in body["materials"] if m["name"] == name)


def consumption(body, name):
    return next(r for r in body["consumption"]["rows"] if r["resource"]["name"] == name)


def titanium_at_design_review(on_hand):
    """Setup: Design Review also needs 0.45 kg Titanium, with little stock."""
    from manufacturing.models import Resource, StandardConsumption, Step

    ti = Resource.objects.get(name="Titanium Powder")
    ti.on_hand = Decimal(on_hand)
    ti.save()
    StandardConsumption.objects.create(
        step=Step.objects.get(route__name=IMPLANT, position=1), resource=ti, quantity_per_unit=Decimal("0.45")
    )


# --- Material stock ---------------------------------------------------------


def test_every_material_with_stock_figures(api, master_data):
    body = resources(api)

    assert [m["name"] for m in body["materials"]] == ["Argon Gas", "Cutting Fluid", "Resin", "Titanium Powder"]
    ti = material(body, "Titanium Powder")
    assert ti == {**ti, "unit": "kg", "on_hand": "1.200", "reserved": "0.000", "available": "1.200", "low": False}
    assert ti["blocked_orders"] == []


def test_low_when_available_is_under_30_percent_and_names_the_blocked_order(api, implant):
    titanium_at_design_review(on_hand="0.5")
    act(api, released(api, implant), "start")  # reserves 0.45, leaves 0.05
    waiting = released(api, implant)

    ti = material(resources(api), "Titanium Powder")

    assert (ti["available"], ti["low"]) == ("0.050", True)
    assert ti["blocked_orders"] == [{"id": waiting["id"], "code": waiting["code"]}]


def test_out_of_stock_is_low(api, master_data):
    from manufacturing.models import Resource

    Resource.objects.filter(name="Resin").update(on_hand=0)

    assert material(resources(api), "Resin")["low"] is True


def test_held_orders_are_not_listed_as_blocked(api, implant):
    titanium_at_design_review(on_hand="0.3")
    act(api, released(api, implant), "hold")

    assert material(resources(api), "Titanium Powder")["blocked_orders"] == []


# --- Consumption ------------------------------------------------------------


def test_consumption_totals_compare_standard_with_actual(api, implant):
    a, b = released(api, implant), released(api, implant)
    for order, used in ((a, "1.25"), (b, "0.5")):
        act(api, order, "start")
        act(api, order, "complete", {"actuals": actuals(api, order, Engineer=used)})

    body = resources(api)

    assert body["consumption"]["days"] == 7
    engineer = consumption(body, "Engineer")
    assert engineer["resource"] == {"name": "Engineer", "type": "Labour", "unit": "h"}
    assert (engineer["standard"], engineer["actual"], engineer["variance"]) == ("2.000", "1.750", "-0.250")
    assert engineer["variance_pct"] == -12


def test_consumption_includes_what_a_cancel_recorded(api, implant):
    order = released(api, implant)
    act(api, order, "start")
    act(api, order, "cancel", {"reason": "Other", "actuals": actuals(api, order, Engineer="0.4")})

    engineer = consumption(resources(api), "Engineer")

    assert (engineer["standard"], engineer["actual"]) == ("1.000", "0.400")


def test_consumption_can_be_filtered_by_type(api, implant):
    order = released(api, implant)
    act(api, order, "start")
    act(api, order, "complete", {"actuals": actuals(api, order)})
    act(api, order, "start")
    act(api, order, "complete", {"actuals": actuals(api, order)})  # 3D Printing: all three types

    rows = resources(api, type="Material")["consumption"]["rows"]

    assert {r["resource"]["type"] for r in rows} == {"Material"}
    assert {r["resource"]["name"] for r in rows} == {"Titanium Powder", "Argon Gas"}


def test_the_period_leaves_out_older_records(api, implant):
    from manufacturing.models import ActualConsumption

    order = released(api, implant)
    act(api, order, "start")
    act(api, order, "complete", {"actuals": actuals(api, order)})
    ActualConsumption.objects.update(recorded_at=timezone.now() - timedelta(days=10))

    assert resources(api, days=7)["consumption"]["rows"] == []
    assert consumption(resources(api, days=30), "Engineer")["actual"] == "1.000"


def test_nothing_recorded_gives_no_rows(api, master_data):
    assert resources(api)["consumption"]["rows"] == []


@pytest.mark.parametrize("params", [{"days": "0"}, {"days": "abc"}, {"days": "400"}, {"type": "Water"}])
def test_bad_filters_are_rejected(api, master_data, params):
    assert api.get("/api/resources/", params).status_code == 400
