"""Chairperson-only Post-Tourney thank-you email workflow."""
import html
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.ballkid import SeasonParticipation
from api.models.post_tourney import PostTournamentEmail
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
        if email.sent_at:
            return Response({"detail": "This tournament's thank-you email has already been sent."}, status=409)

        action = request.data.get("action")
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
