from django.db import migrations, models
import django.db.models.deletion
import api.models.wed_thu_roster


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0112_ballkid_is_banned"),
    ]

    operations = [
        migrations.CreateModel(
            name="WedThuRoster",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("year", models.PositiveSmallIntegerField(default=api.models.wed_thu_roster.current_roster_year)),
                ("availability", models.CharField(
                    choices=[("unavailable", "Unavailable"), ("wed", "Wednesday"), ("thu", "Thursday"), ("both", "Both days")],
                    default="unavailable",
                    max_length=12,
                )),
                ("assignment", models.CharField(
                    choices=[("unassigned", "Unassigned"), ("wed", "Wednesday"), ("thu", "Thursday"), ("both", "Both days")],
                    default="unassigned",
                    max_length=12,
                )),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("ballkid", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="wed_thu_rosters",
                    to="api.ballkid",
                )),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(fields=("ballkid", "year"), name="unique_wed_thu_roster_per_ballkid_year"),
                ],
            },
        ),
    ]
