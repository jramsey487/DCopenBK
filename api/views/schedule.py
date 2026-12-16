from datetime import timedelta, datetime, date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.utils import timezone
from api.models.schedule import Schedule, Tournament
from rest_framework import generics, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated

from api.serializers import *
from api.permissions import *
from api.utils.consts import *
from api.utils.utils import get_current_year, refresh_ballkid_ages

import logging

from django.core.validators import validate_email
from django.core.exceptions import ValidationError

logger = logging.getLogger("api.schedule")


DEFAULT_TOURNAMENT_TIMEZONE = "America/New_York"


def parse_tournament_timezone(value):
    """Return a valid IANA timezone name, or None for invalid/blank input."""
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 64:
        return None
    name = value.strip()
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None
    return name


def parse_tournament_date(value):
    """Calendar date from `YYYY-MM-DD` or a legacy ISO datetime string."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raw = str(value).strip()
    if len(raw) >= 10 and raw[4] == "-" and raw[7] == "-":
        try:
            return date.fromisoformat(raw[:10])
        except ValueError:
            return None
    try:
        return datetime.strptime(raw, T_YEAR_MONTH_DAY_Z_FORMAT_STR).date()
    except ValueError:
        return None


def get_days_shifts(param):
    if param == "":
        target_date = timezone.localdate()
    else:
        target_date = datetime.strptime(param, SLASH_MONTH_DAY_YEAR_FORMAT_STR).date()
    start_hour = timezone.make_aware(
        datetime(year=target_date.year, month=target_date.month, day=target_date.day, hour=8)
    )
    end_hour = start_hour + timedelta(days=1)

    return Schedule.objects.filter(start__gte=start_hour, start__lt=end_hour)


class GetSchedule(generics.ListAPIView):
    serializer_class = ScheduleSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        param = self.request.query_params.get("date")
        shifts = get_days_shifts(param).order_by("start", "id")
        return shifts


class CreateSchedule(APIView):
    permission_classes = [IsChairperson]

    @transaction.atomic
    def post(self, request, format=None):
        start_hour = datetime.strptime(
            f"{request.data['date']} {request.data['start_hour']}",
            f"{SLASH_MONTH_DAY_YEAR_FORMAT_STR} {HOUR_COLON_MINUTE_FORMAT_STR}",
        )
        start_hour = timezone.make_aware(
            start_hour, timezone.get_current_timezone()
        )
        if get_days_shifts(request.data["date"]).exists():
            return Response(
                {"detail": "A schedule already exists for this date. Delete it before creating a new one."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        num_teams = request.data["num_teams"]
        num_hours = request.data["num_hours"]
        num_courts = request.data["num_courts"]
        courts = NUM_COURTS_TO_COURTS[num_courts]

        logger.info(
            f"[CreateSchedule] num_teams {num_teams}, num_hours {num_hours}, num_courts {num_courts} with courts {courts}"
        )

        team_index = 0
        for hour_index in range(num_hours):
            hour = start_hour + timedelta(hours=hour_index)
            for court in courts:
                shift = Schedule(
                    start=hour,
                    team=(team_index % num_teams) + 1,
                    court=court,
                )
                logger.info(f"[CreateSchedule] creating shift {shift}")
                shift.save()

                team_index += 1
            if team_index % num_teams == 0:
                courts = courts[-1:] + courts[:-1]

        return Response(
            {"Success": f"Created schedule starting at {start_hour}"},
            status=status.HTTP_200_OK,
        )


class DeleteSchedule(APIView):
    permission_classes = [IsChairperson]

    @transaction.atomic
    def delete(self, request, format=None):
        param = self.request.query_params.get("date")

        shifts = get_days_shifts(param).select_for_update().order_by("pk")
        locked_shifts = list(shifts)
        logger.info(
            f"[DeleteSchedule] for param {param}, deleting {len(shifts)} shifts {shifts}"
        )
        shifts.delete()

        return Response(
            {"Success": f"Deleted schedule for {param}"},
            status=status.HTTP_200_OK,
        )


class AddDeleteHour(APIView):
    permission_classes = [IsChairperson]

    @transaction.atomic
    def post(self, request, format=None):
        date = request.data["date"]
        shifts = list(
            get_days_shifts(date).select_for_update().order_by("pk")
        )
        courts = sorted({shift.court for shift in shifts})

        max_hour = max((shift.start for shift in shifts), default=None)
        if max_hour is None:
            return Response(
                {"detail": "No schedule exists for this date."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        next_hour = max_hour + timedelta(hours=1)

        logger.info(f"[AddHour] for date {date}, max_hour was {max_hour}")

        for court in courts:
            shift, created = Schedule.objects.get_or_create(
                start=next_hour,
                court=court,
            )
            logger.info(f"[AddHour] Created {created} shift {shift}")

        return Response(
            {"Success": f"Added hour at {next_hour}"}, status=status.HTTP_200_OK
        )

    @transaction.atomic
    def delete(self, request, format=None):
        date = request.data["date"]
        shifts = list(
            get_days_shifts(date).select_for_update().order_by("pk")
        )
        max_hour = max((shift.start for shift in shifts), default=None)
        if max_hour is None:
            return Response(
                {"detail": "No schedule exists for this date."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        logger.info(f"[DeleteHour] for date {date}, max_hour was {max_hour}")

        for shift in [shift for shift in shifts if shift.start == max_hour]:
            logger.info(f"[DeleteHour] deleting shift {shift}")
            shift.delete()

        return Response(
            {"Success": f"Deleted hour {max_hour}"}, status=status.HTTP_200_OK
        )


class AddCourt(APIView):
    permission_classes = [IsChairperson]

    @transaction.atomic
    def post(self, request, format=None):
        param = request.data["date"]
        shifts = list(
            get_days_shifts(param).select_for_update().order_by("pk")
        )
        starts = sorted({shift.start for shift in shifts})

        logger.info(f"[AddCourt] for date {param} with starts {starts}")

        for start in starts:
            shift, created = Schedule.objects.get_or_create(
                start=start,
                court="",
            )
            logger.info(f"[AddCourt] Created {created} shift {shift}")

        return Response({"Success": f"Added court"}, status=status.HTTP_200_OK)


class UpdateSchedule(APIView):
    permission_classes = [IsChairperson]

    @transaction.atomic
    def patch(self, request, format=None):
        try:
            hour = request.data["hour"]
            start = datetime.strptime(f"{hour}", T_YEAR_MONTH_DAY_FORMAT_STR)
            start = timezone.make_aware(start, timezone.get_current_timezone())

            court = request.data["court"].strip()
            raw_team = request.data["team"]
            team = 0 if raw_team in ("", None) else int(raw_team)

            shift = Schedule.objects.select_for_update().get(start=start, court=court)
            shift.team = team
            shift.save()

            logger.info(
                f"[UpdateSchedule] updated shift with start {start} and court {court} to team {team}"
            )

            return Response(
                {"Success": f"Updated team to {team} at {start} on {court}"},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            # Don't reference start/court/team here: any of them may not exist
            # yet if the failure happened while parsing the request.
            logger.warning(f"[UpdateSchedule] request {request.data}; error: {e}")

            return Response(
                {"Invalid schedule update": f"Error: {e}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

class UpdateCourtName(APIView):
    permission_classes = [IsChairperson]

    @transaction.atomic
    def patch(self, request, format=None):
        old_name = request.data["oldName"]
        new_name = request.data["newName"]

        shifts = get_days_shifts(request.data["date"])
        court_shifts = list(
            shifts.select_for_update().filter(court=old_name).order_by("pk")
        )

        if new_name == old_name:
            return Response(
                {"Success": f"Court name is already {old_name}"},
                status=status.HTTP_200_OK,
            )

        if new_name:
            target_starts = set(
                shifts.filter(court=new_name).values_list("start", flat=True)
            )
            conflicts = [shift.start for shift in court_shifts if shift.start in target_starts]
            if conflicts:
                return Response(
                    {
                        "detail": (
                            f"Cannot rename {old_name} to {new_name}: "
                            "that court already has a schedule entry at one or more of these times."
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

        for shift in court_shifts:
            if new_name == "":
                logger.info(f"[UpdateCourtName] deleting {shift} due to empty new name")
                shift.delete()

            else:
                logger.info(
                    f"[UpdateCourtName] updating shift {shift} to new court name {new_name}"
                )
                shift.court = new_name
                shift.save()

        note_date = (
            timezone.localdate()
            if request.data["date"] == ""
            else datetime.strptime(
                request.data["date"], SLASH_MONTH_DAY_YEAR_FORMAT_STR
            ).date()
        )
        notes = CourtNote.objects.filter(court=old_name, date=note_date)
        if new_name == "":
            deleted, _ = notes.delete()
            if deleted:
                logger.info(
                    f"[UpdateCourtName] deleted {deleted} court note(s) for {old_name} on {note_date}"
                )
        else:
            target_exists = CourtNote.objects.filter(
                court=new_name, date=note_date
            ).exists()
            if target_exists:
                deleted, _ = notes.delete()
                if deleted:
                    logger.info(
                        f"[UpdateCourtName] dropped {deleted} note(s) for {old_name}; {new_name} already had a note on {note_date}"
                    )
            else:
                updated = notes.update(court=new_name)
                if updated:
                    logger.info(
                        f"[UpdateCourtName] renamed {updated} court note(s) from {old_name} to {new_name} on {note_date}"
                    )

        return Response(
            {
                "Success": f"Updated court name {old_name} to {new_name} for {len(court_shifts)} shifts"
            },
            status=status.HTTP_200_OK,
        )


class CourtNotes(APIView):
    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [IsAuthenticated()]
        return [IsChairpersonOrCaptain()]

    def _may_edit_court_notes(self, user):
        """Any captain or chairperson may edit any court's note."""
        return is_chairperson_or_superuser(user) or user.groups.filter(name="captain").exists()

    def get(self, request, format=None):
        param = request.query_params.get("date", "")
        if param == "":
            note_date = timezone.localdate()
        else:
            note_date = datetime.strptime(
                param, SLASH_MONTH_DAY_YEAR_FORMAT_STR
            ).date()

        notes = CourtNote.objects.filter(date=note_date).order_by("court")
        return Response(CourtNoteSerializer(notes, many=True).data)

    def put(self, request, format=None):
        court = (request.data.get("court") or "").strip()
        message = (request.data.get("message") or "").strip()
        param = request.data.get("date", "")

        if not court:
            return Response(
                {"Error": "court is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if param == "":
            note_date = timezone.localdate()
        else:
            note_date = datetime.strptime(
                param, SLASH_MONTH_DAY_YEAR_FORMAT_STR
            ).date()

        if not self._may_edit_court_notes(request.user):
            return Response(
                {"Error": "Only captains and chairpersons can edit court notes"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if message == "":
            deleted, _ = CourtNote.objects.filter(
                court=court, date=note_date
            ).delete()
            logger.info(
                f"[CourtNotes] cleared note for {court} on {note_date} (deleted={deleted})"
            )
            return Response(
                {"court": court, "date": note_date.isoformat(), "message": ""},
                status=status.HTTP_200_OK,
            )

        note, created = CourtNote.objects.update_or_create(
            court=court,
            date=note_date,
            defaults={"message": message},
        )
        logger.info(
            f"[CourtNotes] {'created' if created else 'updated'} note for {court} on {note_date}"
        )
        return Response(
            CourtNoteSerializer(note).data, status=status.HTTP_200_OK
        )


class EndCourt(APIView):
    permission_classes = [IsChairperson]

    @transaction.atomic
    def patch(self, request, format=None):
        court = request.data["court"]
        now = timezone.now()

        locked_shifts = list(
            Schedule.objects.select_for_update()
            .filter(
                court=court,
                start__gt=now - timedelta(hours=1),
                start__lt=now + timedelta(hours=12),
            )
            .order_by("pk")
        )
        remaining_shifts = [shift for shift in locked_shifts if shift.start >= now]

        for shift in remaining_shifts:
            logger.info(f"[EndCourt] clearing team from shift {shift}")
            shift.team = 0
            shift.save()

        current_shifts = [shift for shift in locked_shifts if shift.start < now]
        for shift in current_shifts:
            logger.info(f"[EndCourt] setting end to {now} for shift {shift}")
            shift.end = now
            shift.save()

        return Response(
            {"Success": f"Ended court {court} at {now}"},
            status=status.HTTP_200_OK,
        )


class GetNextShifts(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, format=None):
        """
        Returns all current and future shifts for which a team is assigned.
        E.g. if it is currently 10:30am, then all shifts starting at or after
        10am are returned
        """
        threshold = timezone.now() - timedelta(hours=1)

        # The team cards only display each team's next assignment. Returning
        # every later shift repeats the same team many times without adding
        # information to these consumers. Keep the earliest upcoming shift
        # for each assigned team, then order those rows chronologically.
        earliest_shift_for_team = (
            Schedule.objects.filter(
                team=OuterRef("team"),
                start__gt=threshold,
            )
            .exclude(team=0)
            .order_by("start", "pk")
            .values("pk")[:1]
        )
        shifts = (
            Schedule.objects.exclude(team=0)
            .filter(start__gt=threshold)
            .filter(pk=Subquery(earliest_shift_for_team))
            .order_by("start", "pk")
        )

        return Response(ScheduleSerializer(shifts, many=True).data)


TRYOUT_DATE_FIELDS = ("tryout_date_1", "tryout_date_2")
TRYOUT_LOCATION_FIELDS = ("tryout_location_1", "tryout_location_2")


def parse_tryout_fields(data):
    """
    Pulls whichever tryout date/place fields are present in a request,
    validated and ready to set on a Tournament. Returns (values, error);
    error is a message string, or None if everything parsed. A blank or
    null date clears it, and fields missing from `data` are left alone.
    """
    values = {}
    for field in TRYOUT_DATE_FIELDS:
        if field in data:
            raw = data[field]
            if raw in (None, ""):
                values[field] = None
            else:
                parsed = parse_tournament_date(raw)
                if parsed is None:
                    return {}, f"{field} is not a valid date."
                values[field] = parsed
    for field in TRYOUT_LOCATION_FIELDS:
        if field in data:
            value = (data[field] or "").strip()
            if len(value) > 200:
                return {}, "Tryout places must be 200 characters or fewer."
            values[field] = value
    return values, None


class GetTournament(APIView):
    permission_classes = [IsChairpersonOrAuthenticatedReadOnly]

    def post(self, request, format=None):
        start = parse_tournament_date(
            request.data.get("start_date") or request.data.get("start")
        )
        end = parse_tournament_date(
            request.data.get("end_date") or request.data.get("end")
        )
        if start is None or end is None:
            return Response(
                {"detail": "Start and end dates are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if start >= end:
            return Response(
                {"detail": "Start date must be before end date."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        tryout_values, tryout_error = parse_tryout_fields(request.data)
        if tryout_error:
            return Response(
                {"detail": tryout_error}, status=status.HTTP_400_BAD_REQUEST
            )

        timezone_name = request.data.get("timezone", DEFAULT_TOURNAMENT_TIMEZONE)
        timezone_name = parse_tournament_timezone(timezone_name)
        if timezone_name is None:
            return Response(
                {"detail": "timezone must be a valid IANA timezone name (for example, America/New_York)."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Tournament year is the calendar year of its start date. The client
        # no longer supplies a separate year that can disagree with the dates.
        tournament_year = start.year
        tournament, _ = Tournament.objects.update_or_create(
            year=tournament_year,
            defaults={
                "start_date": start,
                "end_date": end,
                "timezone": timezone_name,
                **tryout_values,
            },
        )
        refresh_ballkid_ages(year=tournament_year)
        return Response(TournamentSerializer(tournament).data)

    def _settings_tournament(self):
        # Prefer the next upcoming tournament so dates can be configured well
        # ahead of the calendar year; fall back to the current-year record.
        today = timezone.localdate()
        tournament = (
            Tournament.objects.filter(start_date__gte=today)
            .order_by("start_date", "year")
            .first()
        )
        return tournament or Tournament.objects.filter(year=get_current_year()).first()

    def get(self, request, format=None):
        tournament = self._settings_tournament()
        logger.info(f"[GetTournament GET] tournament {tournament}")
        return Response(
            TournamentSerializer(tournament).data, status=status.HTTP_200_OK
        )

    def patch(self, request, format=None):
        current_year = get_current_year()
        tournament = self._settings_tournament()
        if tournament is None:
            tournament = Tournament.objects.create(year=current_year)
        previous_start = tournament.start_date
        previous_year = tournament.year

        # Validate tryout dates/places up front so a bad value is rejected
        # before any of the other updates below take effect.
        tryout_values, tryout_error = parse_tryout_fields(request.data)
        if tryout_error:
            return Response(
                {"detail": tryout_error}, status=status.HTTP_400_BAD_REQUEST
            )
        for field, value in tryout_values.items():
            setattr(tournament, field, value)

        for field, label in (
            ("operational_alert_email", "Operational alert email"),
            ("contact_email", "Ballcrew contact email"),
        ):
            if field in request.data:
                email = (request.data.get(field) or "").strip()
                if email:
                    try:
                        validate_email(email)
                    except ValidationError:
                        return Response(
                            {"detail": f"{label} must be a valid email address."},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                setattr(tournament, field, email)

        if "timezone" in request.data:
            timezone_name = parse_tournament_timezone(request.data["timezone"])
            if timezone_name is None:
                return Response(
                    {"detail": "timezone must be a valid IANA timezone name (for example, America/New_York)."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if timezone_name != tournament.timezone and Schedule.objects.exists():
                return Response(
                    {"detail": "The tournament time zone cannot be changed after shifts have been created. Set it before building the schedule."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            tournament.timezone = timezone_name

        if "time" in request.data:
            timestamp = datetime.strptime(
                request.data["time"],
                f"{SLASH_MONTH_DAY_YEAR_FORMAT_STR}, {HOUR_MINUTE_SECOND_FORMAT_STR}",
            )

        if "show_teams" in request.data:
            tournament.show_teams = request.data["show_teams"]
        if "show_finals_teams" in request.data:
            show_teams = request.data["show_finals_teams"]
            tournament.show_finals_teams = show_teams

            # Update finals history depending on whether or not finals
            # teams are hidden or shown
            for ballkid in Ballkid.objects.filter(is_active=True, is_cut=False):
                ballkid.handle_finals_history_hideshow(show_teams)

        if "daily_briefing_ai_enabled" in request.data:
            ai_enabled = request.data["daily_briefing_ai_enabled"]
            if not isinstance(ai_enabled, bool):
                return Response(
                    {"detail": "daily_briefing_ai_enabled must be a boolean."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            tournament.daily_briefing_ai_enabled = ai_enabled

        if "rcal_calibration_threshold" in request.data:
            tournament.rcal_calibration_threshold = float(
                request.data["rcal_calibration_threshold"]
            )

        if "rcal_ignore_outliers" in request.data:
            tournament.rcal_ignore_outliers = float(
                request.data["rcal_ignore_outliers"]
            )

        if "rcal_year_threshold" in request.data:
            tournament.rcal_year_threshold = int(request.data["rcal_year_threshold"])

        if "rcal_bucket_size" in request.data:
            tournament.rcal_bucket_size = int(request.data["rcal_bucket_size"])

        if "start" in request.data or "start_date" in request.data:
            start = parse_tournament_date(
                request.data.get("start_date") or request.data.get("start")
            )
            if start is None:
                return Response(
                    {"detail": "Start date is invalid."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            tournament.start_date = start

        if "end" in request.data or "end_date" in request.data:
            end = parse_tournament_date(
                request.data.get("end_date") or request.data.get("end")
            )
            if end is None:
                return Response(
                    {"detail": "End date is invalid."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            tournament.end_date = end

        if tournament.start_date and tournament.end_date:
            if tournament.start_date >= tournament.end_date:
                return Response(
                    {"detail": "Start date must be before end date."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        # Normalize the record's year from the start date, even when
        # dates were saved before this behavior was introduced.
        if tournament.start_date:
            inferred_year = tournament.start_date.year
            existing_target = Tournament.objects.filter(year=inferred_year).exclude(pk=tournament.pk).first()
            if existing_target:
                # Preserve the already-existing target record's non-date
                # settings, while moving this record's date/tryout settings.
                for field in (
                    "start_date", "end_date", "tryout_date_1", "tryout_date_2",
                    "tryout_location_1", "tryout_location_2",
                ):
                    setattr(existing_target, field, getattr(tournament, field))
                existing_target.save()
                if tournament.year != inferred_year:
                    tournament.start_date = None
                    tournament.end_date = None
                    tournament.tryout_date_1 = None
                    tournament.tryout_date_2 = None
                    tournament.tryout_location_1 = ""
                    tournament.tryout_location_2 = ""
                    tournament.save()
                tournament = existing_target
            else:
                tournament.year = inferred_year

        tournament.save()

        if tournament.start_date != previous_start or tournament.year != previous_year:
            refresh_ballkid_ages(year=tournament.year)

        logger.info(
            f"[GetTournament PATCH] tournament {tournament} updated with request {request.data}"
        )

        return Response(
            {"Success": f"Updated tournament"},
            status=status.HTTP_200_OK,
        )


class ShiftSchedule(APIView):
    permission_classes = [IsChairperson]

    @transaction.atomic
    def patch(self, request, format=None):
        hour = request.data["hour"]
        start = datetime.strptime(f"{hour}", T_YEAR_MONTH_DAY_FORMAT_STR)
        start = timezone.make_aware(start, timezone.get_current_timezone())
        direction = request.data["direction"]
        if direction not in ("down", "up"):
            return Response(
                {"detail": "direction must be 'up' or 'down'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        step = timedelta(minutes=30)

        logger.info(f"[ShiftSchedule] shifting schedule {direction} by 30m at {start}")

        lock_start = start - step if direction == "up" else start
        locked_shifts = list(
            Schedule.objects.select_for_update()
            .filter(start__gte=lock_start, start__lt=start + timedelta(hours=12))
            .order_by("pk")
        )

        # Shift schedule later by 30 minutes (insert empty gap at pivot)
        if direction == "down":
            courts = [shift.court for shift in locked_shifts if shift.start == start]

            # Moving later must happen from latest to earliest so each
            # destination slot is vacated before the preceding row reaches it.
            for shift in sorted(
                (shift for shift in locked_shifts if shift.start >= start),
                key=lambda item: (item.start, item.pk),
                reverse=True,
            ):
                logger.info(
                    f"[ShiftSchedule] shifting shift {shift} later by 30 minutes"
                )
                shift.start = shift.start + step
                shift.save()

            for court in courts:
                shift = Schedule.objects.create(court=court, start=start, team=0)
                logger.info(f"[ShiftSchedule] created shift {shift}")

        # Shift schedule earlier by 30 minutes
        elif direction == "up":
            for shift in [shift for shift in locked_shifts if shift.start == start - step]:
                logger.info(f"[ShiftSchedule] deleting shift {shift}")
                shift.delete()

            # Moving earlier must happen from earliest to latest for the
            # same reason: vacate each destination before moving into it.
            for shift in sorted(
                (shift for shift in locked_shifts if shift.start >= start),
                key=lambda item: (item.start, item.pk),
            ):
                logger.info(
                    f"[ShiftSchedule] shifting shift {shift} earlier by 30 minutes"
                )
                shift.start = shift.start - step
                shift.save()

        return Response(
            {"Success": f"Shifted schedule {direction} by 30m at {start}"},
            status=status.HTTP_200_OK,
        )
