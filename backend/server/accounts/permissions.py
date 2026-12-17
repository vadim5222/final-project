from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import BasePermission, SAFE_METHODS


def role_of(user):
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return "admin"
    names = {group.name for group in user.groups.all()}
    if "admin" in names:
        return "admin"
    return "organizer" if "organizer" in names else "participant"


def can_manage(user, event):
    role = role_of(user)
    return role == "admin" or (role == "organizer" and user.pk == event.organizer_id)


def require_manager(user, event):
    if not can_manage(user, event):
        raise PermissionDenied()


class IsAdministrator(BasePermission):
    def has_permission(self, request, view):
        return role_of(request.user) == "admin"


class IsParticipant(BasePermission):
    def has_permission(self, request, view):
        return role_of(request.user) == "participant"


class IsOrganizerOrAdmin(BasePermission):
    def has_permission(self, request, view):
        return role_of(request.user) in ("admin", "organizer")


class CatalogPermission(IsAdministrator):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or super().has_permission(request, view)


class EventPermission(IsOrganizerOrAdmin):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or super().has_permission(request, view)

    def has_object_permission(self, request, view, obj):
        return request.method in SAFE_METHODS or can_manage(request.user, obj)
