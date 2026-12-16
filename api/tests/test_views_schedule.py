from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from django.utils import timezone

from api.models.schedule import Schedule
from api.models.enums import COURT
from api.utils.utils import setup_testing_client
from api.utils.consts import T_YEAR_MONTH_DAY_FORMAT_STR

from datetime import datetime, timedelta
from unittest.mock import patch


class TestShiftSchedule(APITestCase):
    def setUp(self):
        self.client = setup_testing_client()
        self.start = timezone.make_aware(datetime(2026, 8, 5, 11, 0, 0))
        self.hour_str = self.start.strftime(T_YEAR_MONTH_DAY_FORMAT_STR)

        Schedule.objects.create(
            team=1, court=COURT.STADIUM, start=self.start
        )
        Schedule.objects.create(
            team=2, court=COURT.STADIUM, start=self.start + timedelta(hours=1)
        )
        Schedule.objects.create(
            team=3, court=COURT.STADIUM, start=self.start + timedelta(hours=2)
        )

    def test_shift_schedule_handles_half_hour_slots_without_unique_collisions(self):
        half_hour = Schedule.objects.create(
            team=4,
            court=COURT.STADIUM,
            start=self.start + timedelta(minutes=30),
        )

        response = self.client.patch(
            reverse("shift-schedule"),
            {"direction": "down", "hour": self.hour_str},
            format="json",
        )
        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(
            [
                self.start,
                self.start + timedelta(minutes=30),
                self.start + timedelta(hours=1),
                self.start + timedelta(hours=1, minutes=30),
                self.start + timedelta(hours=2, minutes=30),
            ],
            list(Schedule.objects.order_by("start").values_list("start", flat=True)),
        )

        response = self.client.patch(
            reverse("shift-schedule"),
            {
                "direction": "up",
                "hour": (self.start + timedelta(minutes=30)).strftime(
                    T_YEAR_MONTH_DAY_FORMAT_STR
                ),
            },
            format="json",
        )
        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(
            [
                self.start,
                self.start + timedelta(minutes=30),
                self.start + timedelta(hours=1),
                self.start + timedelta(hours=2),
            ],
            list(Schedule.objects.order_by("start").values_list("start", flat=True)),
        )
        self.assertTrue(Schedule.objects.filter(pk=half_hour.pk).exists())

    def test_duplicate_start_and_court_are_rejected_by_database(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Schedule.objects.create(
                    team=99, court=COURT.STADIUM, start=self.start
                )

    def test_down_then_up_restores_hourly_starts(self):
        response = self.client.patch(
            reverse("shift-schedule"),
            {"direction": "down", "hour": self.hour_str},
            format="json",
        )
        self.assertEqual(status.HTTP_200_OK, response.status_code)

        starts = list(
            Schedule.objects.order_by("start").values_list("start", "team")
        )
        self.assertEqual(
            [
                (self.start, 0),
                (self.start + timedelta(minutes=30), 1),
                (self.start + timedelta(hours=1, minutes=30), 2),
                (self.start + timedelta(hours=2, minutes=30), 3),
            ],
            starts,
        )

        response = self.client.patch(
            reverse("shift-schedule"),
            {
                "direction": "up",
                "hour": (self.start + timedelta(minutes=30)).strftime(
                    T_YEAR_MONTH_DAY_FORMAT_STR
                ),
            },
            format="json",
        )
        self.assertEqual(status.HTTP_200_OK, response.status_code)

        starts = list(
            Schedule.objects.order_by("start").values_list("start", "team")
        )
        self.assertEqual(
            [
                (self.start, 1),
                (self.start + timedelta(hours=1), 2),
                (self.start + timedelta(hours=2), 3),
            ],
            starts,
        )


    def test_shift_schedule_rolls_back_all_rows_if_a_save_fails(self):
        before = list(
            Schedule.objects.order_by("pk").values_list("pk", "start", "team")
        )
        original_save = Schedule.save
        calls = {"count": 0}

        def fail_on_second_save(instance, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("simulated schedule write failure")
            return original_save(instance, *args, **kwargs)

        with patch.object(Schedule, "save", new=fail_on_second_save):
            with self.assertRaises(RuntimeError):
                self.client.patch(
                    reverse("shift-schedule"),
                    {"direction": "down", "hour": self.hour_str},
                    format="json",
                )

        after = list(
            Schedule.objects.order_by("pk").values_list("pk", "start", "team")
        )
        self.assertEqual(before, after)

    def test_shift_schedule_rejects_unknown_direction_without_changes(self):
        before = list(
            Schedule.objects.order_by("pk").values_list("pk", "start", "team")
        )
        response = self.client.patch(
            reverse("shift-schedule"),
            {"direction": "sideways", "hour": self.hour_str},
            format="json",
        )

        self.assertEqual(status.HTTP_400_BAD_REQUEST, response.status_code)
        after = list(
            Schedule.objects.order_by("pk").values_list("pk", "start", "team")
        )
        self.assertEqual(before, after)


class TestGetNextShifts(APITestCase):
    def setUp(self):
        self.client = setup_testing_client()
        self.now = timezone.make_aware(datetime(2026, 8, 5, 10, 30, 0))
        self.threshold = self.now - timedelta(hours=1)

    @patch("api.views.schedule.timezone.now")
    def test_returns_only_earliest_upcoming_shift_per_assigned_team(self, mock_now):
        mock_now.return_value = self.now
        first_team_one = Schedule.objects.create(
            team=1,
            court=COURT.STADIUM,
            start=self.threshold + timedelta(minutes=1),
        )
        Schedule.objects.create(
            team=1,
            court=COURT.HARRIS,
            start=self.threshold + timedelta(minutes=31),
        )
        team_two = Schedule.objects.create(
            team=2,
            court=COURT.GRANDSTAND,
            start=self.threshold + timedelta(minutes=16),
        )
        Schedule.objects.create(
            team=0,
            court=COURT.FOUR,
            start=self.threshold + timedelta(minutes=2),
        )

        response = self.client.get(reverse("get-next-shifts"))

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(
            [first_team_one.id, team_two.id],
            [shift["id"] for shift in response.data],
        )
        self.assertEqual([1, 2], [shift["team"] for shift in response.data])
        self.assertEqual(
            [first_team_one.start.isoformat(), team_two.start.isoformat()],
            [shift["start"] for shift in response.data],
        )

    @patch("api.views.schedule.timezone.now")
    def test_ignores_shifts_before_one_hour_lookback(self, mock_now):
        mock_now.return_value = self.now
        Schedule.objects.create(
            team=1,
            court=COURT.STADIUM,
            start=self.threshold,
        )
        future = Schedule.objects.create(
            team=1,
            court=COURT.HARRIS,
            start=self.threshold + timedelta(seconds=1),
        )

        response = self.client.get(reverse("get-next-shifts"))

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual([future.id], [shift["id"] for shift in response.data])
