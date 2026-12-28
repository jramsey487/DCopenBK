from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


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
    ]
