from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from api.models.messaging import DirectMessage


class Command(BaseCommand):
    help = "Permanently delete direct messages older than 365 days."

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=365)
        deleted, _ = DirectMessage.objects.filter(created_at__lt=cutoff).delete()
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} expired direct-message records."))
