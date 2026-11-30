from django.urls import path

from . import orders, views

urlpatterns = [
    path("products/", views.ProductList.as_view(), name="product-list"),
    path("board/", views.Board.as_view(), name="board"),
    path("summary/", views.Summary.as_view(), name="summary"),
    path("orders/", views.OrderListCreate.as_view(), name="order-list"),
    path("orders/<int:pk>/", views.OrderDetail.as_view(), name="order-detail"),
    path(
        "orders/<int:pk>/release/",
        views.OrderCommand.as_view(command=orders.release_order),
        name="order-release",
    ),
    path(
        "orders/<int:pk>/start/",
        views.OrderCommand.as_view(command=orders.start_order),
        name="order-start",
    ),
    path("orders/<int:pk>/complete/", views.CompleteOrder.as_view(), name="order-complete"),
    path("orders/<int:pk>/cancel/", views.CancelOrder.as_view(), name="order-cancel"),
    path(
        "orders/<int:pk>/hold/",
        views.OrderCommand.as_view(command=orders.hold_order),
        name="order-hold",
    ),
    path(
        "orders/<int:pk>/resume/",
        views.OrderCommand.as_view(command=orders.resume_order),
        name="order-resume",
    ),
    path("resources/", views.Resources.as_view(), name="resources"),
]
