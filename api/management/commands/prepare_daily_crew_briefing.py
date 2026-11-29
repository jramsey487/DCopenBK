from datetime import date
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from api.models.daily_briefing import DailyCrewBriefing
from api.utils.daily_crew_briefing import (
    current_tournament,
    generate_improvement_themes,
    get_or_create_briefing,
    tournament_for_date,
)


class Command(BaseCommand):
    help = "Prepare the daily crew briefing draft; never sends without chairperson approval."

    def add_arguments(self, parser):
        parser.add_argument(
            "--date",
            dest="briefing_date",
            help="Briefing date in YYYY-MM-DD format (defaults to tournament-local today).",
        )

    def handle(self, *args, **options):
        raw_date = options.get("briefing_date")
        if raw_date:
            try:
                day = date.fromisoformat(raw_date)
            except ValueError as exc:
                raise CommandError("--date must use YYYY-MM-DD format.") from exc
        else:
            current = current_tournament()
            if current and current.timezone:
                day = timezone.localtime(timezone.now(), ZoneInfo(current.timezone)).date()
            else:
                day = timezone.localdate()

        tournament = tournament_for_date(day)
        if tournament is None:
            raise CommandError(f"No tournament is configured for {day.year}.")

        briefing = get_or_create_briefing(day, tournament)
        if briefing.status == DailyCrewBriefing.Status.SENT:
            self.stdout.write(self.style.WARNING(f"Briefing for {day} was already sent."))
            return

        if tournament.daily_briefing_ai_enabled:
            try:
                themes = generate_improvement_themes(briefing)
            except Exception as exc:
                self.stderr.write(
                    self.style.WARNING(
                        f"AI draft skipped: {exc}. The briefing remains available for manual editing."
                    )
                )
            else:
                briefing.improvement_themes = themes
                briefing.ai_generated_at = timezone.now()
                if not briefing.final_body.strip():
                    parts = [briefing.leadership_notes.strip()]
                    if themes.strip():
                        parts.extend(["Areas to work on", themes.strip()])
                    briefing.final_body = "\\n\\n".join(part for part in parts if part)
                briefing.status = DailyCrewBriefing.Status.DRAFT
                briefing.save(
                    update_fields=[
                        "improvement_themes",
                        "ai_generated_at",
                        "final_body",
                        "status",
                        "updated_at",
                    ]
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Prepared briefing for {day}. It is a draft only; chairperson approval is required before email delivery."
            )
        )
