# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Goods receiving URLs.

from django.urls import path

from . import receiving_views


urlpatterns = [
    path(
        "orders/<int:order_id>/receive/",
        receiving_views.receipt_create,
        name="receipt-create",
    ),
    path(
        "receipts/<int:pk>/",
        receiving_views.receipt_detail,
        name="receipt-detail",
    ),
    path(
        "receipts/<int:pk>/confirm/",
        receiving_views.receipt_confirm,
        name="receipt-confirm",
    ),
    path(
        "stock-locations/new/",
        receiving_views.stock_location_create,
        name="stock-location-create",
    ),
]