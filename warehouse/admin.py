from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Location, MovementLog, OccupancyHistory, Pallet, Shuttle, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "role", "is_active", "is_staff")
    fieldsets = BaseUserAdmin.fieldsets + (("Warehouse Role", {"fields": ("role",)}),)


admin.site.register(Location)
admin.site.register(Pallet)
admin.site.register(Shuttle)
admin.site.register(OccupancyHistory)
admin.site.register(MovementLog)
