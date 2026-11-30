"""Load the master data for the two demo Products. Safe to run repeatedly.

Only missing rows are created; existing rows are left untouched, so changes
made in Django Admin survive a restart and nothing is duplicated.
"""

from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from manufacturing.models import Product, Resource, Route, StandardConsumption, Step

MATERIAL, MACHINE, LABOUR = Resource.Type.MATERIAL, Resource.Type.MACHINE, Resource.Type.LABOUR

# name: (type, unit, initial on_hand)
RESOURCES = {
    "Titanium Powder": (MATERIAL, "kg", "1.200"),
    "Resin": (MATERIAL, "L", "6.000"),
    "Argon Gas": (MATERIAL, "m³", "40.000"),
    "Cutting Fluid": (MATERIAL, "L", "12.000"),
    "3D Printer": (MACHINE, "h", "0"),
    "Furnace": (MACHINE, "h", "0"),
    "CNC Machine": (MACHINE, "h", "0"),
    "Engineer": (LABOUR, "h", "0"),
    "Technician": (LABOUR, "h", "0"),
}

# Product (and its Route) -> ordered Steps: (name, capacity, {resource: qty per unit})
ROUTES = {
    "Patient-Specific Implant": [
        ("Design Review", 3, {"Engineer": "1.0"}),
        ("3D Printing", 3, {"Titanium Powder": "0.45", "Argon Gas": "2.0", "3D Printer": "6.0", "Technician": "0.5"}),
        ("Heat Treatment", 4, {"Argon Gas": "1.0", "Furnace": "4.0", "Technician": "0.25"}),
        ("CNC Finishing", 1, {"Cutting Fluid": "0.2", "CNC Machine": "1.5", "Technician": "1.0"}),
        ("Cleaning & Sterilization", 2, {"Technician": "0.5"}),
        ("Quality Inspection", 2, {"Engineer": "0.5"}),
    ],
    "Surgical Guide": [
        ("Design Review", 3, {"Engineer": "0.5"}),
        ("3D Printing", 2, {"Resin": "0.2", "3D Printer": "2.0", "Technician": "0.25"}),
        ("Post-processing", 2, {"Technician": "0.5"}),
        ("Quality Inspection", 2, {"Engineer": "0.25"}),
    ],
}


class Command(BaseCommand):
    help = "Create or update the demo Routes, Steps, Products, Resources and Standard Consumption."

    @transaction.atomic
    def handle(self, *args, **options):
        resources = {}
        for name, (rtype, unit, on_hand) in RESOURCES.items():
            resource, created = Resource.objects.get_or_create(
                name=name,
                defaults={"type": rtype, "unit": unit, "on_hand": Decimal(on_hand)},
            )
            resources[name] = resource

        for product_name, steps in ROUTES.items():
            route, _ = Route.objects.get_or_create(name=product_name)
            Product.objects.get_or_create(name=product_name, defaults={"route": route})

            for position, (step_name, capacity, usage) in enumerate(steps, start=1):
                step, _ = Step.objects.get_or_create(
                    route=route,
                    position=position,
                    defaults={"name": step_name, "capacity": capacity},
                )
                for resource_name, qty in usage.items():
                    StandardConsumption.objects.get_or_create(
                        step=step,
                        resource=resources[resource_name],
                        defaults={"quantity_per_unit": Decimal(qty)},
                    )

        if options["verbosity"]:
            self.stdout.write(self.style.SUCCESS("Master data seeded."))
