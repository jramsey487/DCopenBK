from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0110_daily_briefing_report_list"),
    ]

    operations = [
        migrations.AddField(
            model_name="dailycrewbriefing",
            name="generated_schedule_section",
            field=models.TextField(blank=True, default=""),
        ),
    ]
}
