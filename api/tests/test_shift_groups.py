from django.test import TestCase

from api.models.ballkid import Ballkid
from api.models.shift_group import ShiftGroup
from api.serializers_shift_group import ShiftGroupSerializer


class ShiftGroupSerializerTests(TestCase):
    def setUp(self):
        self.first = Ballkid.objects.create(first_name="First", last_name="Test")
        self.second = Ballkid.objects.create(first_name="Second", last_name="Test")
        self.third = Ballkid.objects.create(first_name="Third", last_name="Test")

    def test_rejects_ballkid_already_in_another_group(self):
        existing = ShiftGroup.objects.create(name="Existing")
        existing.ballkids.set([self.first, self.second])

        serializer = ShiftGroupSerializer(
            data={"name": "New", "ballkids": [self.second.pk, self.third.pk]}
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("only belong to one shift group", str(serializer.errors))

    def test_update_allows_members_already_in_the_group(self):
        group = ShiftGroup.objects.create(name="Existing")
        group.ballkids.set([self.first, self.second])

        serializer = ShiftGroupSerializer(
            group,
            data={"name": "Renamed", "ballkids": [self.first.pk, self.second.pk]},
        )

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_rejects_duplicate_ids_in_one_group(self):
        serializer = ShiftGroupSerializer(
            data={"name": "Duplicate", "ballkids": [self.first.pk, self.first.pk]}
        )

        self.assertFalse(serializer.is_valid())
        self.assertIn("only appear once", str(serializer.errors))
