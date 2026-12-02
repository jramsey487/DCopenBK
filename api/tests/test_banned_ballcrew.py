from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIRequestFactory, force_authenticate

from api.models.application import ApplicationSettings
from api.models.ballkid import Ballkid
from api.views.application import ApplicationSettingsView, SubmitApplicationView


class BannedBallcrewApplicationTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
        self.user = User.objects.create_user(
            username="banned-ballcrew",
            email="banned@example.com",
            password="test-password",
        )
        self.ballcrew = Ballkid.all_objects.create(
            user=self.user,
            first_name="Jordan",
            last_name="Volunteer",
            date_of_birth=date(2001, 2, 3),
            is_banned=True,
        )
        settings_obj = ApplicationSettings.get_solo()
        settings_obj.is_open = False
        settings_obj.save(update_fields=["is_open"])

    def submit(self, payload, user=None):
        request = self.factory.post(
            "/api/submit-application", payload, format="json"
        )
        if user is not None:
            force_authenticate(request, user=user)
        return SubmitApplicationView.as_view()(request)

    def test_banned_linked_account_cannot_submit(self):
        response = self.submit({}, user=self.user)

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "BALLCREW_BANNED")
        self.assertIn("DC Open Ballcrew program", response.data["detail"])

    def test_banned_ballcrew_is_matched_by_email_even_if_name_changes(self):
        response = self.submit(
            {
                "email": " BANNED@example.com ",
                "first_name": "Different",
                "last_name": "Name",
                "date_of_birth": "1999-09-09",
            }
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "BALLCREW_BANNED")

    def test_banned_ballcrew_is_matched_by_exact_name_and_birth_date(self):
        response = self.submit(
            {
                "email": "alternate@example.com",
                "first_name": "jordan",
                "last_name": "volunteer",
                "date_of_birth": "2001-02-03",
            }
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "BALLCREW_BANNED")

    def test_signed_in_applicant_settings_report_banned_status(self):
        request = self.factory.get("/api/application-settings")
        force_authenticate(request, user=self.user)

        response = ApplicationSettingsView.as_view()(request)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["applicant_banned"])

    def test_unbanned_ballcrew_reaches_normal_application_gate(self):
        self.ballcrew.is_banned = False
        self.ballcrew.save(update_fields=["is_banned"])

        response = self.submit({}, user=self.user)

        self.assertNotEqual(response.data.get("code"), "BALLCREW_BANNED")
        self.assertEqual(response.status_code, 403)
