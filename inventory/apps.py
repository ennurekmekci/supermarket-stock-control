# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: Inventory application configuration.

from django.apps import AppConfig


class InventoryConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'inventory'

    def ready(self):
        from django.db.models.signals import post_save
        from .agent import stock_changed
        from .models import ProductBatch, StockBalance
        for model in (StockBalance, ProductBatch):
            post_save.connect(stock_changed, sender=model, dispatch_uid="shelf-refresh")
