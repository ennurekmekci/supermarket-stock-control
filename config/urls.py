# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Root URL configuration.

from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path


from inventory.rules import rules
from inventory.damage_views import damage
from inventory.removal_views import removals
from inventory.sale_views import sales
from inventory.transfer_views import transfers

urlpatterns = [
    path("rules/", rules, name="rules"),
    path("rules/<int:pk>/", rules, name="edit-rule"),
    path("damage/", damage, name="damage"),
    path("removals/", removals, name="removals"),
    path("sales/", sales, name="sales"),
    path("transfers/", transfers, name="transfers"),
    path("admin/", admin.site.urls),
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
        ),
        name="login",
    ),
    path(
        "logout/",
        auth_views.LogoutView.as_view(),
        name="logout",
    ),
    path("orders/", include("inventory.order_urls")),
    path("", include("inventory.urls")),
    path("", include("inventory.receiving_urls")),
]