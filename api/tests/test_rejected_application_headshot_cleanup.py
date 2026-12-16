from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from api.models.application import BallcrewApplication
from api.views.application import UpdateApplicationStatusView


class TestRejectedApplicationHeadshotCleanup(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = User.objects.create_user(
            username="rejection-chair",
            email="chair@example.com",
            password="test",
        )
        chairperson_group, _ = Group.objects.get_or_create(name="chairperson")
        self.user.groups.add(chairperson_group)

    def make_application(self, **extra):
        return BallcrewApplication.objects.create(
            email="applicant@example.com",
            first_name="Taylor",
            last_name="Applicant",
            gender="M",
            date_of_birth=date(2000, 1, 1),
            state="DC",
            phone="2025550100",
            emergency_contact_name="Emergency Contact",
            emergency_contact_phone="2025550101",
            tshirt_size="M",
            shorts_size="M",
            shoe_size="9",
            motivation="I enjoy tennis.",
            is_vegetarian=False,
            is_veteran=False,
            waiver_signature_name="Taylor Applicant",
            **extra,
        )

    def test_rejecting_application_deletes_both_uploads_and_clears_fields(self):
        application = self.make_application(
            headshot="headshots/applications/1/original.jpg",
            headshot_update="headshots/applications/1/updated.jpg",
        )
        storage = application.headshot.storage

        request = self.factory.patch(
            f"/api/applications/{application.pk}/status",
            {"status": "rejected", "notify": False},
            format="json",
        )
        force_authenticate(request, user=self.user)

        with patch.object(storage, "delete") as delete_file:
            response = UpdateApplicationStatusView.as_view()(
                request, pk=application.pk
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {call.args[0] for call in delete_file.call_args_list},
            {
                "headshots/applications/1/original.jpg",
                "headshots/applications/1/updated.jpg",
            },
        )
        application.refresh_from_db()
        self.assertEqual(application.status, "rejected")
        self.assertFalse(application.headshot)
        self.assertFalse(application.headshot_update)

    def test_non_rejected_status_does_not_delete_uploads(self):
        application = self.make_application(
            headshot="headshots/applications/2/original.jpg",
        )
        storage = application.headshot.storage

        request = self.factory.patch(
            f"/api/applications/{application.pk}/status",
            {"status": "waitlisted", "notify": False},
            format="json",
        )
        force_authenticate(request, user=self.user)

        with patch.object(storage, "delete") as delete_file:
            response = UpdateApplicationStatusView.as_view()(
                request, pk=application.pk
            )

        self.assertEqual(response.status_code, 200)
        delete_file.assert_not_called()
        application.refresh_from_db()
        self.assertEqual(
            application.headshot.name,
            "headshots/applications/2/original.jpg",
        )
