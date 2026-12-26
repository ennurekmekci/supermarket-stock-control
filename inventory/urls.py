# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Dashboard, catalog, stock and supplier URLs.

from django.urls import path

from . import stock_views, supplier_views, views


urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path(
        "categories/",
        views.category_list,
        name="category-list",
    ),
    path(
        "categories/new/",
        views.category_create,
        name="category-create",
    ),
    path(
        "categories/<int:pk>/edit/",
        views.category_update,
        name="category-update",
    ),
    path(
        "products/",
        views.product_list,
        name="product-list",
    ),
    path(
        "products/new/",
        views.product_create,
        name="product-create",
    ),
    path(
        "products/<int:pk>/edit/",
        views.product_update,
        name="product-update",
    ),
    path(
        "stock/",
        stock_views.stock_overview,
        name="stock-overview",
    ),
    path(
        "batches/",
        stock_views.batch_expiration_list,
        name="batch-expiration-list",
    ),
    path(
        "suppliers/",
        supplier_views.supplier_list,
        name="supplier-list",
    ),
    path(
        "suppliers/new/",
        supplier_views.supplier_create,
        name="supplier-create",
    ),
    path(
        "suppliers/<int:pk>/edit/",
        supplier_views.supplier_update,
        name="supplier-update",
    ),
]