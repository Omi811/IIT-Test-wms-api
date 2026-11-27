from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class User(AbstractUser):
    """Custom user model with explicit warehouse role."""

    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        AUDITOR = "AUDITOR", "Auditor"
        TECHNICIAN = "TECHNICIAN", "Technician"

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.TECHNICIAN,
    )

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"


class Location(models.Model):
    """One cell on the 5x5 warehouse floor (A1-E5). A1 is the transfer point."""

    code = models.CharField(max_length=2, primary_key=True)
    col = models.CharField(max_length=1)
    row = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    is_transfer_point = models.BooleanField(default=False)

    class Meta:
        ordering = ["row", "col"]

    def __str__(self) -> str:
        kind = "Transfer" if self.is_transfer_point else "Storage"
        return f"{self.code} ({kind})"


class Pallet(models.Model):
    """A pallet currently stored in a warehouse storage location."""

    pallet_number = models.CharField(max_length=64, unique=True)
    barcode = models.CharField(max_length=64)
    item_name = models.CharField(max_length=128)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    location = models.OneToOneField(
        Location,
        on_delete=models.PROTECT,
        related_name="pallet",
    )
    loaded_at = models.DateTimeField(auto_now_add=True)
    loaded_by = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="loaded_pallets",
    )

    class Meta:
        ordering = ["location__row", "location__col"]

    def __str__(self) -> str:
        return f"{self.pallet_number} @ {self.location_id}"


class Shuttle(models.Model):
    """Database-backed status for the warehouse shuttle."""

    class Status(models.TextChoices):
        IDLE = "IDLE", "Idle"
        ACTIVE = "ACTIVE", "Active"
        CHARGING = "CHARGING", "Charging"
        MAINTENANCE = "MAINTENANCE", "Maintenance"

    identifier = models.CharField(max_length=64, unique=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IDLE,
    )
    battery_percent = models.PositiveSmallIntegerField(
        default=100,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"{self.identifier} ({self.status}, {self.battery_percent}%)"


class OccupancyHistory(models.Model):
    """Daily snapshot of occupied vs. free storage capacity (24 total slots)."""

    date = models.DateField(unique=True)
    occupied_count = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(24)]
    )
    free_count = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(24)]
    )

    class Meta:
        ordering = ["date"]

    def __str__(self) -> str:
        return f"{self.date}: {self.occupied_count}/24 occupied"


class MovementLog(models.Model):
    """Immutable audit log of pallet LOAD and UNLOAD operations."""

    class Action(models.TextChoices):
        LOAD = "LOAD", "Load"
        UNLOAD = "UNLOAD", "Unload"

    action = models.CharField(max_length=10, choices=Action.choices)
    pallet_number = models.CharField(max_length=64)
    barcode = models.CharField(max_length=64)
    item_name = models.CharField(max_length=128)
    quantity = models.PositiveIntegerField()
    location_code = models.CharField(max_length=2)
    actor = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="movements",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.action} {self.pallet_number} @ {self.location_code}"

