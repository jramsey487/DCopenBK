from django.utils import timezone
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.notifications import NotificationFeedItem


class NotificationFeedView(APIView):
    """Chronological, per-user in-app notification history."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        unread_count = NotificationFeedItem.objects.filter(user=request.user, read_at__isnull=True).count()
        if request.query_params.get("summary") == "1":
            return Response({"unread_count": unread_count})
        items = NotificationFeedItem.objects.filter(user=request.user).order_by("-created_at", "-id")[:100]
        return Response({
            "unread_count": unread_count,
            "items": [{
                "id": item.id,
                "kind": item.kind,
                "title": item.title,
                "body": item.body,
                "target_url": item.target_url,
                "created_at": item.created_at,
                "read": item.read_at is not None,
            } for item in items],
        })

    def patch(self, request):
        queryset = NotificationFeedItem.objects.filter(user=request.user, read_at__isnull=True)
        item_id = request.data.get("id")
        now = timezone.now()
        if item_id:
            queryset = queryset.filter(pk=item_id)
        updated = queryset.count()
        queryset.update(read_at=now)
        return Response({"updated": updated})
