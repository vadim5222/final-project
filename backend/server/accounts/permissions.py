from rest_framework.permissions import SAFE_METHODS, BasePermission

from .roles import Role, get_role


class RolePermission(BasePermission):
    def has_permission(self, request, view):
        return get_role(request.user) in view.allowed_roles


class CatalogPermission(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS or get_role(request.user) == Role.ADMIN
