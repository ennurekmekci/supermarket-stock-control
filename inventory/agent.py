# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-16 task generation, FEFO and shortages.

"""Rule-based shelf planning. Only confirmed transfers change physical balances."""
from collections import defaultdict
from django.db import transaction
from django.db.models import F
from .models import ReplenishmentTask as Task, ShelfStockRule, StockBalance


class Policy:
    @staticmethod
    def need(stock, minimum, target, incoming):
        if min(stock, minimum, incoming) < 0 or target <= minimum:
            raise ValueError("Invalid shelf quantities")
        return max(0, target - stock - incoming) if stock < minimum else 0


def build_plans():
    """Read locked balances and reserve each available unit at most once."""
    rules = list(ShelfStockRule.objects.select_for_update().order_by("pk"))
    sources = defaultdict(list)
    available, level = {}, defaultdict(int)
    for b in StockBalance.objects.select_for_update().select_related("batch", "location").order_by(
            F("batch__expiration_date").asc(nulls_last=True), "pk"):
        if b.location.location_type == "Storage":
            sources[b.batch.product_id].append(b)
            available[b.pk] = b.saleable_quantity
        else:
            level[b.batch.product_id, b.location_id] += b.saleable_quantity
    incoming = defaultdict(int)
    active = Task.objects.select_for_update().filter(
        status__in=[Task.Status.PENDING, Task.Status.ACTIVE]
    ).prefetch_related("transfers").order_by("pk")
    for task in active:
        remaining = max(0, task.remaining)
        incoming[task.rule_id] += remaining
        available[task.source_id] = max(0, available.get(task.source_id, 0) - remaining)

    plans = []
    for r in rules:
        allocations = []
        stock = level[r.product_id, r.shelf_id]
        need = Policy.need(stock, r.minimum, r.target, incoming[r.pk])
        for b in sources[r.product_id]:
            if not need:
                break
            amount = min(need, available[b.pk])
            if amount <= 0:
                continue
            allocations.append((b, amount))
            available[b.pk] -= amount
            need -= amount
        plans.append((r, stock, allocations, need))
    return plans


@transaction.atomic
def assess():
    """Persist all allocations and unmet needs together, without moving stock."""
    plans = build_plans()
    for rule, stock, allocations, shortage in plans:
        for source, amount in allocations:
            Task.objects.create(
                rule=rule, source=source, planned=amount, creation_source="AI Agent",
                status=Task.Status.PENDING, priority="Normal",
                reason=f"Saleable shelf stock {stock} below minimum {rule.minimum}. "
                       f"Target {rule.target}. FEFO allocation {amount}.",
            )
        if rule.shortage != shortage:
            rule.shortage = shortage
            rule.save(update_fields=["shortage"])
    return plans


def stock_changed(sender, raw, **kwargs):
    if not raw:
        # Wait for the whole sale, receipt or transfer. A failed refresh can retry on the timer.
        transaction.on_commit(assess, robust=True)
