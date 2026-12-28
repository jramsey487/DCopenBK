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
