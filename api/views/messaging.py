from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, F, OuterRef, Prefetch, Q, Subquery
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.messaging import (
    Conversation,
    ConversationParticipant,
    ConversationMessage,
)
from api.models.schedule import Tournament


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
        if (
            local_now.year == tournament.year
            and tournament.start_date <= local_now.date() <= tournament.end_date
        ):
            return tournament
    return None


def season_required():
    if active_messaging_tournament() is None:
        return Response(
            {"detail": "Messaging is available only during the active tournament season."},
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
    if user.is_superuser or "chairperson" in groups:
        role = "Chairperson"
    elif "captain" in groups:
        role = "Team Leader"
    else:
        role = "Ballcrew"
    return {"id": user.pk, "name": name, "role": role}


def conversation_for_user_or_none(conversation_id, user):
    return Conversation.objects.filter(
        pk=conversation_id,
        kind=Conversation.KIND_DIRECT,
        participants__user=user,
    ).first()


class MessagingStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tournament = active_messaging_tournament()
        available = tournament is not None
        unread_count = 0
        if available:
            unread_count = ConversationMessage.objects.filter(
                conversation__participants__user=request.user,
                created_at__gt=F("conversation__participants__last_read_at"),
            ).exclude(sender=request.user).count()

        return Response({
            "available": available,
            "tournament_year": tournament.year if tournament else None,
            "unread_count": unread_count,
            "retention_days": MESSAGE_RETENTION_DAYS,
        })


class MessagingPeopleView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unavailable = season_required()
        if unavailable:
            return unavailable
        query = request.query_params.get("q", "").strip()[:80]
        users = User.objects.filter(is_active=True).exclude(pk=request.user.pk).exclude(
            groups__name="ticketing"
        ).distinct().prefetch_related("ballkid", "groups")
        if query:
            users = users.filter(
                Q(username__icontains=query)
                | Q(first_name__icontains=query)
                | Q(last_name__icontains=query)
                | Q(ballkid__first_name__icontains=query)
                | Q(ballkid__last_name__icontains=query)
            ).distinct()
        return Response([
            display_user(user)
            for user in users.order_by("first_name", "last_name", "username")[:50]
        ])


class MessagingConversationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unavailable = season_required()
        if unavailable:
            return unavailable

        last_message = ConversationMessage.objects.filter(
            conversation=OuterRef("pk")
        ).order_by("-created_at", "-pk")
        other_participants = ConversationParticipant.objects.exclude(
            user=request.user
        ).select_related("user").prefetch_related("user__ballkid", "user__groups")
        conversations = (
            Conversation.objects.filter(
                kind=Conversation.KIND_DIRECT,
                participants__user=request.user,
            )
            .prefetch_related(
                Prefetch("participants", queryset=other_participants)
            )
            .annotate(
                unread_count=Count(
                    "messages",
                    filter=Q(messages__created_at__gt=F("participants__last_read_at"))
                    & ~Q(messages__sender=request.user),
                ),
                last_message_body=Subquery(last_message.values("body")[:1]),
                last_message_at=Subquery(last_message.values("created_at")[:1]),
                last_message_sender_id=Subquery(last_message.values("sender_id")[:1]),
            )
            .order_by("-last_message_at", "-updated_at")
        )

        results = []
        for conversation in conversations:
            participants = list(conversation.participants.all())
            if not participants:
                continue
            other_user = participants[0].user
            results.append({
                "id": conversation.pk,
                "other_user": display_user(other_user),
                "last_message": conversation.last_message_body,
                "last_message_at": conversation.last_message_at,
                "last_message_sender_id": conversation.last_message_sender_id,
                "unread_count": conversation.unread_count,
            })
        return Response(results)

    @transaction.atomic
    def post(self, request):
        unavailable = season_required()
        if unavailable:
            return unavailable
        try:
            recipient_id = int(request.data.get("recipient_id"))
        except (TypeError, ValueError):
            return Response(
                {"detail": "A valid recipient_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if recipient_id == request.user.pk:
            return Response(
                {"detail": "You cannot start a conversation with yourself."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        recipient = User.objects.filter(pk=recipient_id, is_active=True).exclude(
            groups__name="ticketing"
        ).prefetch_related("ballkid", "groups").first()
        if recipient is None:
            return Response(
                {"detail": "That user is not available for messaging."},
                status=status.HTTP_404_NOT_FOUND,
            )

        first_id, second_id = sorted([request.user.pk, recipient.pk])
        direct_key = f"{first_id}:{second_id}"
        conversation, created = Conversation.objects.get_or_create(
            direct_key=direct_key,
            defaults={
                "kind": Conversation.KIND_DIRECT,
                "created_by": request.user,
            },
        )
        if created:
            # A tiny timestamp cushion ensures the first immediately-sent message
            # is newer than the recipient's initial read cursor.
            now = timezone.now() - timedelta(seconds=1)
            ConversationParticipant.objects.bulk_create([
                ConversationParticipant(
                    conversation=conversation,
                    user_id=first_id,
                    last_read_at=now,
                ),
                ConversationParticipant(
                    conversation=conversation,
                    user_id=second_id,
                    last_read_at=now,
                ),
            ])
        return Response({
            "id": conversation.pk,
            "other_user": display_user(recipient),
        }, status=status.HTTP_200_OK)


class MessagingConversationMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, conversation_id):
        unavailable = season_required()
        if unavailable:
            return unavailable
        conversation = conversation_for_user_or_none(conversation_id, request.user)
        if conversation is None:
            return Response({"detail": "Conversation not found."}, status=status.HTTP_404_NOT_FOUND)

        participant = ConversationParticipant.objects.get(
            conversation=conversation,
            user=request.user,
        )
        participant.last_read_at = timezone.now()
        participant.save(update_fields=["last_read_at"])

        messages = conversation.messages.select_related("sender").prefetch_related("sender__ballkid", "sender__groups").order_by("created_at", "pk")
        after_id = request.query_params.get("after_id")
        after = request.query_params.get("after")
        if after_id:
            try:
                messages = messages.filter(pk__gt=int(after_id))
            except (TypeError, ValueError):
                return Response(
                    {"detail": "Invalid after_id."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        elif after:
            parsed_after = parse_datetime(after)
            if parsed_after is None:
                return Response(
                    {"detail": "Invalid after timestamp."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if timezone.is_naive(parsed_after):
                parsed_after = timezone.make_aware(
                    parsed_after, timezone.get_current_timezone()
                )
            messages = messages.filter(created_at__gt=parsed_after)
        else:
            messages = list(reversed(list(messages.order_by("-created_at", "-pk")[:100])))

        return Response([
            {
                "id": message.pk,
                "sender_id": message.sender_id,
                "sender_name": display_user(message.sender)["name"],
                "body": message.body,
                "created_at": message.created_at,
            }
            for message in messages
        ])

    @transaction.atomic
    def post(self, request, conversation_id):
        unavailable = season_required()
        if unavailable:
            return unavailable
        conversation = conversation_for_user_or_none(conversation_id, request.user)
        if conversation is None:
            return Response({"detail": "Conversation not found."}, status=status.HTTP_404_NOT_FOUND)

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
            conversation=conversation,
            sender=request.user,
            body=body,
        )
        conversation.save(update_fields=["updated_at"])
        return Response({
            "id": message.pk,
            "sender_id": message.sender_id,
            "sender_name": display_user(request.user)["name"],
            "body": message.body,
            "created_at": message.created_at,
        }, status=status.HTTP_201_CREATED)
