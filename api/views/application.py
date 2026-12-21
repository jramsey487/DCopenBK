"""
Views for the ballcrew application + tryout review workflow.

URLs (see api/urls.py):

    submit-application                      public submit
    application-edit/<uuid:token>           applicant self-edit
    applications                            review list (chairperson)
    applications/export                     CSV export (chairperson)
    applications/tryout-reminders           GET preview / POST send reminders
    applications/waitlist-promote           POST promote from the waitlist
    applications/<int:pk>                   review detail
    applications/<int:pk>/status            PATCH {"status", "notify"}
    applications/<int:pk>/apply-headshot-update
    promote-application/<int:pk>            POST {"ballkid_id"?, "create_login"?}
    ...
"""

import csv
import logging
import re
from datetime import date

from django.conf import settings
from django.contrib.auth.models import Group, User
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Avg, F, Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, status
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from accounts.emails import send_set_password_emails_async
from api.models.application import (
    ApplicationInterest,
    ApplicationLaunchDecision,
    ApplicationLaunchEmailLog,
    ApplicationSettings,
    APPLICATION_STATUS_CHOICES,
    BallcrewApplication,
    BallkidAdditionalContact,
    derive_last_day,
    TryoutReview,
)
from api.models.ballkid import Ballkid, SeasonParticipation
from api.models.wed_thu_roster import WedThuRoster
from api.utils.utils import get_current_year
from api.utils.contact_email import get_tournament_contact_email
from api.models.schedule import Tournament
from api.permissions import IsChairperson, IsChairpersonOrCaptain
from api.serializers_application import (
    ApplicationStatusUpdateSerializer,
    BallcrewApplicationEditSerializer,
    BallcrewApplicationReviewSerializer,
    BallcrewApplicationSubmitSerializer,
    get_tournament_start_date,
    get_tryout_slot_info,
    recommendation_counts,
    TryoutReviewSerializer,
)
from api.utils.application_launch_email import (
    build_launch_preview,
    launch_send_in_progress,
    send_launch_notifications_async,
    send_launch_test_email,
)
from api.utils.application_decision_email import (
    applicant_emails_enabled,
    reminders_in_progress,
    send_application_email_async,
    send_tryout_reminders_async,
    STATUS_TO_KIND,
    tryout_reminder_candidates,
)
from api.utils.headshot_processing import render_headshot, store_ballkid_headshot
from api.utils.application_email import (
    INTEREST_BATCH_LIMIT,
    interest_send_in_progress,
    pending_interest_entries,
    send_application_confirmation_async,
    send_interest_notifications_async,
)



logger = logging.getLogger(__name__)

def _as_bool(value, default=True):
    """Request values may be real booleans or strings like "false"."""
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip().lower() not in ("false", "0", "no", "off", "")
    return bool(value)


def review_queryset():
    """Applications with everything the review serializer touches prefetched."""
    return BallcrewApplication.objects.all().prefetch_related(
        Prefetch(
            "tryout_reviews",
            queryset=TryoutReview.objects.select_related("reviewer"),
        ),
        "email_logs",
    )


class ApplicationSubmitThrottle(AnonRateThrottle):
    # DRF requires a matching entry in settings.py:
    #   REST_FRAMEWORK = {
    #       "DEFAULT_THROTTLE_RATES": {"application-submit": "5/hour"},
    #   }
    scope = "application-submit"


class ApplicationEditThrottle(AnonRateThrottle):
    # Sets its own rate (instead of a settings.py entry) so this feature
    # doesn't require touching settings. Per-IP; generous enough for an
    # applicant to load the page and save a few times. The edit token is a
    # random UUID, so guessing is infeasible regardless.
    scope = "application-edit"
    rate = "60/hour"


def application_opening_blockers():
    """Return human-readable missing requirements before public applications open.

    At least one tryout slot must have both a date and a location. A partially
    filled slot is also a blocker so applicants never see an incomplete option.
    """
    today = timezone.localdate()
    tournament = (
        Tournament.objects.filter(start_date__gte=today)
        .order_by("start_date", "year")
        .first()
        or Tournament.objects.filter(year=get_current_year()).first()
        or Tournament.objects.order_by("-year").first()
    )
    blockers = []
    if not tournament or not tournament.start_date or not tournament.end_date:
        blockers.append("Configure both tournament start and end dates in Tournament Settings.")

    complete_slots = 0
    partial_slots = []
    for slot in (1, 2):
        tryout_date = getattr(tournament, f"tryout_date_{slot}", None) if tournament else None
        location = (getattr(tournament, f"tryout_location_{slot}", "") or "").strip() if tournament else ""
        if tryout_date and location:
            complete_slots += 1
        elif tryout_date or location:
            partial_slots.append(slot)
    if partial_slots:
        blockers.append(
            "Complete both the date and location for tryout slot"
            + ("s " if len(partial_slots) > 1 else " ")
            + ", ".join(str(slot) for slot in partial_slots)
            + "."
        )
    if complete_slots == 0:
        blockers.append("Configure at least one tryout date and location in Tournament Settings.")
    return blockers


def _user_is_banned_ballcrew(user):
    """Only reveal the applicant-facing blocked state to their own signed-in account."""
    if not user or not user.is_authenticated:
        return False
    return Ballkid.all_objects.filter(user_id=user.pk, is_banned=True).exists()


def _submission_matches_banned_ballcrew(request):
    """Match a banned Ballcrew by account, email, or exact name + date of birth."""
    banned = Ballkid.all_objects.filter(is_banned=True)
    user = getattr(request, "user", None)
    if user and user.is_authenticated and banned.filter(user_id=user.pk).exists():
        return True

    email = str(request.data.get("email") or "").strip()
    if email:
        if banned.filter(user__email__iexact=email).exists():
            return True

        banned_ids = banned.values_list("pk", flat=True)
        if BallcrewApplication.objects.filter(
            promoted_ballkid_id__in=banned_ids,
            email__iexact=email,
        ).exists():
            return True

    first_name = str(request.data.get("first_name") or "").strip()
    last_name = str(request.data.get("last_name") or "").strip()
    date_of_birth = request.data.get("date_of_birth")
    if first_name and last_name and date_of_birth:
        return banned.filter(
            first_name__iexact=first_name,
            last_name__iexact=last_name,
            date_of_birth=date_of_birth,
        ).exists()

    return False


class ApplicationSettingsView(APIView):
    """
    GET is public (the /apply page checks this before showing the form).
    PATCH is chairperson-only (the toggle on the review dashboard).
    """

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsChairperson()]

    def get(self, request):
        start_date = get_tournament_start_date()
        tryout_slots = get_tryout_slot_info()
        return Response(
            {
                "is_open": ApplicationSettings.get_solo().is_open,
                "applicant_banned": _user_is_banned_ballcrew(request.user),
                "contact_email": get_tournament_contact_email(),
                # Lets the public form compute and display real calendar
                # dates (e.g. "Saturday, July 25") for each semantic day key
                # without hardcoding a year -- see api/models/application.py
                "tournament_start_date": start_date.isoformat() if start_date else None,
                "tryout_slots": tryout_slots,
                # First-timer applications auto-close once both tryout
                # slots are full -- there'd be nowhere left to send a
                # rookie for a tryout. Veterans are unaffected.
                "rookie_tryouts_available": any(not s["full"] for s in tryout_slots),
            }
        )

    def patch(self, request):
        settings_obj = ApplicationSettings.get_solo()
        update_fields = []
        for field in ("is_open", "send_confirmation_emails"):
            if field in request.data:
                value = request.data[field]
                if value is None:
                    raise ValidationError({field: "This field may not be null."})
                parsed_value = _as_bool(value, default=False)
                if field == "is_open" and parsed_value:
                    blockers = application_opening_blockers()
                    if blockers:
                        return Response(
                            {"detail": "Cannot open applications yet: " + " ".join(blockers),
                             "requirements": blockers},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                setattr(settings_obj, field, parsed_value)
                update_fields.append(field)
        if not update_fields:
            raise ValidationError(
                {"detail": "Provide is_open and/or send_confirmation_emails."}
            )
        settings_obj.save(update_fields=update_fields)
        return Response(
            {
                "is_open": settings_obj.is_open,
                "send_confirmation_emails": settings_obj.send_confirmation_emails,
            }
        )


class SubmitApplicationView(generics.CreateAPIView):
    """Public endpoint. Replaces the Google Form entirely."""

    queryset = BallcrewApplication.objects.all()
    serializer_class = BallcrewApplicationSubmitSerializer
    permission_classes = [AllowAny]
    throttle_classes = [ApplicationSubmitThrottle]

    def create(self, request, *args, **kwargs):
        if _submission_matches_banned_ballcrew(request):
            return Response(
                {
                    "code": "BALLCREW_BANNED",
                    "detail": (
                        "Application unavailable. You are currently not eligible "
                        "to submit an application for the DC Open Ballcrew program. "
                        "If you believe this is an error, please contact the "
                        "ballcrew program administration."
                    ),
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        if not ApplicationSettings.get_solo().is_open:
            return Response(
                {"detail": "Applications are currently closed."},
                status=status.HTTP_403_FORBIDDEN,
            )
        blockers = application_opening_blockers()
        if blockers:
            return Response(
                {"detail": "Applications are unavailable until setup is complete: " + " ".join(blockers)},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        application = serializer.save()
        # Email a copy of their answers once the row is safely committed.
        # Runs in a background thread and never affects the submission.
        transaction.on_commit(
            lambda: send_application_confirmation_async(application.pk)
        )


def _edit_lock_reason(application):
    """
    Returns a human-readable reason an application can't be edited by its
    applicant right now, or None if editing is allowed. Enforced server-side
    on every PATCH -- the frontend just mirrors it.
    """
    contact = settings.SUPPORT_EMAIL
    if application.promoted_ballkid_id or application.status != "pending":
        return (
            "This application has already been reviewed, so it can't be edited "
            f"here anymore. Email {contact} if something needs to change."
        )
    # Edits stay open after applications close (the is_open toggle only
    # gates brand-new submissions) but end once the tournament starts. If no
    # Tournament/start date exists yet, there's nothing to lock on.
    start_date = get_tournament_start_date()
    if start_date is not None and date.today() >= start_date:
        return (
            "The tournament has started, so applications can no longer be "
            f"edited here. Email {contact} if something needs to change."
        )
    return None


class ApplicationEditView(APIView):
    """
    Public, token-authenticated endpoint letting an applicant view and edit
    their own submitted application. The token is the UUID in their
    confirmation email / thank-you page link (/apply?edit=<token>).

    GET   -> {application, editable, locked_reason}
    PATCH -> updates the application (multipart/form-data, same shape as
             submitting); 403 if locked. The veteran/first-timer branch
             can't be changed.

    Editing is allowed while the application is still pending, including
    after applications close, until the tournament's start date. See
    _edit_lock_reason.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ApplicationEditThrottle]

    def get(self, request, token):
        application = get_object_or_404(BallcrewApplication, edit_token=token)
        reason = _edit_lock_reason(application)
        data = BallcrewApplicationEditSerializer(
            application, context={"request": request}
        ).data
        return Response(
            {
                "application": data,
                "editable": reason is None,
                "locked_reason": reason,
            }
        )

    def patch(self, request, token):
        application = get_object_or_404(BallcrewApplication, edit_token=token)
        reason = _edit_lock_reason(application)
        if reason:
            return Response({"detail": reason}, status=status.HTTP_403_FORBIDDEN)

        serializer = BallcrewApplicationEditSerializer(
            application,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        # Remember the files currently stored so any that get replaced can be
        # deleted afterward (otherwise the old photo is orphaned in R2).
        old_files = [
            (name, getattr(application, name))
            for name in ("headshot", "headshot_update")
            if getattr(application, name)
        ]

        application = serializer.save(edited_at=timezone.now())

        for name, old_file in old_files:
            new_file = getattr(application, name)
            if not new_file or new_file.name != old_file.name:
                old_file.storage.delete(old_file.name)

        transaction.on_commit(
            lambda: send_application_confirmation_async(application.pk, updated=True)
        )
        return Response(serializer.data)


class ApplicationListView(generics.ListAPIView):
    """
    Chairperson-only. Supports ?status=pending style filtering for the
    review dashboard.
    """

    serializer_class = BallcrewApplicationReviewSerializer
    permission_classes = [IsChairperson]

    def get_queryset(self):
        qs = review_queryset()
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        return qs


class ApplicationVeterancyRosterView(APIView):
    """
    Chairperson-only roster of Ballkids who checked in during a selected
    season. This is the evidence-based prior-season list used by Application
    Launch; roster assignment alone never creates a row.
    """

    permission_classes = [IsChairperson]

    def get(self, request):
        current_year = get_current_year()
        default_year = (
            current_year
            if SeasonParticipation.objects.filter(year=current_year).exists()
            else current_year - 1
        )
        raw_year = request.query_params.get("year", default_year)
        try:
            year = int(raw_year)
        except (TypeError, ValueError):
            return Response(
                {"year": "Provide a valid calendar year."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if year < 1900 or year > get_current_year():
            return Response(
                {"year": "Year must be between 1900 and the current tournament year."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        participation_rows = list(
            SeasonParticipation.objects.filter(year=year)
            .select_related("ballkid", "ballkid__user")
            .prefetch_related(
                Prefetch(
                    "ballkid__season_participations",
                    queryset=SeasonParticipation.objects.filter(
                        year__lte=year,
                        year__gt=F("ballkid__veterancy_baseline_through_year"),
                    ).only("ballkid_id", "year"),
                    to_attr="veterancy_participations",
                )
            )
            .order_by("ballkid__last_name", "ballkid__first_name", "ballkid_id")
        )
        decisions = {
            decision.ballkid_id: decision
            for decision in ApplicationLaunchDecision.objects.filter(
                year=year + 1,
                source_year=year,
                ballkid_id__in=[row.ballkid_id for row in participation_rows],
            )
        }
        roster = []
        for participation in participation_rows:
            ballkid = participation.ballkid
            launch_decision = decisions.get(ballkid.id)
            verified_years = len(
                {
                    season.year
                    for season in getattr(ballkid, "veterancy_participations", [])
                }
            )
            historical_years = ballkid.veterancy_baseline_years
            roster.append(
                {
                    "ballkid_id": ballkid.id,
                    "first_name": ballkid.first_name,
                    "last_name": ballkid.last_name,
                    "full_name": ballkid.get_name(),
                    "email": ballkid.user.email if ballkid.user_id else "",
                    "participation_year": participation.year,
                    "decision": (
                        launch_decision.decision
                        if launch_decision
                        else ApplicationLaunchDecision.DECISION_UNDECIDED
                    ),
                    "decision_notes": launch_decision.notes if launch_decision else "",
                    "last_checkin": (
                        participation.last_checkin.isoformat()
                        if participation.last_checkin
                        else None
                    ),
                    "historical_veterancy_years": historical_years,
                    "verified_veterancy_years": verified_years,
                    "veterancy_years": historical_years + verified_years,
                }
            )
        return Response(
            {
                "year": year,
                "available_years": list(
                    SeasonParticipation.objects.order_by("-year")
                    .values_list("year", flat=True)
                    .distinct()
                ),
                "count": len(roster),
                "results": roster,
            }
        )


class ApplicationLaunchDecisionView(APIView):
    """Save a chairperson's per-season invite-back / tryout decision."""

    permission_classes = [IsChairperson]

    def patch(self, request, ballkid_id):
        target_year = request.data.get("year", get_current_year())
        try:
            year = int(target_year)
        except (TypeError, ValueError):
            return Response(
                {"year": "Provide a valid calendar year."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if year < 1900 or year > get_current_year() + 1:
            return Response(
                {"year": "Year must be between 1900 and the current tournament year."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        decision = request.data.get("decision")
        allowed_decisions = {
            value for value, _label in ApplicationLaunchDecision.DECISION_CHOICES
        }
        if decision not in allowed_decisions:
            return Response(
                {"decision": "Choose invite back, must try out, no email notification, or undecided."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        source_year = year - 1
        if not SeasonParticipation.objects.filter(
            ballkid_id=ballkid_id, year=source_year
        ).exists():
            return Response(
                {"detail": "No recorded check-in for this Ballkid in the prior tournament year."},
                status=status.HTTP_404_NOT_FOUND,
            )

        launch_decision, _created = ApplicationLaunchDecision.objects.get_or_create(
            ballkid_id=ballkid_id,
            year=year,
            defaults={
                "source_year": source_year,
                "decision": decision,
                "updated_by": request.user,
            },
        )
        launch_decision.source_year = source_year
        launch_decision.decision = decision
        launch_decision.updated_by = request.user
        if "notes" in request.data:
            launch_decision.notes = request.data.get("notes") or ""
        launch_decision.save()
        return Response(
            {
                "ballkid_id": ballkid_id,
                "year": year,
                "source_year": source_year,
                "decision": launch_decision.decision,
                "notes": launch_decision.notes,
                "updated_at": launch_decision.updated_at.isoformat(),
            }
        )


class ApplicationLaunchTournamentView(APIView):
    """Read target tournament dates configured in Tournament Settings."""

    permission_classes = [IsChairperson]

    def get(self, request):
        raw_year = request.query_params.get("year")
        try:
            year = int(raw_year)
        except (TypeError, ValueError):
            raise ValidationError({"year": "Provide a valid target tournament year."})
        if year < 1900 or year > get_current_year() + 10:
            raise ValidationError({"year": "Target tournament year is outside the supported range."})

        # Older settings may still be keyed to the year they were saved,
        # while the tournament itself belongs to start_date.year. Prefer the
        # date-derived year so Application Launch works before settings are
        # re-saved and normalized.
        tournament = (
            Tournament.objects.filter(start_date__year=year).order_by("year").first()
            or Tournament.objects.filter(year=year).first()
        )
        return Response({
            "year": year,
            "exists": tournament is not None,
            "start_date": tournament.start_date.isoformat() if tournament and tournament.start_date else "",
            "end_date": tournament.end_date.isoformat() if tournament and tournament.end_date else "",
            "configured": bool(tournament and tournament.start_date and tournament.end_date),
        })


class ApplicationLaunchPreviewView(APIView):
    """Chairperson-only, side-effect-free preview of returning-volunteer emails."""

    permission_classes = [IsChairperson]

    def get(self, request):
        raw_year = request.query_params.get("source_year")
        if raw_year is None:
            current_year = get_current_year()
            raw_year = (
                current_year
                if SeasonParticipation.objects.filter(year=current_year).exists()
                else current_year - 1
            )
        try:
            source_year = int(raw_year)
        except (TypeError, ValueError):
            return Response(
                {"source_year": "Provide a valid calendar year."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if source_year < 1900 or source_year > get_current_year():
            return Response(
                {"source_year": "Year must be between 1900 and the current tournament year."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(build_launch_preview(source_year))


class ApplicationLaunchSendView(APIView):
    """Start a guarded, resumable batch of returning-volunteer invitations."""

    permission_classes = [IsChairperson]

    def post(self, request):
        raw_year = request.data.get("source_year")
        try:
            source_year = int(raw_year)
        except (TypeError, ValueError):
            return Response(
                {"source_year": "Provide the prior tournament year."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if source_year < 1900 or source_year > get_current_year():
            return Response(
                {"source_year": "Year must be between 1900 and the current tournament year."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not ApplicationSettings.get_solo().is_open:
            return Response(
                {"detail": "Open applications before sending invitation emails."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if launch_send_in_progress():
            return Response(
                {"detail": "A launch email batch is already in progress."},
                status=status.HTTP_409_CONFLICT,
            )
        preview = build_launch_preview(source_year)
        if not preview["tournament_configured"]:
            return Response(
                {"detail": f"Configure start and end dates for tournament {source_year + 1} before sending."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if preview["undecided"]:
            return Response(
                {
                    "detail": "Resolve all invitation / tryout decisions before sending.",
                    "undecided": preview["undecided"],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        if preview["missing_email"]:
            return Response(
                {
                    "detail": "Add an email address for every person being invited.",
                    "missing_email": preview["missing_email"],
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        send_launch_notifications_async(source_year)
        return Response(
            {
                "queued": preview["sendable"],
                "year": preview["year"],
                "detail": "Invitation batch started. Refresh the preview to see delivery status.",
            },
            status=status.HTTP_202_ACCEPTED,
        )



class ApplicationLaunchTestEmailView(APIView):
    """Send a selected launch-email preview only to the requesting chairperson."""

    permission_classes = [IsChairperson]

    def post(self, request):
        try:
            ballkid_id = int(request.data.get("ballkid_id"))
            source_year = int(request.data.get("source_year"))
        except (TypeError, ValueError):
            return Response(
                {"detail": "Provide a Ballkid and prior tournament year."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not request.user.email:
            return Response(
                {"detail": "Add an email address to your chairperson account before sending a test."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        decision_row = get_object_or_404(
            ApplicationLaunchDecision,
            ballkid_id=ballkid_id,
            year=source_year + 1,
            source_year=source_year,
        )
        if decision_row.decision not in (
            ApplicationLaunchDecision.DECISION_INVITE_BACK,
            ApplicationLaunchDecision.DECISION_MUST_TRY_OUT,
        ):
            return Response(
                {"detail": "Choose invite back or must try out before sending a test."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        ballkid = get_object_or_404(Ballkid, pk=ballkid_id)
        tournament = (
            Tournament.objects.filter(start_date__year=source_year + 1).order_by("year").first()
            or Tournament.objects.filter(year=source_year + 1).first()
        )
        tournament_dates = (
            f"{tournament.start_date.strftime('%B %d, %Y').replace(' 0', ' ')} – "
            f"{tournament.end_date.strftime('%B %d, %Y').replace(' 0', ' ')}"
            if tournament and tournament.start_date and tournament.end_date
            else None
        )
        try:
            subject = send_launch_test_email(
                ballkid.first_name,
                decision_row.decision,
                source_year + 1,
                tournament_dates,
                request.user.email,
            )
        except Exception:
            logger.exception("Application launch test email failed")
            return Response(
                {"detail": "Unable to send the test email. Check server email logs."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(
            {"sent": True, "to": request.user.email, "subject": subject},
            status=status.HTTP_200_OK,
        )


class ApplicationDetailView(generics.RetrieveAPIView):
    queryset = review_queryset()
    serializer_class = BallcrewApplicationReviewSerializer
    permission_classes = [IsChairperson]


class UpdateApplicationStatusView(generics.UpdateAPIView):
    """
    PATCH {"status": "accepted" | "rejected" | "waitlisted" | "pending",
           "notify": true}

    When the status actually changes to accepted / waitlisted / rejected and
    notify is true (the default), the applicant is emailed in the background.
    Each kind of email is only ever sent once per applicant.
    """

    queryset = BallcrewApplication.objects.all()
    serializer_class = ApplicationStatusUpdateSerializer
    permission_classes = [IsChairperson]

    def perform_update(self, serializer):
        previous = serializer.instance.status
        application = serializer.save(
            reviewed_by=self.request.user, reviewed_at=timezone.now()
        )

        # Rejected applications retain their review history, but their
        # uploaded photos are no longer needed. Keep promoted applicants'
        # files intact because a Ballkid profile may still reference them.
        # Clear each ImageField only after its storage deletion succeeds, so
        # a later PATCH can retry any failed cleanup without losing the key.
        if application.status == "rejected" and not application.promoted_ballkid_id:
            cleared_fields = []
            for field_name in ("headshot", "headshot_update"):
                uploaded_file = getattr(application, field_name)
                if not uploaded_file:
                    continue
                try:
                    uploaded_file.storage.delete(uploaded_file.name)
                except Exception:
                    logger.exception(
                        "Could not delete rejected application %s %s upload",
                        application.pk,
                        field_name,
                    )
                    continue
                setattr(application, field_name, None)
                cleared_fields.append(field_name)

            if cleared_fields:
                application.save(update_fields=cleared_fields)

        notify = _as_bool(self.request.data.get("notify"), default=True)
        kind = STATUS_TO_KIND.get(application.status)
        if notify and kind and application.status != previous:
            transaction.on_commit(
                lambda: send_application_email_async(application.pk, kind)
            )


class PromoteFromWaitlistView(APIView):
    """
    POST {"application_id"?: int, "notify"?: bool}

    Accepts a waitlisted applicant when a spot opens up. Without an
    application_id, picks the best waitlisted applicant from this season:
    highest average overall tryout rating first (unrated last), then
    whoever applied earliest. Sends the "a spot opened up" email by default.
    Promoting them to a Ballkid is still the separate Promote step.
    """

    permission_classes = [IsChairperson]

    def post(self, request):
        waitlisted = BallcrewApplication.objects.filter(
            status="waitlisted", promoted_ballkid__isnull=True
        )
        tournament = Tournament.objects.order_by("-year").first()
        if tournament:
            waitlisted = waitlisted.filter(submitted_at__year=tournament.year)

        application_id = request.data.get("application_id")
        if application_id:
            application = get_object_or_404(waitlisted, pk=application_id)
        else:
            application = (
                waitlisted.annotate(avg_overall=Avg("tryout_reviews__overall_rating"))
                .order_by(F("avg_overall").desc(nulls_last=True), "submitted_at", "id")
                .first()
            )
            if application is None:
                return Response(
                    {"detail": "There are no waitlisted applicants."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        application.status = "accepted"
        application.reviewed_by = request.user
        application.reviewed_at = timezone.now()
        application.save(update_fields=["status", "reviewed_by", "reviewed_at"])

        if _as_bool(request.data.get("notify"), default=True):
            application_pk = application.pk
            transaction.on_commit(
                lambda: send_application_email_async(application_pk, "waitlist_promoted")
            )

        fresh = review_queryset().get(pk=application.pk)
        return Response(
            BallcrewApplicationReviewSerializer(
                fresh, context={"request": request}
            ).data
        )


def _ensure_login(ballkid, application):
    """
    Makes sure the ballkid has a login. Returns (user, created).

    - Already linked to a user: nothing to do.
    - Otherwise creates User "first.last" (numbered if taken) with no usable
      password, in the ballkid / captain / chairperson group matching the
      profile. If a free-standing account with that username and the same
      email already exists, it is linked instead of creating a duplicate.
    """
    if ballkid.user_id:
        return ballkid.user, False

    first = ballkid.first_name.strip()
    last = ballkid.last_name.strip()
    base = f"{first.lower()}.{last.lower()}"
    email = (application.email or "").strip().lower()

    username = base
    number = 1
    while True:
        existing = User.objects.filter(username=username).first()
        if existing is None:
            break
        if (
            email
            and (existing.email or "").strip().lower() == email
            and not Ballkid.all_objects.filter(user=existing).exists()
        ):
            ballkid.user = existing
            ballkid.save(update_fields=["user"])
            return existing, False
        number += 1
        username = f"{base}{number}"

    user = User(username=username, first_name=first, last_name=last, email=email)
    user.set_unusable_password()
    user.save()

    if ballkid.is_chairperson:
        group_name = "chairperson"
    elif ballkid.is_captain:
        group_name = "captain"
    else:
        group_name = "ballkid"
    group, _ = Group.objects.get_or_create(name=group_name)
    user.groups.add(group)
    Token.objects.get_or_create(user=user)

    ballkid.user = user
    ballkid.save(update_fields=["user"])
    return user, True


class PromoteApplicationView(APIView):
    """
    Creates a real Ballkid record from an accepted application. Application
    rows are never written directly into Ballkid -- this is the one path.

    Body (all optional): {"ballkid_id": int, "create_login": bool}

    create_login (default true): if the ballkid has no login yet, creates
    one and emails them a link to choose their password. The response
    includes a "login" object describing what happened.
    """

    permission_classes = [IsChairperson]

    @transaction.atomic
    def post(self, request, pk):
        try:
            application = BallcrewApplication.objects.get(pk=pk)
        except BallcrewApplication.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if application.status != "accepted":
            raise ValidationError(
                "Application must be marked accepted before promotion."
            )
        if application.promoted_ballkid_id:
            raise ValidationError("Application has already been promoted.")

        # Derive preferred position: prefer the applicant's own stated
        # position (veterans), fall back to what tryout reviewers observed.
        preferred_position = application.position
        if not preferred_position:
            reviews = application.tryout_reviews.exclude(observed_position="")
            if reviews.exists():
                preferred_position = reviews.first().observed_position

        image_url = self._resolve_headshot_url(application)
        last_day = self._resolve_last_day(application)

        existing_ballkid_id = request.data.get("ballkid_id")

        if existing_ballkid_id:
            # Returning veteran, matched to their existing record by a
            # chairperson (never automatically -- see ApplyHeadshotUpdateView
            # for why). Update it rather than creating a duplicate.
            #
            # Contact/identity fields are refreshed from this year's
            # application, since those legitimately change year to year
            # (phone numbers, and -- deliberately handled by matching on
            # more than just name -- a legal name change after marriage).
            # num_years_experience is auto-incremented from the existing
            # record rather than trusted from the application's
            # self-reported number, since people misremember their own
            # tenure. is_captain is left untouched entirely -- captain
            # status is set through a separate process outside applications.
            try:
                ballkid = Ballkid.objects.get(pk=existing_ballkid_id)
            except Ballkid.DoesNotExist:
                return Response(
                    {"ballkid_id": "No ballkid found with that id."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            ballkid.first_name = application.first_name
            ballkid.last_name = application.last_name
            ballkid.date_of_birth = application.date_of_birth
            ballkid.phone = application.phone
            ballkid.emergency_name = application.emergency_contact_name
            ballkid.emergency_phone = application.emergency_contact_phone
            ballkid.num_years_experience = (ballkid.num_years_experience or 0) + 1
            if preferred_position:
                ballkid.preferred_position = preferred_position
            if image_url:
                ballkid.image = image_url
            ballkid.is_active = True
            ballkid.last_day = last_day
            ballkid.save()
        else:
            # First-time applicant, or a veteran with no existing record
            # found (e.g. an old record that's since been purged) -- create
            # fresh, same as before.
            ballkid_kwargs = dict(
                first_name=application.first_name,
                last_name=application.last_name,
                date_of_birth=application.date_of_birth,
                phone=application.phone,
                emergency_name=application.emergency_contact_name,
                emergency_phone=application.emergency_contact_phone,
                num_years_experience=application.years_experience or 0,
                is_active=True,
                last_day=last_day,
            )
            if preferred_position:
                ballkid_kwargs["preferred_position"] = preferred_position
            if image_url:
                ballkid_kwargs["image"] = image_url

            ballkid = Ballkid.objects.create(**ballkid_kwargs)

        # Seed the Wed/Thu roster from the application exactly once.
        # get_or_create preserves chairperson/volunteer edits on any later processing.
        roster_year = (
            Tournament.objects.filter(start_date__gte=timezone.localdate())
            .order_by("start_date", "year")
            .values_list("year", flat=True)
            .first()
            or get_current_year()
        )
        initial_choice = getattr(application, "veteran_wed_thu_choice", "") or ""
        if initial_choice not in {"wed", "thu", "both"}:
            initial_choice = "unavailable"
        WedThuRoster.objects.get_or_create(
            ballkid=ballkid,
            year=roster_year,
            defaults={
                "availability": initial_choice,
                "assignment": initial_choice if initial_choice in {"wed", "thu", "both"} else "unassigned",
            },
        )

        # Persist the "Additional Email Contact" (a parent, spouse, etc.)
        # onto the Ballkid so it's copied on ballcrew-wide emails year
        # after year. A non-blank answer replaces whatever was there; a
        # blank one leaves an existing contact alone rather than silently
        # deleting it (a chairperson can clear it manually in Django admin).
        if application.additional_email:
            BallkidAdditionalContact.objects.update_or_create(
                ballkid=ballkid,
                defaults={"email": application.additional_email},
            )

        # Login: create one (and email an invite) if they don't have one yet.
        login = {"created": False, "username": None, "invite_queued": False}
        if _as_bool(request.data.get("create_login"), default=True):
            user, created = _ensure_login(ballkid, application)
            login["username"] = user.username if user else None
            login["created"] = created
            if created and user.email:
                login["invite_queued"] = True
                user_id = user.id
                transaction.on_commit(
                    lambda: send_set_password_emails_async([user_id])
                )

        application.promoted_ballkid = ballkid
        application.save(update_fields=["promoted_ballkid"])

        fresh = review_queryset().get(pk=application.pk)
        payload = dict(
            BallcrewApplicationReviewSerializer(
                fresh, context={"request": request}
            ).data
        )
        payload["login"] = login
        return Response(payload, status=status.HTTP_201_CREATED)

    @staticmethod
    def _resolve_headshot_url(application):
        """Create a square face-centered profile image from the upload."""
        source_field = application.headshot or application.headshot_update
        if not source_field:
            return None
        return store_ballkid_headshot(source_field, application.pk)

    @staticmethod
    def _resolve_last_day(application):
        """
        Maps derive_last_day()'s semantic day key (or "END") onto whatever
        string Ballkid.last_day / LAST_DAY_OPTIONS actually use -- plain
        weekday names, with "End" for the tournament's final day.
        """
        day_key = derive_last_day(application)
        label_by_key = {
            "sat_1": "Saturday",
            "sun_1": "Sunday",
            "mon": "Monday",
            "tue": "Tuesday",
            "wed": "Wednesday",
            "thu": "Thursday",
            "fri": "Friday",
            "sat_2": "Saturday",
            "sun_2": "Sunday",
            "END": "End",
        }
        return label_by_key.get(day_key, "End")


class TryoutReviewCreateView(generics.CreateAPIView):
    """Chairpersons and captains can both submit tryout evaluations."""

    queryset = TryoutReview.objects.all()
    serializer_class = TryoutReviewSerializer
    permission_classes = [IsChairpersonOrCaptain]


class TryoutReviewListView(generics.ListAPIView):
    """All reviews submitted for one applicant -- chairperson-only, since
    this is used on the aggregated decision dashboard."""

    serializer_class = TryoutReviewSerializer
    permission_classes = [IsChairperson]

    def get_queryset(self):
        return TryoutReview.objects.filter(
            application_id=self.kwargs["application_id"]
        )


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------


def _csv_safe(value):
    """Stops spreadsheet apps treating a cell as a formula (CSV injection)."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


class ApplicationExportView(APIView):
    """GET ?status=pending (optional) -> CSV of applications + review scores."""

    permission_classes = [IsChairperson]

    COLUMNS = [
        "First name",
        "Last name",
        "Email",
        "Additional email",
        "Phone",
        "State",
        "Gender",
        "Date of birth",
        "Type",
        "Status",
        "Years experience",
        "Position",
        "Likelihood",
        "Tryout",
        "Availability",
        "Traveling with",
        "Vegetarian",
        "T-shirt",
        "Shorts",
        "Shoe",
        "Reviews",
        "Avg overall",
        "Strong yes",
        "Yes",
        "No",
        "Strong no",
        "Motivation",
        "Fun fact",
        "Submitted",
    ]

    def get(self, request):
        applications = review_queryset()
        status_filter = request.query_params.get("status")
        if status_filter:
            applications = applications.filter(status=status_filter)
        applications = applications.order_by("last_name", "first_name")

        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            'attachment; filename="ballcrew-applications.csv"'
        )
        response.write("\ufeff")  # byte-order mark so Excel reads UTF-8
        writer = csv.writer(response)
        writer.writerow(self.COLUMNS)

        for a in applications:
            reviews = list(a.tryout_reviews.all())
            average = (
                round(sum(r.overall_rating for r in reviews) / len(reviews), 2)
                if reviews
                else ""
            )
            counts = recommendation_counts(a)
            row = [
                a.first_name,
                a.last_name,
                a.email,
                a.additional_email,
                a.phone,
                a.state,
                a.get_gender_display(),
                a.date_of_birth.isoformat() if a.date_of_birth else "",
                "Veteran" if a.is_veteran else "First-time",
                a.status,
                a.years_experience if a.years_experience is not None else "",
                a.position or "",
                a.get_likelihood_display() if a.likelihood else "",
                a.tryout_date or "",
                ", ".join(a.availability_days or []),
                a.traveling_with_names,
                "Yes" if a.is_vegetarian else "No",
                a.tshirt_size,
                a.shorts_size,
                a.shoe_size,
                len(reviews),
                average,
                counts["strong_yes"],
                counts["yes"],
                counts["no"],
                counts["strong_no"],
                a.motivation,
                a.fun_fact,
                a.submitted_at.strftime("%Y-%m-%d %H:%M") if a.submitted_at else "",
            ]
            writer.writerow([_csv_safe(value) for value in row])
        return response


# ---------------------------------------------------------------------------
# Tryout reminders
# ---------------------------------------------------------------------------


class TryoutRemindersView(APIView):
    """
    GET  -> {"pending": n, "sending": bool}: how many reminders would go out
            now (first-timers whose tryout is within the next 2 days).
    POST -> sends them in the background. Safe to click again: anyone already
            reminded is skipped.
    """

    permission_classes = [IsChairperson]
    DAYS_AHEAD = 2

    def get(self, request):
        return Response(
            {
                "pending": len(tryout_reminder_candidates(self.DAYS_AHEAD)),
                "sending": reminders_in_progress(),
                "emails_enabled": applicant_emails_enabled(),
            }
        )

    def post(self, request):
        if not applicant_emails_enabled():
            raise ValidationError(
                {"detail": "Applicant emails are switched off. Turn them on first."}
            )
        if reminders_in_progress():
            return Response(
                {"detail": "A send is already in progress. Give it a minute."},
                status=status.HTTP_409_CONFLICT,
            )
        pending = len(tryout_reminder_candidates(self.DAYS_AHEAD))
        if pending == 0:
            return Response({"queued": 0})
        send_tryout_reminders_async(self.DAYS_AHEAD)
        return Response({"queued": pending})


class PurgeUnpromotedApplicationsView(APIView):
    """
    GET returns a preview (count + breakdown by status) so the frontend can
    show exactly what a confirm dialog is about to delete. POST performs
    the deletion. Chairperson-only, both methods -- this is destructive.
    """

    permission_classes = [IsChairperson]

    def _candidates(self):
        return BallcrewApplication.objects.filter(promoted_ballkid__isnull=True)

    def get(self, request):
        candidates = self._candidates()
        by_status = {}
        for value, _ in APPLICATION_STATUS_CHOICES:
            by_status[value] = candidates.filter(status=value).count()
        return Response({"count": candidates.count(), "by_status": by_status})

    def post(self, request):
        candidates = self._candidates()
        count = candidates.count()
        # QuerySet.delete() still fires pre_delete per-instance, so the
        # headshot-cleanup signal in api/models/application.py runs for each.
        candidates.delete()
        return Response({"deleted_count": count})


class ApplicationHeadshotPreviewView(APIView):
    """Return an authenticated, uncached preview of the automatic square crop."""

    permission_classes = [IsChairperson]

    def get(self, request, pk):
        application = get_object_or_404(BallcrewApplication, pk=pk)
        source_field = application.headshot_update or application.headshot
        if not source_field:
            return Response(
                {"detail": "This application has no headshot."},
                status=status.HTTP_404_NOT_FOUND,
            )
        try:
            image_bytes = render_headshot(source_field)
        except Exception:
            logger.exception("Could not render headshot preview for application %s", pk)
            return Response(
                {"detail": "The uploaded image could not be processed."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        response = HttpResponse(image_bytes, content_type="image/jpeg")
        response["Cache-Control"] = "private, no-store"
        return response


class ApplyHeadshotUpdateView(APIView):
    """
    Applies a veteran applicant's updated headshot (application.headshot_
    update, already sitting in R2 from the moment they submitted) onto an
    EXISTING Ballkid's image field -- for a returning veteran whose
    application isn't going through the promote-a-new-Ballkid flow at all.

    Deliberately requires the chairperson to name which Ballkid this is
    (ballkid_id in the request body) rather than matching by name
    automatically -- same reasoning as shift groups: an automatic
    name-match here could silently overwrite the wrong person's photo, and
    that's worse than requiring one extra click to confirm.
    """

    permission_classes = [IsChairperson]

    def post(self, request, pk):
        try:
            application = BallcrewApplication.objects.get(pk=pk)
        except BallcrewApplication.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        if not application.headshot_update:
            raise ValidationError(
                "This application has no updated headshot to apply."
            )

        ballkid_id = request.data.get("ballkid_id")
        if not ballkid_id:
            raise ValidationError({"ballkid_id": "Required."})

        try:
            ballkid = Ballkid.objects.get(pk=ballkid_id)
        except Ballkid.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        # Create a separate processed profile image; the application
        # upload remains unchanged for the review/audit trail. Never replace
        # an existing profile image with the original applicant upload or
        # clear it when processing/storage fails.
        processed_image = store_ballkid_headshot(
            application.headshot_update, application.pk
        )
        if not processed_image:
            return Response(
                {"detail": "The updated headshot could not be processed and stored. The existing profile image was left unchanged."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        ballkid.image = processed_image
        ballkid.save(update_fields=["image"])

        return Response({"updated_ballkid_id": ballkid.id, "image": ballkid.image})


# ---------------------------------------------------------------------------
# Interest list ("email me when applications open")
# ---------------------------------------------------------------------------


class ApplicationInterestThrottle(AnonRateThrottle):
    # Needs "application-interest" in DEFAULT_THROTTLE_RATES in settings.py.
    scope = "application-interest"


class ApplicationInterestSignupView(APIView):
    """
    Public: join the interest list from the /apply page while applications
    are closed. Always answers the same way for a valid email, whether or not
    it was already on the list, so the form can't be used to find out who is.
    """

    permission_classes = [AllowAny]
    throttle_classes = [ApplicationInterestThrottle]

    def post(self, request):
        # Honeypot: real people never see or fill this hidden field.
        if request.data.get("website"):
            return Response({"detail": "ok"})

        email = (request.data.get("email") or "").strip().lower()
        try:
            if not email or len(email) > 254:
                raise DjangoValidationError("invalid")
            validate_email(email)
        except DjangoValidationError:
            raise ValidationError({"email": "Enter a valid email address."})

        first_name = (request.data.get("first_name") or "").strip()[:100]
        ApplicationInterest.objects.get_or_create(
            email=email, defaults={"first_name": first_name}
        )
        return Response({"detail": "ok"})


class ApplicationInterestSummaryView(APIView):
    """Chairperson: counts for the interest-list card on the review page."""

    permission_classes = [IsChairperson]

    def get(self, request):
        total = ApplicationInterest.objects.count()
        emailed = ApplicationInterest.objects.filter(
            last_notified_at__isnull=False
        ).count()
        not_emailed = total - emailed
        pending = len(pending_interest_entries())
        return Response(
            {
                "total": total,
                "emailed": emailed,
                "pending": pending,
                # not emailed yet, but already applied this season, so skipped
                "already_applied": not_emailed - pending,
                "batch_limit": INTEREST_BATCH_LIMIT,
                "sending": interest_send_in_progress(),
            }
        )


class ApplicationInterestEntriesView(APIView):
    """Chairperson-only, searchable/exportable interest-list source data."""

    permission_classes = [IsChairperson]

    def get(self, request):
        pending_ids = {
            entry.pk for entry in pending_interest_entries()
        }
        applications = BallcrewApplication.objects.all()
        tournament = Tournament.objects.order_by("-year").first()
        if tournament:
            applications = applications.filter(submitted_at__year=tournament.year)
        applied_emails = {
            email.strip().lower()
            for email in applications.values_list("email", flat=True)
            if email
        }

        entries = []
        for entry in ApplicationInterest.objects.all().order_by("created_at", "pk"):
            if entry.last_notified_at:
                notification_status = "notified"
            elif entry.email.lower() in applied_emails:
                notification_status = "already_applied"
            else:
                notification_status = "pending"
            entries.append(
                {
                    "id": entry.pk,
                    "first_name": entry.first_name,
                    "email": entry.email,
                    "created_at": entry.created_at.isoformat(),
                    "last_notified_at": (
                        entry.last_notified_at.isoformat()
                        if entry.last_notified_at else None
                    ),
                    "notification_status": notification_status,
                    "pending_notification": entry.pk in pending_ids,
                }
            )
        return Response({"count": len(entries), "results": entries})


class ApplicationInterestImportView(APIView):
    """
    Chairperson: add many emails at once (e.g. pasted from the existing
    Google Sheet). Anything that looks like an email is added; names and other
    text around them are ignored. If `already_emailed` is true, the new
    people are marked as already notified so the button won't email them.
    """

    permission_classes = [IsChairperson]

    def post(self, request):
        raw = str(request.data.get("emails") or "")
        if len(raw) > 200_000:
            raise ValidationError({"emails": "That's too much text at once."})
        already_emailed = bool(request.data.get("already_emailed"))

        tokens = re.split(r"[\s,;]+", raw)
        seen, invalid = set(), []
        for token in tokens:
            token = token.strip("<>\"'()[]")
            if "@" not in token:
                continue
            email = token.lower()
            if email in seen:
                continue
            seen.add(email)
            try:
                validate_email(email)
            except DjangoValidationError:
                invalid.append(token)

        valid = [e for e in seen if e not in {t.lower() for t in invalid}]
        if len(valid) > 5000:
            raise ValidationError({"emails": "Please add 5,000 or fewer at a time."})

        existing = set(
            ApplicationInterest.objects.filter(email__in=valid).values_list(
                "email", flat=True
            )
        )
        now = timezone.now()
        new_entries = [
            ApplicationInterest(
                email=e, last_notified_at=now if already_emailed else None
            )
            for e in valid
            if e not in existing
        ]
        ApplicationInterest.objects.bulk_create(new_entries, ignore_conflicts=True)
        return Response(
            {
                "added": len(new_entries),
                "already_on_list": len(valid) - len(new_entries),
                "invalid": invalid[:20],
            }
        )


class ApplicationInterestNotifyView(APIView):
    """
    Chairperson: email the application link to everyone on the interest list
    who hasn't been emailed yet. Only allowed while applications are open
    (otherwise the link in the email wouldn't work). Sends in the background.
    """

    permission_classes = [IsChairperson]

    def post(self, request):
        if not ApplicationSettings.get_solo().is_open:
            raise ValidationError(
                {"detail": "Open applications first, so the link in the email works."}
            )
        if interest_send_in_progress():
            return Response(
                {"detail": "A send is already in progress. Give it a minute."},
                status=status.HTTP_409_CONFLICT,
            )

        pending = len(pending_interest_entries())
        if pending == 0:
            return Response({"queued": 0, "remaining_after": 0})

        send_interest_notifications_async()
        queued = min(pending, INTEREST_BATCH_LIMIT)
        return Response({"queued": queued, "remaining_after": pending - queued})
