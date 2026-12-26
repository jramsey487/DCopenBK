# Generated for Morning Meeting checklist persistence.
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0116_shared_rating_feedback"),
    ]

    operations = [
        migrations.AddField(
            model_name="dailycrewbriefing",
            name="morning_meeting_source_hash",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
        migrations.AddField(
            model_name="dailycrewbriefing",
            name="morning_meeting_items",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
