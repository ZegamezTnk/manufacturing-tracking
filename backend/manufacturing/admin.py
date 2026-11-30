from django.contrib import admin

from .models import Order, OrderEvent, Product, Resource, Route, StandardConsumption, Step


class StepInline(admin.TabularInline):
    model = Step
    extra = 0
    fields = ("position", "name", "capacity")
    ordering = ("position",)
    show_change_link = True


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ("name", "step_count")
    inlines = [StepInline]

    @admin.display(description="Steps")
    def step_count(self, obj):
        return obj.steps.count()


class StandardConsumptionInline(admin.TabularInline):
    model = StandardConsumption
    extra = 0
    autocomplete_fields = ("resource",)


@admin.register(Step)
class StepAdmin(admin.ModelAdmin):
    list_display = ("name", "route", "position", "capacity")
    list_filter = ("route",)
    ordering = ("route", "position")
    inlines = [StandardConsumptionInline]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "route")


@admin.register(Resource)
class ResourceAdmin(admin.ModelAdmin):
    list_display = ("name", "type", "unit", "on_hand")
    list_filter = ("type",)
    search_fields = ("name",)


class OrderEventInline(admin.TabularInline):
    model = OrderEvent
    extra = 0
    can_delete = False
    readonly_fields = ("type", "step", "at", "reason", "note")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Read-only: Orders change state only through the app's commands."""

    list_display = ("code", "product", "quantity", "status", "current_step", "step_status", "due_date")
    list_filter = ("status", "product")
    inlines = [OrderEventInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
