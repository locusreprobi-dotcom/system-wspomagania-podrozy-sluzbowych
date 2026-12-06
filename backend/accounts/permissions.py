from rest_framework.permissions import BasePermission

from .roles import ROLE_ADMIN, ROLE_EMPLOYEE, get_role


class IsAdminRole(BasePermission):
    message = "Ta operacja wymaga uprawnień administratora."
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and get_role(user) == ROLE_ADMIN)


class IsEmployeeRole(BasePermission):
    message = "Ta operacja jest dostępna tylko dla pracowników."
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and get_role(user) == ROLE_EMPLOYEE)
