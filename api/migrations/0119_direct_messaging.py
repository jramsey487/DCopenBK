# Generated for DCopenBK direct messaging.
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0118_post_tourney_email"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="DirectConversation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("user_one_last_read_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("user_two_last_read_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user_one", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="direct_conversations_one", to=settings.AUTH_USER_MODEL)),
                ("user_two", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="direct_conversations_two", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("user_one", "user_two"), name="unique_direct_conversation_pair"),
                    models.CheckConstraint(condition=models.Q(("user_one__lt", models.F("user_two"))), name="direct_conversation_users_ordered"),
                ],
                "indexes": [
                    models.Index(fields=["user_one", "-updated_at"], name="dm_user_one_updated_idx"),
                    models.Index(fields=["user_two", "-updated_at"], name="dm_user_two_updated_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="DirectMessage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("body", models.CharField(max_length=4000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("conversation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="messages", to="api.directconversation")),
                ("sender", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sent_direct_messages", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["created_at", "pk"],
                "indexes": [
                    models.Index(fields=["conversation", "created_at"], name="dm_message_thread_idx"),
                    models.Index(fields=["created_at"], name="dm_message_expiry_idx"),
                ],
            },
        ),
    ]
