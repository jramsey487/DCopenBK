from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, Q, Subquery, OuterRef
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.ballkid import Ballkid, TeamHistory
from api.models.messaging import Conversation, ConversationParticipant, ConversationMessage
from api.models.schedule import Schedule, Tournament


User = get_user_model()
MESSAGE_RETENTION_DAYS = 365
MAX_MESSAGE_LENGTH = 4000


def active_messaging_tournament(now=None):
    """Return the tournament whose local calendar dates currently include today."""
    now = now or timezone.now()
    candidate_years = {now.year - 1, now.year, now.year + 1}
    for tournament in Tournament.objects.filter(
        year__in=candidate_years,
        start_date__isnull=False,
        end_date__isnull=False,
    ):
        try:
            local_now = timezone.localtime(now, ZoneInfo(tournament.timezone))
        except (ZoneInfoNotFoundError, ValueError):
            continue
        if local_now.year == tournament.year and tournament.start_date <= local_now.date() <= tournament.end_date:
            return tournament
    return None


def season_required():
    if active_messaging_tournament() is None:
        return Response(
            {"detail": "Team chats are available only during the active tournament."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


def display_user(user):
    """Return a safe display identity without exposing email or account details."""
    ballkids = [ballkid for ballkid in user.ballkid.all() if ballkid.is_active]
    if ballkids:
        ballkid = ballkids[0]
        name = f"{ballkid.first_name} {ballkid.last_name}".strip()
    else:
        name = user.get_full_name().strip() or user.username
    groups = {group.name for group in user.groups.all()}
    if user.is_superuser or "chairperson" in groups or any(b.is_chairperson for b in ballkids):
        role = "Chairperson"
    elif any(b.is_captain for b in ballkids) or "captain" in groups:
        role = "Team Leader"
    else:
        role = "Ballcrew"
    return {"id": user.pk, "name": name, "role": role}


def is_chairperson(user):
    return (
        user.is_superuser
        or user.groups.filter(name="chairperson").exists()
        or Ballkid.objects.filter(user=user, is_chairperson=True, is_active=True).exists()
    )


def scheduled_team_days(tournament):
    """Return the unique local dates and teams that actually have scheduled shifts."""
    try:
        zone = ZoneInfo(tournament.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo("America/New_York")
    rows = Schedule.objects.filter(team__gt=0, start__isnull=False).only("start", "team")
    days = set()
    for shift in rows.iterator():
        local_day = timezone.localtime(shift.start, zone).date()
        if tournament.start_date <= local_day <= tournament.end_date:
            days.add((local_day, shift.team))
    return sorted(days)


def sync_team_chat_members(conversation, tournament):
    """Synchronize access from the roster that belonged to this team on this date."""
    try:
        zone = ZoneInfo(tournament.timezone)
    except (ZoneInfoNotFoundError, ValueError):
        zone = ZoneInfo("America/New_York")
    day_start = timezone.make_aware(datetime.combine(conversation.context_date, time.min), zone)
    day_end = day_start + timedelta(days=1)
    historical_assignment = Q(
        teamhistory__team=conversation.team_number,
        teamhistory__start__lt=day_end,
    ) & (Q(teamhistory__end__isnull=True) | Q(teamhistory__end__gte=day_start))
    # A small compatibility fallback covers imported/legacy roster rows that
    # predate TeamHistory tracking. Once a Ballkid has history, use the dated
    # history exclusively so later team moves do not rewrite yesterday's chat.
    no_history_fallback = Q(teamhistory__isnull=True, current_team=conversation.team_number)
    assigned_user_ids = set(
        Ballkid.objects.filter(
            is_active=True,
            user__isnull=False,
            user__is_active=True,
        ).filter(historical_assignment | no_history_fallback)
        .exclude(user__groups__name="ticketing")
        .values_list("user_id", flat=True).distinct()
    )
    chair_ids = set(
        User.objects.filter(
            Q(is_superuser=True) | Q(groups__name="chairperson") |
            Q(ballkid__is_chairperson=True, ballkid__is_active=True),
            is_active=True,
        ).values_list("pk", flat=True).distinct()
    )
    allowed_ids = assigned_user_ids | chair_ids
    current_ids = set(conversation.participants.values_list("user_id", flat=True))
    remove_ids = current_ids - allowed_ids
    add_ids = allowed_ids - current_ids
    if remove_ids:
        ConversationParticipant.objects.filter(
            conversation=conversation, user_id__in=remove_ids
        ).delete()
    if add_ids:
        ConversationParticipant.objects.bulk_create([
            ConversationParticipant(
                conversation=conversation,
                user_id=user_id,
                last_read_at=timezone.now() - timedelta(seconds=1),
            )
            for user_id in add_ids
        ], ignore_conflicts=True)


@transaction.atomic
def sync_team_chats(tournament):
    """Create the daily team channels and refresh their authorized membership."""
    for context_date, team_number in scheduled_team_days(tournament):
        title = f"{context_date.strftime('%A, %B')} {context_date.day} — Team {team_number:02d}"
        conversation, _ = Conversation.objects.get_or_create(
            kind=Conversation.KIND_TEAM,
            context_date=context_date,
            team_number=team_number,
            defaults={"title": title},
        )
        if conversation.title != title:
            conversation.title = title
            conversation.save(update_fields=["title"])
        sync_team_chat_members(conversation, tournament)


def team_conversation_for_user(conversation_id, user):
    conversation = Conversation.objects.filter(
        pk=conversation_id,
        kind=Conversation.KIND_TEAM,
        participants__user=user,
    ).first()
    return conversation


class MessagingStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tournament = active_messaging_tournament()
        if tournament:
            sync_team_chats(tournament)
        unread_count = 0
        if tournament:
            unread_count = ConversationMessage.objects.filter(
                conversation__kind=Conversation.KIND_TEAM,
                conversation__participants__user=request.user,
                created_at__gt=F("conversation__participants__last_read_at"),
            ).exclude(sender=request.user).count()
        return Response({
            "available": tournament is not None,
            "tournament_year": tournament.year if tournament else None,
            "unread_count": unread_count,
            "retention_days": MESSAGE_RETENTION_DAYS,
            "mode": "team_chats",
            "user_id": request.user.pk,
        })


class MessagingPeopleView(APIView):
    """Legacy endpoint intentionally disabled: users cannot browse or DM one another."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {"detail": "Private messaging has been replaced by daily team chats."},
            status=status.HTTP_410_GONE,
        )


class MessagingConversationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unavailable = season_required()
        if unavailable:
            return unavailable
        tournament = active_messaging_tournament()
        sync_team_chats(tournament)

        last_message = ConversationMessage.objects.filter(
            conversation=OuterRef("pk")
        ).order_by("-created_at", "-pk")
        conversations = (
            Conversation.objects.filter(
                kind=Conversation.KIND_TEAM,
                participants__user=request.user,
                context_date__gte=tournament.start_date,
                context_date__lte=tournament.end_date,
            )
            .annotate(
                unread_count=Count(
                    "messages",
                    filter=Q(messages__created_at__gt=F("participants__last_read_at"))
                    & ~Q(messages__sender=request.user),
                ),
                last_message_body=Subquery(last_message.values("body")[:1]),
                last_message_at=Subquery(last_message.values("created_at")[:1]),
            )
            .order_by("context_date", "team_number")
            .distinct()
        )
        return Response([{
            "id": channel.pk,
            "title": channel.title,
            "context_date": channel.context_date,
            "team_number": channel.team_number,
            "last_message": channel.last_message_body,
            "last_message_at": channel.last_message_at,
            "unread_count": channel.unread_count,
            "participants_count": channel.participants.count(),
        } for channel in conversations])

    def post(self, request):
        return Response(
            {"detail": "Private conversations are disabled. Use your assigned daily team chat."},
            status=status.HTTP_410_GONE,
        )


class MessagingConversationMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        unavailable = season_required()
        if unavailable:
            return unavailable
        tournament = active_messaging_tournament()
        sync_team_chats(tournament)
        conversation = team_conversation_for_user(conversation_id, request.user)
        if conversation is None:
            return Response({"detail": "Team chat not found."}, status=status.HTTP_404_NOT_FOUND)

        participant = ConversationParticipant.objects.get(
            conversation=conversation, user=request.user
        )
        participant.last_read_at = timezone.now()
        participant.save(update_fields=["last_read_at"])

        messages = conversation.messages.select_related("sender").prefetch_related(
            "sender__ballkid", "sender__groups"
        ).order_by("created_at", "pk")
        after_id = request.query_params.get("after_id")
        after = request.query_params.get("after")
        if after_id:
            try:
                messages = messages.filter(pk__gt=int(after_id))
            except (TypeError, ValueError):
                return Response({"detail": "Invalid after_id."}, status=status.HTTP_400_BAD_REQUEST)
        elif after:
            parsed_after = parse_datetime(after)
            if parsed_after is None:
                return Response({"detail": "Invalid after timestamp."}, status=status.HTTP_400_BAD_REQUEST)
            if timezone.is_naive(parsed_after):
                parsed_after = timezone.make_aware(parsed_after, timezone.get_current_timezone())
            messages = messages.filter(created_at__gt=parsed_after)

        return Response([{
            "id": message.pk,
            "sender_id": message.sender_id,
            "sender_name": display_user(message.sender)["name"],
            "sender_role": display_user(message.sender)["role"],
            "body": message.body,
            "created_at": message.created_at,
        } for message in messages])

    @transaction.atomic
    def post(self, request, conversation_id):
        unavailable = season_required()
        if unavailable:
            return unavailable
        tournament = active_messaging_tournament()
        sync_team_chats(tournament)
        conversation = team_conversation_for_user(conversation_id, request.user)
        if conversation is None:
            return Response({"detail": "Team chat not found."}, status=status.HTTP_404_NOT_FOUND)

        body = request.data.get("body")
        if not isinstance(body, str):
            return Response({"detail": "Message text is required."}, status=status.HTTP_400_BAD_REQUEST)
        body = body.strip()
        if not body:
            return Response({"detail": "Message cannot be empty."}, status=status.HTTP_400_BAD_REQUEST)
        if len(body) > MAX_MESSAGE_LENGTH:
            return Response(
                {"detail": f"Messages must be {MAX_MESSAGE_LENGTH} characters or fewer."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        message = ConversationMessage.objects.create(
            conversation=conversation, sender=request.user, body=body
        )
        conversation.save(update_fields=["updated_at"])
        identity = display_user(request.user)
        return Response({
            "id": message.pk,
            "sender_id": message.sender_id,
            "sender_name": identity["name"],
            "sender_role": identity["role"],
            "body": message.body,
            "created_at": message.created_at,
        }, status=status.HTTP_201_CREATED)
