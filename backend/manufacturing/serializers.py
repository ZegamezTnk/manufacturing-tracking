from decimal import Decimal

from rest_framework import serializers

from .models import (
    ActualConsumption,
    Order,
    OrderEvent,
    Product,
    Reservation,
    Resource,
    Route,
    StandardConsumption,
    Step,
)


class ResourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Resource
        fields = ["id", "name", "type", "unit"]


class StandardConsumptionSerializer(serializers.ModelSerializer):
    resource = ResourceSerializer()

    class Meta:
        model = StandardConsumption
        fields = ["resource", "quantity_per_unit"]


class StepSerializer(serializers.ModelSerializer):
    standard_consumption = StandardConsumptionSerializer(
        source="standard_consumptions", many=True
    )

    class Meta:
        model = Step
        fields = ["id", "position", "name", "capacity", "standard_consumption"]


class RouteSerializer(serializers.ModelSerializer):
    steps = StepSerializer(many=True)

    class Meta:
        model = Route
        fields = ["id", "name", "steps"]


class ProductSerializer(serializers.ModelSerializer):
    route = RouteSerializer()

    class Meta:
        model = Product
        fields = ["id", "name", "route"]


# --- Orders -------------------------------------------------------------------


class ProductRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["id", "name"]


class StepRefSerializer(serializers.ModelSerializer):
    class Meta:
        model = Step
        fields = ["id", "position", "name"]


class OrderEventSerializer(serializers.ModelSerializer):
    step = StepRefSerializer(allow_null=True)

    class Meta:
        model = OrderEvent
        fields = ["id", "type", "step", "at", "reason", "note"]


class OrderSerializer(serializers.ModelSerializer):
    code = serializers.CharField(read_only=True)
    overdue = serializers.BooleanField(read_only=True)
    days_overdue = serializers.IntegerField(read_only=True)
    product = ProductRefSerializer()
    current_step = StepRefSerializer(allow_null=True)
    last_event = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "code",
            "product",
            "quantity",
            "due_date",
            "status",
            "current_step",
            "step_status",
            "created_at",
            "status_changed_at",
            "overdue",
            "days_overdue",
            "last_event",
        ]

    def get_last_event(self, order):
        # Uses the prefetched events when the view provides them.
        events = list(order.events.all())
        return OrderEventSerializer(events[0]).data if events else None


class ReservationSerializer(serializers.ModelSerializer):
    resource = serializers.SerializerMethodField()
    step = StepRefSerializer()

    class Meta:
        model = Reservation
        fields = ["resource", "step", "quantity"]

    def get_resource(self, reservation):
        return {"name": reservation.resource.name, "unit": reservation.resource.unit}


class ActualConsumptionSerializer(serializers.ModelSerializer):
    step = StepRefSerializer()
    resource = serializers.SerializerMethodField()
    variance = serializers.DecimalField(max_digits=13, decimal_places=3, read_only=True)

    class Meta:
        model = ActualConsumption
        fields = ["step", "resource", "standard_quantity", "actual_quantity", "variance", "recorded_at"]

    def get_resource(self, row):
        r = row.resource
        return {"name": r.name, "type": r.type, "unit": r.unit}


class OrderDetailSerializer(OrderSerializer):
    events = OrderEventSerializer(many=True)
    reservations = serializers.SerializerMethodField()
    consumption = serializers.SerializerMethodField()
    current_step_standard = serializers.SerializerMethodField()
    next_step = serializers.SerializerMethodField()

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + [
            "events",
            "reservations",
            "consumption",
            "current_step_standard",
            "next_step",
            "route_progress",
        ]

    route_progress = serializers.SerializerMethodField()

    def get_route_progress(self, order):
        """Each Step of the Route: done, current, cancelled or not_reached, with times.

        Built from the Order Events, so it is exactly what the history says.
        """
        started, completed, cancelled_at_step = {}, {}, None
        for event in sorted(order.events.all(), key=lambda e: (e.at, e.id)):
            if event.type == OrderEvent.Type.STARTED:
                started[event.step_id] = event.at
            elif event.type == OrderEvent.Type.COMPLETED:
                completed[event.step_id] = event.at
            elif event.type == OrderEvent.Type.CANCELLED:
                cancelled_at_step = event.step_id

        progress = []
        for step in order.product.route.steps.order_by("position"):
            if step.id in completed:
                state = "done"
            elif step.id == order.current_step_id:
                state = "current"
            elif step.id == cancelled_at_step:
                state = "cancelled"
            else:
                state = "not_reached"
            progress.append(
                {
                    "step": StepRefSerializer(step).data,
                    "state": state,
                    "step_status": order.step_status if state == "current" else None,
                    "started_at": started.get(step.id),
                    "completed_at": completed.get(step.id),
                }
            )
        return progress

    def get_reservations(self, order):
        active = order.reservations.filter(released_at__isnull=True).select_related(
            "resource", "step"
        )
        return ReservationSerializer(active, many=True).data

    def get_consumption(self, order):
        rows = order.consumption.select_related("resource", "step").order_by(
            "step__position", "resource__type", "resource__name"
        )
        return ActualConsumptionSerializer(rows, many=True).data

    def get_current_step_standard(self, order):
        """Standard Consumption x quantity for the Step the Order is at (prefills Complete)."""
        from .stock import fmt, standard_for

        if order.current_step is None:
            return []
        standard = standard_for(order.current_step, order)
        return [
            {"resource": ResourceSerializer(r).data, "quantity": fmt(qty)}
            for r, qty in sorted(standard.items(), key=lambda item: (item[0].type, item[0].name))
        ]

    def get_next_step(self, order):
        from .orders import next_step

        if order.current_step is None:
            return None
        following = next_step(order.current_step)
        return StepRefSerializer(following).data if following else None


class ActualSerializer(serializers.Serializer):
    resource = serializers.IntegerField()
    quantity = serializers.DecimalField(max_digits=12, decimal_places=3, min_value=Decimal("0"))


class CompleteSerializer(serializers.Serializer):
    actuals = ActualSerializer(many=True, allow_empty=True)

    def validate_actuals(self, rows):
        ids = [row["resource"] for row in rows]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Each Resource may appear only once.")
        return rows

    def as_map(self):
        return {row["resource"]: row["quantity"] for row in self.validated_data["actuals"]}


class CancelSerializer(CompleteSerializer):
    reason = serializers.ChoiceField(choices=[])
    note = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)
    actuals = ActualSerializer(many=True, allow_empty=True, required=False)

    def __init__(self, *args, **kwargs):
        from .orders import CANCEL_REASONS

        super().__init__(*args, **kwargs)
        self.fields["reason"].choices = CANCEL_REASONS

    def as_map(self):
        return super().as_map() if "actuals" in self.validated_data else None


class CreateOrderSerializer(serializers.Serializer):
    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.IntegerField(min_value=1)
    due_date = serializers.DateField(required=False, allow_null=True)
    release = serializers.BooleanField(required=False, default=False)

    def to_internal_value(self, data):
        # IntegerField accepts 1.5 as 1; an Order quantity must be a whole number.
        quantity = data.get("quantity") if hasattr(data, "get") else None
        if isinstance(quantity, float) and not quantity.is_integer():
            raise serializers.ValidationError({"quantity": ["A whole number is required."]})
        return super().to_internal_value(data)
