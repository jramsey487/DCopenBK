from unittest.mock import patch

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from api.models.ballkid import Ballkid
from api.models.schedule import Tournament
from api.utils.utils import get_current_year, setup_testing_client


class BulkRosterAtomicityTests(APITestCase):
    def setUp(self):
        self.client = setup_testing_client()
        Tournament.objects.create(year=get_current_year())

    def make_ballkids(self, **overrides):
        defaults = {"last_name": "Kid"}
        defaults.update(overrides)
        return [
            Ballkid.objects.create(first_name=name, **defaults)
            for name in ("Alex", "Blair")
        ]

    def fail_on_second_validation(self):
        original_validate = Ballkid.validate
        calls = {"count": 0}

        def validate_with_failure(ballkid, *args, **kwargs):
            calls["count"] += 1
            if calls["count"] == 2:
                raise RuntimeError("forced bulk-operation failure")
            return original_validate(ballkid, *args, **kwargs)

        return validate_with_failure

    def assert_bulk_failure_rolls_back(self, url, payload, ballkids, fields):
        validate = self.fail_on_second_validation()
        with patch.object(Ballkid, "validate", new=validate):
            with self.assertRaises(RuntimeError):
                self.client.patch(url, payload, format="json")

        for ballkid in ballkids:
            ballkid.refresh_from_db()
            for field, expected in fields.items():
                self.assertEqual(getattr(ballkid, field), expected)

    def test_checkout_all_rolls_back_every_ballkid_on_failure(self):
        ballkids = self.make_ballkids(is_checked_in=True)
        self.assert_bulk_failure_rolls_back(
            reverse("checkout-all"),
            {"checkout_group": "all"},
            ballkids,
            {"is_checked_in": True},
        )

    def test_cut_all_rolls_back_every_ballkid_on_failure(self):
        ballkids = self.make_ballkids()
        cut_status = ballkids[0].cut_status
        self.assert_bulk_failure_rolls_back(
            reverse("cut-all"),
            {"should_cut": True, "self_cut": False, "cut_status": cut_status},
            ballkids,
            {"is_cut": False, "cut_status": cut_status},
        )

    def test_archive_all_rolls_back_every_ballkid_on_failure(self):
        ballkids = self.make_ballkids(comments="keep me", num_tickets=2)
        self.assert_bulk_failure_rolls_back(
            reverse("archive-all"),
            {},
            ballkids,
            {
                "is_active": True,
                "num_tickets": 2,
                "comments": "keep me",
            },
        )

    def test_reset_data_rolls_back_roster_changes_on_failure(self):
        ballkids = self.make_ballkids(
            is_checked_in=True, comments="keep me", num_tickets=2
        )
        self.assert_bulk_failure_rolls_back(
            reverse("reset-data"),
            {"year": get_current_year()},
            ballkids,
            {
                "is_active": True,
                "is_checked_in": True,
                "num_tickets": 2,
                "comments": "keep me",
            },
        )

    def test_clear_team_rolls_back_every_ballkid_on_failure(self):
        ballkids = self.make_ballkids(current_team=4)
        self.assert_bulk_failure_rolls_back(
            reverse("clear-team"),
            {"current_team": 4},
            ballkids,
            {"current_team": 4},
        )

    def test_create_teams_rolls_back_assignments_on_failure(self):
        ballkids = self.make_ballkids(is_checked_in=True, is_chairperson=True)
        self.assert_bulk_failure_rolls_back(
            reverse("create-teams"),
            {"numTeams": 1},
            ballkids,
            {"current_team": 0},
        )
