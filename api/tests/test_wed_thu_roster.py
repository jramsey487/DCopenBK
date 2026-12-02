from datetime import timedelta

from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from api.models.ballkid import Ballkid
from api.models.schedule import Tournament
from api.models.wed_thu_roster import WedThuRoster
from api.utils.utils import get_current_year


class WedThuRosterTests(APITestCase):
    def setUp(self):
        self.chair = User.objects.create_superuser(
            username="chair", email="chair@example.com", password="test"
        )
        self.volunteer_user = User.objects.create_user(
            username="volunteer", email="volunteer@example.com", password="test"
        )
        self.volunteer = Ballkid.objects.create(
            user=self.volunteer_user,
            first_name="Volunteer",
            last_name="Example",
            is_active=True,
            is_cut=False,
            last_day="End",
        )
        self.chair_client = self.client
        self.chair_client.force_authenticate(user=self.chair)
        self.roster_url = reverse("wed-thu-roster")
        self.my_url = reverse("my-wed-thu-availability")

    def test_chairperson_can_assign_days_and_see_counts(self):
        WedThuRoster.objects.create(
            ballkid=self.volunteer,
            availability="both",
            assignment="unassigned",
        )
        response = self.chair_client.patch(
            reverse("wed-thu-roster-item", args=[self.volunteer.pk]),
            {"assignment": "both"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.volunteer.refresh_from_db()
        self.assertFalse(self.volunteer.is_cut)

        availability_response = self.chair_client.patch(
            reverse("wed-thu-roster-item", args=[self.volunteer.pk]),
            {"availability": "wed"},
            format="json",
        )
        self.assertEqual(availability_response.status_code, status.HTTP_200_OK)
        self.assertIn("Thursday", availability_response.data["conflicts"][0])

        listing = self.chair_client.get(self.roster_url)
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["counts"]["wednesday"], 1)
        self.assertEqual(listing.data["counts"]["thursday"], 1)

    def test_cut_volunteer_is_not_listed_or_reassignable(self):
        self.volunteer.is_cut = True
        self.volunteer.save(update_fields=["is_cut"])
        listing = self.chair_client.get(self.roster_url)
        self.assertEqual(listing.status_code, status.HTTP_200_OK)
        self.assertEqual(listing.data["rows"], [])
        response = self.chair_client.patch(
            reverse("wed-thu-roster-item", args=[self.volunteer.pk]),
            {"assignment": "wed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_volunteer_can_update_availability_and_last_day(self):
        Tournament.objects.update_or_create(
            year=get_current_year(),
            defaults={"start_date": timezone.localdate() + timedelta(days=20)},
        )
        self.client.force_authenticate(user=self.volunteer_user)
        response = self.client.patch(
            self.my_url,
            {"availability": "both", "last_day": "End"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        roster = WedThuRoster.objects.get(ballkid=self.volunteer)
        self.assertEqual(roster.availability, "both")
        self.volunteer.refresh_from_db()
        self.assertEqual(self.volunteer.last_day, "End")
        self.assertFalse(self.volunteer.is_cut)

    def test_availability_locks_after_monday_but_last_day_remains_editable(self):
        Tournament.objects.update_or_create(
            year=get_current_year(),
            defaults={"start_date": timezone.localdate() - timedelta(days=1)},
        )
        self.client.force_authenticate(user=self.volunteer_user)
        response = self.client.patch(
            self.my_url,
            {"availability": "wed"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        response = self.client.patch(
            self.my_url,
            {"availability": "wed", "last_day": "Wednesday"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["availability_update_rejected"])
        roster = WedThuRoster.objects.get(ballkid=self.volunteer)
        self.assertEqual(roster.availability, "unavailable")
        self.volunteer.refresh_from_db()
        self.assertEqual(self.volunteer.last_day, "Wednesday")

    def test_assignment_availability_conflict_is_reported(self):
        WedThuRoster.objects.create(
            ballkid=self.volunteer,
            availability="wed",
            assignment="both",
        )
        response = self.chair_client.get(self.roster_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        row = response.data["rows"][0]
        self.assertEqual(len(row["conflicts"]), 1)
        self.assertIn("Thursday", row["conflicts"][0])
