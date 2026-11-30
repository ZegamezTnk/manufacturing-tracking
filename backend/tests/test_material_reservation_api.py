"""Start reserves Material; a Start that would over-commit stock is refused.

Design Review normally uses no Material, so these tests give it Titanium
Powder (and set stock) as master-data setup, the way an admin would.
"""

import threading
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.db import connection
from rest_framework.test import APIClient

IMPLANT = "Patient-Specific Implant"


def setup_material_at_first_step(per_unit="0.45", on_hand="1.2", extra=None):
    from manufacturing.models import Resource, StandardConsumption, Step

    step = Step.objects.get(route__name=IMPLANT, position=1)
    usage = {"Titanium Powder": per_unit, **(extra or {})}
    for name, qty in usage.items():
        resource = Resource.objects.get(name=name)
        StandardConsumption.objects.update_or_create(
            step=step, resource=resource, defaults={"quantity_per_unit": Decimal(qty)}
        )
    Resource.objects.filter(name="Titanium Powder").update(on_hand=Decimal(on_hand))


@pytest.fixture
def implant(api, master_data):
    setup_material_at_first_step()
    return next(p for p in api.get("/api/products/").json() if p["name"] == IMPLANT)


def released(api, product, quantity=1):
    res = api.post(
        "/api/orders/", {"product": product["id"], "quantity": quantity, "release": True}, format="json"
    )
    assert res.status_code == 201
    return res.json()


def start(api, order):
    return api.post(f"/api/orders/{order['id']}/start/")


def test_start_reserves_material_and_refuses_once_stock_is_committed(api, implant):
    a, b, c = (released(api, implant) for _ in range(3))
    assert start(api, a).status_code == 200
    assert start(api, b).status_code == 200

    res = start(api, c)

    assert res.status_code == 409
    body = res.json()
    assert body["code"] == "insufficient_material"
    assert body["shortages"] == [
        {"resource": "Titanium Powder", "unit": "kg", "needed": "0.450", "available": "0.300"}
    ]
    assert "Titanium Powder" in body["detail"]
    assert api.get(f"/api/orders/{c['id']}/").json()["step_status"] == "Queued"


def test_needed_material_scales_with_quantity(api, implant):
    big = released(api, implant, quantity=3)  # needs 1.35 kg, only 1.2 kg on hand

    res = start(api, big)

    assert res.status_code == 409
    assert res.json()["shortages"][0]["needed"] == "1.350"
    assert res.json()["shortages"][0]["available"] == "1.200"


def test_a_refused_start_reserves_nothing(api, implant):
    big, small = released(api, implant, quantity=3), released(api, implant)
    start(api, big)  # refused

    assert start(api, small).status_code == 200


def test_only_short_materials_are_listed(api, master_data):
    setup_material_at_first_step(per_unit="2.0", extra={"Argon Gas": "1.0"})
    implant = next(p for p in api.get("/api/products/").json() if p["name"] == IMPLANT)

    res = start(api, released(api, implant))

    assert [s["resource"] for s in res.json()["shortages"]] == ["Titanium Powder"]


def test_order_detail_lists_active_reservations(api, implant):
    order = released(api, implant, quantity=2)
    start(api, order)

    reservations = api.get(f"/api/orders/{order['id']}/").json()["reservations"]

    assert reservations == [
        {
            "resource": {"name": "Titanium Powder", "unit": "kg"},
            "step": {"id": reservations[0]["step"]["id"], "position": 1, "name": "Design Review"},
            "quantity": "0.900",
        }
    ]


def test_queued_order_has_no_reservation(api, implant):
    order = released(api, implant)

    assert api.get(f"/api/orders/{order['id']}/").json()["reservations"] == []


def test_board_explains_a_material_shortage_before_start(api, implant):
    start(api, released(api, implant))
    start(api, released(api, implant))
    waiting = released(api, implant)

    queued = api.get("/api/board/", {"product": implant["id"]}).json()["steps"][0]["queued"]

    card = next(o for o in queued if o["code"] == waiting["code"])
    assert card["can_start"] is False
    assert card["blocked_reason"]["code"] == "insufficient_material"
    assert "Titanium Powder" in card["blocked_reason"]["detail"]
    assert card["blocked_reason"]["shortages"][0]["available"] == "0.300"


def test_capacity_is_reported_before_stock(api, implant):
    from manufacturing.models import Step

    Step.objects.filter(route__name=IMPLANT, position=1).update(capacity=1)
    start(api, released(api, implant, quantity=1))
    res = start(api, released(api, implant, quantity=3))

    assert res.json()["code"] == "capacity_full"


@pytest.mark.django_db(transaction=True)
def test_parallel_starts_at_different_steps_cannot_both_reserve_the_last_stock():
    """Two Steps (on two Routes) draw on the same Material at the same moment.

    Starts at one Step are already serialised by the Step lock, so the race
    that matters is across Steps: only the Material lock prevents it.
    """
    from manufacturing.models import Resource, StandardConsumption, Step

    call_command("seed_master_data", verbosity=0)
    setup_material_at_first_step(per_unit="0.45", on_hand="0.5")  # room for exactly one
    StandardConsumption.objects.create(
        step=Step.objects.get(route__name="Surgical Guide", position=1),
        resource=Resource.objects.get(name="Titanium Powder"),
        quantity_per_unit=Decimal("0.45"),
    )
    client = APIClient()
    products = {p["name"]: p for p in client.get("/api/products/").json()}
    a = released(client, products[IMPLANT])
    b = released(client, products["Surgical Guide"])

    barrier = threading.Barrier(2)
    results = []

    def attempt(order):
        try:
            barrier.wait()
            results.append(APIClient().post(f"/api/orders/{order['id']}/start/").status_code)
        finally:
            connection.close()

    threads = [threading.Thread(target=attempt, args=(o,)) for o in (a, b)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(results) == [200, 409]
