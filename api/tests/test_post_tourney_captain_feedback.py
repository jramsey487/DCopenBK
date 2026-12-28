from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from api.models.ballkid import Ballkid
from api.models.captain_rating import CaptainFeedbackDelivery, CaptainFeedbackEmail, CaptainRating
from api.utils.captain_feedback_emails import (
    post_tourney_feedback_status,
    send_post_tourney_feedback,
)


class PostTourneyCaptainFeedbackTests(TestCase):
    def setUp(self):
        captain_user = User.objects.create_user(
            username="captain-final", password="test", email="captain-final@example.com"
        )
        self.captain = Ballkid.objects.create(
            user=captain_user, first_name="Casey", last_name="Captain", is_captain=True
        )
        self.raters = [
            Ballkid.objects.create(first_name=f"Volunteer{i}", last_name="Example")
            for i in range(4)
        ]
        self.year = 2026

    def add_feedback(self, count):
        return [
            CaptainRating.objects.create(
                year=self.year, rater=self.raters[index], captain=self.captain,
                comments=f"Helpful feedback {index}.", share_name=False,
            )
            for index in range(count)
        ]

    def test_first_post_tourney_round_includes_feedback_even_below_three(self):
        self.add_feedback(2)
        status = post_tourney_feedback_status(self.year)
        self.assertEqual(status["ready"], 1)
        self.assertEqual(status["rows"][0]["new_feedback_count"], 2)

        with patch("api.utils.captain_feedback_emails.render_to_string", return_value="<p>feedback</p>"), patch(
            "api.utils.captain_feedback_emails._deliver_html_email"
        ) as deliver:
            result = send_post_tourney_feedback(self.year)

        self.assertEqual(result["sent"], 1)
        self.assertEqual(deliver.call_args.args[0], "captain-final@example.com")
        self.assertEqual(CaptainFeedbackDelivery.objects.count(), 1)
        self.assertEqual(post_tourney_feedback_status(self.year)["ready"], 0)

    def test_final_round_only_includes_feedback_after_initial_notification(self):
        ratings = self.add_feedback(3)
        CaptainFeedbackEmail.objects.create(
            year=self.year, captain=self.captain, rating_count=2,
            rating_ids=[ratings[0].id, ratings[1].id],
        )
        status = post_tourney_feedback_status(self.year)
        self.assertEqual(status["ready"], 1)
        self.assertEqual(status["rows"][0]["new_feedback_count"], 1)
        self.assertEqual(status["rows"][0]["preview_entries"][0]["comments"], "Helpful feedback 2.")

    def test_subsequent_round_only_includes_entries_not_in_prior_round(self):
        ratings = self.add_feedback(2)
        CaptainFeedbackDelivery.objects.create(
            year=self.year, captain=self.captain,
            rating_ids=[ratings[0].id], rating_count=1, delivery_key="first-round-key",
        )
        status = post_tourney_feedback_status(self.year)
        self.assertEqual(status["rows"][0]["new_feedback_count"], 1)
        self.assertEqual(status["rows"][0]["preview_entries"][0]["comments"], "Helpful feedback 1.")
