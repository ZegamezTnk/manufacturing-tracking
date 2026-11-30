"""Master data for the manufacturing process.

Terms follow GLOSSARY.md: a Product is made by following its Route, an ordered
list of Steps; each Step consumes Resources at a Standard Consumption per unit.
"""

from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Route(models.Model):
    name = models.CharField(max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Step(models.Model):
    route = models.ForeignKey(Route, on_delete=models.CASCADE, related_name="steps")
    position = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    name = models.CharField(max_length=100)
    capacity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        help_text="How many Orders this Step can have In Progress at once.",
    )

    class Meta:
        ordering = ["route", "position"]
        constraints = [
            models.UniqueConstraint(
                fields=["route", "position"], name="unique_step_position_per_route"
            ),
            models.CheckConstraint(
                condition=models.Q(capacity__gte=1), name="step_capacity_positive"
            ),
        ]

    def __str__(self):
        return f"{self.route} · {self.position}. {self.name}"


class Product(models.Model):
    name = models.CharField(max_length=100, unique=True)
    route = models.ForeignKey(Route, on_delete=models.PROTECT, related_name="products")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Resource(models.Model):
    class Type(models.TextChoices):
        MATERIAL = "Material"
        MACHINE = "Machine"
        LABOUR = "Labour"

    name = models.CharField(max_length=100, unique=True)
    type = models.CharField(max_length=10, choices=Type.choices)
    unit = models.CharField(max_length=10)
    on_hand = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0"))],
        help_text="Stock currently held. Only used for Material.",
    )

    class Meta:
        ordering = ["type", "name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(on_hand__gte=0), name="resource_on_hand_not_negative"
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.unit})"


class StandardConsumption(models.Model):
    step = models.ForeignKey(
        Step, on_delete=models.CASCADE, related_name="standard_consumptions"
    )
    resource = models.ForeignKey(
        Resource, on_delete=models.PROTECT, related_name="standard_consumptions"
    )
    quantity_per_unit = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
        help_text="Expected use per unit of Product.",
    )

    class Meta:
        ordering = ["step", "resource__type", "resource__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["step", "resource"], name="unique_resource_per_step"
            ),
        ]

    def __str__(self):
        return f"{self.step}: {self.quantity_per_unit} {self.resource.unit} {self.resource.name}"


class Order(models.Model):
    """A request to make a quantity of a Product; moves through its Route whole."""

    class Status(models.TextChoices):
        PENDING = "Pending"
        IN_PRODUCTION = "In Production"
        ON_HOLD = "On Hold"
        COMPLETED = "Completed"
        CANCELLED = "Cancelled"

    class StepStatus(models.TextChoices):
        QUEUED = "Queued"
        IN_PROGRESS = "In Progress"

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="orders")
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    current_step = models.ForeignKey(
        Step, on_delete=models.PROTECT, null=True, blank=True, related_name="orders"
    )
    step_status = models.CharField(
        max_length=20, choices=StepStatus.choices, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    status_changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gte=1), name="order_quantity_positive"
            ),
        ]

    @property
    def code(self):
        return f"ORD-{self.pk:04d}" if self.pk else "ORD-new"

    @property
    def days_overdue(self) -> int:
        """Whole days past the Due Date; 0 when not late, finished, or no Due Date."""
        if self.due_date is None or self.status in (self.Status.COMPLETED, self.Status.CANCELLED):
            return 0
        return max(0, (timezone.localdate() - self.due_date).days)

    @property
    def overdue(self) -> bool:
        return self.days_overdue > 0

    def __str__(self):
        return self.code


class Reservation(models.Model):
    """Material set aside for an Order when it starts a Step.

    Active while `released_at` is empty. Available stock is On Hand minus the
    sum of active Reservations.
    """

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="reservations")
    step = models.ForeignKey(Step, on_delete=models.PROTECT, related_name="+")
    resource = models.ForeignKey(Resource, on_delete=models.PROTECT, related_name="reservations")
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    created_at = models.DateTimeField(auto_now_add=True)
    released_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]
        indexes = [models.Index(fields=["resource", "released_at"])]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0), name="reservation_quantity_positive"
            ),
        ]

    def __str__(self):
        return f"{self.order.code}: {self.quantity} {self.resource.unit} {self.resource.name}"


class ActualConsumption(models.Model):
    """What an Order really used of one Resource at one Step.

    `standard_quantity` is a snapshot of Standard Consumption x quantity at the
    time it was recorded, so later master-data edits do not rewrite history.
    """

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="consumption")
    step = models.ForeignKey(Step, on_delete=models.PROTECT, related_name="+")
    resource = models.ForeignKey(Resource, on_delete=models.PROTECT, related_name="consumption")
    standard_quantity = models.DecimalField(max_digits=12, decimal_places=3)
    actual_quantity = models.DecimalField(
        max_digits=12, decimal_places=3, validators=[MinValueValidator(Decimal("0"))]
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["recorded_at", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(actual_quantity__gte=0), name="actual_quantity_not_negative"
            ),
            models.UniqueConstraint(
                fields=["order", "step", "resource"], name="one_actual_per_order_step_resource"
            ),
        ]

    @property
    def variance(self):
        return self.actual_quantity - self.standard_quantity


class OrderEvent(models.Model):
    """One recorded change of an Order's state; together they form its history."""

    class Type(models.TextChoices):
        CREATED = "Created"
        RELEASED = "Released"
        STARTED = "Started"
        COMPLETED = "Completed"
        HELD = "Held"
        RESUMED = "Resumed"
        CANCELLED = "Cancelled"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    type = models.CharField(max_length=20, choices=Type.choices)
    step = models.ForeignKey(
        Step, on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    at = models.DateTimeField(auto_now_add=True)
    reason = models.CharField(max_length=50, blank=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-at", "-id"]

    def __str__(self):
        return f"{self.order.code} {self.type}"
