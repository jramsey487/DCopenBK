from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):

    dependencies = [
        ("api", "0121_notification_feed"),
    ]

    operations = [
        migrations.AddConstraint(
            model_name="conversation",
            constraint=models.UniqueConstraint(
                fields=("context_date", "team_number"),
                condition=Q(kind="team"),
                name="dm_team_day_unique",
            ),
        ),
    ]
