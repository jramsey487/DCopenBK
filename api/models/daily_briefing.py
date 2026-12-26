from django.conf import settings
from django.db import models
from django.utils import timezone

from api.models.schedule import Tournament


class DailyCrewBriefing(models.Model):
    class Status(models.TextChoices):
        COLLECTING = "collecting", "Collecting notes"
        DRAFT = "draft", "Draft ready"
        APPROVED = "approved", "Approved"
        SENT = "sent", "Sent"

    tournament = models.ForeignKey(Tournament, on_delete=models.CASCADE, related_name="daily_crew_briefings")
    briefing_date = models.DateField()
    leadership_notes = models.TextField(blank=True, default="")
    next_day_checkin_time = models.TimeField(null=True, blank=True)
    report_list_enabled = models.BooleanField(default=False)
    report_list_time = models.TimeField(null=True, blank=True)
    report_list_notes = models.TextField(blank=True, default="")
    generated_schedule_section = models.TextField(blank=True, default="")
    include_possibly_keep = models.BooleanField(default=False)
    improvement_themes = models.TextField(blank=True, default="")
    final_body = models.TextField(blank=True, default="")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.COLLECTING)
    ai_generated_at = models.DateTimeField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_crew_briefings")
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    morning_meeting_source_hash = models.CharField(max_length=64, blank=True, default="")
    morning_meeting_items = models.JSONField(default=list, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("tournament", "briefing_date"), name="unique_daily_crew_briefing")
        ]
        ordering = ("-briefing_date",)

    def __str__(self):
        return f"{self.tournament.year} daily crew briefing for {self.briefing_date}"


class BriefingContribution(models.Model):
    briefing = models.ForeignKey(DailyCrewBriefing, on_delete=models.CASCADE, related_name="contributions")
    author = models.ForeignKey("api.Ballkid", null=True, blank=True, on_delete=models.SET_NULL, related_name="briefing_contributions")
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_included = models.BooleanField(default=True)

    class Meta:
        ordering = ("created_at", "id")

    def __str__(self):
        return f"Daily briefing contribution {self.pk} for {self.briefing.briefing_date}"


class BriefingEmailDelivery(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENDING = "sending", "Sending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    briefing = models.ForeignKey(DailyCrewBriefing, on_delete=models.CASCADE, related_name="deliveries")
    recipient_email = models.EmailField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    attempt_count = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("briefing", "recipient_email"), name="unique_briefing_recipient")
        ]
        ordering = ("recipient_email",)

    def __str__(self):
        return f"{self.recipient_email}: {self.status} ({self.briefing.briefing_date})"
