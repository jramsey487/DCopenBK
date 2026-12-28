from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone

from api.models.ballkid import Ballkid
from api.models.notifications import NotificationFeedItem


def _audience_users(audience, ballkid_id=None):
    users = User.objects.filter(is_active=True).exclude(groups__name="ticketing")
    if audience == "captains":
        users = users.filter(
            Q(is_superuser=True)
            | Q(groups__name__in=("captain", "chairperson"))
            | Q(ballkid__is_captain=True)
            | Q(ballkid__is_chairperson=True)
        )
    elif audience == "ballkid":
        user_id = Ballkid.objects.filter(pk=ballkid_id).values_list("user_id", flat=True).first() if ballkid_id else None
        users = users.filter(pk=user_id) if user_id else users.none()
    elif audience != "all":
        return User.objects.none()
    return users.distinct()


def publish_banner_to_feed(banner):
    """Mirror a dashboard banner into each intended recipient's timeline."""
    users = _audience_users(banner.audience, banner.ballkid_id)
    source_key = f"banner:{banner.pk}"
    recipient_ids = list(users.values_list("pk", flat=True))
    NotificationFeedItem.objects.filter(source_key=source_key).exclude(user_id__in=recipient_ids).delete()
    for user in users.iterator():
        NotificationFeedItem.objects.update_or_create(
            user=user,
            source_key=source_key,
            defaults={
                "kind": NotificationFeedItem.KIND_BANNER,
                "title": "Announcement",
                "body": banner.message,
                "target_url": "/",
                "created_at": banner.timestamp or timezone.now(),
            },
        )


def publish_alert_to_feed(audience, title, message, key):
    """Persist an in-app alert for its audience, independent of push preferences."""
    for user in _audience_users(audience).iterator():
        NotificationFeedItem.objects.get_or_create(
            user=user,
            source_key=f"alert:{key}",
            defaults={
                "kind": NotificationFeedItem.KIND_ALERT,
                "title": title,
                "body": message,
                "target_url": "/",
            },
        )
