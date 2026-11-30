import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command

PSI_ROUTE = [
    ("Design Review", 3),
    ("3D Printing", 3),
    ("Heat Treatment", 4),
    ("CNC Finishing", 1),
    ("Cleaning & Sterilization", 2),
    ("Quality Inspection", 2),
]
SG_ROUTE = [
    ("Design Review", 3),
    ("3D Printing", 2),
    ("Post-processing", 2),
    ("Quality Inspection", 2),
]


def _by_name(products):
    return {p["name"]: p for p in products}


def test_lists_products_with_their_route_steps_in_order(api, master_data):
    res = api.get("/api/products/")

    assert res.status_code == 200
    products = _by_name(res.json())
    assert set(products) == {"Patient-Specific Implant", "Surgical Guide"}

    psi_steps = products["Patient-Specific Implant"]["route"]["steps"]
    assert [(s["name"], s["capacity"]) for s in psi_steps] == PSI_ROUTE
    assert [s["position"] for s in psi_steps] == [1, 2, 3, 4, 5, 6]

    sg_steps = products["Surgical Guide"]["route"]["steps"]
    assert [(s["name"], s["capacity"]) for s in sg_steps] == SG_ROUTE


def test_steps_expose_their_standard_consumption(api, master_data):
    products = _by_name(api.get("/api/products/").json())
    printing = products["Patient-Specific Implant"]["route"]["steps"][1]

    usage = {c["resource"]["name"]: c for c in printing["standard_consumption"]}
    assert usage["Titanium Powder"]["quantity_per_unit"] == "0.450"
    assert usage["Titanium Powder"]["resource"]["type"] == "Material"
    assert usage["Titanium Powder"]["resource"]["unit"] == "kg"
    assert usage["3D Printer"]["resource"]["type"] == "Machine"
    assert usage["Technician"]["resource"]["type"] == "Labour"


def test_seeding_twice_does_not_duplicate_master_data(api, master_data):
    call_command("seed_master_data", verbosity=0)

    products = api.get("/api/products/").json()
    assert len(products) == 2
    psi = _by_name(products)["Patient-Specific Implant"]
    assert len(psi["route"]["steps"]) == 6


def test_seeding_again_keeps_changes_made_in_admin(api, master_data):
    from manufacturing.models import Resource, StandardConsumption, Step

    Step.objects.filter(route__name="Surgical Guide", position=1).update(capacity=7)
    StandardConsumption.objects.filter(resource__name="Resin").update(quantity_per_unit="0.300")
    Resource.objects.filter(name="Resin").update(on_hand="2.500")

    call_command("seed_master_data", verbosity=0)

    guide = _by_name(api.get("/api/products/").json())["Surgical Guide"]
    assert guide["route"]["steps"][0]["capacity"] == 7
    printing = guide["route"]["steps"][1]
    resin = next(c for c in printing["standard_consumption"] if c["resource"]["name"] == "Resin")
    assert resin["quantity_per_unit"] == "0.300"
    assert str(Resource.objects.get(name="Resin").on_hand) == "2.500"


def test_empty_database_lists_no_products(api, db):
    res = api.get("/api/products/")

    assert res.status_code == 200
    assert res.json() == []


# Master data is edited in Django Admin, which validates through model
# validation; these two tests cover that rule directly (no API exists for it).
def test_step_position_is_unique_within_a_route(master_data):
    from manufacturing.models import Route, Step

    route = Route.objects.get(name="Patient-Specific Implant")
    duplicate = Step(route=route, position=1, name="Duplicate", capacity=1)

    with pytest.raises(ValidationError):
        duplicate.full_clean()


def test_step_capacity_must_be_positive(master_data):
    from manufacturing.models import Route, Step

    route = Route.objects.get(name="Surgical Guide")
    step = Step(route=route, position=99, name="Zero", capacity=0)

    with pytest.raises(ValidationError):
        step.full_clean()
