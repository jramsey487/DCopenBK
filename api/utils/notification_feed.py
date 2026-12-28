from django.utils import timezone

from api.models.ballkid import Ballkid
from api.models.notifications import NotificationFeedItem


def _banner_recipients(banner):
    ballkids = Ballkid.objects.filter(is_active=True, user__isnull=False)
    if banner.audience == "captains":
        ballkids = ballkids.filter(is_captain=True) | ballkids.filter(is_chairperson=True)
    elif banner.audience == "ballkid":
        ballkids = ballkids.filter(pk=banner.ballkid_id) if banner.ballkid_id else ballkids.none()
    elif banner.audience != "all":
        return []
    return list({ballkid.user_id: ballkid.user for ballkid in ballkids.select_related("user") if ballkid.user_id}.values())


def publish_banner_to_feed(banner):
    """Mirror a dashboard banner into each intended recipient's timeline."""
    users = _banner_recipients(banner)
    source_key = f"banner:{banner.pk}"
    recipient_ids = [user.pk for user in users]
    NotificationFeedItem.objects.filter(source_key=source_key).exclude(user_id__in=recipient_ids).delete()
    for user in users:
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
    ballkids = Ballkid.objects.filter(is_active=True, user__isnull=False).select_related("user")
    if audience == "captains":
        ballkids = ballkids.filter(is_captain=True) | ballkids.filter(is_chairperson=True)
    users = {ballkid.user_id: ballkid.user for ballkid in ballkids if ballkid.user_id}
    for user in users.values():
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
