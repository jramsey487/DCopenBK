from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.core import mail
from django.test import TestCase
from rest_framework.test import APIClient

from api.models.ballkid import Ballkid, SeasonParticipation
from api.models.schedule import Tournament
from api.models.post_tourney import PostTournamentEmail


class PostTourneyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.chair_group, _ = Group.objects.get_or_create(name="chairperson")
        self.chair = User.objects.create_user("chair", password="test", email="chair@example.com")
        self.chair.groups.add(self.chair_group)
        self.tournament = Tournament.objects.create(year=2026)
        self.volunteer_user = User.objects.create_user("volunteer", password="test", email="volunteer@example.com")
        self.volunteer = Ballkid.objects.create(user=self.volunteer_user, first_name="Taylor", last_name="Volunteer")
        SeasonParticipation.objects.create(ballkid=self.volunteer, year=2026)
        self.roster_only = Ballkid.objects.create(first_name="Roster", last_name="Only")
        imported_user = User.objects.create_user("imported", password="test", email="imported@example.com")
        imported = Ballkid.objects.create(user=imported_user, first_name="Imported", last_name="Only")
        SeasonParticipation.objects.create(
            ballkid=imported,
            year=2026,
            source=SeasonParticipation.SOURCE_IMPORTED,
        )
        self.client.force_authenticate(self.chair)

    def test_page_lists_only_people_who_worked(self):
        response = self.client.get("/api/post-tourney?year=2026")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["recipient_count"], 1)
        self.assertEqual(response.data["recipients"][0]["name"], "Taylor Volunteer")
        self.assertNotIn("Roster Only", [row["name"] for row in response.data["recipients"]])

    def test_non_chairperson_cannot_view(self):
        user = User.objects.create_user("captain", password="test")
        group, _ = Group.objects.get_or_create(name="captain")
        user.groups.add(group)
        self.client.force_authenticate(user)
        response = self.client.get("/api/post-tourney?year=2026")
        self.assertEqual(response.status_code, 403)

    def test_saves_draft_without_sending(self):
        response = self.client.post("/api/post-tourney", {
            "year": 2026, "action": "save", "subject": "Thanks",
            "body": "Thank you for working the tournament.",
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["sent_at"])
        self.assertEqual(len(mail.outbox), 0)

    def test_checklist_is_year_specific_and_persistent(self):
        response = self.client.get("/api/post-tourney?year=2026")
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(len(response.data["checklist"]), 6)
        item = next(row for row in response.data["checklist"] if row["key"] == "participation_records")

        updated = self.client.post("/api/post-tourney", {
            "year": 2026, "action": "checklist_update",
            "item_id": item["id"], "is_complete": True, "notes": "Verified.",
        }, format="json")
        self.assertEqual(updated.status_code, 200)
        saved = next(row for row in updated.data["checklist"] if row["id"] == item["id"])
        self.assertTrue(saved["is_complete"])
        self.assertEqual(saved["notes"], "Verified.")

    def test_checklist_remains_editable_after_thank_you_email_is_sent(self):
        PostTournamentEmail.objects.create(
            tournament=self.tournament, subject="Thanks", body="Thank you.", sent_at=__import__("django.utils.timezone", fromlist=["now"]).now()
        )
        response = self.client.get("/api/post-tourney?year=2026")
        item = response.data["checklist"][0]
        updated = self.client.post("/api/post-tourney", {
            "year": 2026, "action": "checklist_update",
            "item_id": item["id"], "is_complete": True,
        }, format="json")
        self.assertEqual(updated.status_code, 200)


    @patch("api.views.post_tourney.EmailMultiAlternatives")
    def test_send_uses_bcc_and_prevents_duplicate_send(self, email_class):
        email_class.return_value.send.return_value = 1
        PostTournamentEmail.objects.create(
            tournament=self.tournament, subject="Thanks", body="Thank you."
        )
        response = self.client.post("/api/post-tourney", {
            "year": 2026, "action": "send", "confirm_send": True,
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["sent_recipient_count"], 1)
        self.assertEqual(response.data["is_sent"], True)
        self.assertEqual(email_class.call_args.kwargs["bcc"], ["volunteer@example.com"])

        duplicate = self.client.post("/api/post-tourney", {
            "year": 2026, "action": "send", "confirm_send": True,
        }, format="json")
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(email_class.return_value.send.call_count, 1)
