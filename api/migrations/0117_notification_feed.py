from django.conf import settings
from django.db import migrations, models
from django.db.models import Q
import django.db.models.deletion
import django.utils.timezone



def backfill_existing_feed_items(apps, schema_editor):
    Banner = apps.get_model("api", "Banner")
    Ballkid = apps.get_model("api", "Ballkid")
    User = apps.get_model("auth", "User")
    FeedItem = apps.get_model("api", "NotificationFeedItem")
    Delivery = apps.get_model("api", "NotificationDelivery")

    for banner in Banner.objects.all().iterator():
        users = User.objects.filter(is_active=True).exclude(groups__name="ticketing")
        if banner.audience == "captains":
            users = users.filter(
                Q(is_superuser=True)
                | Q(groups__name__in=("captain", "chairperson"))
                | Q(ballkid__is_captain=True)
                | Q(ballkid__is_chairperson=True)
            )
        elif banner.audience == "ballkid":
            user_id = Ballkid.objects.filter(pk=banner.ballkid_id).values_list("user_id", flat=True).first() if banner.ballkid_id else None
            users = users.filter(pk=user_id) if user_id else users.none()
        elif banner.audience != "all":
            continue
        for user_id in users.values_list("pk", flat=True).distinct():
            FeedItem.objects.get_or_create(
                user_id=user_id,
                source_key=f"banner:{banner.pk}",
                defaults={
                    "kind": "banner",
                    "title": "Announcement",
                    "body": banner.message,
                    "target_url": "/",
                    "created_at": banner.timestamp or django.utils.timezone.now(),
                },
            )

    for delivery in Delivery.objects.filter(notification_type="announcement").iterator():
        payload = delivery.payload or {}
        FeedItem.objects.get_or_create(
            user_id=delivery.user_id,
            source_key=f"alert-delivery:{delivery.pk}",
            defaults={
                "kind": "alert",
                "title": payload.get("title") or "DC Open Ballcrew",
                "body": payload.get("body") or "",
                "target_url": payload.get("url") or "/",
                "created_at": delivery.sent_at or delivery.created_at,
            },
        )


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("api", "0116_shared_rating_feedback"),
    ]

    operations = [
        migrations.CreateModel(
            name="NotificationFeedItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("kind", models.CharField(choices=[("banner", "Announcement / banner"), ("alert", "Alert"), ("system", "System notification")], default="banner", max_length=16)),
                ("title", models.CharField(blank=True, max_length=120)),
                ("body", models.TextField()),
                ("target_url", models.CharField(blank=True, default="/", max_length=255)),
                ("source_key", models.CharField(max_length=140)),
                ("created_at", models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notification_feed_items", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at", "-id"]},
        ),
        migrations.AddConstraint(
            model_name="notificationfeeditem",
            constraint=models.UniqueConstraint(fields=("user", "source_key"), name="unique_feed_item_per_user_source"),
        ),
        migrations.AddIndex(
            model_name="notificationfeeditem",
            index=models.Index(fields=["user", "read_at", "-created_at"], name="feed_user_read_date_idx"),
        ),
        migrations.RunPython(backfill_existing_feed_items, migrations.RunPython.noop),
    ]
