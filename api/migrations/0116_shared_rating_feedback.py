from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0115_unique_schedule_start_court"),
    ]

    operations = [
        migrations.AddField(
            model_name="rating",
            name="comments_shared",
            field=models.BooleanField(default=False),
        ),
        migrations.AlterField(
            model_name="notificationdelivery",
            name="notification_type",
            field=models.CharField(
                choices=[
                    ("shift_reminder", "Shift reminder"),
                    ("team_change", "Team change"),
                    ("ticket_round", "Ticket round live"),
                    ("ticket_results", "Ticket results"),
                    ("waitlist_spot", "Waitlist spot opened"),
                    ("announcement", "Announcement"),
                    ("feedback_shared", "Feedback shared"),
                ],
                max_length=40,
            ),
        ),
    ]
