from django.contrib.auth.models import Group, User
from rest_framework import status
from rest_framework.test import APIClient, APITestCase


class DjoserUserCreatePermissionTests(APITestCase):
    """Djoser's built-in registration route must match DCopenBK account policy."""

    url = "/accounts/users/"

    def setUp(self):
        chairperson_group, _ = Group.objects.get_or_create(name="chairperson")
        ballkid_group, _ = Group.objects.get_or_create(name="ballkid")

        self.chairperson = User.objects.create_user(
            username="chairperson-test",
            email="chairperson@example.com",
            password="chairperson-password",
        )
        self.chairperson.groups.add(chairperson_group)

        self.ballkid = User.objects.create_user(
            username="ballkid-test",
            email="ballkid@example.com",
            password="ballkid-password",
        )
        self.ballkid.groups.add(ballkid_group)

        self.payload = {
            "username": "new-volunteer",
            "email": "new-volunteer@example.com",
            "password": "new-volunteer-password",
        }

    def test_anonymous_user_cannot_register_through_djoser(self):
        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(User.objects.filter(username="new-volunteer").exists())

    def test_regular_ballkid_cannot_register_through_djoser(self):
        self.client.force_authenticate(user=self.ballkid)

        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(User.objects.filter(username="new-volunteer").exists())

    def test_chairperson_can_register_through_djoser(self):
        self.client.force_authenticate(user=self.chairperson)

        response = self.client.post(self.url, self.payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(User.objects.filter(username="new-volunteer").exists())
