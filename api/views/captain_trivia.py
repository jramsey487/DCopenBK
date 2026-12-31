"""Safe application trivia facts for a captain's assigned team."""

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models.ballkid import Ballkid
from api.models.schedule import Tournament
from api.permissions import IsChairpersonOrCaptain
from api.utils.trivia import current_score, latest_applications, usable_fact
from api.utils.utils import get_current_year


class CaptainTeamTrivia(APIView):
    """Return only reviewed, safe-to-share facts from the requesting captain's team."""

    permission_classes = [IsAuthenticated, IsChairpersonOrCaptain]

    def get(self, request):
        if not request.user.groups.filter(name="captain").exists():
            return Response({"facts": []})

        captain = Ballkid.objects.filter(user=request.user, is_captain=True).first()
        if captain is None or not captain.current_team:
            return Response({"facts": []})

        year = get_current_year()
        tournament = Tournament.objects.filter(year=year).first()
        if not tournament or not tournament.show_teams:
            return Response({"facts": []})

        facts = []
        for ballkid_id, application in latest_applications(year).items():
            teammate = application.promoted_ballkid
            if (
                teammate.current_team != captain.current_team
                or teammate.is_cut
                or not teammate.is_active
                or not usable_fact(application.fun_fact)
            ):
                continue

            score = current_score(application)
            # Unreviewed or unsafe facts must never be surfaced as icebreakers.
            if score is None or not score.is_safe:
                continue

            facts.append(
                {
                    "id": ballkid_id,
                    "name": teammate.get_name(),
                    "fun_fact": application.fun_fact.strip(),
                    "interest_score": score.interest_score,
                }
            )

        facts.sort(key=lambda fact: (-fact["interest_score"], fact["name"].casefold()))
        return Response({"team": captain.current_team, "facts": facts})
