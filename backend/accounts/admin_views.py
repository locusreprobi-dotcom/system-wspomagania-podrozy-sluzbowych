import unicodedata

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .permissions import IsAdminRole
from .roles import ROLE_ADMIN, ROLE_EMPLOYEE, ROLE_LABELS, get_role, serialize_user

User = get_user_model()


def serialize_account(user) -> dict:
    return {
        **serialize_user(user),
        "is_active": user.is_active,
    }


def _text(data, field: str, max_length: int) -> str:
    return str(data.get(field) or "").strip()[:max_length]


def _login_part(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.replace("ł", "l").replace("Ł", "L"))
    letters = [char for char in plain if char.isascii() and char.isalpha()]
    return "".join(letters[:3]).lower()


def generate_username(first_name: str, last_name: str) -> str:
    base = (_login_part(first_name) + _login_part(last_name)) or "user"
    username, number = base, 1
    while User.objects.filter(username__iexact=username).exists():
        number += 1
        username = f"{base}{number}"
    return username


def _check_password(password, user, errors: dict) -> None:
    if not isinstance(password, str) or not password:
        errors["password"] = "Podaj hasło."
        return
    try:
        validate_password(password, user)
    except DjangoValidationError as exc:
        errors["password"] = " ".join(exc.messages)


def _apply_profile(user, data, errors: dict) -> None:
    if "first_name" in data:
        user.first_name = _text(data, "first_name", 150)
        if not user.first_name:
            errors["first_name"] = "Podaj imię."
    if "last_name" in data:
        user.last_name = _text(data, "last_name", 150)
        if not user.last_name:
            errors["last_name"] = "Podaj nazwisko."


def _apply_role(user, role, errors: dict) -> None:
    if role not in ROLE_LABELS:
        errors["role"] = "Wybierz poziom dostępu."
        return
    user.is_staff = role == ROLE_ADMIN


@api_view(["GET", "POST"])
@permission_classes([IsAdminRole])
def users(request):
    if request.method == "GET":
        rows = User.objects.order_by("last_name", "first_name", "username")
        return Response([serialize_account(row) for row in rows])
    errors: dict = {}
    user = User()
    _apply_profile(user, {"first_name": "", "last_name": "", **request.data}, errors)
    _apply_role(user, request.data.get("role", ROLE_EMPLOYEE), errors)
    _check_password(request.data.get("password"), user, errors)
    if errors:
        raise ValidationError(errors)

    user.username = generate_username(user.first_name, user.last_name)
    user.set_password(request.data["password"])
    user.save()
    return Response(serialize_account(user), status=status.HTTP_201_CREATED)


@api_view(["PATCH"])
@permission_classes([IsAdminRole])
def user_detail(request, pk):
    user = get_object_or_404(User, pk=pk)
    errors: dict = {}
    _apply_profile(user, request.data, errors)

    is_self = user.pk == request.user.pk
    if "role" in request.data and request.data["role"] != get_role(user):
        errors["role"] = "Poziomu dostępu nie można zmienić po utworzeniu konta."
    if "is_active" in request.data:
        if is_self and not request.data["is_active"]:
            errors["is_active"] = "Nie możesz zablokować własnego konta."
        else:
            user.is_active = bool(request.data["is_active"])
    if errors:
        raise ValidationError(errors)

    user.save()
    return Response(serialize_account(user))


@api_view(["POST"])
@permission_classes([IsAdminRole])
def user_password(request, pk):
    user = get_object_or_404(User, pk=pk)
    errors: dict = {}
    _check_password(request.data.get("password"), user, errors)
    if errors:
        raise ValidationError(errors)
    user.set_password(request.data["password"])
    user.save()
    return Response(status=status.HTTP_204_NO_CONTENT)
