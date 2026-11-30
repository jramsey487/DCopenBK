from django.db import transaction
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.ballkid import Ballkid, CHECKOUT_TIMES


class UpdateMyCheckoutTime(APIView):
    """Allow a checked-in volunteer to edit only their own planned checkout time."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, format=None):
        # This endpoint intentionally accepts no target ballkid ID and no other
        # editable fields, preventing ID substitution or profile side effects.
        if not isinstance(request.data, dict) or set(request.data.keys()) != {
            "checkout_comments"
        }:
            return Response(
                {"detail": "Submit only checkout_comments."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        value = request.data.get("checkout_comments")
        allowed_values = {choice for choice, _label in CHECKOUT_TIMES.choices}
        if value in ("", None):
            value = None
        elif not isinstance(value, str) or value not in allowed_values:
            return Response(
                {"checkout_comments": "Select a valid planned checkout time."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            try:
                ballkid = Ballkid.objects.select_for_update().get(user=request.user)
            except (Ballkid.DoesNotExist, Ballkid.MultipleObjectsReturned):
                return Response(
                    {"detail": "Your account is not linked to exactly one ballkid."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if not ballkid.is_checked_in:
                return Response(
                    {"detail": "You can update your planned checkout time only while checked in."},
                    status=status.HTTP_403_FORBIDDEN,
                )

            ballkid.checkout_comments = value
            ballkid.save(update_fields=["checkout_comments"])

        return Response(
            {
                "checkout_comments": ballkid.checkout_comments,
                "is_checked_in": ballkid.is_checked_in,
            },
            status=status.HTTP_200_OK,
        )
