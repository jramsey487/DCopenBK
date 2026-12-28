from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from api.models.messaging import ConversationMessage


class Command(BaseCommand):
    help = "Permanently delete conversation messages older than 365 days."

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=365)
        deleted, _ = ConversationMessage.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} expired conversation-message records."))
