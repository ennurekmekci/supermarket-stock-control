from django.urls import path

from . import order_views


urlpatterns = [
    path("", order_views.order_list, name="order-list"),
    path("new/", order_views.order_edit, name="order-create"),
    path("<int:pk>/", order_views.order_detail, name="order-detail"),
    path("<int:pk>/edit/", order_views.order_edit, name="order-update"),
    path(
        "<int:pk>/approve/",
        order_views.order_action,
        {"action": "approve"},
        name="order-approve",
    ),
    path(
        "<int:pk>/send/",
        order_views.order_action,
        {"action": "send"},
        name="order-send",
    ),
    path(
        "<int:pk>/cancel/",
        order_views.order_action,
        {"action": "cancel"},
        name="order-cancel",
    ),
]