from django.contrib.auth import authenticate, get_user_model, login, logout
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .roles import serialize_user

User = get_user_model()


@ensure_csrf_cookie
@api_view(["GET"])
@permission_classes([AllowAny])
def csrf(request):
    return Response({"detail": "ok"})


@api_view(["GET"])
@permission_classes([AllowAny])
def me(request):
    if not request.user.is_authenticated:
        return Response({"user": None})
    return Response({"user": serialize_user(request.user)})


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    username = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""

    if not username or not password:
        return Response(
            {"detail": "Podaj login i hasło."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    account = User.objects.filter(username__iexact=username).first()
    if account is not None:
        username = account.username
    user = authenticate(request, username=username, password=password)
    if user is None:
        return Response(
            {"detail": "Nieprawidłowy login lub hasło."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    login(request, user)
    return Response({"user": serialize_user(user)})


@api_view(["POST"])
@permission_classes([AllowAny])
def logout_view(request):
    logout(request)
    return Response(status=status.HTTP_204_NO_CONTENT)
