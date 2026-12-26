from datetime import timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from api.models.ballkid import Ballkid
from api.models.daily_briefing import DailyCrewBriefing
from api.models.rating import Rating
from api.models.schedule import Tournament


class MorningMeetingTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.source_date = self.today - timedelta(days=1)
        self.tournament = Tournament.objects.create(year=self.source_date.year)
        chair_group = Group.objects.create(name="chairperson")
        self.user = User.objects.create_user(username="meeting-chair", password="test")
        self.user.groups.add(chair_group)
        self.chair = Ballkid.objects.create(
            user=self.user, first_name="Meeting", last_name="Chair",
            is_active=True, is_chairperson=True,
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_previous_evening_sent_email_becomes_persistent_checklist(self):
        briefing = DailyCrewBriefing.objects.create(
            tournament=self.tournament, briefing_date=self.source_date,
            status=DailyCrewBriefing.Status.SENT, sent_at=timezone.now(),
            final_body=(
                "Good evening crew!\n\n"
                "Please arrive ready for check-in at 9:30am.\n\n"
                "Radio reminders:\n- Keep calls short.\n- Confirm the court before moving.\n\n"
                "**First Name | Last Name**\nAlex | Crew"
            ),
        )
        response = self.client.get("/api/morning-meeting")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["email_sent"])
        items = response.data["checklist"]
        self.assertEqual(len(items), 3)
        self.assertIn("Please arrive ready for check-in", items[0]["text"])
        self.assertIn("Radio reminders: Keep calls short.", items[1]["text"])
        self.assertNotIn("Alex | Crew", " ".join(item["text"] for item in items))

        saved = self.client.post(
            "/api/morning-meeting",
            {"action": "toggle_checklist_item", "item_id": 0, "checked": True},
            format="json",
        )
        self.assertEqual(saved.status_code, 200)
        briefing.refresh_from_db()
        self.assertTrue(briefing.morning_meeting_items[0]["checked"])
        again = self.client.get("/api/morning-meeting")
        self.assertTrue(again.data["checklist"][0]["checked"])

    def test_daily_mvp_requires_two_distinct_completed_reviewers_and_shows_notes(self):
        ratee_user = User.objects.create_user(username="mvp-volunteer", password="test")
        ratee = Ballkid.objects.create(
            user=ratee_user, first_name="Jordan", last_name="MVP", is_active=True
        )
        reviewer_one_user = User.objects.create_user(username="reviewer-one", password="test")
        reviewer_one = Ballkid.objects.create(
            user=reviewer_one_user, first_name="Review", last_name="One", is_active=True
        )
        reviewer_two_user = User.objects.create_user(username="reviewer-two", password="test")
        reviewer_two = Ballkid.objects.create(
            user=reviewer_two_user, first_name="Review", last_name="Two", is_active=True
        )
        Rating.objects.create(
            ratee=ratee, rater=reviewer_one, date=self.source_date,
            rating=4.8, comments="Excellent court awareness and anticipation.",
        )
        Rating.objects.create(
            ratee=ratee, rater=reviewer_two, date=self.source_date,
            rating=4.7, comments="Quick reactions and clear communication.",
        )
        response = self.client.get("/api/morning-meeting")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["mvp"]["name"], "Jordan MVP")
        self.assertEqual(response.data["mvp"]["review_count"], 2)
        self.assertEqual(len(response.data["mvp"]["notes"]), 2)

    def test_unmailed_briefing_does_not_appear_as_email_checklist(self):
        DailyCrewBriefing.objects.create(
            tournament=self.tournament, briefing_date=self.source_date,
            status=DailyCrewBriefing.Status.DRAFT,
            final_body="Please be ready for the morning.",
        )
        response = self.client.get("/api/morning-meeting")
        self.assertFalse(response.data["email_sent"])
        self.assertEqual(response.data["checklist"], [])

    def test_daily_mvp_is_not_awarded_with_only_one_review(self):
        ratee_user = User.objects.create_user(username="one-review-volunteer", password="test")
        ratee = Ballkid.objects.create(
            user=ratee_user, first_name="Single", last_name="Review", is_active=True
        )
        reviewer_user = User.objects.create_user(username="single-reviewer", password="test")
        reviewer = Ballkid.objects.create(
            user=reviewer_user, first_name="Only", last_name="Reviewer", is_active=True
        )
        Rating.objects.create(
            ratee=ratee, rater=reviewer, date=self.source_date,
            rating=5.0, comments="Outstanding effort and awareness.",
        )

        response = self.client.get("/api/morning-meeting")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["mvp"])
