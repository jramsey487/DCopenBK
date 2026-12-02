from datetime import timedelta
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.application import BallcrewApplication
from api.models.ballkid import Ballkid
from api.models.enums import DAY_OF_WEEK
from api.models.schedule import Tournament
from api.models.wed_thu_roster import WedThuRoster
from api.permissions import IsChairperson
from api.utils.utils import get_current_year


DAY_CAPACITY = 60
AVAILABILITY_VALUES = {value for value, _ in WedThuRoster.AVAILABILITY_CHOICES}
ASSIGNMENT_VALUES = {value for value, _ in WedThuRoster.ASSIGNMENT_CHOICES}
LAST_DAY_VALUES = {value for value, _ in DAY_OF_WEEK.choices}
DAY_INDEX = {
    "Monday": 0, "Tuesday": 1, "Wednesday": 2, "Thursday": 3,
    "Friday": 4, "Saturday": 5, "Sunday": 6, "End": 7,
}


def _application_preference(ballkid_id):
    application = (
        BallcrewApplication.objects.filter(promoted_ballkid_id=ballkid_id)
        .order_by("-submitted_at", "-pk")
        .first()
    )
    if not application:
        return "unavailable"
    choice = getattr(application, "veteran_wed_thu_choice", "") or ""
    return choice if choice in {"wed", "thu", "both"} else "unavailable"


def _roster_year():
    tournament, _, _ = _tournament_and_deadline()
    return tournament.year if tournament else get_current_year()


def _ensure_roster(ballkid):
    """Create initial roster state once per tournament; never overwrite edits."""
    year = _roster_year()
    roster = WedThuRoster.objects.filter(ballkid=ballkid, year=year).first()
    if roster:
        return roster
    preference = _application_preference(ballkid.pk)
    roster, _ = WedThuRoster.objects.get_or_create(
        ballkid=ballkid,
        year=year,
        defaults={
            "availability": preference,
            "assignment": preference if preference in {"wed", "thu", "both"} else "unassigned",
        },
    )
    return roster


def _day_conflicts(roster, last_day):
    conflicts = []
    assignment_days = (
        {"wed", "thu"} if roster.assignment == "both"
        else {roster.assignment} if roster.assignment in {"wed", "thu"}
        else set()
    )
    available_days = (
        {"wed", "thu"} if roster.availability == "both"
        else {roster.availability} if roster.availability in {"wed", "thu"}
        else set()
    )
    for day in sorted(assignment_days):
        if day not in available_days:
            day_label = "Wednesday" if day == "wed" else "Thursday"
            conflicts.append(f"Assigned {day_label} but volunteer availability does not include it.")
    if last_day and last_day in DAY_INDEX and last_day != "End":
        last_index = DAY_INDEX[last_day]
        if "wed" in assignment_days and last_index < DAY_INDEX["Wednesday"]:
            conflicts.append("Wednesday assignment is after the volunteer's last day.")
        if "thu" in assignment_days and last_index < DAY_INDEX["Thursday"]:
            conflicts.append("Thursday assignment is after the volunteer's last day.")
    return conflicts


def _tournament_and_deadline():
    today = timezone.localdate()
    tournament = (
        Tournament.objects.filter(start_date__gte=today).order_by("start_date", "year").first()
        or Tournament.objects.filter(year=get_current_year()).first()
        or Tournament.objects.order_by("-year").first()
    )
    if not tournament or not tournament.start_date:
        return tournament, None, None
    deadline = tournament.start_date - timedelta(days=tournament.start_date.weekday())
    zone = ZoneInfo(tournament.timezone or "America/New_York")
    local_today = timezone.now().astimezone(zone).date()
    return tournament, deadline, local_today


def _availability_payload(ballkid, roster, deadline_info=None):
    tournament, deadline, local_today = deadline_info or _tournament_and_deadline()
    return {
        "ballkid_id": ballkid.pk,
        "availability": roster.availability,
        "assignment": roster.assignment,
        "last_day": ballkid.last_day or "",
        "can_edit_availability": deadline is None or local_today <= deadline,
        "availability_deadline": deadline.isoformat() if deadline else None,
        "availability_locked": deadline is not None and local_today > deadline,
    }


class WedThuRosterView(APIView):
    """Chairperson roster management and counts for the Cut Page."""

    permission_classes = [IsChairperson]

    def get(self, request):
        ballkids = list(
            Ballkid.objects.filter(
                is_active=True, is_cut=False, is_chairperson=False
            ).order_by("last_name", "first_name", "pk")
        )
        year = _roster_year()
        existing = set(
            WedThuRoster.objects.filter(ballkid_id__in=[b.pk for b in ballkids], year=year)
            .values_list("ballkid_id", flat=True)
        )
        apps = {
            app.promoted_ballkid_id: app.veteran_wed_thu_choice
            for app in BallcrewApplication.objects.filter(
                promoted_ballkid_id__in=[b.pk for b in ballkids]
            ).order_by("submitted_at", "pk")
        }
        missing = []
        for ballkid in ballkids:
            if ballkid.pk in existing:
                continue
            pref = apps.get(ballkid.pk, "")
            pref = pref if pref in {"wed", "thu", "both"} else "unavailable"
            missing.append(WedThuRoster(
                ballkid=ballkid,
                year=year,
                availability=pref,
                assignment=pref if pref in {"wed", "thu", "both"} else "unassigned",
            ))
        if missing:
            WedThuRoster.objects.bulk_create(missing, ignore_conflicts=True)

        roster_by_id = {
            item.ballkid_id: item
            for item in WedThuRoster.objects.filter(
                ballkid_id__in=[b.pk for b in ballkids], year=year
            )
        }
        rows = []
        deadline_info = _tournament_and_deadline()
        wed_count = thu_count = 0
        for ballkid in ballkids:
            roster = roster_by_id[ballkid.pk]
            if roster.assignment in {"wed", "both"}:
                wed_count += 1
            if roster.assignment in {"thu", "both"}:
                thu_count += 1
            rows.append({
                **_availability_payload(ballkid, roster, deadline_info),
                "name": f"{ballkid.first_name} {ballkid.last_name}".strip(),
                "conflicts": _day_conflicts(roster, ballkid.last_day),
            })
        return Response({
            "rows": rows,
            "counts": {
                "wednesday": wed_count,
                "thursday": thu_count,
                "unique": sum(1 for row in rows if row["assignment"] != "unassigned"),
                "both": sum(1 for row in rows if row["assignment"] == "both"),
                "wednesday_only": sum(1 for row in rows if row["assignment"] == "wed"),
                "thursday_only": sum(1 for row in rows if row["assignment"] == "thu"),
                "unassigned": sum(1 for row in rows if row["assignment"] == "unassigned"),
                "capacity_per_day": DAY_CAPACITY,
                "wednesday_remaining": DAY_CAPACITY - wed_count,
                "thursday_remaining": DAY_CAPACITY - thu_count,
            },
        })

    @transaction.atomic
    def patch(self, request, pk):
        ballkid = Ballkid.objects.select_for_update().filter(pk=pk).first()
        if not ballkid:
            return Response(status=status.HTTP_404_NOT_FOUND)
        if ballkid.is_cut or not ballkid.is_active or ballkid.is_chairperson:
            return Response(
                {"detail": "Cut or inactive ballcrew cannot be assigned to this roster."},
                status=status.HTTP_409_CONFLICT,
            )
        roster = _ensure_roster(ballkid)
        changed = []
        if "availability" in request.data:
            availability = request.data.get("availability")
            if availability not in AVAILABILITY_VALUES:
                return Response({"availability": "Invalid availability."}, status=status.HTTP_400_BAD_REQUEST)
            roster.availability = availability
            changed.append("availability")
        if "assignment" in request.data:
            assignment = request.data.get("assignment")
            if assignment not in ASSIGNMENT_VALUES:
                return Response({"assignment": "Invalid assignment."}, status=status.HTTP_400_BAD_REQUEST)
            roster.assignment = assignment
            changed.append("assignment")
        if "last_day" in request.data:
            last_day = request.data.get("last_day") or ""
            if last_day not in LAST_DAY_VALUES and last_day != "":
                return Response({"last_day": "Invalid last day."}, status=status.HTTP_400_BAD_REQUEST)
            ballkid.last_day = last_day or None
            ballkid.save(update_fields=["last_day"])
        if changed:
            roster.save(update_fields=changed + ["updated_at"])
        return Response({
            **_availability_payload(ballkid, roster),
            "name": f"{ballkid.first_name} {ballkid.last_name}".strip(),
            "conflicts": _day_conflicts(roster, ballkid.last_day),
        })


class MyWedThuAvailabilityView(APIView):
    permission_classes = [IsAuthenticated]

    def _my_ballkid(self, request):
        return Ballkid.objects.filter(user=request.user, is_active=True).first()

    def get(self, request):
        ballkid = self._my_ballkid(request)
        if not ballkid:
            return Response({"detail": "No active ballcrew profile is linked."}, status=status.HTTP_404_NOT_FOUND)
        roster = _ensure_roster(ballkid)
        return Response(_availability_payload(ballkid, roster))

    @transaction.atomic
    def patch(self, request):
        ballkid = self._my_ballkid(request)
        if not ballkid:
            return Response({"detail": "No active ballcrew profile is linked."}, status=status.HTTP_404_NOT_FOUND)
        roster = _ensure_roster(ballkid)
        availability_update_rejected = False
        if "availability" in request.data:
            availability = request.data.get("availability")
            if availability not in AVAILABILITY_VALUES:
                return Response({"availability": "Invalid availability."}, status=status.HTTP_400_BAD_REQUEST)
            tournament, deadline, local_today = _tournament_and_deadline()
            if deadline is not None and local_today > deadline:
                if "last_day" not in request.data:
                    return Response(
                        {"detail": "Wednesday/Thursday availability is locked. Please contact a chairperson to request a change."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                availability_update_rejected = True
            else:
                roster.availability = availability
                roster.save(update_fields=["availability", "updated_at"])
        if "last_day" in request.data:
            last_day = request.data.get("last_day") or ""
            if last_day not in LAST_DAY_VALUES and last_day != "":
                return Response({"last_day": "Invalid last day."}, status=status.HTTP_400_BAD_REQUEST)
            ballkid.last_day = last_day or None
            ballkid.save(update_fields=["last_day"])
        payload = _availability_payload(ballkid, roster)
        if availability_update_rejected:
            payload["availability_update_rejected"] = True
        return Response(payload)
