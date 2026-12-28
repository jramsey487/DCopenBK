from django.conf import settings
from django.db import models

from api.models.schedule import Tournament


class PostTournamentEmail(models.Model):
    """One editable thank-you email and send record per tournament."""

    tournament = models.OneToOneField(
        Tournament,
        on_delete=models.CASCADE,
        related_name="post_tourney_email",
    )
    subject = models.CharField(max_length=250)
    body = models.TextField(blank=True, default="")
    sent_at = models.DateTimeField(null=True, blank=True)
    sent_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="post_tourney_emails_sent",
    )
    recipient_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-tournament__year",)

    def __str__(self):
        return f"{self.tournament.year} Post-Tourney thank-you email"


class PostTournamentChecklistItem(models.Model):
    """Year-specific Post-Tourney closeout task and optional chairperson notes."""

    CATEGORY_COMMUNICATION = "communication"
    CATEGORY_RECORDS = "records"
    CATEGORY_ARCHIVE = "archive"
    CATEGORY_CHOICES = (
        (CATEGORY_COMMUNICATION, "Ballcrew communication"),
        (CATEGORY_RECORDS, "Evaluations and records"),
        (CATEGORY_ARCHIVE, "Archive and export"),
    )

    tournament = models.ForeignKey(
        Tournament, on_delete=models.CASCADE, related_name="post_tourney_checklist"
    )
    key = models.CharField(max_length=80)
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES)
    title = models.CharField(max_length=200)
    description = models.CharField(max_length=500, blank=True, default="")
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_custom = models.BooleanField(default=False)
    is_complete = models.BooleanField(default=False)
    notes = models.TextField(blank=True, default="")
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="post_tourney_checklist_completed"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("category", "sort_order", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("tournament", "key"),
                name="post_tourney_checklist_key_uniq",
            )
        ]

    def __str__(self):
        return f"{self.tournament.year}: {self.title}"
