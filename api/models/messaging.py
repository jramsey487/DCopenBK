from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Conversation(models.Model):
    """A conversation container; direct and future team chats share this model."""

    KIND_DIRECT = "direct"
    KIND_TEAM = "team"
    KIND_CHOICES = (
        (KIND_DIRECT, "Direct message"),
        (KIND_TEAM, "Team chat"),
    )

    kind = models.CharField(max_length=12, choices=KIND_CHOICES, default=KIND_DIRECT)
    title = models.CharField(max_length=120, blank=True, default="")
    context_date = models.DateField(null=True, blank=True)
    team_number = models.PositiveSmallIntegerField(null=True, blank=True)
    # Canonical sorted user IDs (for example, "12:48") enforce one DM thread
    # per pair. Group conversations leave this nullable field empty.
    direct_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_conversations",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["context_date", "team_number"],
                condition=Q(kind="team"),
                name="dm_team_day_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["kind", "-updated_at"], name="dm_conversation_updated_idx"),
            models.Index(fields=["kind", "context_date", "team_number"], name="dm_team_context_idx"),
        ]

    def __str__(self):
        return self.title or f"{self.get_kind_display()} conversation {self.pk}"


class ConversationParticipant(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="participants",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="conversation_memberships",
    )
    last_read_at = models.DateTimeField(default=timezone.now)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "user"],
                name="dm_participant_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "last_read_at"], name="dm_participant_user_read_idx"),
        ]

    def __str__(self):
        return f"User {self.user_id} in conversation {self.conversation_id}"


class ConversationMessage(models.Model):
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_conversation_messages",
    )
    body = models.CharField(max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        indexes = [
            models.Index(fields=["conversation", "created_at"], name="dm_message_thread_idx"),
            models.Index(fields=["created_at"], name="dm_message_expiry_idx"),
        ]

    def __str__(self):
        return f"Message {self.pk} in conversation {self.conversation_id}"
