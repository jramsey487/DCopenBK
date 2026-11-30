from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from api.models.ballkid import Ballkid, CheckinHistory


class UpdateMyCheckoutTimeTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="volunteer", password="test")
        self.ballkid = Ballkid.objects.create(
            user=self.user,
            first_name="Volunteer",
            last_name="Example",
            is_checked_in=True,
            checkout_comments="End",
            last_day="Tuesday",
            current_team=4,
            is_cut=False,
        )
        self.history = CheckinHistory.objects.create(
            ballkid=self.ballkid,
            start=timezone.now() - timedelta(hours=2),
            duration=timedelta(hours=2),
            is_first_checkin=True,
        )
        self.client.force_authenticate(user=self.user)
        self.url = reverse("update-my-checkout-time")

    def test_checked_in_volunteer_can_update_own_planned_checkout_time(self):
        response = self.client.patch(
            self.url,
            {"checkout_comments": "5pm"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.ballkid.refresh_from_db()
        self.assertEqual(self.ballkid.checkout_comments, "5pm")
        self.assertTrue(self.ballkid.is_checked_in)
        self.assertEqual(self.ballkid.last_day, "Tuesday")
        self.assertEqual(self.ballkid.current_team, 4)
        self.assertFalse(self.ballkid.is_cut)
        self.history.refresh_from_db()
        self.assertEqual(CheckinHistory.objects.filter(ballkid=self.ballkid).count(), 1)
        self.assertIsNone(self.history.end)
        self.assertEqual(self.history.duration, timedelta(hours=2))

    def test_unchecked_volunteer_cannot_update_checkout_time(self):
        self.ballkid.is_checked_in = False
        self.ballkid.save(update_fields=["is_checked_in"])

        response = self.client.patch(
            self.url,
            {"checkout_comments": "5pm"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.ballkid.refresh_from_db()
        self.assertEqual(self.ballkid.checkout_comments, "End")

    def test_invalid_checkout_time_is_rejected(self):
        response = self.client.patch(
            self.url,
            {"checkout_comments": "tomorrow"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.ballkid.refresh_from_db()
        self.assertEqual(self.ballkid.checkout_comments, "End")

    def test_cannot_submit_another_ballkid_id_or_extra_fields(self):
        other_user = User.objects.create_user(username="other", password="test")
        other_ballkid = Ballkid.objects.create(
            user=other_user,
            first_name="Other",
            last_name="Volunteer",
            is_checked_in=True,
            checkout_comments="End",
        )

        response = self.client.patch(
            self.url,
            {
                "checkout_comments": "7pm",
                "ballkid_id": other_ballkid.id,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        other_ballkid.refresh_from_db()
        self.assertEqual(other_ballkid.checkout_comments, "End")

    def test_can_clear_checkout_preference(self):
        response = self.client.patch(
            self.url,
            {"checkout_comments": ""},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.ballkid.refresh_from_db()
        self.assertIsNone(self.ballkid.checkout_comments)

    def test_requires_authentication(self):
        self.client.force_authenticate(user=None)
        response = self.client.patch(
            self.url,
            {"checkout_comments": "6pm"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
