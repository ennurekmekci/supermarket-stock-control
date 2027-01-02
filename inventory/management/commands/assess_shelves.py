# Name(s) Surname(s): Seda Sarıcalı, Ennur Ekmekçi, Berra Naz Uğuz
# Student No(s): 241805056, 241805040, 241805043
# General Comments: US-16 scheduled shelf assessment.

from time import sleep
from django.core.management.base import BaseCommand, CommandError
from django.db import close_old_connections
from inventory.agent import assess


class Command(BaseCommand):
    help = "Assess once or periodically every N seconds."

    def add_arguments(self, parser):
        parser.add_argument("--interval", type=int, default=0)

    def handle(self, interval, **kwargs):
        if interval < 0:
            raise CommandError("Expected nonnegative seconds.")
        while True:
            close_old_connections()
            plans = assess()
            self.stdout.write(f"Shelf assessment complete. Rules checked: {len(plans)}")
            if not interval:
                return
            sleep(interval)
