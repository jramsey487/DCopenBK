from rest_framework import serializers
from api.models.ballkid import *
from api.models.schedule import *
from api.models.rating import *
from api.permissions import is_chairperson_or_superuser
from api.utils.tickets import as_et, option_label, winner_confirm_by
from api.utils.utils import calculate_ballkid_age


# Fields needed on list screens (check-in, rate-by-name, cut, teams, etc.).
# Omits private/profile-only data to shrink list payloads.
BALLKID_LIST_MODEL_FIELDS = (
    "id",
    "first_name",
    "last_name",
    "age",
    "image",
    "num_years_experience",
    "is_out_of_town",
    "is_captain",
    "is_chairperson",
    "preferred_position",
    "is_cut",
    "cut_status",
    "is_active",
    "is_banned",
    "is_checked_in",
    "current_team",
    "board_order",
    "finals_team",
    "position",
    "finals_position",
    "num_tickets",
    "last_day",
    "checkout_comments",
)

# Heavy / profile-only columns deferred at the DB for list querysets.
BALLKID_LIST_DEFER_FIELDS = (
    "user",
    "date_of_birth",
    "phone",
    "emergency_name",
    "emergency_phone",
    "comments",
)


def viewer_is_chairperson_or_superuser(request):
    """Return and cache the chairperson-level list permission per request."""
    if request is None:
        return False

    cache_attribute = "_ballkid_list_is_chairperson_or_superuser"
    if hasattr(request, cache_attribute):
        return getattr(request, cache_attribute)

    user = getattr(request, "user", None)
    result = is_chairperson_or_superuser(user)
    setattr(request, cache_attribute, result)
    return result


def viewer_can_see_age(request):
    """Captains and chairpersons may see ages; regular ballcrew may not.

    Cache the decision on the request because this helper is called once per
    serialized ballkid. The chairperson check is shared with banned-status
    visibility so list serialization does not repeat group queries per row.
    With no request in serializer context, hide age.
    """
    if request is None:
        return False

    cache_attribute = "_ballkid_list_can_see_age"
    if hasattr(request, cache_attribute):
        return getattr(request, cache_attribute)

    user = getattr(request, "user", None)
    can_see_age = False
    if user is not None and user.is_authenticated:
        can_see_age = viewer_is_chairperson_or_superuser(request)
        if not can_see_age:
            can_see_age = user.groups.filter(name="captain").exists()

    setattr(request, cache_attribute, can_see_age)
    return can_see_age


class BallkidSerializer(serializers.ModelSerializer):
    # Checkin leaderboard fields
    checkin_duration = serializers.DurationField(required=False)
    checkin_days = serializers.IntegerField(required=False)
    avg_checkin_time = serializers.CharField(required=False)
    # Rating leaderboard fields
    num_ratings = serializers.IntegerField(required=False)
    raw_avg = serializers.FloatField(required=False)
    raw_stdev = serializers.FloatField(required=False)
    calibrated_avg = serializers.FloatField(required=False)
    calibrated_stdev = serializers.FloatField(required=False)
    scale = serializers.FloatField(required=False)
    offset = serializers.FloatField(required=False)
    distance_to_ideal = serializers.FloatField(required=False)
    # Court leaderboard fields
    court_duration = serializers.DurationField(required=False)
    stadium_duration = serializers.DurationField(required=False)
    harris_duration = serializers.DurationField(required=False)
    grandstand_duration = serializers.DurationField(required=False)
    four_duration = serializers.DurationField(required=False)
    five_duration = serializers.DurationField(required=False)
    # Other fields
    num_my_ratings = serializers.IntegerField(required=False)
    have_draft = serializers.BooleanField(required=False)
    self_cut = serializers.BooleanField(required=False)
    rank = serializers.IntegerField(required=False)

    class Meta:
        model = Ballkid
        fields = "__all__"

    def to_representation(self, instance):
        data = super().to_representation(instance)
        date_of_birth = (
            instance.get("date_of_birth")
            if isinstance(instance, dict)
            else getattr(instance, "date_of_birth", None)
        )
        if date_of_birth:
            data["age"] = calculate_ballkid_age(date_of_birth)
        return data


class BallkidListSerializer(serializers.ModelSerializer):
    """Lean serializer for list endpoints — skips profile-only fields."""

    num_ratings = serializers.IntegerField(required=False)
    calibrated_avg = serializers.FloatField(required=False)
    num_my_ratings = serializers.IntegerField(required=False)
    have_draft = serializers.BooleanField(required=False)
    self_cut = serializers.BooleanField(required=False)
    rank = serializers.IntegerField(required=False)

    class Meta:
        model = Ballkid
        fields = BALLKID_LIST_MODEL_FIELDS + (
            "num_ratings",
            "calibrated_avg",
            "num_my_ratings",
            "have_draft",
            "self_cut",
            "rank",
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if not viewer_can_see_age(request):
            data.pop("age", None)
        if not viewer_is_chairperson_or_superuser(request):
            data.pop("is_banned", None)
        return data


class ScheduleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Schedule
        fields = "__all__"


class CourtNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourtNote
        fields = ("id", "court", "date", "message", "updated_at")


class TeamPairSerializer(serializers.ModelSerializer):
    ballkid_a_name = serializers.SerializerMethodField()
    ballkid_b_name = serializers.SerializerMethodField()

    class Meta:
        model = TeamPair
        fields = (
            "id",
            "team",
            "position",
            "ballkid_a",
            "ballkid_b",
            "ballkid_a_name",
            "ballkid_b_name",
            "created_at",
        )

    def get_ballkid_a_name(self, obj):
        return obj.ballkid_a.get_name()

    def get_ballkid_b_name(self, obj):
        return obj.ballkid_b.get_name()


class TournamentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tournament
        # Calibration internals are persisted for the chairperson-only
        # calibrated-ratings endpoint, not exposed through tournament settings.
        exclude = (
            "rcal_calibration_status",
            "rcal_calibration_excluded",
            "rcal_calibration_error",
            "rcal_calibration_signature",
        )


class CheckinAnalyticsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CheckinAnalytics
        fields = "__all__"


class CourtAnalyticsSerializer(serializers.ModelSerializer):
    class Meta:
        model = CourtAnalytics
        fields = "__all__"


class CaptainAnalyticsSerializer(serializers.ModelSerializer):
    # Lean list serializer: the full BallkidSerializer would nest phone,
    # emergency contact, DOB and private comments for every captain.
    captain = BallkidListSerializer()

    class Meta:
        model = CaptainAnalytics
        fields = ("captain", "count", "duration")


class CheckinHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CheckinHistory
        fields = "__all__"


class TeamHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TeamHistory
        fields = "__all__"


class CaptainHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CaptainHistory
        fields = "__all__"


class FinalsHistorySerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(max_length=60, required=False)
    last_name = serializers.CharField(max_length=60, required=False)

    class Meta:
        model = FinalsHistory
        fields = "__all__"


class FinalsAnalyticsSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(max_length=60, required=False)
    last_name = serializers.CharField(max_length=60, required=False)

    class Meta:
        model = FinalsAnalytics
        fields = "__all__"


class CutHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = CutHistory
        fields = "__all__"


class RatingSerializer(serializers.ModelSerializer):
    ratee_name = serializers.CharField(max_length=60, required=False)
    rater_name = serializers.CharField(max_length=60, required=False)
    year = serializers.IntegerField(required=False)
    month = serializers.IntegerField(required=False)
    day = serializers.IntegerField(required=False)

    class Meta:
        model = Rating
        fields = "__all__"


class CalibrationParamsSerializer(serializers.ModelSerializer):
    name = serializers.CharField(max_length=60, required=False)

    class Meta:
        model = CalibrationParams
        fields = "__all__"


class BannerSerializer(serializers.ModelSerializer):
    ballkid_name = serializers.CharField(max_length=60, required=False)

    class Meta:
        model = Banner
        fields = "__all__"


class TicketSerializer(serializers.ModelSerializer):
    ballkid_name = serializers.CharField(max_length=60, required=False)
    num_tickets = serializers.SerializerMethodField()
    option_label = serializers.SerializerMethodField()
    winner_confirm_by = serializers.SerializerMethodField()
    waitlist_run_at = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = "__all__"

    def get_num_tickets(self, obj):
        ballkid = getattr(obj, "ballkid", None)
        if ballkid is not None:
            return ballkid.num_tickets or 0
        return getattr(obj, "num_tickets", 0) or 0

    def get_option_label(self, obj):
        if getattr(obj, "ticket_option_id", None):
            return option_label(obj.ticket_option)
        return obj.session or ""

    def get_winner_confirm_by(self, obj):
        session = getattr(obj, "ticket_session", None)
        if session is None:
            return None
        return as_et(winner_confirm_by(session)).isoformat()

    def get_waitlist_run_at(self, obj):
        session = getattr(obj, "ticket_session", None)
        if session is None or not session.waitlist_run_at:
            return None
        return as_et(session.waitlist_run_at).isoformat()