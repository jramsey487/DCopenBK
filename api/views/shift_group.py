"""
Views for managing ShiftGroups (admin-only "keep these ballkids on the same
team/shift" mappings).

Wire into api/urls.py:

    path("shift-groups", ShiftGroupListCreateView.as_view()),
    path("shift-groups/<int:pk>", ShiftGroupDetailView.as_view()),
"""

from django.db import transaction
from rest_framework import generics

from api.models.ballkid import Ballkid
from api.models.shift_group import ShiftGroup
from api.permissions import IsChairperson
from api.serializers_shift_group import ShiftGroupSerializer


class ShiftGroupLockingMixin:
    def _lock_requested_ballkids(self, request):
        ids = request.data.get("ballkids")
        if not isinstance(ids, (list, tuple)):
            return

        # Serialize overlapping membership changes by locking the selected
        # ballkid rows in a stable order before serializer validation runs.
        valid_ids = []
        for ballkid_id in ids:
            try:
                valid_ids.append(int(ballkid_id))
            except (TypeError, ValueError):
                continue

        list(
            Ballkid.objects.select_for_update()
            .filter(pk__in=valid_ids)
            .order_by("pk")
            .values_list("pk", flat=True)
        )


class ShiftGroupListCreateView(ShiftGroupLockingMixin, generics.ListCreateAPIView):
    queryset = ShiftGroup.objects.all().prefetch_related("ballkids")
    serializer_class = ShiftGroupSerializer
    permission_classes = [IsChairperson]

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        self._lock_requested_ballkids(request)
        return super().create(request, *args, **kwargs)


class ShiftGroupDetailView(ShiftGroupLockingMixin, generics.RetrieveUpdateDestroyAPIView):
    queryset = ShiftGroup.objects.all().prefetch_related("ballkids")
    serializer_class = ShiftGroupSerializer
    permission_classes = [IsChairperson]

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        self._lock_requested_ballkids(request)
        return super().update(request, *args, **kwargs)
