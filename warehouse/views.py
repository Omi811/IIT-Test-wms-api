from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Location, MovementLog, OccupancyHistory, Pallet, Shuttle, User
from .permissions import IsAdminRole, IsAuditorOrAdmin, IsTechnicianOrAdmin
from .serializers import (
    CreateUserSerializer,
    CustomTokenObtainPairSerializer,
    LoadPalletSerializer,
    LocationSerializer,
    MovementLogSerializer,
    OccupancyHistorySerializer,
    PalletSerializer,
    ResetPasswordSerializer,
    ShuttleSerializer,
    UnloadPalletSerializer,
    UserSerializer,
)

TOTAL_STORAGE_LOCATIONS = 24


def sync_today_occupancy() -> OccupancyHistory:
    """Keep today's OccupancyHistory row synchronized with live pallet count."""
    today = timezone.localdate()
    occupied = Pallet.objects.count()
    free = max(0, TOTAL_STORAGE_LOCATIONS - occupied)
    obj, _ = OccupancyHistory.objects.update_or_create(
        date=today,
        defaults={"occupied_count": occupied, "free_count": free},
    )
    return obj


class LoginView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(UserSerializer(request.user).data)


class WarehouseMapView(APIView):
    """Returns all 25 grid locations with pallet state and summary counts."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        locations = Location.objects.select_related("pallet", "pallet__loaded_by").all()
        occupied_count = sum(
            1 for loc in locations if not loc.is_transfer_point and hasattr(loc, "pallet")
        )
        free_count = TOTAL_STORAGE_LOCATIONS - occupied_count
        return Response(
            {
                "locations": LocationSerializer(locations, many=True).data,
                "summary": {
                    "total_storage": TOTAL_STORAGE_LOCATIONS,
                    "occupied": occupied_count,
                    "free": free_count,
                },
            }
        )


class LoadPalletView(APIView):
    """Loads a pallet at A1 and transfers it immediately to a storage location."""

    permission_classes = [IsTechnicianOrAdmin]

    def post(self, request):
        serializer = LoadPalletSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        with transaction.atomic():
            try:
                location = Location.objects.select_for_update().get(
                    code=data["destination"]
                )
            except Location.DoesNotExist:
                return Response(
                    {"detail": f"Location '{data['destination']}' does not exist."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if location.is_transfer_point:
                return Response(
                    {"detail": "Cannot store pallets at transfer point A1."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if Pallet.objects.filter(location=location).exists():
                return Response(
                    {"detail": f"Location '{location.code}' is already occupied."},
                    status=status.HTTP_409_CONFLICT,
                )

            pallet = Pallet.objects.create(
                pallet_number=data["pallet_number"],
                barcode=data["barcode"],
                item_name=data["item_name"],
                quantity=data["quantity"],
                location=location,
                loaded_by=request.user,
            )
            MovementLog.objects.create(
                action=MovementLog.Action.LOAD,
                pallet_number=pallet.pallet_number,
                barcode=pallet.barcode,
                item_name=pallet.item_name,
                quantity=pallet.quantity,
                location_code=location.code,
                actor=request.user,
            )
            sync_today_occupancy()

        return Response(
            {
                "message": f"Pallet {pallet.pallet_number} loaded into {location.code}.",
                "pallet": PalletSerializer(pallet).data,
            },
            status=status.HTTP_201_CREATED,
        )


class UnloadPalletView(APIView):
    """Returns a pallet to A1 and removes it from warehouse stock."""

    permission_classes = [IsTechnicianOrAdmin]

    def post(self, request):
        serializer = UnloadPalletSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        loc_code = serializer.validated_data["location"]

        with transaction.atomic():
            try:
                location = Location.objects.select_for_update().get(code=loc_code)
            except Location.DoesNotExist:
                return Response(
                    {"detail": f"Location '{loc_code}' does not exist."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if location.is_transfer_point:
                return Response(
                    {"detail": "Transfer point A1 cannot be unloaded."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                pallet = Pallet.objects.select_for_update().get(location=location)
            except Pallet.DoesNotExist:
                return Response(
                    {"detail": f"Location '{loc_code}' is already empty."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            removed_number = pallet.pallet_number
            MovementLog.objects.create(
                action=MovementLog.Action.UNLOAD,
                pallet_number=pallet.pallet_number,
                barcode=pallet.barcode,
                item_name=pallet.item_name,
                quantity=pallet.quantity,
                location_code=loc_code,
                actor=request.user,
            )
            pallet.delete()
            sync_today_occupancy()

        return Response(
            {
                "message": f"Pallet {removed_number} unloaded from {loc_code} via A1.",
                "location": loc_code,
            }
        )


class ShuttleStatusView(APIView):
    """Returns the database-backed status of the warehouse shuttle."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        shuttle = Shuttle.objects.first()
        if not shuttle:
            return Response(
                {"detail": "No shuttle record configured."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(ShuttleSerializer(shuttle).data)


class AuditorDashboardView(APIView):
    """Current counts, 7-day occupancy history, and active pallet list."""

    permission_classes = [IsAuditorOrAdmin]

    def get(self, request):
        sync_today_occupancy()
        today = timezone.localdate()
        start_date = today - timedelta(days=6)
        history = OccupancyHistory.objects.filter(
            date__gte=start_date, date__lte=today
        ).order_by("date")
        pallets = Pallet.objects.select_related("location", "loaded_by").all()
        movements = MovementLog.objects.select_related("actor")[:25]
        occupied_count = pallets.count()

        return Response(
            {
                "summary": {
                    "total_storage": TOTAL_STORAGE_LOCATIONS,
                    "occupied": occupied_count,
                    "free": TOTAL_STORAGE_LOCATIONS - occupied_count,
                    "occupancy_percent": round(
                        (occupied_count / TOTAL_STORAGE_LOCATIONS) * 100, 1
                    ),
                },
                "history": OccupancyHistorySerializer(history, many=True).data,
                "pallets": PalletSerializer(pallets, many=True).data,
                "movements": MovementLogSerializer(movements, many=True).data,
            }
        )


class UserViewSet(viewsets.ModelViewSet):
    """Admin-only user management endpoints."""

    queryset = User.objects.all().order_by("username")
    permission_classes = [IsAdminRole]

    def get_serializer_class(self):
        if self.action == "create":
            return CreateUserSerializer
        return UserSerializer

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.id == request.user.id:
            if request.data.get("is_active") is False:
                return Response(
                    {"detail": "Admins cannot deactivate their own account."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            new_role = request.data.get("role")
            if new_role and new_role != User.Role.ADMIN:
                return Response(
                    {"detail": "Admins cannot remove their own ADMIN role."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.id == request.user.id:
            return Response(
                {"detail": "Admins cannot delete their own account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        user = self.get_object()
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["password"])
        user.save()
        return Response({"message": f"Password updated for {user.username}."})
