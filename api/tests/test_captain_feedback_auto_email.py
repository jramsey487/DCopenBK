from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from api.models.ballkid import Ballkid
from api.models.captain_rating import CaptainRating
from api.utils.utils import get_current_year
from api.utils.captain_feedback_emails import queue_feedback_emails_if_ready


class CaptainFeedbackAutomaticEmailTests(TestCase):
    def setUp(self):
        captain_user = User.objects.create_user(
            username="captain", password="test", email="captain@example.com"
        )
        self.captain = Ballkid.objects.create(
            user=captain_user,
            first_name="Casey",
            last_name="Captain",
            is_captain=True,
        )
        self.year = get_current_year()
        self.raters = [
            Ballkid.objects.create(first_name=f"Volunteer{i}", last_name="Example")
            for i in range(3)
        ]

    def add_feedback(self, count):
        for rater in self.raters[:count]:
            CaptainRating.objects.create(
                year=self.year,
                rater=rater,
                captain=self.captain,
                comments="Helpful and supportive during the shift.",
            )

    @patch("api.utils.captain_feedback_emails.send_feedback_emails_async")
    @patch("api.utils.captain_feedback_emails.transaction.on_commit")
    def test_does_not_queue_email_before_three_submissions(
        self, on_commit, send_async
    ):
        self.add_feedback(2)

        ready = queue_feedback_emails_if_ready(self.year)

        self.assertEqual(0, ready)
        on_commit.assert_not_called()
        send_async.assert_not_called()

    @patch("api.utils.captain_feedback_emails.send_feedback_emails_async")
    @patch("api.utils.captain_feedback_emails.transaction.on_commit")
    def test_queues_email_when_third_submission_arrives(self, on_commit, send_async):
        self.add_feedback(3)
        on_commit.side_effect = lambda callback: callback()

        ready = queue_feedback_emails_if_ready(self.year)

        self.assertEqual(1, ready)
        on_commit.assert_called_once()
        send_async.assert_called_once_with(self.year)

    @patch("api.utils.captain_feedback_emails.send_feedback_emails_async")
    @patch("api.utils.captain_feedback_emails.transaction.on_commit")
    def test_does_not_queue_email_without_recipient_email(self, on_commit, send_async):
        self.captain.user.email = ""
        self.captain.user.save(update_fields=["email"])
        self.add_feedback(3)

        ready = queue_feedback_emails_if_ready(self.year)

        self.assertEqual(0, ready)
        on_commit.assert_not_called()
        send_async.assert_not_called()
