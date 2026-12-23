from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import status
from django.shortcuts import get_object_or_404

from api.models.rating import Rating
from api.models.ballkid import Ballkid
from api.permissions import is_chairperson_or_superuser
from api.utils.push_notifications import deliver_push


class ShareRatingFeedback(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request):
        if not is_chairperson_or_superuser(request.user):
            return Response({"detail": "Only chairpersons can share evaluation comments."}, status=status.HTTP_403_FORBIDDEN)

        rating = get_object_or_404(Rating.objects.select_related("ratee__user"), pk=request.data.get("rating_id"))
        was_shared = rating.comments_shared and bool((rating.comments or "").strip())
        comments = (rating.comments or "").strip()
        should_share = bool(request.data.get("share_comments")) and bool(comments)
        rating.comments_shared = should_share
        rating.save(update_fields=["comments_shared"])

        if should_share and not was_shared and rating.ratee.user_id:
            deliver_push(
                rating.ratee.user,
                "feedback_shared",
                f"rating-{rating.pk}",
                {
                    "title": "Feedback has been shared with you",
                    "body": "Feedback has been shared with you",
                    "url": "/my-profile",
                },
            )

        return Response({"comments_shared": should_share})


class MySharedFeedback(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        ballkid_id = Ballkid.objects.filter(user=request.user).values_list("id", flat=True).first()
        if ballkid_id is None:
            return Response([], status=status.HTTP_200_OK)
        ratings = Rating.objects.filter(
            ratee_id=ballkid_id,
            comments_shared=True,
            status="Complete",
        ).exclude(comments__regex=r"^\\s*$").order_by("-date", "-id")
        return Response([
            {"id": rating.id, "date": rating.date.isoformat(), "comments": rating.comments}
            for rating in ratings
        ])
