from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0110_daily_briefing_report_list"),
    ]

    operations = [
        migrations.AddField(
            model_name="tournament",
            name="rcal_calibration_status",
            field=models.CharField(default="203", max_length=3),
        ),
        migrations.AddField(
            model_name="tournament",
            name="rcal_calibration_excluded",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name="tournament",
            name="rcal_calibration_error",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AddField(
            model_name="tournament",
            name="rcal_calibration_signature",
            field=models.CharField(blank=True, default="", max_length=64),
        ),
    ]
