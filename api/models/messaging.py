from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class DirectConversation(models.Model):
    """A persistent one-to-one conversation between two application users."""

    user_one = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="direct_conversations_one",
    )
    user_two = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="direct_conversations_two",
    )
    user_one_last_read_at = models.DateTimeField(default=timezone.now)
    user_two_last_read_at = models.DateTimeField(default=timezone.now)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user_one", "user_two"],
                name="unique_direct_conversation_pair",
            ),
            models.CheckConstraint(
                condition=Q(user_one__lt=models.F("user_two")),
                name="direct_conversation_users_ordered",
            ),
        ]
        indexes = [
            models.Index(fields=["user_one", "-updated_at"], name="dm_user_one_updated_idx"),
            models.Index(fields=["user_two", "-updated_at"], name="dm_user_two_updated_idx"),
        ]

    def __str__(self):
        return f"Direct conversation {self.pk}: {self.user_one_id} / {self.user_two_id}"

    def other_user(self, user):
        if user.pk == self.user_one_id:
            return self.user_two
        if user.pk == self.user_two_id:
            return self.user_one
        return None

    def mark_read(self, user, at=None):
        at = at or timezone.now()
        if user.pk == self.user_one_id:
            self.user_one_last_read_at = at
            self.save(update_fields=["user_one_last_read_at"])
        elif user.pk == self.user_two_id:
            self.user_two_last_read_at = at
            self.save(update_fields=["user_two_last_read_at"])


class DirectMessage(models.Model):
    conversation = models.ForeignKey(
        DirectConversation,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_direct_messages",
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
