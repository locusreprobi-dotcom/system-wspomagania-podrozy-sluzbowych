from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

DEMO_USERS = [
    {
        "username": "jankow",
        "password": "pracownik1234!",
        "first_name": "Jan",
        "last_name": "Kowalski",
        "is_staff": False,
        "is_superuser": False,
    },
    {
        "username": "annnow",
        "password": "admin1234!",
        "first_name": "Anna",
        "last_name": "Nowak",
        "is_staff": True,
        "is_superuser": True,
    },
]


class Command(BaseCommand):
    help = "Tworzy (lub resetuje) dwa konta testowe: pracownika i administratora. Tylko do developmentu!"

    def handle(self, *args, **options):
        User = get_user_model()
        for data in DEMO_USERS:
            data = dict(data)
            password = data.pop("password")
            user, created = User.objects.update_or_create(
                username=data.pop("username"), defaults=data
            )
            user.set_password(password)
            user.save()
            action = "Utworzono" if created else "Zaktualizowano"
            self.stdout.write(self.style.SUCCESS(f"{action}: {user.username} / {password}"))
