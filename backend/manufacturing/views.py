from datetime import timedelta

from django.db.models import Count, Prefetch
from django.utils import timezone
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import orders, stock
from .board import board_for
from .models import Order, OrderEvent, Product, Resource, StandardConsumption, Step
from .serializers import (
    CancelSerializer,
    CompleteSerializer,
    CreateOrderSerializer,
    OrderDetailSerializer,
    OrderSerializer,
    ProductSerializer,
)


class ProductList(generics.ListAPIView):
    serializer_class = ProductSerializer
    pagination_class = None

    def get_queryset(self):
        steps = Step.objects.order_by("position").prefetch_related(
            Prefetch(
                "standard_consumptions",
                queryset=StandardConsumption.objects.select_related("resource"),
            )
        )
        return Product.objects.select_related("route").prefetch_related(
            Prefetch("route__steps", queryset=steps)
        )


def _orders_queryset():
    return Order.objects.select_related("product", "current_step").prefetch_related(
        Prefetch("events", queryset=OrderEvent.objects.select_related("step"))
    )


def _detail(order_id, http_status=status.HTTP_200_OK):
    order = get_object_or_404(_orders_queryset(), pk=order_id)
    return Response(OrderDetailSerializer(order).data, status=http_status)


def _conflict(error: orders.TransitionError):
    return Response(
        {"code": error.code, "detail": error.detail, **error.extra},
        status=status.HTTP_409_CONFLICT,
    )


class OrderListCreate(APIView):
    """GET lists Orders (optionally by status) with counts; POST creates one."""

    def get(self, request):
        wanted = request.query_params.get("status")
        if wanted and wanted not in Order.Status.values:
            return Response(
                {"status": [f"Unknown status. Use one of: {', '.join(Order.Status.values)}."]},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = _orders_queryset()
        if wanted:
            queryset = queryset.filter(status=wanted)

        per_status = dict(
            Order.objects.values_list("status").annotate(n=Count("id")).values_list("status", "n")
        )
        counts = {"All": sum(per_status.values())}
        counts.update({s: per_status.get(s, 0) for s in Order.Status.values})

        return Response(
            {"orders": OrderSerializer(queryset, many=True).data, "counts": counts}
        )

    def post(self, request):
        payload = CreateOrderSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            order = orders.create_order(**payload.validated_data)
        except orders.TransitionError as error:
            return _conflict(error)
        return _detail(order.pk, status.HTTP_201_CREATED)


class OrderDetail(APIView):
    def get(self, request, pk):
        return _detail(pk)


class OrderCommand(APIView):
    """POST /orders/{id}/<command>/: run one state change, return the Order."""

    command = None  # set by as_view(command=...)

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        try:
            self.command(order)
        except orders.TransitionError as error:
            return _conflict(error)
        return _detail(pk)


class CompleteOrder(APIView):
    """POST /orders/{id}/complete/ with {actuals: [{resource, quantity}]}."""

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        payload = CompleteSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            orders.complete_order(order, payload.as_map())
        except orders.TransitionError as error:
            return _conflict(error)
        except orders.InvalidInput as error:
            return Response(error.errors, status=status.HTTP_400_BAD_REQUEST)
        return _detail(pk)


class CancelOrder(APIView):
    """POST /orders/{id}/cancel/ with {reason, note?, actuals?}."""

    def post(self, request, pk):
        order = get_object_or_404(Order, pk=pk)
        payload = CancelSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            orders.cancel_order(
                order,
                reason=payload.validated_data["reason"],
                note=payload.validated_data["note"],
                actuals=payload.as_map(),
            )
        except orders.TransitionError as error:
            return _conflict(error)
        except orders.InvalidInput as error:
            return Response(error.errors, status=status.HTTP_400_BAD_REQUEST)
        return _detail(pk)


class Resources(APIView):
    """GET /resources/?days=7&type=Material: stock now, consumption over the period."""

    def get(self, request):
        days = request.query_params.get("days", "7")
        resource_type = request.query_params.get("type") or None
        errors = {}
        if not days.isdigit() or not 1 <= int(days) <= 365:
            errors["days"] = ["A whole number of days from 1 to 365."]
        if resource_type and resource_type not in Resource.Type.values:
            errors["type"] = [f"Use one of: {', '.join(Resource.Type.values)}."]
        if errors:
            return Response(errors, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            {
                "materials": stock.material_summary(),
                "consumption": {
                    "days": int(days),
                    "type": resource_type,
                    "rows": stock.consumption_totals(int(days), resource_type),
                },
            }
        )


class Summary(APIView):
    """GET /summary/: Order counts per status, how many are late, how many finished in 7 days."""

    def get(self, request):
        per_status = dict(
            Order.objects.values_list("status").annotate(n=Count("id")).values_list("status", "n")
        )
        open_statuses = [Order.Status.PENDING, Order.Status.IN_PRODUCTION, Order.Status.ON_HOLD]
        return Response(
            {
                "counts": {s: per_status.get(s, 0) for s in Order.Status.values},
                "overdue": Order.objects.filter(
                    status__in=open_statuses, due_date__lt=timezone.localdate()
                ).count(),
                "completed_last_7_days": Order.objects.filter(
                    status=Order.Status.COMPLETED,
                    status_changed_at__gte=timezone.now() - timedelta(days=7),
                ).count(),
            }
        )


class Board(APIView):
    def get(self, request):
        product_id = request.query_params.get("product", "")
        if not product_id.isdigit():
            return Response(
                {"product": ["A Product id is required."]}, status=status.HTTP_400_BAD_REQUEST
            )
        product = get_object_or_404(Product.objects.select_related("route"), pk=int(product_id))
        return Response(board_for(product))
