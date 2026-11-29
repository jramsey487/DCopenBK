# Generated for next-day check-in and post-cuts reporting details.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0109_daily_crew_briefing"),
    ]

    operations = [
        migrations.AddField(
            model_name="dailycrewbriefing",
            name="next_day_checkin_time",
            field=models.TimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="dailycrewbriefing",
            name="report_list_enabled",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="dailycrewbriefing",
            name="report_list_time",
            field=models.TimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="dailycrewbriefing",
            name="report_list_notes",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="dailycrewbriefing",
            name="include_possibly_keep",
            field=models.BooleanField(default=False),
        ),
    ]
}
