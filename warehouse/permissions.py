from rest_framework.permissions import BasePermission
from .models import User


class IsAdminRole(BasePermission):
    """Allows access only to users with the ADMIN role."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )


class IsTechnicianOrAdmin(BasePermission):
    """Allows stock operations for TECHNICIAN and ADMIN roles."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (User.Role.TECHNICIAN, User.Role.ADMIN)
        )


class IsAuditorOrAdmin(BasePermission):
    """Allows auditor dashboard access for AUDITOR and ADMIN roles."""

    def has_permission(self, request, view) -> bool:
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role in (User.Role.AUDITOR, User.Role.ADMIN)
        )
