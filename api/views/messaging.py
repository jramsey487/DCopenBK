from datetime import timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import (
    Case,
    Count,
    F,
    OuterRef,
    Q,
    Subquery,
    When,
)
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.messaging import DirectConversation, DirectMessage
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


def messaging_is_available():
    return active_messaging_tournament() is not None


def season_required():
    if not messaging_is_available():
        return Response(
            {"detail": "Messaging is available only during the active tournament season."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None


def display_user(user):
    """Return a safe display identity without exposing email or account details."""
    ballkid = user.ballkid.filter(is_active=True).first()
    if ballkid:
        name = f"{ballkid.first_name} {ballkid.last_name}".strip()
    else:
        name = user.get_full_name().strip() or user.username
    groups = set(user.groups.values_list("name", flat=True))
    if user.is_superuser or "chairperson" in groups:
        role = "Chairperson"
    elif "captain" in groups:
        role = "Team Leader"
    else:
        role = "Ballcrew"
    return {"id": user.pk, "name": name, "role": role}


def conversation_for_user_or_404(conversation_id, user):
    return DirectConversation.objects.filter(pk=conversation_id).filter(
        Q(user_one=user) | Q(user_two=user)
    ).first()


class MessagingStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        available = messaging_is_available()
        unread_count = 0
        if available:
            conversations = DirectConversation.objects.filter(
                Q(user_one=request.user) | Q(user_two=request.user)
            ).annotate(
                read_at=Case(
                    When(user_one=request.user, then=F("user_one_last_read_at")),
                    default=F("user_two_last_read_at"),
                )
            )
            unread_count = DirectMessage.objects.filter(
                conversation__in=conversations,
                created_at__gt=OuterRef("read_at"),
            ).count() if False else 0
            # Count unread messages without exposing conversation contents.
            for conversation in conversations:
                read_at = (
                    conversation.user_one_last_read_at
                    if conversation.user_one_id == request.user.pk
                    else conversation.user_two_last_read_at
                )
                unread_count += conversation.messages.filter(
                    created_at__gt=read_at
                ).exclude(sender=request.user).count()

        tournament = active_messaging_tournament() if available else None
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
        return Response([display_user(user) for user in users.order_by("first_name", "last_name", "username")[:50]])


class MessagingConversationListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unavailable = season_required()
        if unavailable:
            return unavailable

        last_message = DirectMessage.objects.filter(
            conversation=OuterRef("pk")
        ).order_by("-created_at", "-pk")
        conversations = (
            DirectConversation.objects.filter(
                Q(user_one=request.user) | Q(user_two=request.user)
            )
            .select_related("user_one", "user_two")
            .annotate(
                read_at=Case(
                    When(user_one=request.user, then=F("user_one_last_read_at")),
                    default=F("user_two_last_read_at"),
                ),
                unread_count=Count(
                    "messages",
                    filter=Q(messages__created_at__gt=F("read_at"))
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
            other = conversation.other_user(request.user)
            results.append({
                "id": conversation.pk,
                "other_user": display_user(other),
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
        ).first()
        if recipient is None:
            return Response(
                {"detail": "That user is not available for messaging."},
                status=status.HTTP_404_NOT_FOUND,
            )

        first, second = sorted([request.user, recipient], key=lambda user: user.pk)
        now = timezone.now()
        conversation, _ = DirectConversation.objects.get_or_create(
            user_one=first,
            user_two=second,
            defaults={
                "user_one_last_read_at": now,
                "user_two_last_read_at": now,
            },
        )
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
        conversation = conversation_for_user_or_404(conversation_id, request.user)
        if conversation is None:
            return Response({"detail": "Conversation not found."}, status=status.HTTP_404_NOT_FOUND)

        conversation.mark_read(request.user)
        after = request.query_params.get("after")
        messages = conversation.messages.select_related("sender").order_by("created_at", "pk")
        if after:
            from django.utils.dateparse import parse_datetime
            parsed_after = parse_datetime(after)
            if parsed_after is None:
                return Response({"detail": "Invalid after timestamp."}, status=status.HTTP_400_BAD_REQUEST)
            messages = messages.filter(created_at__gt=parsed_after)
        else:
            messages = messages.order_by("-created_at", "-pk")[:100]
            messages = list(reversed(list(messages)))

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
        conversation = conversation_for_user_or_404(conversation_id, request.user)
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

        message = DirectMessage.objects.create(
            conversation=conversation,
            sender=request.user,
            body=body,
        )
        conversation.updated_at = message.created_at
        conversation.save(update_fields=["updated_at"])
        return Response({
            "id": message.pk,
            "sender_id": message.sender_id,
            "sender_name": display_user(request.user)["name"],
            "body": message.body,
            "created_at": message.created_at,
        }, status=status.HTTP_201_CREATED)
