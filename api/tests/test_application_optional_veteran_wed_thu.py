from types import SimpleNamespace

from django.test import SimpleTestCase
from rest_framework import serializers

from api.models.application import (
    DAY_TUE,
    DAY_WED,
    DAY_THU,
    DAY_FRI,
    DAY_SAT_2,
    DAY_SUN_2,
    derive_last_day,
)
from api.serializers_application import ApplicationValidationMixin


class VeteranWedThuOptionalValidationHarness(
    ApplicationValidationMixin, serializers.Serializer
):
    pass


class TestOptionalVeteranWedThuAvailability(SimpleTestCase):
    def test_veteran_without_wed_thu_or_late_days_defaults_last_day_to_tuesday(self):
        application = SimpleNamespace(
            is_veteran=True,
            availability_days=[],
            veteran_wed_thu_choice="",
        )

        self.assertEqual(derive_last_day(application), DAY_TUE)

    def test_veteran_wed_thu_choice_sets_last_day_when_no_later_days_selected(self):
        for choice, expected in ((DAY_WED, DAY_WED), (DAY_THU, DAY_THU), ("both", DAY_THU)):
            with self.subTest(choice=choice):
                application = SimpleNamespace(
                    is_veteran=True,
                    availability_days=[],
                    veteran_wed_thu_choice=choice,
                )
                self.assertEqual(derive_last_day(application), expected)

    def test_later_tournament_availability_takes_precedence_over_wed_thu(self):
        application = SimpleNamespace(
            is_veteran=True,
            availability_days=[DAY_FRI, DAY_SAT_2],
            veteran_wed_thu_choice="",
        )

        self.assertEqual(derive_last_day(application), DAY_SAT_2)

    def test_final_sunday_maps_to_end(self):
        application = SimpleNamespace(
            is_veteran=True,
            availability_days=[DAY_SUN_2],
            veteran_wed_thu_choice="",
        )

        self.assertEqual(derive_last_day(application), "END")

    def test_veteran_can_submit_without_wed_thu_answer(self):
        serializer = VeteranWedThuOptionalValidationHarness()
        data = {
            "is_veteran": True,
            "position": "Net",
            "likelihood": "certain",
            "veteran_sunday_or_monday": "sun_1",
            "waiver_signature_name": "Test Volunteer",
            "parent_signature_name": "",
        }

        validated = serializer.validate(data)

        self.assertNotIn("veteran_wed_thu_choice", validated)
