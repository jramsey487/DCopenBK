from datetime import datetime, time, timedelta

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from api.management.commands.cleanup_direct_messages import Command as CleanupCommand
from api.models.ballkid import Ballkid
from api.models.messaging import Conversation, ConversationMessage
from api.models.schedule import Schedule, Tournament


class DailyTeamChatTests(TestCase):
    def setUp(self):
        today = timezone.now().date()
        tomorrow = today + timedelta(days=1)
        self.today = today
        Tournament.objects.create(
            year=today.year,
            start_date=today,
            end_date=tomorrow,
            timezone="UTC",
        )
        self.alice = User.objects.create_user(
            username="alice", first_name="Alice", last_name="Able", password="test-password"
        )
        self.bob = User.objects.create_user(
            username="bob", first_name="Bob", last_name="Baker", password="test-password"
        )
        self.charlie = User.objects.create_user(
            username="charlie", first_name="Charlie", last_name="Carter", password="test-password"
        )
        self.chair = User.objects.create_user(
            username="chair", first_name="Casey", last_name="Chair", password="test-password"
        )
        chair_group, _ = Group.objects.get_or_create(name="chairperson")
        self.chair.groups.add(chair_group)

        for user, team in ((self.alice, 4), (self.bob, 4), (self.charlie, 5)):
            Ballkid.objects.create(
                user=user,
                first_name=user.first_name,
                last_name=user.last_name,
                current_team=team,
                is_active=True,
            )

        def shift(day, team, hour):
            start = timezone.make_aware(datetime.combine(day, time(hour, 0)))
            Schedule.objects.create(start=start, end=start + timedelta(hours=1), team=team, court=f"Court {team}-{hour}")

        shift(today, 4, 10)
        shift(today, 5, 11)
        shift(tomorrow, 4, 10)

        self.client = APIClient()
        self.client.force_authenticate(user=self.alice)

    def channel_list(self):
        return self.client.get(reverse("messaging-conversations"))

    def messages_url(self, channel_id):
        return reverse("messaging-conversation-messages", kwargs={"conversation_id": channel_id})

    def test_users_only_see_daily_chats_for_their_assigned_team(self):
        response = self.channel_list()

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(2, len(response.data))
        self.assertTrue(all(item["team_number"] == 4 for item in response.data))
        self.assertEqual(2, Conversation.objects.filter(kind=Conversation.KIND_TEAM).count())

    def test_chairpeople_can_access_all_team_chats(self):
        self.client.force_authenticate(user=self.chair)

        response = self.channel_list()

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual({4, 5}, {item["team_number"] for item in response.data})
        self.assertEqual(3, len(response.data))

    def test_only_current_team_members_and_chairpeople_can_read_or_post(self):
        channel = self.channel_list().data[0]
        sent = self.client.post(self.messages_url(channel["id"]), {"body": "Team briefing"}, format="json")
        self.assertEqual(status.HTTP_201_CREATED, sent.status_code)

        self.client.force_authenticate(user=self.charlie)
        denied = self.client.get(self.messages_url(channel["id"]))
        self.assertEqual(status.HTTP_404_NOT_FOUND, denied.status_code)

        self.client.force_authenticate(user=self.bob)
        allowed = self.client.get(self.messages_url(channel["id"]))
        self.assertEqual(status.HTTP_200_OK, allowed.status_code)
        self.assertEqual(["Team briefing"], [item["body"] for item in allowed.data])

    def test_private_conversation_creation_is_disabled(self):
        response = self.client.post(
            reverse("messaging-conversations"),
            {"recipient_id": self.bob.pk},
            format="json",
        )
        self.assertEqual(status.HTTP_410_GONE, response.status_code)
        self.assertFalse(Conversation.objects.filter(kind=Conversation.KIND_DIRECT).exists())

    def test_legacy_direct_message_routes_do_not_expose_old_conversations(self):
        direct = Conversation.objects.create(
            kind=Conversation.KIND_DIRECT,
            direct_key=f"{min(self.alice.pk, self.bob.pk)}:{max(self.alice.pk, self.bob.pk)}",
        )
        from api.models.messaging import ConversationParticipant
        ConversationParticipant.objects.create(conversation=direct, user=self.alice)
        response = self.client.get(self.messages_url(direct.pk))
        self.assertEqual(status.HTTP_404_NOT_FOUND, response.status_code)

    def test_messaging_is_unavailable_outside_tournament_dates(self):
        Tournament.objects.all().update(
            start_date=self.today - timedelta(days=10),
            end_date=self.today - timedelta(days=5),
        )
        response = self.channel_list()
        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)

        status_response = self.client.get(reverse("messaging-status"))
        self.assertFalse(status_response.data["available"])

    def test_expired_messages_are_permanently_deleted_but_team_channel_remains(self):
        channel = self.channel_list().data[0]
        conversation = Conversation.objects.get(pk=channel["id"])
        expired = ConversationMessage.objects.create(
            conversation=conversation, sender=self.alice, body="Old team message"
        )
        recent = ConversationMessage.objects.create(
            conversation=conversation, sender=self.bob, body="Recent team message"
        )
        cutoff = timezone.now() - timedelta(days=366)
        ConversationMessage.objects.filter(pk=expired.pk).update(created_at=cutoff)
        ConversationMessage.objects.filter(pk=recent.pk).update(created_at=timezone.now())

        CleanupCommand().handle()

        self.assertFalse(ConversationMessage.objects.filter(pk=expired.pk).exists())
        self.assertTrue(ConversationMessage.objects.filter(pk=recent.pk).exists())
        self.assertTrue(Conversation.objects.filter(pk=conversation.pk).exists())
