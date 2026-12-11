from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from api.utils.utils import *
from api.models.enums import COURT


class Schedule(models.Model):
    start = models.DateTimeField(default=timezone.now)
    end = models.DateTimeField(blank=True, null=True)
    team = models.IntegerField(default=0)
    court = models.CharField(max_length=50, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["start", "court"], name="unique_schedule_start_court"
            )
        ]

    def __str__(self):
        return f"Team {self.team} on {self.court} at {self.start}"


class CourtNote(models.Model):
    court = models.CharField(max_length=50)
    date = models.DateField()
    message = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["court", "date"], name="unique_court_note_per_day"
            )
        ]

    def __str__(self):
        return f"Note for {self.court} on {self.date}: {self.message[:40]}"


class Tournament(models.Model):
    year = models.IntegerField(default=0)
    timezone = models.CharField(max_length=64, default="America/New_York")
    start_date = models.DateField(null=True)
    end_date = models.DateField(null=True)

    # Ballcrew tryouts for this season: when and where. Set from the
    # Tournament Settings page; shown on the public application form.
    tryout_date_1 = models.DateField(null=True, blank=True)
    tryout_date_2 = models.DateField(null=True, blank=True)
    tryout_location_1 = models.CharField(max_length=200, blank=True)
    tryout_location_2 = models.CharField(max_length=200, blank=True)

    show_teams = models.BooleanField(default=False)
    show_finals_teams = models.BooleanField(default=False)
    on_rain_delay = models.BooleanField(default=False)

    rcal_calibration_threshold = models.FloatField(default=1)
    rcal_ignore_outliers = models.FloatField(default=1.5)
    rcal_year_threshold = models.IntegerField(default=2000)
    rcal_bucket_size = models.IntegerField(default=3)
    ticket_emails_enabled = models.BooleanField(default=True)
    operational_alert_email = models.EmailField(blank=True, default="")
    contact_email = models.EmailField(blank=True, default="")
    daily_briefing_ai_enabled = models.BooleanField(default=False)

    # Last calibration outcome, persisted so read-only rating endpoints can
    # reuse saved reviewer scales/offsets without losing 203/206 diagnostics.
    rcal_calibration_status = models.CharField(max_length=3, default="203")
    rcal_calibration_excluded = models.JSONField(default=list, blank=True)
    rcal_calibration_error = models.TextField(blank=True, default="")
    rcal_calibration_signature = models.CharField(max_length=64, blank=True, default="")

    def __str__(self):
        return f"Year {self.year} with show_teams {self.show_teams}, show_finals_teams {self.show_finals_teams}, and on_rain_delay {self.on_rain_delay}"
