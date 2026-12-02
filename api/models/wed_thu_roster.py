from django.db import models
from django.utils import timezone


def current_roster_year():
    return timezone.localdate().year


class WedThuRoster(models.Model):
    """Per-ballcrew, per-season Wed/Thu availability and assignment."""

    AVAILABILITY_CHOICES = [
        ("unavailable", "Unavailable"),
        ("wed", "Wednesday"),
        ("thu", "Thursday"),
        ("both", "Both days"),
    ]
    ASSIGNMENT_CHOICES = [
        ("unassigned", "Unassigned"),
        ("wed", "Wednesday"),
        ("thu", "Thursday"),
        ("both", "Both days"),
    ]

    ballkid = models.ForeignKey(
        "api.Ballkid",
        on_delete=models.CASCADE,
        related_name="wed_thu_rosters",
    )
    year = models.PositiveSmallIntegerField(default=current_roster_year)
    availability = models.CharField(
        max_length=12,
        choices=AVAILABILITY_CHOICES,
        default="unavailable",
    )
    assignment = models.CharField(
        max_length=12,
        choices=ASSIGNMENT_CHOICES,
        default="unassigned",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["ballkid", "year"],
                name="unique_wed_thu_roster_per_ballkid_year",
            )
        ]

    def __str__(self):
        return f"{self.ballkid} {self.year} Wed/Thu: {self.assignment}"
