"""Create the demo Orders an assessor sees on first start.

Every Order is built by running the same commands the API runs (create,
release, start, complete, hold, cancel), so its Order Events, Reservations,
consumption and stock all agree. A simulated clock spreads that history over
the past week, so elapsed times and the "last 7 days" figures look real.

Runs only on a database with no Orders, so it never touches real data and is
safe to run on every start.
"""

from contextlib import contextmanager
from datetime import timedelta
from decimal import Decimal
from unittest import mock

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from manufacturing import orders, stock
from manufacturing.models import Order, Product, Resource

IMPLANT = "Patient-Specific Implant"
GUIDE = "Surgical Guide"

# Titanium stock bought for the week. Four implants print through it, one more
# is printing, and what is left is too little for the next one: the demo shows a
# Low Material blocking a Start.
TITANIUM_STOCK = Decimal("2.4")


class Clock:
    """A moving "now". Inside `at_now()`, Django's timezone.now() returns it."""

    def __init__(self, start):
        self.now = start

    def advance(self, hours=0, minutes=0):
        self.now += timedelta(hours=hours, minutes=minutes)

    @contextmanager
    def at_now(self):
        with mock.patch("django.utils.timezone.now", lambda: self.now):
            yield


class Command(BaseCommand):
    help = "Create 10 demo Orders covering every state, unless Orders already exist."

    def handle(self, *args, **options):
        if Order.objects.exists():
            if options["verbosity"]:
                self.stdout.write("Orders already exist; demo Orders not created.")
            return

        with transaction.atomic():
            self._seed()
        if options["verbosity"]:
            self.stdout.write(self.style.SUCCESS("Demo Orders created."))

    # --- helpers --------------------------------------------------------------

    def _actuals(self, order, **overrides):
        """Standard x quantity for the Order's current Step, with some values changed."""
        order.refresh_from_db()
        return {
            r.id: Decimal(overrides.get(r.name, qty))
            for r, qty in stock.standard_for(order.current_step, order).items()
        }

    def _run_step(self, order, clock, hours, **overrides):
        """Start the current Step, work `hours`, complete it, then wait a little."""
        with clock.at_now():
            orders.start_order(order)
        clock.advance(hours=hours)
        with clock.at_now():
            orders.complete_order(order, self._actuals(order, **overrides))
        clock.advance(minutes=40)

    def _new(self, clock, product, quantity, due_in_days, release=True):
        due = timezone.localdate() + timedelta(days=due_in_days)
        with clock.at_now():
            order = orders.create_order(product, quantity, due_date=due, release=False)
        clock.advance(minutes=20)
        if release:
            with clock.at_now():
                orders.release_order(order)
            clock.advance(minutes=30)
        return order

    # --- the story ------------------------------------------------------------

    def _seed(self):
        implant = Product.objects.get(name=IMPLANT)
        guide = Product.objects.get(name=GUIDE)
        Resource.objects.filter(name="Titanium Powder").update(on_hand=TITANIUM_STOCK)

        now = timezone.now()

        # 1. Implant, finished yesterday, a little over plan on printing.
        c = Clock(now - timedelta(days=6, hours=3))
        a = self._new(c, implant, 1, due_in_days=1)
        self._run_step(a, c, 1.5, Engineer="1.25")
        self._run_step(a, c, 6.5, **{"Titanium Powder": "0.47", "3D Printer": "6.5"})
        self._run_step(a, c, 4)
        self._run_step(a, c, 1.75, **{"CNC Machine": "1.75"})
        self._run_step(a, c, 0.5)
        self._run_step(a, c, 0.5)

        # 2. Two surgical guides, finished two days ago.
        c = Clock(now - timedelta(days=4, hours=6))
        b = self._new(c, guide, 2, due_in_days=-1)
        self._run_step(b, c, 1)
        self._run_step(b, c, 4, Resin="0.38")
        self._run_step(b, c, 1)
        self._run_step(b, c, 0.5)

        # 3. Implant, two days late, now finishing on the only CNC slot.
        c = Clock(now - timedelta(days=4))
        late = self._new(c, implant, 1, due_in_days=-2)
        self._run_step(late, c, 1)
        self._run_step(late, c, 6, **{"Titanium Powder": "0.46"})
        self._run_step(late, c, 4.5, **{"Furnace": "4.5"})
        c = Clock(now - timedelta(minutes=50))
        with c.at_now():
            orders.start_order(late)  # CNC Finishing: 1 of 1 in use

        # 4. Implant waiting for CNC Finishing, which is full.
        c = Clock(now - timedelta(days=3, hours=2))
        waiting_cnc = self._new(c, implant, 1, due_in_days=3)
        self._run_step(waiting_cnc, c, 1)
        self._run_step(waiting_cnc, c, 6)
        self._run_step(waiting_cnc, c, 4)

        # 5. Implant cancelled half-way through Heat Treatment (quality issue).
        c = Clock(now - timedelta(days=3))
        scrapped = self._new(c, implant, 1, due_in_days=2)
        self._run_step(scrapped, c, 1)
        self._run_step(scrapped, c, 6, **{"Titanium Powder": "0.44"})
        with c.at_now():
            orders.start_order(scrapped)
        c.advance(hours=2)
        with c.at_now():
            orders.cancel_order(
                scrapped,
                reason="Quality issue",
                note="Porosity found in the print; reprint ordered.",
                actuals=self._actuals(scrapped, **{"Furnace": "2", "Argon Gas": "0.5", "Technician": "0.25"}),
            )

        # 6. Implant printing now (reserves the Titanium it needs).
        c = Clock(now - timedelta(hours=7))
        printing = self._new(c, implant, 1, due_in_days=4)
        self._run_step(printing, c, 1)
        c = Clock(now - timedelta(hours=2, minutes=45))
        with c.at_now():
            orders.start_order(printing)

        # 7. Implant queued for 3D Printing, blocked: too little Titanium left.
        c = Clock(now - timedelta(hours=5))
        self._run_step(self._new(c, implant, 1, due_in_days=6), c, 1.25)

        # 8. Surgical guides on hold before printing, one day late.
        c = Clock(now - timedelta(days=2))
        held = self._new(c, guide, 3, due_in_days=-1)
        self._run_step(held, c, 1.5)
        with c.at_now():
            orders.hold_order(held)

        # 9. Implant in Design Review now.
        c = Clock(now - timedelta(hours=1, minutes=40))
        reviewing = self._new(c, implant, 1, due_in_days=10)
        with c.at_now():
            orders.start_order(reviewing)

        # 10. Surgical guide accepted but not released yet.
        c = Clock(now - timedelta(minutes=25))
        self._new(c, guide, 1, due_in_days=12, release=False)
