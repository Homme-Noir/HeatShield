"""Create the fictional demo accounts: one staff coordinator and one non-staff volunteer.

    python manage.py seed_users

In debug mode the passwords default to the documented demo values. Anywhere else, set
HEATSHIELD_SEED_PASSWORD (12+ characters); both accounts get that password.
"""

import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

DEMO_USERS = (
    ("coordinator", True, "coordinator-demo-pass"),
    ("volunteer", False, "volunteer-demo-pass"),
)


class Command(BaseCommand):
    help = "Create or update the fictional demo accounts (safe to repeat)."

    def handle(self, *args: object, **options: object) -> None:
        shared = os.environ.get("HEATSHIELD_SEED_PASSWORD", "")
        if not settings.DEBUG and len(shared) < 12:
            raise CommandError("Set HEATSHIELD_SEED_PASSWORD (12+ characters) outside debug mode.")
        user_model = get_user_model()
        for username, is_staff, demo_password in DEMO_USERS:
            user, created = user_model.objects.get_or_create(username=username)
            user.is_staff = is_staff
            user.set_password(shared or demo_password)
            user.save()
            role = "staff" if is_staff else "non_staff"
            self.stdout.write(f"{'Created' if created else 'Updated'} {username} ({role})")
