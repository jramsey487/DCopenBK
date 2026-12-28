from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def backfill_initial_feedback_ids(apps, schema_editor):
    CaptainFeedbackEmail = apps.get_model("api", "CaptainFeedbackEmail")
    CaptainRating = apps.get_model("api", "CaptainRating")
    for delivery in CaptainFeedbackEmail.objects.all().iterator():
        ids = list(
            CaptainRating.objects.filter(
                year=delivery.year, captain_id=delivery.captain_id
            ).order_by("created_at", "id").values_list("id", flat=True)[:delivery.rating_count]
        )
        delivery.rating_ids = ids
        delivery.save(update_fields=["rating_ids"])


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0119_direct_messaging"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="captainfeedbackemail",
            name="rating_ids",
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.CreateModel(
            name="PostTournamentChecklistItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("key", models.CharField(max_length=80)),
                ("category", models.CharField(choices=[("communication", "Ballcrew communication"), ("records", "Evaluations and records"), ("archive", "Archive and export")], max_length=24)),
                ("title", models.CharField(max_length=200)),
                ("description", models.CharField(blank=True, default="", max_length=500)),
                ("sort_order", models.PositiveSmallIntegerField(default=0)),
                ("is_custom", models.BooleanField(default=False)),
                ("is_complete", models.BooleanField(default=False)),
                ("notes", models.TextField(blank=True, default="")),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("completed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="post_tourney_checklist_completed", to=settings.AUTH_USER_MODEL)),
                ("tournament", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="post_tourney_checklist", to="api.tournament")),
            ],
            options={"ordering": ("category", "sort_order", "id")},
        ),
        migrations.AddConstraint(
            model_name="posttournamentchecklistitem",
            constraint=models.UniqueConstraint(fields=("tournament", "key"), name="post_tourney_checklist_key_uniq"),
        ),

        migrations.CreateModel(
            name="CaptainFeedbackDelivery",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("year", models.IntegerField(db_index=True)),
                ("rating_ids", models.JSONField(blank=True, default=list)),
                ("rating_count", models.PositiveIntegerField(default=0)),
                ("delivery_key", models.CharField(max_length=64, unique=True)),
                ("sent_at", models.DateTimeField(auto_now_add=True)),
                ("captain", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="captain_feedback_deliveries", to="api.ballkid")),
            ],
            options={"ordering": ("sent_at", "id")},
        ),
        migrations.AddIndex(
            model_name="captainfeedbackdelivery",
            index=models.Index(fields=["year", "captain"], name="captain_fb_deliv_year_idx"),
        ),
        migrations.RunPython(backfill_initial_feedback_ids, migrations.RunPython.noop),
    ]
