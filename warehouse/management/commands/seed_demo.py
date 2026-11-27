import os
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from warehouse.models import Location, OccupancyHistory, Pallet, Shuttle, User
from warehouse.views import TOTAL_STORAGE_LOCATIONS, sync_today_occupancy

COLUMNS = ["A", "B", "C", "D", "E"]
ROWS = [1, 2, 3, 4, 5]

SAMPLE_PALLETS = [
    ("PLT-1001", "8901001001", "Hydraulic Valves", 24, "B2"),
    ("PLT-1002", "8901001002", "Servo Motors", 12, "C3"),
    ("PLT-1003", "8901001003", "Steel Fasteners M8", 200, "D1"),
    ("PLT-1004", "8901001004", "Optical Sensors", 40, "E4"),
    ("PLT-1005", "8901001005", "Conveyor Rollers", 16, "B5"),
    ("PLT-1006", "8901001006", "Control Boards", 30, "D4"),
]

# Deterministic past occupancy for D-6 .. D-1
PAST_OCCUPANCY_OFFSETS = [11, 14, 13, 16, 15, 10]


class Command(BaseCommand):
    help = "Idempotently seed warehouse locations, shuttle, history, and demo accounts."

    def handle(self, *args, **options):
        self._seed_locations()
        self._seed_shuttle()
        self._seed_demo_users()
        self._seed_initial_pallets()
        self._seed_history()
        self.stdout.write(self.style.SUCCESS("seed_demo completed."))

    def _seed_locations(self):
        for row in ROWS:
            for col in COLUMNS:
                code = f"{col}{row}"
                Location.objects.get_or_create(
                    code=code,
                    defaults={
                        "col": col,
                        "row": row,
                        "is_transfer_point": code == "A1",
                    },
                )

    def _seed_shuttle(self):
        if not Shuttle.objects.exists():
            Shuttle.objects.create(
                identifier="SHUTTLE-01",
                status=Shuttle.Status.IDLE,
                battery_percent=87,
            )

    def _seed_demo_users(self):
        specs = [
            (
                os.environ.get("EVAL_ADMIN_USERNAME") or "demo_admin",
                os.environ.get("EVAL_ADMIN_PASSWORD"),
                User.Role.ADMIN,
                True,
            ),
            (
                os.environ.get("EVAL_AUDITOR_USERNAME") or "demo_auditor",
                os.environ.get("EVAL_AUDITOR_PASSWORD"),
                User.Role.AUDITOR,
                False,
            ),
            (
                os.environ.get("EVAL_TECHNICIAN_USERNAME") or "demo_technician",
                os.environ.get("EVAL_TECHNICIAN_PASSWORD"),
                User.Role.TECHNICIAN,
                False,
            ),
        ]
        for username, password, role, is_staff in specs:
            if not password:
                self.stdout.write(
                    self.style.WARNING(
                        f"Skipping {username}: password env var not set."
                    )
                )
                continue
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "role": role,
                    "is_active": True,
                    "is_staff": is_staff,
                },
            )
            user.role = role
            user.is_active = True
            user.is_staff = is_staff
            user.set_password(password)
            user.save()
            verb = "Created" if created else "Updated"
            self.stdout.write(f"{verb} demo account '{username}' ({role}).")

    def _seed_initial_pallets(self):
        if Pallet.objects.exists():
            return
        tech = User.objects.filter(role=User.Role.TECHNICIAN).first()
        for number, barcode, item_name, qty, loc_code in SAMPLE_PALLETS:
            loc = Location.objects.get(code=loc_code)
            Pallet.objects.create(
                pallet_number=number,
                barcode=barcode,
                item_name=item_name,
                quantity=qty,
                location=loc,
                loaded_by=tech,
            )

    def _seed_history(self):
        today = timezone.localdate()
        for idx, occupied in enumerate(PAST_OCCUPANCY_OFFSETS):
            day = today - timedelta(days=6 - idx)
            OccupancyHistory.objects.get_or_create(
                date=day,
                defaults={
                    "occupied_count": occupied,
                    "free_count": TOTAL_STORAGE_LOCATIONS - occupied,
                },
            )
        sync_today_occupancy()
