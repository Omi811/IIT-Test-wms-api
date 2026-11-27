from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from .models import Location, MovementLog, OccupancyHistory, Pallet, Shuttle, User


class UserSerializer(serializers.ModelSerializer):
    """Public representation of a user account."""

    class Meta:
        model = User
        fields = ("id", "username", "role", "is_active", "date_joined")
        read_only_fields = ("id", "date_joined")


class CreateUserSerializer(serializers.ModelSerializer):
    """Admin serializer to create a new user with a role and password."""

    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ("id", "username", "password", "role", "is_active")
        read_only_fields = ("id",)

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user


class ResetPasswordSerializer(serializers.Serializer):
    """Admin serializer to reset a user's password."""

    password = serializers.CharField(write_only=True, min_length=8)

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Returns JWT tokens along with the authenticated user's profile."""

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class PalletSerializer(serializers.ModelSerializer):
    loaded_by_username = serializers.CharField(
        source="loaded_by.username", read_only=True, default=None
    )

    class Meta:
        model = Pallet
        fields = (
            "id",
            "pallet_number",
            "barcode",
            "item_name",
            "quantity",
            "location",
            "loaded_at",
            "loaded_by_username",
        )


class LocationSerializer(serializers.ModelSerializer):
    status = serializers.SerializerMethodField()
    pallet = serializers.SerializerMethodField()

    class Meta:
        model = Location
        fields = ("code", "col", "row", "is_transfer_point", "status", "pallet")

    def get_status(self, obj: Location) -> str:
        if obj.is_transfer_point:
            return "TRANSFER"
        return "OCCUPIED" if hasattr(obj, "pallet") else "FREE"

    def get_pallet(self, obj: Location):
        if hasattr(obj, "pallet"):
            return PalletSerializer(obj.pallet).data
        return None


class LoadPalletSerializer(serializers.Serializer):
    """Validates a pallet load request from A1 into a storage location."""

    pallet_number = serializers.CharField(max_length=64)
    barcode = serializers.CharField(max_length=64)
    item_name = serializers.CharField(max_length=128)
    quantity = serializers.IntegerField(min_value=1)
    destination = serializers.CharField(max_length=2)

    def validate_pallet_number(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Pallet number is required.")
        if Pallet.objects.filter(pallet_number=cleaned).exists():
            raise serializers.ValidationError(
                f"Pallet '{cleaned}' is already in warehouse stock."
            )
        return cleaned

    def validate_barcode(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Barcode is required.")
        return cleaned

    def validate_item_name(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Item name is required.")
        return cleaned

    def validate_destination(self, value: str) -> str:
        return value.strip().upper()


class UnloadPalletSerializer(serializers.Serializer):
    """Validates an unload request for a storage location."""

    location = serializers.CharField(max_length=2)

    def validate_location(self, value: str) -> str:
        return value.strip().upper()


class ShuttleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Shuttle
        fields = ("id", "identifier", "status", "battery_percent", "updated_at")


class OccupancyHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = OccupancyHistory
        fields = ("date", "occupied_count", "free_count")


class MovementLogSerializer(serializers.ModelSerializer):
    actor_username = serializers.CharField(
        source="actor.username", read_only=True, default=None
    )

    class Meta:
        model = MovementLog
        fields = (
            "id",
            "action",
            "pallet_number",
            "barcode",
            "item_name",
            "quantity",
            "location_code",
            "actor_username",
            "created_at",
        )

