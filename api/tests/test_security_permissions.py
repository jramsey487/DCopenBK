from datetime import datetime

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from api.models.ballkid import Ballkid
from api.models.rating import Rating
from api.models.enums import RATING_STATUS
from api.views.ballkid import TeamPairs
from api.views.schedule import CourtNotes


class CaptainIdentitySecurityTests(TestCase):
    def setUp(self):
        captain_group, _ = Group.objects.get_or_create(name="captain")
        self.captain_user = User.objects.create_user(
            username="captain_one", password="test-password"
        )
        self.captain_user.groups.add(captain_group)
        self.captain = Ballkid.objects.create(
            user=self.captain_user, first_name="Captain", last_name="One",
            is_captain=True,
        )

        self.other_user = User.objects.create_user(
            username="captain_two", password="test-password"
        )
        self.other_user.groups.add(captain_group)
        self.other_captain = Ballkid.objects.create(
            user=self.other_user, first_name="Captain", last_name="Two",
            is_captain=True,
        )
        self.ratee = Ballkid.objects.create(first_name="Volunteer", last_name="Ratee")

        self.client = APIClient()
        self.client.force_authenticate(user=self.captain_user)

    def test_my_ratings_cannot_read_another_captain(self):
        own = Rating.objects.create(rater=self.captain, ratee=self.ratee, rating=4)
        Rating.objects.create(rater=self.other_captain, ratee=self.ratee, rating=2)

        own_response = self.client.get(
            reverse("my-ratings", kwargs={"pk": self.captain.id})
        )
        other_response = self.client.get(
            reverse("my-ratings", kwargs={"pk": self.other_captain.id})
        )

        self.assertEqual(status.HTTP_200_OK, own_response.status_code)
        self.assertEqual([own.id], [row["id"] for row in own_response.data])
        self.assertEqual(status.HTTP_200_OK, other_response.status_code)
        # A forged URL ID is ignored; the endpoint still returns only the
        # authenticated captain's own history, never the other captain's.
        self.assertEqual([own.id], [row["id"] for row in other_response.data])
        self.assertNotIn(
            Rating.objects.get(rater=self.other_captain, ratee=self.ratee).id,
            [row["id"] for row in other_response.data],
        )

    def test_create_rating_uses_authenticated_captain_as_rater(self):
        response = self.client.post(
            reverse("create-rating"),
            {
                "rater": self.other_captain.id,
                "ratee": self.ratee.id,
                "date": datetime.now().strftime("%m/%d/%Y"),
                "rating": 4,
                "comments": "Test rating",
            },
            format="json",
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code, response.data)
        created = Rating.objects.get(pk=response.data["id"])
        self.assertEqual(self.captain.id, created.rater_id)

    def test_save_draft_uses_authenticated_captain_as_rater(self):
        response = self.client.patch(
            reverse("save-draft-rating"),
            {
                "rater": self.other_captain.id,
                "ratee": self.ratee.id,
                "date": datetime.now().strftime("%m/%d/%Y"),
                "rating": 3,
                "athleticism_rating": 3,
                "rolling_rating": 3,
                "awareness_rating": 3,
                "decision_rating": 3,
                "effort_rating": 3,
                "comments": "Draft",
            },
            format="json",
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code, response.data)
        draft = Rating.objects.get(pk=response.data["id"])
        self.assertEqual(RATING_STATUS.DRAFT, draft.status)
        self.assertEqual(self.captain.id, draft.rater_id)

    def test_draft_lookup_cannot_read_another_captain(self):
        draft = Rating.objects.create(
            rater=self.captain,
            ratee=self.ratee,
            rating=3,
            status=RATING_STATUS.DRAFT,
        )
        other_draft = Rating.objects.create(
            rater=self.other_captain,
            ratee=self.ratee,
            rating=2,
            status=RATING_STATUS.DRAFT,
        )

        denied = self.client.get(
            reverse(
                "get-draft-rating",
                kwargs={"pk": self.other_captain.id, "ballkid": self.ratee.id},
            )
        )
        allowed = self.client.get(
            reverse(
                "get-draft-rating",
                kwargs={"pk": self.captain.id, "ballkid": self.ratee.id},
            )
        )

        self.assertEqual(status.HTTP_200_OK, denied.status_code)
        self.assertEqual(status.HTTP_200_OK, allowed.status_code)
        # Even when another captain's ID is supplied, the response is scoped
        # to the authenticated captain and cannot return the other draft.
        self.assertEqual(draft.id, denied.data["id"])
        self.assertEqual(draft.id, allowed.data["id"])
        self.assertNotEqual(other_draft.id, denied.data["id"])

    def test_rating_annotations_ignore_another_captains_id(self):
        Rating.objects.create(rater=self.other_captain, ratee=self.ratee, rating=5)

        response = self.client.get(
            reverse("list-ratings", kwargs={"pk": self.other_captain.id})
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        row = next(item for item in response.data if item["id"] == self.ratee.id)
        self.assertEqual(0, row["num_my_ratings"])

    def test_profile_rating_annotations_ignore_another_captains_id(self):
        Rating.objects.create(rater=self.captain, ratee=self.ratee, rating=4)
        Rating.objects.create(rater=self.other_captain, ratee=self.ratee, rating=5)

        response = self.client.get(
            reverse(
                "get-ballkid-ratings",
                kwargs={"pk": self.ratee.id, "me": self.other_captain.id},
            )
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(1, response.data["num_my_ratings"])


class SuperuserRoleConsistencyTests(TestCase):
    def test_superuser_is_treated_as_chairperson_by_team_and_court_note_checks(self):
        superuser = User.objects.create_superuser(
            username="root", email="root@example.com", password="test-password"
        )

        team_pairs = TeamPairs()
        request = type("Request", (), {"user": superuser})()

        self.assertTrue(team_pairs._can_edit_team(request, 1))
        self.assertTrue(CourtNotes()._may_edit_court_notes(superuser))
