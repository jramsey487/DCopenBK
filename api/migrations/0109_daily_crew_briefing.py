# Generated for the Daily Crew Briefing feature.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0108_tournament_contact_email"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="tournament",
            name="daily_briefing_ai_enabled",
            field=models.BooleanField(default=False),
        ),
        migrations.CreateModel(
            name="DailyCrewBriefing",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("briefing_date", models.DateField()),
                ("leadership_notes", models.TextField(blank=True, default="")),
                ("improvement_themes", models.TextField(blank=True, default="")),
                ("final_body", models.TextField(blank=True, default="")),
                ("status", models.CharField(choices=[("collecting", "Collecting notes"), ("draft", "Draft ready"), ("approved", "Approved"), ("sent", "Sent")], default="collecting", max_length=16)),
                ("ai_generated_at", models.DateTimeField(blank=True, null=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="approved_crew_briefings", to=settings.AUTH_USER_MODEL)),
                ("tournament", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="daily_crew_briefings", to="api.tournament")),
            ],
            options={"ordering": ("-briefing_date",)},
        ),
        migrations.AddConstraint(
            model_name="dailycrewbriefing",
            constraint=models.UniqueConstraint(fields=("tournament", "briefing_date"), name="unique_daily_crew_briefing"),
        ),
        migrations.CreateModel(
            name="BriefingContribution",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("content", models.TextField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("is_included", models.BooleanField(default=True)),
                ("author", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="briefing_contributions", to="api.ballkid")),
                ("briefing", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="contributions", to="api.dailycrewbriefing")),
            ],
            options={"ordering": ("created_at", "id")},
        ),
        migrations.CreateModel(
            name="BriefingEmailDelivery",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("recipient_email", models.EmailField(max_length=254)),
                ("status", models.CharField(choices=[("pending", "Pending"), ("sending", "Sending"), ("sent", "Sent"), ("failed", "Failed")], default="pending", max_length=12)),
                ("attempt_count", models.PositiveSmallIntegerField(default=0)),
                ("last_error", models.TextField(blank=True, default="")),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("briefing", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="deliveries", to="api.dailycrewbriefing")),
            ],
            options={"ordering": ("recipient_email",)},
        ),
        migrations.AddConstraint(
            model_name="briefingemaildelivery",
            constraint=models.UniqueConstraint(fields=("briefing", "recipient_email"), name="unique_briefing_recipient"),
        ),
    ]
