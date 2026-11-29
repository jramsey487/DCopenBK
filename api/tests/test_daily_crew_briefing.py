import json
import os
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from api.models.ballkid import Ballkid
from api.models.daily_briefing import DailyCrewBriefing, BriefingContribution, BriefingEmailDelivery
from api.models.rating import Rating
from api.models.schedule import Tournament
from api.models.enums import RATING_STATUS
from api.utils.daily_crew_briefing import (
    collect_anonymized_inputs,
    get_or_create_briefing,
    recipient_addresses,
    send_approved_briefing,
)


class DailyCrewBriefingTests(TestCase):
    def setUp(self):
        self.year = timezone.localdate().year
        self.tournament = Tournament.objects.create(year=self.year)
        self.chair_group = Group.objects.create(name="chairperson")
        self.captain_group = Group.objects.create(name="captain")

        self.chair_user = User.objects.create_user(
            username="chair", password="test-password", email="chair@example.org"
        )
        self.chair_user.groups.add(self.chair_group)
        self.chair = Ballkid.objects.create(
            user=self.chair_user, first_name="Chair", last_name="Person",
            is_active=True, is_chairperson=True, is_checked_in=False,
        )

        self.captain_user = User.objects.create_user(
            username="captain", password="test-password", email="captain@example.org"
        )
        self.captain_user.groups.add(self.captain_group)
        self.captain = Ballkid.objects.create(
            user=self.captain_user, first_name="Captain", last_name="Person",
            is_active=True, is_captain=True, is_checked_in=False,
        )

        self.client = APIClient()
        self.client.force_authenticate(self.chair_user)
        self.day = timezone.localdate()

    def test_get_creates_one_briefing_per_tournament_date(self):
        url = f"/api/daily-crew-briefing?date={self.day.isoformat()}"
        first = self.client.get(url)
        second = self.client.get(url)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(
            DailyCrewBriefing.objects.filter(
                tournament=self.tournament, briefing_date=self.day
            ).count(),
            1,
        )

    def test_captain_can_add_contribution_but_cannot_edit_central_notes(self):
        self.client.force_authenticate(self.captain_user)
        response = self.client.post(
            "/api/daily-crew-briefing",
            {"date": self.day.isoformat(), "action": "add_contribution", "content": "Please keep radio calls concise."},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("final_body", response.data)
        self.assertNotIn("leadership_notes", response.data)
        self.assertEqual(BriefingContribution.objects.count(), 1)
        denied = self.client.post(
            "/api/daily-crew-briefing",
            {"date": self.day.isoformat(), "action": "save_notes", "leadership_notes": "Chair-only."},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)

    def test_captain_payload_does_not_include_chair_email_draft_or_notes(self):
        briefing = get_or_create_briefing(self.day, self.tournament)
        briefing.leadership_notes = "Chair-only central notes."
        briefing.improvement_themes = "Chair-only AI themes."
        briefing.final_body = "Chair-only email draft."
        briefing.save()

        self.client.force_authenticate(self.captain_user)
        response = self.client.get(
            f"/api/daily-crew-briefing?date={self.day.isoformat()}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("leadership_notes", response.data)
        self.assertNotIn("improvement_themes", response.data)
        self.assertNotIn("final_body", response.data)
        self.assertNotIn("deliveries", response.data)

    def test_anonymized_evaluation_prompt_contains_only_comment_text(self):
        ratee_user = User.objects.create_user(username="volunteer", password="x")
        ratee = Ballkid.objects.create(
            user=ratee_user, first_name="Jeff", last_name="Ramsey", is_active=True
        )
        Rating.objects.create(
            ratee=ratee, rater=self.captain, date=self.day, rating=4.8,
            comments="Jeff Ramsey should call the next ball earlier.",
            status=RATING_STATUS.COMPLETE,
        )
        briefing = get_or_create_briefing(self.day, self.tournament)
        notes, comments = collect_anonymized_inputs(briefing)
        self.assertEqual(notes, "")
        self.assertEqual(len(comments), 1)
        self.assertNotIn("Jeff", comments[0])
        self.assertNotIn("Ramsey", comments[0])
        self.assertIn("call the next ball earlier", comments[0])

    def test_recipient_list_includes_checked_out_active_crew_and_excludes_archived_and_ticketing(self):
        active_email = User.objects.create_user(
            username="activecrew", password="x", email="crew@example.org"
        )
        Ballkid.objects.create(
            user=active_email, first_name="Active", last_name="Crew",
            is_active=True, is_checked_in=False,
        )
        archived_user = User.objects.create_user(
            username="archived", password="x", email="archived@example.org"
        )
        Ballkid.objects.create(
            user=archived_user, first_name="Archived", last_name="Crew",
            is_active=False, is_checked_in=False,
        )
        ticket_user = User.objects.create_user(
            username="ticketing", password="x", email="ticketing@example.org"
        )
        ticketing_group, _ = Group.objects.get_or_create(name="ticketing")
        ticket_user.groups.add(ticketing_group)
        Ballkid.objects.create(
            user=ticket_user, first_name="Ticket", last_name="Crew",
            is_active=True, is_checked_in=False,
        )
        emails = recipient_addresses()
        self.assertIn("crew@example.org", emails)
        self.assertNotIn("archived@example.org", emails)
        self.assertNotIn("ticketing@example.org", emails)
        self.assertIn("chair@example.org", emails)
        self.assertIn("captain@example.org", emails)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", DEFAULT_FROM_EMAIL="test@example.org")
    def test_send_requires_approval_and_is_idempotent_after_success(self):
        briefing = get_or_create_briefing(self.day, self.tournament)
        briefing.final_body = "Crew: please communicate clearly."
        briefing.save()
        with self.assertRaises(ValueError):
            send_approved_briefing(briefing)

        briefing.status = DailyCrewBriefing.Status.APPROVED
        briefing.approved_at = timezone.now()
        briefing.save()
        result = send_approved_briefing(briefing)
        self.assertEqual(result["failed"], 0)
        self.assertGreater(result["sent"], 0)
        briefing.refresh_from_db()
        self.assertEqual(briefing.status, DailyCrewBriefing.Status.SENT)
        again = send_approved_briefing(briefing)
        self.assertTrue(again["already_sent"])
        self.assertEqual(
            BriefingEmailDelivery.objects.filter(
                briefing=briefing, status=BriefingEmailDelivery.Status.SENT
            ).count(),
            result["sent"],
        )


    def test_generate_themes_updates_existing_email_draft_without_losing_manual_text(self):
        briefing = get_or_create_briefing(self.day, self.tournament)
        self.tournament.daily_briefing_ai_enabled = True
        self.tournament.save(update_fields=["daily_briefing_ai_enabled"])
        briefing.final_body = "Good evening crew. Thank you for today."
        briefing.save(update_fields=["final_body"])

        with patch(
            "api.views.daily_crew_briefing.generate_improvement_themes",
            return_value="- Make radio calls earlier.",
        ):
            first = self.client.post(
                "/api/daily-crew-briefing",
                {"date": self.day.isoformat(), "action": "generate_ai"},
                format="json",
            )

        self.assertEqual(first.status_code, 200)
        self.assertIn("Good evening crew. Thank you for today.", first.data["final_body"])
        self.assertIn("Areas to work on\n- Make radio calls earlier.", first.data["final_body"])

        # Regeneration replaces the previous generated section, but preserves
        # other text that was manually added to the draft.
        briefing.refresh_from_db()
        briefing.final_body += "\n\nAdditional manual closing."
        briefing.save(update_fields=["final_body"])
        with patch(
            "api.views.daily_crew_briefing.generate_improvement_themes",
            return_value="- Maintain clear handoffs.",
        ):
            second = self.client.post(
                "/api/daily-crew-briefing",
                {"date": self.day.isoformat(), "action": "generate_ai"},
                format="json",
            )

        self.assertEqual(second.status_code, 200)
        self.assertIn("Good evening crew. Thank you for today.", second.data["final_body"])
        self.assertIn("Areas to work on\n- Maintain clear handoffs.", second.data["final_body"])
        self.assertIn("Additional manual closing.", second.data["final_body"])
        self.assertNotIn("Make radio calls earlier", second.data["final_body"])

    def test_generate_ai_includes_next_day_checkin_and_cuts_keep_report_list(self):
        from datetime import time, timedelta

        briefing = get_or_create_briefing(self.day, self.tournament)
        self.tournament.daily_briefing_ai_enabled = True
        self.tournament.save(update_fields=["daily_briefing_ai_enabled"])
        briefing.next_day_checkin_time = time(9, 30)
        briefing.report_list_enabled = True
        briefing.report_list_time = time(10, 30)
        briefing.report_list_notes = "Matches start at noon."
        briefing.save()

        keep_user = User.objects.create_user(username="keptvolunteer", password="x")
        Ballkid.objects.create(
            user=keep_user, first_name="Alex", last_name="Survivor",
            is_active=True, is_cut=False, cut_status="Definitely Keep",
        )

        # Ticket access is a perk for volunteer ballcrew, not a separate
        # roster category. The default Ballkid manager hides this group, but
        # the Cuts report list must include them when their status qualifies.
        ticket_group, _ = Group.objects.get_or_create(name="ticketing")
        ticket_user = User.objects.create_user(username="ticketperkvolunteer", password="x")
        ticket_user.groups.add(ticket_group)
        Ballkid.objects.create(
            user=ticket_user, first_name="Morgan", last_name="Ticketperk",
            is_active=True, is_cut=False, cut_status="Definitely Keep",
        )

        cut_user = User.objects.create_user(username="cutvolunteer", password="x")
        Ballkid.objects.create(
            user=cut_user, first_name="Casey", last_name="Cut",
            is_active=True, is_cut=True, cut_status="Definitely Cut",
        )
        possible_user = User.objects.create_user(username="possiblevolunteer", password="x")
        Ballkid.objects.create(
            user=possible_user, first_name="Taylor", last_name="Maybe",
            is_active=True, is_cut=False, cut_status="Possibly Keep",
        )

        with patch(
            "api.views.daily_crew_briefing.generate_improvement_themes",
            return_value="- Communicate clearly.",
        ):
            response = self.client.post(
                "/api/daily-crew-briefing",
                {"date": self.day.isoformat(), "action": "generate_ai"},
                format="json",
            )

        self.assertEqual(response.status_code, 200)
        next_day = self.day + timedelta(days=1)
        self.assertIn(f"Check-In for {next_day:%A} {next_day.month}/{next_day.day} is at 9:30am", response.data["final_body"])
        self.assertIn("report to the tent at **10:30am", response.data["final_body"])
        self.assertIn("Alex | Survivor", response.data["final_body"])
        self.assertIn("Morgan | Ticketperk", response.data["final_body"])
        self.assertNotIn("Casey | Cut", response.data["final_body"])
        self.assertNotIn("Taylor | Maybe", response.data["final_body"])
        self.assertIn("Matches start at noon.", response.data["final_body"])

    def test_briefing_html_renders_bold_and_report_list_as_table(self):
        from api.utils.daily_crew_briefing import _briefing_html_body

        rendered = _briefing_html_body(
            "**Check-In for Tuesday 7/28 is at 9:30am.**\n\n"
            "**First Name | Last Name**\nAlex | Survivor"
        )
        self.assertIn("<strong>Check-In for Tuesday 7/28 is at 9:30am.</strong>", rendered)
        self.assertIn("<table", rendered)
        self.assertIn("<th", rendered)
        self.assertIn("<td", rendered)

    def test_gemini_receives_redacted_text_only_and_returns_improvement_themes(self):
        from api.utils.daily_crew_briefing import generate_improvement_themes

        ratee_user = User.objects.create_user(username="privatevolunteer", password="x")
        ratee = Ballkid.objects.create(
            user=ratee_user, first_name="Jeff", last_name="Ramsey", is_active=True
        )
        Rating.objects.create(
            ratee=ratee, rater=self.captain, date=self.day, rating=4.8,
            comments="Jeff should call the next ball earlier.",
            status=RATING_STATUS.COMPLETE,
        )
        briefing = get_or_create_briefing(self.day, self.tournament)
        briefing.leadership_notes = "Keep radio calls concise."
        briefing.save()

        class MockResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps({
                    "candidates": [{
                        "content": {"parts": [{"text": "- Make calls earlier and more clearly."}]}
                    }]
                }).encode("utf-8")

        with patch.dict(os.environ, {"GEMINI_API_KEY": "unit-test-key"}):
            with patch("api.utils.daily_crew_briefing.urllib.request.urlopen", return_value=MockResponse()) as mocked:
                result = generate_improvement_themes(briefing)

        request = mocked.call_args.args[0]
        prompt = json.loads(request.data)["contents"][0]["parts"][0]["text"]
        self.assertNotIn("Jeff", prompt)
        self.assertNotIn("Ramsey", prompt)
        self.assertNotIn("4.8", prompt)
        self.assertIn("call the next ball earlier", prompt)
        self.assertIn("Keep radio calls concise.", prompt)
        self.assertNotIn("good things", result.lower())
        self.assertIn("Make calls earlier", result)
