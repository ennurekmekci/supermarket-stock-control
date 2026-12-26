# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Dashboard, category and product pages (US-01, US-02).

from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CategoryForm, ProductForm
from .models import Category, Product


@login_required
def dashboard(request):
    return render(request, "inventory/dashboard.html")


@login_required
def category_list(request):
    categories = Category.objects.all()

    return render(
        request,
        "inventory/category_list.html",
        {"categories": categories},
    )


@login_required
def category_create(request):
    form = CategoryForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("category-list")

    return render(
        request,
        "inventory/category_form.html",
        {"form": form, "page_title": "Create Category"},
    )


@login_required
def category_update(request, pk):
    category = get_object_or_404(Category, pk=pk)

    form = CategoryForm(
        request.POST if request.method == "POST" else None,
        instance=category,
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("category-list")

    return render(
        request,
        "inventory/category_form.html",
        {"form": form, "page_title": "Update Category"},
    )


@login_required
def product_list(request):
    products = Product.objects.select_related("category").all()

    return render(
        request,
        "inventory/product_list.html",
        {"products": products},
    )


@login_required
def product_create(request):
    form = ProductForm(
        request.POST if request.method == "POST" else None
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("product-list")

    return render(
        request,
        "inventory/product_form.html",
        {"form": form, "page_title": "Register Product"},
    )


@login_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)

    form = ProductForm(
        request.POST if request.method == "POST" else None,
        instance=product,
    )

    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("product-list")

    return render(
        request,
        "inventory/product_form.html",
        {"form": form, "page_title": "Update Product"},
    )