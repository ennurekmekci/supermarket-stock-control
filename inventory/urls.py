from django.urls import path

from . import views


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
]