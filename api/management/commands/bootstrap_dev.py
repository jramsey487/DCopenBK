from django.core.management.base import BaseCommand, CommandError

from api.dev_local import DEFAULT_DEV_PASSWORD, create_dev_user, ensure_dev_groups


class Command(BaseCommand):
    help = (
        "Local dev: create the default chairperson, ticketing, captain, "
        f"and ballkid accounts (password: {DEFAULT_DEV_PASSWORD})."
    )

    def handle(self, *args, **options):
        try:
            ensure_dev_groups()
            defaults = [
                ("Local", "Chair", "chairperson", {}),
                ("Alexis", "Tickets", "ticketing", {}),
                ("Benjamin", "Apelbaum", "captain", {"num_years_experience": 4}),
                ("Test", "Ballkid", "ballkid", {}),
            ]
            users = []
            for first_name, last_name, role, extra in defaults:
                _, user = create_dev_user(
                    first_name=first_name,
                    last_name=last_name,
                    role=role,
                    **extra,
                )
                users.append(user)

        except (RuntimeError, ValueError) as exc:
            raise CommandError(str(exc)) from exc

        credentials = ", ".join(
            f"{user.username} / {DEFAULT_DEV_PASSWORD}" for user in users
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Ready. Local development logins: {credentials}. "
                "Open /debug to seed additional tournament data."
            )
        )
