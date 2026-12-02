from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0111_generated_schedule_section"),
    ]

    operations = [
        migrations.AddField(
            model_name="ballkid",
            name="is_banned",
            field=models.BooleanField(default=False),
        ),
    ]
}
