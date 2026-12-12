from datetime import datetime, timedelta, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from api.management.commands.send_notifications import Command
from api.models.ballkid import Ballkid, TeamHistory
from api.models.notifications import NotificationSettings, PushSubscription
from api.models.schedule import Schedule, Tournament


class NotificationSchedulerTests(TestCase):
    def setUp(self):
        self.now = datetime(2026, 8, 3, 14, 0, tzinfo=dt_timezone.utc)
        self.command = Command()

    def make_ballkid(
        self,
        *,
        team=1,
        active=True,
        checked_in=True,
        cut=False,
        shift_enabled=True,
        team_changes_enabled=True,
    ):
        user = User.objects.create_user(
            username=f"notification-test-{User.objects.count()}",
            password="not-a-real-password",
        )
        ballkid = Ballkid.objects.create(
            user=user,
            first_name="Test",
            last_name="Ballkid",
            current_team=team,
            is_active=active,
            is_checked_in=checked_in,
            is_cut=cut,
        )
        PushSubscription.objects.create(
            user=user,
            endpoint=f"https://fcm.googleapis.com/fcm/send/test-{user.pk}",
            p256dh="test-key",
            auth="test-auth",
        )
        if not shift_enabled or not team_changes_enabled:
            NotificationSettings.objects.create(
                user=user,
                shift_reminders_enabled=shift_enabled,
                team_changes_enabled=team_changes_enabled,
            )
        return ballkid

    def make_tournament(self, *, show_teams=True, start_date=None, end_date=None):
        tournament_date = timezone.now().date()
        return Tournament.objects.create(
            year=tournament_date.year,
            start_date=start_date or tournament_date,
            end_date=end_date or tournament_date,
            timezone="UTC",
            show_teams=show_teams,
        )

    def test_shift_reminder_queues_for_schedule_within_ten_minute_window(self):
        with timezone.override("UTC"), patch(
            "api.management.commands.send_notifications.deliver_push",
            return_value=True,
        ) as deliver:
            first = Schedule.objects.create(
                start=self.now + timedelta(minutes=10),
                team=1,
                court="Stadium",
            )
            boundary = Schedule.objects.create(
                start=self.now + timedelta(minutes=10, seconds=30),
                team=2,
                court="Court 2",
            )
            Schedule.objects.create(
                start=self.now + timedelta(minutes=10, seconds=31),
                team=3,
                court="Court 3",
            )
            Schedule.objects.create(
                start=self.now + timedelta(minutes=5),
                team=0,
                court="Unassigned",
            )
            first_ballkid = self.make_ballkid(team=1)
            boundary_ballkid = self.make_ballkid(team=2)
            self.make_ballkid(team=1, shift_enabled=False)
            self.make_ballkid(team=1, checked_in=False)
            self.make_ballkid(team=1, active=False)
            self.make_ballkid(team=1, cut=True)

            queued = self.command.send_shift_reminders(self.now)

        self.assertEqual(queued, 2)
        self.assertEqual(deliver.call_count, 2)
        calls = {call.args[2]: call for call in deliver.call_args_list}
        self.assertIn(str(first.id), calls)
        self.assertIn(str(boundary.id), calls)
        self.assertEqual(calls[str(first.id)].args[0], first_ballkid.user)
        self.assertEqual(calls[str(boundary.id)].args[0], boundary_ballkid.user)
        self.assertEqual(calls[str(first.id)].args[3]["url"], "/schedule")

    def test_shift_reminder_does_not_queue_before_or_after_window(self):
        with timezone.override("UTC"), patch(
            "api.management.commands.send_notifications.deliver_push",
            return_value=True,
        ) as deliver:
            self.make_ballkid(team=1)
            Schedule.objects.create(
                start=self.now + timedelta(minutes=10, seconds=31),
                team=1,
            )
            queued = self.command.send_shift_reminders(self.now)

        self.assertEqual(queued, 0)
        deliver.assert_not_called()

    def test_team_change_queues_after_five_minutes_and_after_first_shift_starts(self):
        with timezone.override("UTC"), patch(
            "api.management.commands.send_notifications.deliver_push",
            return_value=True,
        ) as deliver:
            ballkid = self.make_ballkid(team=4)
            first_shift = Schedule.objects.create(
                start=self.now - timedelta(minutes=20),
                end=self.now + timedelta(minutes=20),
                team=4,
                court="Stadium",
            )
            history = TeamHistory.objects.create(
                ballkid=ballkid,
                team=4,
                start=self.now - timedelta(minutes=5),
            )

            queued = self.command.send_team_change_notifications(self.now)

        self.assertEqual(queued, 1)
        deliver.assert_called_once()
        args = deliver.call_args.args
        self.assertEqual(args[0], ballkid.user)
        self.assertEqual(args[1:3], ("team_change", str(history.id)))
        self.assertEqual(args[3]["url"], "/teams")
        self.assertIn("Stadium", args[3]["body"])
        self.assertEqual(first_shift.team, 4)

    def test_team_change_is_not_sent_before_first_shift_starts(self):
        with timezone.override("UTC"), patch(
            "api.management.commands.send_notifications.deliver_push",
            return_value=True,
        ) as deliver:
            ballkid = self.make_ballkid(team=4)
            Schedule.objects.create(
                start=self.now + timedelta(minutes=1),
                team=4,
            )
            TeamHistory.objects.create(
                ballkid=ballkid,
                team=4,
                start=self.now - timedelta(minutes=10),
            )

            queued = self.command.send_team_change_notifications(self.now)

        self.assertEqual(queued, 0)
        deliver.assert_not_called()

    def test_team_change_requires_five_minutes_of_stability(self):
        with timezone.override("UTC"), patch(
            "api.management.commands.send_notifications.deliver_push",
            return_value=True,
        ) as deliver:
            ballkid = self.make_ballkid(team=4)
            Schedule.objects.create(
                start=self.now - timedelta(minutes=20),
                team=4,
            )
            TeamHistory.objects.create(
                ballkid=ballkid,
                team=4,
                start=self.now - timedelta(minutes=4, seconds=59),
            )

            queued = self.command.send_team_change_notifications(self.now)

        self.assertEqual(queued, 0)
        deliver.assert_not_called()

    def test_team_change_excludes_disabled_preference_and_ineligible_ballkids(self):
        with timezone.override("UTC"), patch(
            "api.management.commands.send_notifications.deliver_push",
            return_value=True,
        ) as deliver:
            Schedule.objects.create(
                start=self.now - timedelta(minutes=20),
                team=4,
            )
            candidates = [
                self.make_ballkid(team=4, team_changes_enabled=False),
                self.make_ballkid(team=4, checked_in=False),
                self.make_ballkid(team=4, active=False),
                self.make_ballkid(team=4, cut=True),
                self.make_ballkid(team=5),
            ]
            for ballkid in candidates:
                TeamHistory.objects.create(
                    ballkid=ballkid,
                    team=4,
                    start=self.now - timedelta(minutes=10),
                )

            queued = self.command.send_team_change_notifications(self.now)

        self.assertEqual(queued, 0)
        deliver.assert_not_called()

    def test_run_once_skips_schedule_notices_when_no_tournament_is_active(self):
        with (
            patch(
                "api.management.commands.send_notifications.web_push_configured",
                return_value=True,
            ),
            patch(
                "api.management.commands.send_notifications.process_notification_outbox",
                return_value=0,
            ),
            patch(
                "api.management.commands.send_notifications.process_ticket_email_outbox",
                return_value=0,
            ),
            patch.object(self.command, "send_shift_reminders") as shift,
            patch.object(self.command, "send_team_change_notifications") as changes,
        ):
            active = self.command.run_once(verbose=False)

        self.assertFalse(active)
        shift.assert_not_called()
        changes.assert_not_called()

    def test_run_once_skips_schedule_notices_when_teams_are_hidden(self):
        self.make_tournament(show_teams=False)
        with (
            patch(
                "api.management.commands.send_notifications.web_push_configured",
                return_value=True,
            ),
            patch(
                "api.management.commands.send_notifications.process_notification_outbox",
                return_value=0,
            ),
            patch(
                "api.management.commands.send_notifications.process_ticket_email_outbox",
                return_value=0,
            ),
            patch.object(self.command, "send_shift_reminders") as shift,
            patch.object(self.command, "send_team_change_notifications") as changes,
        ):
            active = self.command.run_once(verbose=False)

        self.assertTrue(active)
        shift.assert_not_called()
        changes.assert_not_called()
