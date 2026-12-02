from django.db import models


class WedThuRoster(models.Model):
    """Per-ballcrew Wed/Thu volunteer availability and chairperson assignment."""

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

    ballkid = models.OneToOneField(
        "api.Ballkid",
        on_delete=models.CASCADE,
        related_name="wed_thu_roster",
    )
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

    def __str__(self):
        return f"{self.ballkid} Wed/Thu: {self.assignment}"
