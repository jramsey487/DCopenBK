from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from api.models.ballkid import Ballkid, CheckinAnalytics, CheckinHistory


class BenchmarkCheckinAnalyticsCommandTests(TestCase):
    def setUp(self):
        self.ballkid = Ballkid.objects.create(first_name="Test", last_name="Volunteer")
        now = timezone.now()
        CheckinHistory.objects.create(
            ballkid=self.ballkid,
            start=now - timedelta(hours=2),
            end=now - timedelta(hours=1),
        )
        self.year = now.year

    def test_requires_explicit_rollback_acknowledgement(self):
        with self.assertRaises(CommandError):
            call_command(
                "benchmark_checkin_analytics",
                year=self.year,
                ballkid_id=self.ballkid.pk,
                stdout=StringIO(),
            )

    def test_runs_benchmark_and_rolls_back_analytics_write(self):
        output = StringIO()

        call_command(
            "benchmark_checkin_analytics",
            year=self.year,
            ballkid_id=self.ballkid.pk,
            confirm_rollback=True,
            stdout=output,
        )

        self.assertIn("Benchmark completed", output.getvalue())
        self.assertIn("SQL queries:", output.getvalue())
        self.assertIn("Peak traced Python memory:", output.getvalue())
        self.assertFalse(
            CheckinAnalytics.objects.filter(
                ballkid=self.ballkid,
                year=self.year,
            ).exists()
        )
