from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from api.management.commands.cleanup_direct_messages import Command as CleanupCommand
from api.models.messaging import Conversation, ConversationMessage
from api.models.schedule import Tournament


class DirectMessagingTests(TestCase):
    def setUp(self):
        today = timezone.now().date()
        Tournament.objects.create(
            year=today.year,
            start_date=today,
            end_date=today,
            timezone="UTC",
        )
        self.alice = User.objects.create_user(
            username="alice", first_name="Alice", last_name="Able",
            password="test-password",
        )
        self.bob = User.objects.create_user(
            username="bob", first_name="Bob", last_name="Baker",
            password="test-password",
        )
        self.charlie = User.objects.create_user(
            username="charlie", first_name="Charlie", last_name="Carter",
            password="test-password",
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.alice)

    def start_conversation(self, recipient):
        return self.client.post(
            reverse("messaging-conversations"),
            {"recipient_id": recipient.pk},
            format="json",
        )

    def test_any_authenticated_ballcrew_user_can_start_a_direct_conversation(self):
        response = self.start_conversation(self.bob)

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        conversation = Conversation.objects.get()
        participant_ids = set(conversation.participants.values_list("user_id", flat=True))
        self.assertEqual(participant_ids, {self.alice.pk, self.bob.pk})

    def test_starting_the_same_pair_in_reverse_reuses_the_existing_conversation(self):
        first = self.start_conversation(self.bob)
        self.client.force_authenticate(user=self.bob)
        second = self.start_conversation(self.alice)

        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(1, Conversation.objects.count())
        self.assertEqual(2, Conversation.objects.get().participants.count())

    def test_only_conversation_participants_can_read_messages(self):
        started = self.start_conversation(self.bob)
        conversation_id = started.data["id"]
        self.client.post(
            reverse("messaging-conversation-messages", kwargs={"conversation_id": conversation_id}),
            {"body": "Hello Bob"},
            format="json",
        )

        self.client.force_authenticate(user=self.charlie)
        response = self.client.get(
            reverse("messaging-conversation-messages", kwargs={"conversation_id": conversation_id})
        )

        self.assertEqual(status.HTTP_404_NOT_FOUND, response.status_code)

    def test_messages_are_private_and_unread_count_clears_when_opened(self):
        started = self.start_conversation(self.bob)
        conversation_id = started.data["id"]
        sent = self.client.post(
            reverse("messaging-conversation-messages", kwargs={"conversation_id": conversation_id}),
            {"body": "A private message"},
            format="json",
        )
        self.assertEqual(status.HTTP_201_CREATED, sent.status_code)

        self.client.force_authenticate(user=self.bob)
        status_before = self.client.get(reverse("messaging-status"))
        self.assertEqual(1, status_before.data["unread_count"])

        thread = self.client.get(
            reverse("messaging-conversation-messages", kwargs={"conversation_id": conversation_id})
        )
        self.assertEqual(["A private message"], [message["body"] for message in thread.data])

        status_after = self.client.get(reverse("messaging-status"))
        self.assertEqual(0, status_after.data["unread_count"])

    def test_conversation_inbox_includes_other_user_preview_and_unread_count(self):
        started = self.start_conversation(self.bob)
        conversation_id = started.data["id"]
        self.client.post(
            reverse("messaging-conversation-messages", kwargs={"conversation_id": conversation_id}),
            {"body": "Inbox preview"},
            format="json",
        )

        self.client.force_authenticate(user=self.bob)
        response = self.client.get(reverse("messaging-conversations"))

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(1, len(response.data))
        self.assertEqual("Alice Able", response.data[0]["other_user"]["name"])
        self.assertEqual("Inbox preview", response.data[0]["last_message"])
        self.assertEqual(1, response.data[0]["unread_count"])

    def test_self_messages_are_rejected(self):
        response = self.start_conversation(self.alice)
        self.assertEqual(status.HTTP_400_BAD_REQUEST, response.status_code)

    def test_messaging_is_unavailable_outside_tournament_dates(self):
        Tournament.objects.all().update(
            start_date=timezone.now().date() - timedelta(days=10),
            end_date=timezone.now().date() - timedelta(days=5),
        )
        response = self.client.get(reverse("messaging-conversations"))
        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)

        status_response = self.client.get(reverse("messaging-status"))
        self.assertFalse(status_response.data["available"])

    def test_expired_messages_are_permanently_deleted(self):
        started = self.start_conversation(self.bob)
        conversation = Conversation.objects.get(pk=started.data["id"])
        expired = ConversationMessage.objects.create(
            conversation=conversation, sender=self.alice, body="Old message"
        )
        recent = ConversationMessage.objects.create(
            conversation=conversation, sender=self.bob, body="Recent message"
        )
        cutoff = timezone.now() - timedelta(days=366)
        ConversationMessage.objects.filter(pk=expired.pk).update(created_at=cutoff)
        ConversationMessage.objects.filter(pk=recent.pk).update(created_at=timezone.now())

        CleanupCommand().handle()

        self.assertFalse(ConversationMessage.objects.filter(pk=expired.pk).exists())
        self.assertTrue(ConversationMessage.objects.filter(pk=recent.pk).exists())
        # Keep the conversation itself so the same DM thread can be reused
        # in a future tournament season.
        self.assertTrue(Conversation.objects.filter(pk=conversation.pk).exists())
