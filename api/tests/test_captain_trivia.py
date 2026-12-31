from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import Group, User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from api.models.ballkid import Ballkid


class CaptainTeamTriviaTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="captain")
        self.user.groups.add(Group.objects.create(name="captain"))
        self.captain = Ballkid.objects.create(
            first_name="Casey",
            last_name="Captain",
            user=self.user,
            is_captain=True,
            current_team=3,
            is_active=True,
            is_cut=False,
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.url = reverse("captain-team-trivia")

    @patch("api.views.captain_trivia.get_current_year", return_value=2026)
    @patch("api.views.captain_trivia.Tournament.objects.filter")
    @patch("api.views.captain_trivia.latest_applications")
    @patch("api.views.captain_trivia.current_score")
    def test_returns_only_safe_reviewed_facts_from_own_team(
        self, current_score, latest_applications, tournament_filter, _year
    ):
        teammate = Ballkid.objects.create(
            first_name="Alex", last_name="Teammate", current_team=3,
            is_active=True, is_cut=False,
        )
        other_team = Ballkid.objects.create(
            first_name="Jordan", last_name="Other", current_team=4,
            is_active=True, is_cut=False,
        )
        safe_app = SimpleNamespace(promoted_ballkid=teammate, fun_fact="I once met a famous tennis player.")
        other_app = SimpleNamespace(promoted_ballkid=other_team, fun_fact="I can juggle five balls.")
        latest_applications.return_value = {
            teammate.id: safe_app,
            other_team.id: other_app,
        }
        current_score.side_effect = lambda app: (
            SimpleNamespace(is_safe=True, interest_score=8) if app is safe_app else
            SimpleNamespace(is_safe=True, interest_score=9)
        )
        tournament_filter.return_value.first.return_value = SimpleNamespace(show_teams=True)

        response = self.client.get(self.url)

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual([teammate.id], [fact["id"] for fact in response.data["facts"]])
        self.assertEqual("Alex Teammate", response.data["facts"][0]["name"])
        self.assertEqual(safe_app.fun_fact, response.data["facts"][0]["fun_fact"])

    @patch("api.views.captain_trivia.get_current_year", return_value=2026)
    @patch("api.views.captain_trivia.Tournament.objects.filter")
    def test_hides_facts_until_team_assignments_are_visible(self, tournament_filter, _year):
        tournament_filter.return_value.first.return_value = SimpleNamespace(show_teams=False)

        response = self.client.get(self.url)

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual([], response.data["facts"])

    def test_regular_ballcrew_cannot_access_endpoint(self):
        user = User.objects.create_user(username="ballcrew")
        user.groups.add(Group.objects.create(name="ballkid"))
        client = APIClient()
        client.force_authenticate(user=user)

        response = client.get(self.url)

        self.assertEqual(status.HTTP_403_FORBIDDEN, response.status_code)
