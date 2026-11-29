"""API endpoints for the leadership-only Daily Crew Briefing workspace."""
import logging

from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.ballkid import Ballkid
from api.models.daily_briefing import DailyCrewBriefing, BriefingContribution, BriefingEmailDelivery
from api.models.schedule import Tournament
from api.permissions import is_chairperson_or_superuser
from api.utils.daily_crew_briefing import (
    current_tournament,
    tournament_for_date,
    get_or_create_briefing,
    generate_improvement_themes,
    recipient_addresses,
    send_approved_briefing,
)

logger = logging.getLogger("api.daily_briefing")


def _my_ballkid(user):
    if not user or not user.is_authenticated:
        return None
    return Ballkid.objects.filter(user=user, is_active=True).order_by("id").first()


def _is_leader(user):
    if is_chairperson_or_superuser(user):
        return True
    if not user or not user.is_authenticated:
        return False
    me = _my_ballkid(user)
    return bool(
        (me and (me.is_captain or me.is_chairperson))
        or user.groups.filter(name__in=["captain", "chairperson"]).exists()
    )


class IsBriefingLeader(BasePermission):
    def has_permission(self, request, view):
        return _is_leader(request.user)


def _briefing_payload(briefing, include_delivery=True, include_chair_content=True):
    deliveries = briefing.deliveries.all()
    counts = {choice[0]: 0 for choice in BriefingDeliveryChoices}
    for row in deliveries.values_list("status", flat=True):
        counts[row] = counts.get(row, 0) + 1
    contributions = [
        {
            "id": item.id,
            "content": item.content,
            "is_included": item.is_included,
            "created_at": item.created_at.isoformat(),
            "author": item.author.get_name() if item.author else None,
        }
        for item in briefing.contributions.select_related("author")
    ]
    data = {
        "id": briefing.id,
        "date": briefing.briefing_date.isoformat(),
        "status": briefing.status,
        "ai_generated_at": briefing.ai_generated_at.isoformat() if briefing.ai_generated_at else None,
        "approved_at": briefing.approved_at.isoformat() if briefing.approved_at else None,
        "sent_at": briefing.sent_at.isoformat() if briefing.sent_at else None,
        "contributions": contributions,
        "recipient_count": len(recipient_addresses()),
        "delivery_counts": counts,
        "ai_enabled": briefing.tournament.daily_briefing_ai_enabled,
    }
    if include_chair_content:
        data.update({
            "leadership_notes": briefing.leadership_notes,
            "improvement_themes": briefing.improvement_themes,
            "final_body": briefing.final_body,
        })
    if include_delivery:
        data["deliveries"] = [
            {
                "email": item.recipient_email,
                "status": item.status,
                "attempt_count": item.attempt_count,
                "last_error": item.last_error,
                "sent_at": item.sent_at.isoformat() if item.sent_at else None,
            }
            for item in deliveries.order_by("recipient_email")
        ]
    return data


BriefingDeliveryChoices = tuple(BriefingEmailDelivery.Status.choices)


class DailyCrewBriefingView(APIView):
    permission_classes = [IsAuthenticated, IsBriefingLeader]

    def get(self, request, format=None):
        raw_date = request.query_params.get("date") or timezone.localdate().isoformat()
        try:
            day = timezone.datetime.strptime(raw_date, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return Response({"detail": "date must be YYYY-MM-DD."}, status=400)
        tournament = tournament_for_date(day)
        if tournament is None:
            return Response({"detail": "No tournament is configured for this date."}, status=404)
        briefing = get_or_create_briefing(day, tournament)
        chair = is_chairperson_or_superuser(request.user)
        return Response(_briefing_payload(briefing, include_delivery=chair, include_chair_content=chair))

    def post(self, request, format=None):
        raw_date = request.data.get("date") or timezone.localdate().isoformat()
        try:
            day = timezone.datetime.strptime(raw_date, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            return Response({"detail": "date must be YYYY-MM-DD."}, status=400)
        tournament = tournament_for_date(day)
        if tournament is None:
            return Response({"detail": "No tournament is configured for this date."}, status=404)
        briefing = get_or_create_briefing(day, tournament)

        action = request.data.get("action")
        chair = is_chairperson_or_superuser(request.user)

        if action == "add_contribution":
            if briefing.status == DailyCrewBriefing.Status.SENT:
                return Response({"detail": "A sent briefing cannot be changed."}, status=409)
            content = str(request.data.get("content") or "").strip()
            if not content:
                return Response({"detail": "Enter a note first."}, status=400)
            if len(content) > 8000:
                return Response({"detail": "Notes must be 8,000 characters or fewer."}, status=400)
            BriefingContribution.objects.create(
                briefing=briefing,
                author=_my_ballkid(request.user),
                content=content,
            )
            if briefing.status != DailyCrewBriefing.Status.SENT:
                briefing.status = DailyCrewBriefing.Status.COLLECTING
                briefing.approved_at = None
                briefing.approved_by = None
                briefing.save(update_fields=["status", "approved_at", "approved_by", "updated_at"])
            return Response(_briefing_payload(briefing, include_delivery=chair, include_chair_content=chair), status=201)

        if action == "save_notes":
            if not chair:
                return Response({"detail": "Only chairpeople can edit the central notes."}, status=403)
            notes = str(request.data.get("leadership_notes") or "").strip()
            if len(notes) > 20000:
                return Response({"detail": "Leadership notes must be 20,000 characters or fewer."}, status=400)
            if briefing.status == DailyCrewBriefing.Status.SENT:
                return Response({"detail": "A sent briefing cannot be changed."}, status=409)
            briefing.leadership_notes = notes
            briefing.improvement_themes = ""
            briefing.ai_generated_at = None
            briefing.final_body = ""
            briefing.status = DailyCrewBriefing.Status.COLLECTING
            briefing.approved_at = None
            briefing.approved_by = None
            briefing.save(update_fields=["leadership_notes", "improvement_themes", "ai_generated_at", "final_body", "status", "approved_at", "approved_by", "updated_at"])
            return Response(_briefing_payload(briefing, include_delivery=chair, include_chair_content=chair))

        if action == "toggle_contribution":
            if briefing.status == DailyCrewBriefing.Status.SENT:
                return Response({"detail": "A sent briefing cannot be changed."}, status=409)
            contribution_id = request.data.get("contribution_id")
            contribution = briefing.contributions.filter(pk=contribution_id).first()
            if not contribution:
                return Response({"detail": "Contribution not found."}, status=404)
            if not chair and contribution.author_id != getattr(_my_ballkid(request.user), "id", None):
                return Response({"detail": "You can only change your own contribution."}, status=403)
            contribution.is_included = bool(request.data.get("is_included"))
            contribution.save(update_fields=["is_included", "updated_at"])
            briefing.status = DailyCrewBriefing.Status.COLLECTING
            briefing.approved_at = None
            briefing.approved_by = None
            briefing.save(update_fields=["status", "approved_at", "approved_by", "updated_at"])
            return Response(_briefing_payload(briefing, include_delivery=chair, include_chair_content=chair))

        if action == "set_ai_enabled":
            if not chair:
                return Response({"detail": "Only chairpeople can change AI settings."}, status=403)
            tournament.daily_briefing_ai_enabled = bool(request.data.get("enabled"))
            tournament.save(update_fields=["daily_briefing_ai_enabled"])
            return Response(_briefing_payload(briefing, include_delivery=False, include_chair_content=chair))

        if action == "generate_ai":
            if not chair:
                return Response({"detail": "Only chairpeople can generate the AI draft."}, status=403)
            if not tournament.daily_briefing_ai_enabled:
                return Response({"detail": "Gemini AI is disabled in Tournament Settings."}, status=409)
            if briefing.status == DailyCrewBriefing.Status.SENT:
                return Response({"detail": "A sent briefing cannot be regenerated."}, status=409)
            try:
                themes = generate_improvement_themes(briefing)
            except (RuntimeError, ValueError) as exc:
                return Response({"detail": str(exc)}, status=400)
            except Exception:
                logger.exception("Gemini generation failed for briefing %s", briefing.pk)
                return Response({"detail": "Gemini could not generate themes. You can still write the briefing manually."}, status=502)
            previous_themes = (briefing.improvement_themes or "").strip()
            briefing.ai_generated_at = timezone.now()

            # Keep the generated themes in the actual email draft, not only in
            # the separate preview. On regeneration, replace the exact prior
            # generated section while preserving any surrounding hand-edited text.
            theme_section = (
                "Areas to work on\\n" + themes.strip()
                if themes.strip()
                else ""
            )
            previous_section = (
                "Areas to work on\\n" + previous_themes
                if previous_themes
                else ""
            )
            draft = (briefing.final_body or "").strip()
            if previous_section and previous_section in draft:
                draft = draft.replace(previous_section, theme_section, 1).strip()
            elif theme_section and theme_section not in draft:
                draft = "\\n\\n".join(part for part in [draft, theme_section] if part)

            # For a brand-new draft, include leadership notes ahead of themes.
            if not draft and briefing.leadership_notes.strip():
                draft = briefing.leadership_notes.strip()
                if theme_section:
                    draft = "\\n\\n".join([draft, theme_section])
            briefing.final_body = draft
            briefing.improvement_themes = themes
            briefing.status = DailyCrewBriefing.Status.DRAFT
            briefing.approved_at = None
            briefing.approved_by = None
            briefing.save(update_fields=["improvement_themes", "ai_generated_at", "final_body", "status", "approved_at", "approved_by", "updated_at"])
            return Response(_briefing_payload(briefing, include_delivery=chair, include_chair_content=chair))

        if action == "save_final":
            if not chair:
                return Response({"detail": "Only chairpeople can edit the final email."}, status=403)
            if briefing.status == DailyCrewBriefing.Status.SENT:
                return Response({"detail": "A sent briefing cannot be changed."}, status=409)
            final_body = str(request.data.get("final_body") or "").strip()
            if len(final_body) > 30000:
                return Response({"detail": "The email draft must be 30,000 characters or fewer."}, status=400)
            briefing.final_body = final_body
            briefing.status = DailyCrewBriefing.Status.DRAFT
            briefing.approved_at = None
            briefing.approved_by = None
            briefing.save(update_fields=["final_body", "status", "approved_at", "approved_by", "updated_at"])
            return Response(_briefing_payload(briefing, include_delivery=chair, include_chair_content=chair))

        if action == "approve":
            if not chair:
                return Response({"detail": "Only chairpeople can approve the email."}, status=403)
            if not briefing.final_body.strip():
                return Response({"detail": "Save a final email body before approval."}, status=400)
            if briefing.status == DailyCrewBriefing.Status.SENT:
                return Response({"detail": "This briefing has already been sent."}, status=409)
            briefing.status = DailyCrewBriefing.Status.APPROVED
            briefing.approved_at = timezone.now()
            briefing.approved_by = request.user
            briefing.save(update_fields=["status", "approved_at", "approved_by", "updated_at"])
            return Response(_briefing_payload(briefing, include_delivery=chair, include_chair_content=chair))

        if action == "send":
            if not chair:
                return Response({"detail": "Only chairpeople can send the email."}, status=403)
            try:
                result = send_approved_briefing(briefing)
            except ValueError as exc:
                return Response({"detail": str(exc)}, status=400)
            briefing.refresh_from_db()
            return Response({"result": result, "briefing": _briefing_payload(briefing, include_delivery=chair, include_chair_content=chair)})

        return Response({"detail": "Unknown briefing action."}, status=400)
