"""Chairperson-only Post-Tourney thank-you email workflow."""
import html
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from datetime import datetime, timezone as dt_timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.ballkid import SeasonParticipation
from api.models.post_tourney import PostTournamentEmail, PostTournamentChecklistItem
from api.models.action_log import ActionLog
from api.utils.captain_feedback_emails import post_tourney_feedback_status, send_post_tourney_feedback_async, feedback_send_in_progress
from api.models.schedule import Tournament
from api.permissions import IsChairperson

logger = logging.getLogger("api.post_tourney")

DEFAULT_SUBJECT = "Thank you for being part of the {year} Mubadala DC Open Ballcrew!"
DEFAULT_BODY = """Hi everyone,

Thank you for being part of the {year} Mubadala DC Open Ballcrew! We appreciate the time, energy, and enthusiasm you brought to the tournament. Your hard work helped make the event a success, and we are grateful for everything you did.

We hope to see you back next year!

Thank you,
DC Open Ballcrew Leadership"""


def _recipients(year):
    """Unique email addresses for people with a recorded participation that year."""
    rows = (
        SeasonParticipation.objects.filter(
            year=year,
            source=SeasonParticipation.SOURCE_CHECKIN,
            ballkid__user__isnull=False,
        )
        .exclude(ballkid__user__email="")
        .exclude(ballkid__user__groups__name="ticketing")
        .select_related("ballkid", "ballkid__user")
        .order_by("ballkid__last_name", "ballkid__first_name", "ballkid_id")
    )
    result = []
    seen = set()
    for participation in rows:
        person = participation.ballkid
        email = (person.user.email or "").strip()
        key = email.casefold()
        if not email or key in seen:
            continue
        seen.add(key)
        result.append({
            "name": person.get_name(),
            "email": email,
        })
    return result


def _get_email(year):
    tournament = Tournament.objects.filter(year=year).first()
    if tournament is None:
        return None
    email, _ = PostTournamentEmail.objects.get_or_create(
        tournament=tournament,
        defaults={
            "subject": DEFAULT_SUBJECT.format(year=year),
            "body": DEFAULT_BODY.format(year=year),
        },
    )
    return email




DEFAULT_CHECKLIST = [
    ("thank_you_email", "communication", "Prepare and send the ballcrew thank-you email", "Review the recipient list and send the tournament thank-you.", 10),
    ("captain_feedback", "communication", "Review and send final captain feedback", "Send only feedback entries not already delivered to each captain.", 20),
    ("evaluations_complete", "records", "Confirm evaluations and captain feedback are complete", "Review outstanding evaluation and feedback records.", 10),
    ("participation_records", "records", "Verify check-in and returning-veteran records", "Confirm the tournament's participation history is complete.", 20),
    ("archive_records", "archive", "Archive tournament records", "Archive the season's records when closeout is complete.", 10),
    ("export_records", "archive", "Export records if needed", "Download a copy of tournament records when required.", 20),
]


def _checklist(tournament):
    rows = []
    for key, category, title, description, sort_order in DEFAULT_CHECKLIST:
        item, _ = PostTournamentChecklistItem.objects.get_or_create(
            tournament=tournament, key=key,
            defaults={"category": category, "title": title, "description": description, "sort_order": sort_order},
        )
        rows.append(item)
    rows.extend(tournament.post_tourney_checklist.exclude(key__in=[row[0] for row in DEFAULT_CHECKLIST]))
    return [{
        "id": item.id, "key": item.key, "category": item.category,
        "title": item.title, "description": item.description,
        "is_custom": item.is_custom, "is_complete": item.is_complete,
        "notes": item.notes, "completed_at": item.completed_at.isoformat() if item.completed_at else None,
        "completed_by": item.completed_by.get_full_name() or item.completed_by.username if item.completed_by else None,
    } for item in rows]


def _activity_rollup(year):
    """Compact audit-log signals for the chairpeople's post-tourney review."""
    start = datetime(year, 1, 1, tzinfo=dt_timezone.utc)
    end = datetime(year + 1, 1, 1, tzinfo=dt_timezone.utc)
    qs = ActionLog.objects.filter(created_at__gte=start, created_at__lt=end)
    notable = qs.filter(action__in=[
        "rating.delete", "rating.exclude", "rating.unexclude",
        "team.move", "team.unassign", "ballkid.archive",
        "ticket.round_delete", "ticket.round_live", "ticket.round_unlive",
    ])
    rows = list(notable.order_by("-created_at").values(
        "created_at", "action", "category", "target_name", "detail"
    )[:100])
    for row in rows:
        row["created_at"] = row["created_at"].isoformat()
    counts = {}
    for row in notable.values("action").annotate(total=Count("id")):
        counts[row["action"]] = row["total"]
    return {"year": year, "total_notable_events": notable.count(), "counts": counts, "events": rows}


def _payload(email):
    recipients = _recipients(email.tournament.year)
    return {
        "year": email.tournament.year,
        "subject": email.subject,
        "body": email.body,
        "recipient_count": len(recipients),
        "recipients": recipients,
        "sent_at": email.sent_at.isoformat() if email.sent_at else None,
        "sent_by": email.sent_by.get_full_name() or email.sent_by.username if email.sent_by else None,
        "sent_recipient_count": email.recipient_count,
        "is_sent": email.sent_at is not None,
        "checklist": _checklist(email.tournament),
        "captain_feedback": post_tourney_feedback_status(email.tournament.year),
        "activity_rollup": _activity_rollup(email.tournament.year),
        "available_years": list(
            Tournament.objects.order_by("-year").values_list("year", flat=True)
        ),
    }


def _send_email(email, user):
    """Send one BCC message; the recipient list is never exposed to other recipients."""
    with transaction.atomic():
        locked = PostTournamentEmail.objects.select_for_update().select_related(
            "tournament"
        ).get(pk=email.pk)
        if locked.sent_at:
            raise ValueError("The thank-you email for this tournament has already been sent.")

        recipients = _recipients(locked.tournament.year)
        addresses = [row["email"] for row in recipients]
        if not addresses:
            raise ValueError("There are no eligible ballcrew members with an email address.")
        if not (locked.subject or "").strip() or not (locked.body or "").strip():
            raise ValueError("Add an email subject and message before sending.")

        from_email = (
            getattr(settings, "DEFAULT_FROM_EMAIL", "")
            or getattr(settings, "EMAIL_HOST_USER", "")
        )
        if not from_email:
            raise ValueError("The outgoing email address is not configured.")

        plain = locked.body.strip()
        html_body = "<div style=\"font-family:Arial,sans-serif;line-height:1.6;white-space:pre-wrap\">" + html.escape(plain) + "</div>"
        message = EmailMultiAlternatives(
            subject=locked.subject.strip(),
            body=plain,
            from_email=from_email,
            to=[from_email],
            bcc=addresses,
        )
        message.attach_alternative(html_body, "text/html")
        sent = message.send(fail_silently=False)
        if not sent:
            raise RuntimeError("The email provider did not accept the message.")

        locked.sent_at = timezone.now()
        locked.sent_by = user
        locked.recipient_count = len(addresses)
        locked.save(update_fields=["sent_at", "sent_by", "recipient_count", "updated_at"])
        return locked


class PostTourneyView(APIView):
    permission_classes = [IsAuthenticated, IsChairperson]

    def get(self, request, format=None):
        raw_year = request.query_params.get("year")
        if raw_year:
            try:
                year = int(raw_year)
            except (TypeError, ValueError):
                return Response({"detail": "year must be a four-digit year."}, status=400)
        else:
            year = Tournament.objects.order_by("-year").values_list("year", flat=True).first()

        if year is None:
            return Response({"detail": "No tournament years are configured yet."}, status=404)
        email = _get_email(year)
        if email is None:
            return Response({"detail": "That tournament year was not found."}, status=404)
        return Response(_payload(email))

    def post(self, request, format=None):
        try:
            year = int(request.data.get("year"))
        except (TypeError, ValueError):
            return Response({"detail": "year must be a four-digit year."}, status=400)

        email = _get_email(year)
        if email is None:
            return Response({"detail": "That tournament year was not found."}, status=404)
        action = request.data.get("action")
        if action in ("save", "send") and email.sent_at:
            return Response({"detail": "This tournament's thank-you email has already been sent."}, status=409)

        if action == "checklist_update":
            item = PostTournamentChecklistItem.objects.filter(
                tournament=email.tournament, pk=request.data.get("item_id")
            ).first()
            if item is None:
                return Response({"detail": "Checklist item not found."}, status=404)
            if "is_complete" in request.data:
                item.is_complete = bool(request.data.get("is_complete"))
                item.completed_at = timezone.now() if item.is_complete else None
                item.completed_by = request.user if item.is_complete else None
            if "notes" in request.data:
                item.notes = str(request.data.get("notes") or "")[:10000]
            item.save()
            return Response(_payload(email))

        if action == "checklist_add":
            title = str(request.data.get("title") or "").strip()
            if not title:
                return Response({"detail": "A task title is required."}, status=400)
            if len(title) > 200:
                return Response({"detail": "Task titles must be 200 characters or fewer."}, status=400)
            item = PostTournamentChecklistItem.objects.create(
                tournament=email.tournament,
                key=f"custom_{timezone.now().timestamp()}",
                category=request.data.get("category") if request.data.get("category") in dict(PostTournamentChecklistItem.CATEGORY_CHOICES) else "records",
                title=title, description=str(request.data.get("description") or "")[:500],
                is_custom=True, sort_order=100,
            )
            return Response(_payload(email), status=201)

        if action == "captain_feedback_send":
            if feedback_send_in_progress():
                return Response({"detail": "A captain feedback email is already being sent. Try again shortly."}, status=409)
            if request.data.get("confirm_send") is not True:
                return Response({"detail": "Confirm the captain feedback recipients before sending."}, status=400)
            captain_ids = request.data.get("captain_ids")
            if captain_ids is not None and not isinstance(captain_ids, list):
                return Response({"detail": "captain_ids must be a list."}, status=400)
            status_data = post_tourney_feedback_status(year)
            ready_ids = {row["captain"] for row in status_data["rows"] if row["status"] == "ready"}
            selected = list(ready_ids if captain_ids is None else (ready_ids & set(captain_ids)))
            if not selected:
                return Response({"detail": "There is no new feedback ready to send."}, status=409)
            send_post_tourney_feedback_async(year, selected)
            return Response({"queued": len(selected), "captain_ids": selected}, status=202)

        if action == "save":
            subject = str(request.data.get("subject") or "").strip()
            body = str(request.data.get("body") or "").strip()
            if not subject:
                return Response({"detail": "The email subject is required."}, status=400)
            if len(subject) > 250:
                return Response({"detail": "The email subject must be 250 characters or fewer."}, status=400)
            if not body:
                return Response({"detail": "The email message cannot be blank."}, status=400)
            if len(body) > 30000:
                return Response({"detail": "The email message must be 30,000 characters or fewer."}, status=400)
            email.subject = subject
            email.body = body
            email.save(update_fields=["subject", "body", "updated_at"])
            return Response(_payload(email))

        if action == "send":
            if request.data.get("confirm_send") is not True:
                return Response({"detail": "Confirm the recipient list before sending."}, status=400)
            try:
                sent_email = _send_email(email, request.user)
            except ValueError as exc:
                return Response({"detail": str(exc)}, status=409)
            except Exception:
                logger.exception("Post-Tourney email send failed for %s", year)
                return Response({"detail": "The email could not be sent. The draft remains available; check the mail configuration and try again."}, status=502)
            return Response(_payload(sent_email))

        return Response({"detail": "Unknown Post-Tourney action."}, status=400)
