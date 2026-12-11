from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0114_tournament_calibration_result"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="schedule",
            constraint=models.UniqueConstraint(
                fields=("start", "court"), name="unique_schedule_start_court"
            ),
        ),
    ]
