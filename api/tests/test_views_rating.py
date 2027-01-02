from django.test import TestCase
from django.core.cache import cache
from unittest.mock import patch
import hashlib
from django.urls import reverse
from datetime import datetime, timedelta, date
from rest_framework.test import APITestCase, APIClient

from api.views.rating import *
from api.models.rating import CalibrationParams, Rating
from api.models.enums import RATING_STATUS
from api.models.ballkid import Ballkid
from api.serializers import BallkidSerializer
from api.utils.utils import *
from api.utils.analytics_cache import calibration_signature
from api.calibration import CalibrationParameters


class TestViewsRatingHelpers(TestCase):
    def setUp(self):
        self.tournament = Tournament(year=get_current_year())
        self.tournament.save()

        self.ratee1 = Ballkid(first_name="Lacy", last_name="Iosue")
        self.ratee2 = Ballkid(first_name="Andrea", last_name="Iosue")
        self.ratee3 = Ballkid(first_name="Lace", last_name="Iosue")
        self.rater1 = Ballkid(first_name="Captain", last_name="Iosue")
        self.rater2 = Ballkid(first_name="Joe", last_name="Iosue")
        self.rater3 = Ballkid(first_name="Dino", last_name="Iosue")
        self.ratee1.save()
        self.ratee2.save()
        self.ratee3.save()
        self.rater1.save()
        self.rater2.save()
        self.rater3.save()

        self.days_per_bucket = 3

    def test_queryset_to_rcal_empty(self):
        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        self.assertEqual({}, queryset_to_rcal(ratings))

    def test_queryset_to_rcal_overall_zero(self):
        rating1 = Rating.objects.create(
            ratee=self.ratee1, rater=self.rater1, date=date.today(), rating=0
        )
        rating2 = Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater2,
            date=date.today() - timedelta(days=1),
            rating=0,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_dict = {}

        self.assertEqual(rcal_dict, queryset_to_rcal(ratings))

    def test_queryset_to_rcal_single_rating_per_rater_per_ratee(self):
        rating1 = Rating.objects.create(
            ratee=self.ratee1, rater=self.rater1, date=date.today(), rating=3.5
        )
        rating2 = Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater2,
            date=date.today() - timedelta(days=1),
            rating=5,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_dict = {
            (self.rater1.id, self.ratee1.id, 0): 3.5,
            (self.rater2.id, self.ratee2.id, 0): 5,
        }

        self.assertEqual(rcal_dict, queryset_to_rcal(ratings))

    def test_queryset_to_rcal_multiple_ratings_per_rater(self):
        test_date = date(get_current_year(), 7, 10)
        rating1 = Rating.objects.create(
            ratee=self.ratee1, rater=self.rater1, date=test_date, rating=3.5
        )
        rating2 = Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater1,
            date=test_date - timedelta(days=1),
            rating=5,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_dict = {
            (self.rater1.id, self.ratee1.id, 0): 3.5,
            (self.rater1.id, self.ratee2.id, 0): 5,
        }

        self.assertEqual(rcal_dict, queryset_to_rcal(ratings))

    def test_queryset_to_rcal_multiple_ratings_per_rater_across_buckets(self):
        # Keep both ratings in the same season even when the test runs near
        # New Year's Day. The bucket calculation, not a year boundary, is
        # what this test is intended to exercise.
        current_year = get_current_year()
        latest_date = date(current_year, 7, 10)
        rating1 = Rating.objects.create(
            ratee=self.ratee1, rater=self.rater1, date=latest_date, rating=3.5
        )
        rating2 = Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater1,
            date=latest_date - timedelta(days=5),
            rating=5,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_dict = {
            (self.rater1.id, self.ratee1.id, self.days_per_bucket): 3.5,
            (self.rater1.id, self.ratee2.id, 0): 5,
        }

        self.assertEqual(rcal_dict, queryset_to_rcal(ratings))

    def test_queryset_to_rcal_multiple_ratings_per_ratee(self):
        test_date = date(get_current_year(), 7, 10)
        rating1 = Rating.objects.create(
            ratee=self.ratee1, rater=self.rater1, date=test_date, rating=3.5
        )
        rating2 = Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater2,
            date=test_date - timedelta(days=1),
            rating=5,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_dict = {
            (self.rater1.id, self.ratee1.id, 0): 3.5,
            (self.rater2.id, self.ratee1.id, 0): 5,
        }

        self.assertEqual(rcal_dict, queryset_to_rcal(ratings))

    def test_queryset_to_rcal_multiple_ratings_per_rater_per_ratee_averaged(self):
        rating1 = Rating.objects.create(
            ratee=self.ratee1, rater=self.rater1, date=date.today(), rating=3
        )
        rating2 = Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date.today(),
            rating=5,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_dict = {
            (self.rater1.id, self.ratee1.id, 0): 4,
        }

        self.assertEqual(rcal_dict, queryset_to_rcal(ratings))

    def test_queryset_to_rcal_multiple_ratings_per_rater_per_ratee_nonaveraged(self):
        rating1 = Rating.objects.create(
            ratee=self.ratee1, rater=self.rater1, date=date.today(), rating=3
        )
        rating2 = Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date.today(),
            rating=5,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_dict = {
            (self.rater1.id, self.ratee1.id, 0): [3, 5],
        }

        self.assertEqual(rcal_dict, queryset_to_rcal(ratings, returnAveraged=False))

    def test_queryset_to_rcal_multiple_ratings_per_rater_per_ratee_nonaveraged_ordered(
        self,
    ):
        rating1 = Rating.objects.create(
            ratee=self.ratee1, rater=self.rater1, date=date.today(), rating=5
        )
        rating2 = Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date.today(),
            rating=3,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_dict = {
            (self.rater1.id, self.ratee1.id, 0): [5, 3],
        }

        self.assertEqual(rcal_dict, queryset_to_rcal(ratings, returnAveraged=False))

    def test_queryset_to_rcal_uses_ids_for_duplicate_names(self):
        duplicate_rater = Ballkid.objects.create(
            first_name=self.rater1.first_name,
            last_name=self.rater1.last_name,
        )
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date.today(),
            rating=3,
        )
        Rating.objects.create(
            ratee=self.ratee1,
            rater=duplicate_rater,
            date=date.today(),
            rating=5,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_data = queryset_to_rcal(ratings, returnAveraged=False)

        self.assertEqual(2, len(rcal_data))
        self.assertIn((self.rater1.id, self.ratee1.id, 0), rcal_data)
        self.assertIn((duplicate_rater.id, self.ratee1.id, 0), rcal_data)

    def test_queryset_to_rcal_keeps_prior_seasons_separate(self):
        prior_year = get_current_year() - 1
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date(prior_year, 7, 1),
            rating=4,
        )

        ratings = Rating.objects.annotate(
            ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        )
        rcal_data = queryset_to_rcal(ratings, year=get_current_year())

        self.assertIn((self.rater1.id, (self.ratee1.id, prior_year), 0), rcal_data)

    def test_calibrate_passing(self):
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date.today(),
            rating=5,
            decision_rating=0.5,
        )
        Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater2,
            date=date.today(),
            rating=3,
            decision_rating=2,
        )
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater2,
            date=date.today(),
            rating=4,
            decision_rating=2,
        )
        # ratings = Rating.objects.annotate(
        #     ratee_name=Concat("ratee__first_name", Value(" "), "ratee__last_name"),
        #     rater_name=Concat("rater__first_name", Value(" "), "rater__last_name"),
        # )
        # year_ratings = ratings.filter(date__year=get_current_year())

        # cp, excluded, error = calibrate(ratings, year_ratings)
        cp, _, _, _ = run_calibration_and_save_params(get_current_year())
        self.assertIsInstance(cp, CalibrationParameters, f"Type: {type(cp)}")

    def test_calibrate_excluded(self):
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date.today(),
            rating=5,
            decision_rating=0.5,
        )
        Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater2,
            date=date.today(),
            rating=3,
            decision_rating=2,
        )
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater2,
            date=date.today(),
            rating=4,
            decision_rating=2,
        )
        Rating.objects.create(
            ratee=self.ratee3,
            rater=self.rater3,
            date=date.today(),
            rating=4,
        )

        cp, excluded, error, year_ratings = run_calibration_and_save_params(
            get_current_year()
        )

        self.assertIsInstance(cp, CalibrationParameters, f"Type: {type(cp)}")

        self.assertEqual(1, len(excluded))
        self.assertIn(self.rater3.id, excluded)


    def test_autoexclude_ignores_prior_year_calibration(self):
        current_year = get_current_year()
        prior_year = current_year - 1
        rating = Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date(current_year, 7, 1),
            rating=4,
        )
        CalibrationParams.objects.create(
            ballkid=self.rater1,
            year=prior_year,
            rater_distance_to_ideal=10,
        )

        current_year_ratings = Rating.objects.filter(date__year=current_year)
        autoexclude(current_year_ratings, 1.0, current_year)

        rating.refresh_from_db()
        self.assertEqual(RATING_STATUS.COMPLETE, rating.status)

    def test_autoexclude_uses_current_year_calibration(self):
        current_year = get_current_year()
        rating = Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date(current_year, 7, 1),
            rating=4,
        )
        CalibrationParams.objects.create(
            ballkid=self.rater1,
            year=current_year,
            rater_distance_to_ideal=10,
        )

        current_year_ratings = Rating.objects.filter(date__year=current_year)
        autoexclude(current_year_ratings, 1.0, current_year)

        rating.refresh_from_db()
        self.assertEqual(RATING_STATUS.AUTO_EXCLUDED, rating.status)

    def test_failed_calibration_does_not_apply_stale_auto_exclusions(self):
        current_year = get_current_year()
        ratings = [
            Rating.objects.create(
                ratee=self.ratee1,
                rater=self.rater1,
                date=date.today(),
                rating=5,
            ),
            Rating.objects.create(
                ratee=self.ratee2,
                rater=self.rater2,
                date=date.today(),
                rating=3,
            ),
            Rating.objects.create(
                ratee=self.ratee3,
                rater=self.rater3,
                date=date.today(),
                rating=4,
            ),
        ]
        # Simulate a stale, high bias score left by an earlier successful run.
        CalibrationParams.objects.create(
            ballkid=self.rater1,
            year=current_year,
            rater_distance_to_ideal=100,
            rater_scale=1.25,
            rater_offset=0.5,
        )

        cp, excluded, error, year_ratings = run_calibration_and_save_params(
            current_year
        )

        self.assertIsNone(cp)
        self.assertIsNotNone(error)
        for rating in ratings:
            rating.refresh_from_db()
            self.assertEqual(RATING_STATUS.COMPLETE, rating.status)

        # Failed calibration must not overwrite stale reviewer parameters,
        # but raw ratee statistics must still be refreshed for leaderboards.
        stale_rater_params = CalibrationParams.objects.get(
            ballkid=self.rater1,
            year=current_year,
        )
        self.assertEqual(100, stale_rater_params.rater_distance_to_ideal)
        self.assertEqual(1.25, stale_rater_params.rater_scale)
        self.assertEqual(0.5, stale_rater_params.rater_offset)
        self.assertEqual(1, stale_rater_params.num_rater_ratings)
        self.assertEqual(5, stale_rater_params.rater_raw_avg)

        raw_ratee_params = CalibrationParams.objects.get(
            ballkid=self.ratee1,
            year=current_year,
        )
        self.assertEqual(5, raw_ratee_params.ratee_raw_avg)
        self.assertEqual(1, raw_ratee_params.num_ratee_ratings)
        self.assertIsNone(raw_ratee_params.ratee_calibrated_avg)

    def test_calibrate_fail(self):
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date.today(),
            rating=5,
            decision_rating=0.5,
        )
        Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater2,
            date=date.today(),
            rating=3,
            decision_rating=2,
        )
        Rating.objects.create(
            ratee=self.ratee3,
            rater=self.rater3,
            date=date.today(),
            rating=4,
        )
        cp, excluded, error, year_ratings = run_calibration_and_save_params(
            get_current_year()
        )

        self.assertIsNone(cp)
        self.assertIsNotNone(error)


class TestCalibratedRatingsView(APITestCase):
    def setUp(self):
        self.client = setup_testing_client()
        self.year = get_current_year()

        self.tournament = Tournament(year=self.year)
        self.tournament.save()

        self.ratee1 = Ballkid(first_name="Ballkid", last_name="Iosue")
        self.ratee2 = Ballkid(first_name="Andrea", last_name="Iosue")
        self.ratee3 = Ballkid(first_name="Lacy", last_name="Iosue")
        self.rater1 = Ballkid(first_name="Captain", last_name="Iosue")
        self.rater2 = Ballkid(first_name="Joe", last_name="Iosue")
        self.rater3 = Ballkid(first_name="Ridiculous", last_name="Iosue")
        self.ratee1.save()
        self.ratee2.save()
        self.ratee3.save()
        self.rater1.save()
        self.rater2.save()
        self.rater3.save()

        # Rater 1 uses the full spectrum
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater1,
            date=date.today(),
            rating=1,
        )
        Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater1,
            date=date.today(),
            rating=3,
        )
        Rating.objects.create(
            ratee=self.ratee3,
            rater=self.rater1,
            date=date.today(),
            rating=5,
        )
        # Rater 2 uses the full spectrum
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater2,
            date=date.today(),
            rating=1,
        )
        Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater2,
            date=date.today(),
            rating=3,
        )
        Rating.objects.create(
            ratee=self.ratee3,
            rater=self.rater2,
            date=date.today(),
            rating=5,
        )
        # Rater 3 is ridiculous
        Rating.objects.create(
            ratee=self.ratee1,
            rater=self.rater3,
            date=date.today(),
            rating=5,
        )
        Rating.objects.create(
            ratee=self.ratee2,
            rater=self.rater3,
            date=date.today(),
            rating=5,
        )
        Rating.objects.create(
            ratee=self.ratee3,
            rater=self.rater3,
            date=date.today(),
            rating=5,
        )

    def _save_calibration_outcome(self, outcome, excluded=None):
        signature = hashlib.sha256(
            repr(calibration_signature(self.year)).encode("utf-8")
        ).hexdigest()
        self.tournament.rcal_calibration_status = str(outcome)
        self.tournament.rcal_calibration_excluded = excluded or []
        self.tournament.rcal_calibration_error = (
            "test calibration failure" if outcome == 203 else ""
        )
        self.tournament.rcal_calibration_signature = signature
        self.tournament.save()

    def test_calibrated_ratings_reuses_saved_calibration_after_cache_loss(self):
        # Ensure this fixture produces a successful fit, then prove that the
        # persisted signature/outcome survives an empty per-process cache.
        self.tournament.rcal_calibration_threshold = float("inf")
        self.tournament.save()
        first = self.client.get(
            reverse("calibrated-ratings", kwargs={"year": self.year})
        )
        self.assertEqual(status.HTTP_200_OK, first.status_code)

        cache.clear()
        with patch("api.views.rating.run_calibration_and_save_params") as recalibrate:
            second = self.client.get(
                reverse("calibrated-ratings", kwargs={"year": self.year})
            )

        self.assertEqual(first.status_code, second.status_code)
        recalibrate.assert_not_called()

    def test_calibrated_ratings_preserves_203_and_returns_raw_values(self):
        rating = Rating.objects.filter(rater=self.rater1).first()
        CalibrationParams.objects.update_or_create(
            ballkid=self.rater1,
            year=self.year,
            defaults={"rater_scale": 2, "rater_offset": 0},
        )
        self._save_calibration_outcome(203)

        with patch("api.views.rating.ensure_calibrated"):
            response = self.client.get(
                reverse("calibrated-ratings", kwargs={"year": self.year})
            )

        self.assertEqual(status.HTTP_203_NON_AUTHORITATIVE_INFORMATION, response.status_code)
        returned = next(row for row in response.data if row["id"] == rating.id)
        self.assertEqual(rating.rating, returned["rating"])

    def test_calibrated_ratings_uses_saved_parameters_and_preserves_206(self):
        rating = Rating.objects.filter(rater=self.rater1).first()
        CalibrationParams.objects.update_or_create(
            ballkid=self.rater1,
            year=self.year,
            defaults={"rater_scale": 2, "rater_offset": 0},
        )
        self._save_calibration_outcome(206, excluded=[self.rater3.id])

        with patch("api.views.rating.ensure_calibrated"):
            response = self.client.get(
                reverse("calibrated-ratings", kwargs={"year": self.year})
            )

        self.assertEqual(status.HTTP_206_PARTIAL_CONTENT, response.status_code)
        returned = next(row for row in response.data if row["id"] == rating.id)
        self.assertEqual(min(MAX_RATING, max(MIN_RATING, rating.rating * 2)), returned["rating"])

    def test_num_calibrated_ratings(self):
        response = self.client.get(
            reverse("calibrated-ratings", kwargs={"year": self.year})
        )

        self.assertEqual(status.HTTP_200_OK, response.status_code)
        self.assertEqual(9, len(response.data))

    def test_calibrated_ratee_avg(self):
        # Keep the deliberately extreme reviewer out of this test so the
        # remaining two full-spectrum reviewers produce distinct averages.
        Rating.objects.filter(rater=self.rater3).update(
            status=RATING_STATUS.EXCLUDED
        )

        response = self.client.get(
            reverse("calibrated-ratings", kwargs={"year": self.year})
        )

        ratee_params1 = CalibrationParams.objects.get(ballkid=self.ratee1)
        ratee_params2 = CalibrationParams.objects.get(ballkid=self.ratee2)
        ratee_params3 = CalibrationParams.objects.get(ballkid=self.ratee3)

        self.assertLess(
            ratee_params1.ratee_calibrated_avg, ratee_params2.ratee_calibrated_avg
        )
        self.assertLess(
            ratee_params2.ratee_calibrated_avg, ratee_params3.ratee_calibrated_avg
        )

    def test_calibrated_rater_distance_to_ideal(self):
        # Isolate the distance calculation from the numerical calibration fit.
        # The fit is covered separately; this test verifies that reviewer
        # scales/offsets are persisted and translated into the expected metric.
        cp = CalibrationParameters()
        cp.set_reviewer_scale(self.rater1.id, 1)
        cp.set_reviewer_offset(self.rater1.id, 0)
        cp.set_reviewer_scale(self.rater2.id, 1)
        cp.set_reviewer_offset(self.rater2.id, 0)
        cp.set_reviewer_scale(self.rater3.id, 0)
        cp.set_reviewer_offset(self.rater3.id, 5)

        year_ratings = Rating.objects.filter(date__year=self.year).annotate(
            rater_name=Concat("rater__first_name", Value(" "), "rater__last_name")
        )
        save_rater_params(cp, year_ratings, self.year)

        params1 = CalibrationParams.objects.get(ballkid=self.rater1, year=self.year)
        params2 = CalibrationParams.objects.get(ballkid=self.rater2, year=self.year)
        params3 = CalibrationParams.objects.get(ballkid=self.rater3, year=self.year)

        self.assertEqual(0, params1.rater_distance_to_ideal)
        self.assertEqual(0, params2.rater_distance_to_ideal)
        self.assertEqual(6.75, params3.rater_distance_to_ideal)

    def test_calibration_threshold_change_recalculates_saved_result(self):
        # Start with a successful saved result, then change a calibration
        # setting. The changed signature must force a new fit rather than
        # returning the previously saved result.
        self.tournament.rcal_calibration_threshold = float("inf")
        self.tournament.save()

        first = self.client.get(
            reverse("calibrated-ratings", kwargs={"year": self.year})
        )
        self.assertEqual(status.HTTP_200_OK, first.status_code)

        self.tournament.refresh_from_db()
        original_signature = self.tournament.rcal_calibration_signature

        self.tournament.rcal_calibration_threshold = 1
        self.tournament.save()

        with patch(
            "api.views.rating.run_calibration_and_save_params",
            return_value=(None, set(), None, []),
        ) as recalibrate:
            response = self.client.get(
                reverse("calibrated-ratings", kwargs={"year": self.year})
            )

        recalibrate.assert_called_once_with(self.year)
        self.assertEqual(
            status.HTTP_203_NON_AUTHORITATIVE_INFORMATION,
            response.status_code,
        )

        self.tournament.refresh_from_db()
        expected_signature = hashlib.sha256(
            repr(calibration_signature(self.year)).encode("utf-8")
        ).hexdigest()
        self.assertNotEqual(original_signature, expected_signature)
        self.assertEqual(expected_signature, self.tournament.rcal_calibration_signature)
        self.assertEqual("203", self.tournament.rcal_calibration_status)

    def test_calibrationparams_ratee(self):
        # Keep the deliberately extreme reviewer out so the two full-spectrum
        # reviewers remain available for the raw ratee aggregate.
        Rating.objects.filter(rater=self.rater3).update(
            status=RATING_STATUS.EXCLUDED
        )
        response = self.client.get(
            reverse("calibrated-ratings", kwargs={"year": self.year})
        )

        params = CalibrationParams.objects.get(ballkid=self.ratee1)

        self.assertEqual(1, params.ratee_raw_avg)
        self.assertGreater(1, params.ratee_calibrated_avg)
        self.assertEqual(2, params.num_ratee_ratings)
        self.assertEqual(2, params.num_raters)

    def test_calibrationparams_rater(self):
        response = self.client.get(
            reverse("calibrated-ratings", kwargs={"year": self.year})
        )

        params = CalibrationParams.objects.get(ballkid=self.rater1)

        self.assertEqual(3, params.num_rater_ratings)
        self.assertEqual(0, params.num_ratee_ratings)
        self.assertEqual(3, params.rater_raw_avg)
