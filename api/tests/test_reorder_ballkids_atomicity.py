from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from api.models.ballkid import Ballkid, TeamHistory
from api.models.schedule import Tournament
from api.utils.utils import get_current_year, setup_testing_client


class ReorderBallkidsAtomicityTests(APITestCase):
    def setUp(self):
        self.client = setup_testing_client()
        Tournament.objects.create(year=get_current_year())
        self.url = reverse("reorder-ballkids")

    def make_board(self):
        return [
            Ballkid.objects.create(
                first_name=name,
                last_name="Roster",
                current_team=1,
                is_checked_in=True,
                board_order=index,
            )
            for index, name in enumerate(("Alex", "Blair", "Casey"))
        ]

    def test_reorder_moves_member_and_normalizes_board_order(self):
        alex, blair, casey = self.make_board()

        response = self.client.patch(
            self.url,
            {"ballkid_id": casey.id, "before_id": alex.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["ordered_ids"],
            [casey.id, alex.id, blair.id],
        )
        self.assertEqual(
            list(
                Ballkid.objects.filter(current_team=1)
                .order_by("board_order")
                .values_list("id", flat=True)
            ),
            [casey.id, alex.id, blair.id],
        )
        self.assertEqual(
            list(
                Ballkid.objects.filter(current_team=1)
                .order_by("board_order")
                .values_list("board_order", flat=True)
            ),
            [0, 1, 2],
        )

    def test_assignment_and_reorder_are_applied_together(self):
        alex, blair, casey = self.make_board()

        response = self.client.patch(
            self.url,
            {
                "ballkid_id": casey.id,
                "current_team": 2,
                "group_by": ["current_team"],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        casey.refresh_from_db()
        self.assertEqual(casey.current_team, 2)
        self.assertEqual(casey.board_order, 0)
        self.assertEqual(
            list(
                Ballkid.objects.filter(current_team=1)
                .order_by("board_order")
                .values_list("id", flat=True)
            ),
            [alex.id, blair.id],
        )

    def test_checked_out_ballkid_cannot_be_assigned_to_a_team(self):
        alex, blair, casey = self.make_board()
        casey.is_checked_in = False
        casey.save(update_fields=["is_checked_in"])

        response = self.client.patch(
            self.url,
            {
                "ballkid_id": casey.id,
                "current_team": 2,
                "group_by": ["current_team"],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        casey.refresh_from_db()
        self.assertEqual(casey.current_team, 1)
        self.assertEqual(
            list(
                TeamHistory.objects.filter(ballkid=casey).values_list("team", flat=True)
            ),
            [],
        )

    def test_inactive_or_cut_ballkid_cannot_be_assigned_to_a_team(self):
        for state_field in ("is_active", "is_cut"):
            with self.subTest(state_field=state_field):
                alex, blair, casey = self.make_board()
                setattr(casey, state_field, False if state_field == "is_active" else True)
                casey.save(update_fields=[state_field])

                response = self.client.patch(
                    self.url,
                    {
                        "ballkid_id": casey.id,
                        "current_team": 2,
                        "group_by": ["current_team"],
                    },
                    format="json",
                )

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                casey.refresh_from_db()
                self.assertEqual(casey.current_team, 1)

    def test_invalid_group_field_is_rejected_without_changes(self):
        alex, blair, casey = self.make_board()

        response = self.client.patch(
            self.url,
            {
                "ballkid_id": casey.id,
                "current_team": 2,
                "group_by": ["not_a_roster_field"],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        casey.refresh_from_db()
        self.assertEqual(casey.current_team, 1)
        self.assertEqual(casey.board_order, 2)

    def test_partial_board_reorder_rolls_back_on_save_failure(self):
        alex, blair, casey = self.make_board()
        original_save = Ballkid.save
        calls = {"count": 0}

        def fail_on_second_save(ballkid, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("forced reorder failure")
            return original_save(ballkid, *args, **kwargs)

        with patch.object(Ballkid, "save", new=fail_on_second_save):
            with self.assertRaises(RuntimeError):
                self.client.patch(
                    self.url,
                    {"ballkid_id": casey.id, "before_id": alex.id},
                    format="json",
                )

        for ballkid, expected_order in (
            (alex, 0),
            (blair, 1),
            (casey, 2),
        ):
            ballkid.refresh_from_db()
            self.assertEqual(ballkid.board_order, expected_order)
