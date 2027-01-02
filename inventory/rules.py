# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-15 shelf stock rules.

from django import forms
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from .models import ShelfStockRule, StockLocation


class RuleForm(forms.ModelForm):
    class Meta:
        model = ShelfStockRule
        fields = ("product", "shelf", "minimum", "target")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["shelf"].queryset = StockLocation.objects.filter(location_type="Shelf")
        if self.instance.pk:
            for name in ("product", "shelf"):
                self.fields[name].disabled = True

    def clean(self):
        data = super().clean()
        if "minimum" in data and "target" in data and data["minimum"] >= data["target"]:
            self.add_error("target", "Target must exceed minimum.")
        return data


@login_required
def rules(request, pk=None):
    rule = get_object_or_404(ShelfStockRule, pk=pk) if pk else None
    form = RuleForm(request.POST if request.method == "POST" else None, instance=rule)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("rules")
    return render(request, "inventory/rules.html", dict(form=form, rules=ShelfStockRule.objects.all()))
