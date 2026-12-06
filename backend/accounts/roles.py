ROLE_ADMIN = "admin"
ROLE_EMPLOYEE = "employee"

ROLE_LABELS = {
    ROLE_ADMIN: "Administrator",
    ROLE_EMPLOYEE: "Pracownik",
}


def get_role(user) -> str:
    if user.is_staff:
        return ROLE_ADMIN
    return ROLE_EMPLOYEE


def serialize_user(user) -> dict:
    role = get_role(user)
    return {
        "id": user.pk,
        "username": user.username,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "full_name": user.get_full_name() or user.username,
        "role": role,
        "role_label": ROLE_LABELS[role],
    }
