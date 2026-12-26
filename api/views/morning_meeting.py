"""Chairperson Morning Meeting: previous-evening email checklist and daily MVP."""
import hashlib
import re
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.daily_briefing import DailyCrewBriefing
from api.models.enums import RATING_STATUS
from api.models.rating import Rating
from api.permissions import IsChairperson
from api.utils.daily_crew_briefing import tournament_for_date

MINIMUM_MVP_REVIEWS = 2
GREAT_DAY_THRESHOLD = 4.5


def _clean_email_line(line):
    line = re.sub(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)", "", line.strip())
    line = re.sub(r"^#{1,6}\s*", "", line)
    line = line.replace("**", "").replace("__", "").replace("~~", "")
    line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)
    return re.sub(r"\s+", " ", line).strip()


def _email_checklist_items(body):
    """Create check-off reminders from the email that was actually sent."""
    items = []
    paragraphs = re.split(r"\n\s*\n", (body or "").replace("\r\n", "\n"))
    for paragraph in paragraphs:
        lines = [line.strip() for line in paragraph.splitlines() if line.strip()]
        if not lines or any("first name | last name" in line.lower() for line in lines):
            continue
        cleaned = [_clean_email_line(line) for line in lines]
        cleaned = [line for line in cleaned if line]
        if cleaned and re.match(r"^(good evening|good morning|hello|hi|hey)\b", cleaned[0], re.I):
            cleaned = cleaned[1:]
        if not cleaned:
            continue
        bullets = [
            _clean_email_line(line)
            for line in lines
            if re.match(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)", line)
        ]
        if bullets:
            heading = cleaned[0] if len(cleaned) > len(bullets) else ""
            for bullet in bullets:
                text = f"{heading}: {bullet}" if heading and heading.casefold() not in bullet.casefold() else bullet
                if text and text not in items:
                    items.append(text)
        else:
            text = " ".join(cleaned)
            if text and text not in items:
                items.append(text)
    return [{"id": index, "text": text, "checked": False} for index, text in enumerate(items)]


def _sync_checklist(briefing):
    body = (briefing.final_body or "").strip()
    source_hash = hashlib.sha256(body.encode("utf-8")).hexdigest()
    if source_hash != briefing.morning_meeting_source_hash:
        briefing.morning_meeting_items = _email_checklist_items(body)
        briefing.morning_meeting_source_hash = source_hash
        briefing.save(update_fields=["morning_meeting_items", "morning_meeting_source_hash", "updated_at"])
    return briefing.morning_meeting_items


def _daily_mvp(day):
    """Pick a standout day using completed ratings from distinct reviewers."""
    ratings = (
        Rating.objects.filter(date=day, status=RATING_STATUS.COMPLETE)
        .select_related("ratee", "rater")
        .order_by("ratee_id", "rater_id", "-created_at", "-id")
    )
    grouped = defaultdict(dict)
    for rating in ratings:
        grouped[rating.ratee_id].setdefault(rating.rater_id, rating)

    candidates = []
    for reviewer_ratings in grouped.values():
        unique_ratings = list(reviewer_ratings.values())
        if len(unique_ratings) < MINIMUM_MVP_REVIEWS:
            continue
        average = sum(float(row.rating) for row in unique_ratings) / len(unique_ratings)
        if average < GREAT_DAY_THRESHOLD:
            continue
        notes = [
            row.comments.strip()
            for row in unique_ratings
            if row.rating >= GREAT_DAY_THRESHOLD and row.comments.strip()
        ]
        # Recognition should be explainable from the actual written feedback.
        if not notes:
            continue
        ballkid = unique_ratings[0].ratee
        candidates.append({
            "ballkid_id": ballkid.id,
            "name": ballkid.get_name(),
            "average_rating": round(average, 2),
            "review_count": len(unique_ratings),
            "notes": notes[:5],
        })
    if not candidates:
        return None
    candidates.sort(key=lambda row: (
        -row["average_rating"], -row["review_count"], -len(row["notes"]), row["name"].casefold()
    ))
    return candidates[0]


class MorningMeetingView(APIView):
    permission_classes = [IsAuthenticated, IsChairperson]

    def get(self, request, format=None):
        source_date = timezone.localdate() - timedelta(days=1)
        tournament = tournament_for_date(source_date)
        briefing = None
        if tournament:
            briefing = DailyCrewBriefing.objects.filter(
                tournament=tournament, briefing_date=source_date
            ).first()
        email_sent = bool(
            briefing and briefing.sent_at
            and briefing.status == DailyCrewBriefing.Status.SENT
        )
        items = _sync_checklist(briefing) if email_sent else []
        return Response({
            "meeting_date": timezone.localdate().isoformat(),
            "source_date": source_date.isoformat(),
            "email_sent": email_sent,
            "email_status": briefing.status if briefing else None,
            "checklist": items,
            "mvp": _daily_mvp(source_date),
            "minimum_mvp_reviews": MINIMUM_MVP_REVIEWS,
            "great_day_threshold": GREAT_DAY_THRESHOLD,
        })

    def post(self, request, format=None):
        if request.data.get("action") != "toggle_checklist_item":
            return Response({"detail": "Unknown morning meeting action."}, status=400)
        try:
            item_id = int(request.data.get("item_id"))
        except (TypeError, ValueError):
            return Response({"detail": "A valid checklist item is required."}, status=400)
        checked = request.data.get("checked")
        if not isinstance(checked, bool):
            return Response({"detail": "checked must be true or false."}, status=400)

        source_date = timezone.localdate() - timedelta(days=1)
        tournament = tournament_for_date(source_date)
        if not tournament:
            return Response({"detail": "No tournament is configured for yesterday."}, status=404)
        briefing = DailyCrewBriefing.objects.filter(
            tournament=tournament, briefing_date=source_date,
            status=DailyCrewBriefing.Status.SENT, sent_at__isnull=False,
        ).first()
        if not briefing:
            return Response({"detail": "There is no sent nightly email to review yet."}, status=404)
        items = _sync_checklist(briefing)
        if item_id < 0 or item_id >= len(items) or items[item_id].get("id") != item_id:
            return Response({"detail": "Checklist item not found."}, status=404)
        items[item_id]["checked"] = checked
        briefing.morning_meeting_items = items
        briefing.save(update_fields=["morning_meeting_items", "updated_at"])
        return Response({"checklist": items})
