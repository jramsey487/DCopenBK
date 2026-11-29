from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch


class RecordingEmail:
    sent = []

    def __init__(self, subject, body, *args, to=None, cc=None, bcc=None, **kwargs):
        self.subject = subject
        self.body = body
        self.to = list(to or [])
        self.cc = list(cc or [])
        self.bcc = list(bcc or [])

    def attach_alternative(self, content, mimetype):
        pass

    def attach(self, attachment):
        pass

    def send(self, fail_silently=False):
        self.sent.append((self.to, self.cc, self.bcc))
        return 1


class EmailRecipientPrivacyTests(TestCase):
    def setUp(self):
        RecordingEmail.sent = []

    def assert_individual_private_delivery(self, expected):
        self.assertEqual(
            RecordingEmail.sent,
            [([address], [], []) for address in expected],
        )

    @patch("api.utils.application_decision_email.EmailMultiAlternatives", RecordingEmail)
    @patch("api.utils.application_decision_email.render_to_string", return_value="<p>message</p>")
    @patch("api.utils.application_decision_email.ticket_logo_path", return_value=Path("/missing/logo.png"))
    @patch("api.utils.application_decision_email.settings.SITE_NAME", "DC Open Ballcrew", create=True)
    @patch("api.utils.application_decision_email.settings.SITE_BASE_URL", "https://example.com", create=True)
    @patch("api.utils.application_decision_email.settings.SUPPORT_EMAIL", "support@example.com", create=True)
    def test_decision_email_sends_primary_and_additional_addresses_separately(
        self, *_mocks
    ):
        from api.utils.application_decision_email import _send_message

        application = SimpleNamespace(
            email="applicant@example.com",
            additional_email="guardian@example.com",
        )
        _send_message(application, "Subject", "Heading", ["Body"], None)
        self.assert_individual_private_delivery(
            ["applicant@example.com", "guardian@example.com"]
        )

    @patch("api.utils.application_email.EmailMultiAlternatives", RecordingEmail)
    @patch("api.utils.application_email.close_old_connections")
    @patch("api.utils.application_email.build_confirmation", return_value=("Subject", "Body", "<p>Body</p>"))
    @patch("api.utils.application_email.get_tryout_slot_info", return_value=[])
    @patch("api.utils.application_email.get_tournament_start_date", return_value=None)
    @patch("api.utils.application_email.BallcrewApplication.objects.get")
    @patch("api.utils.application_email.ApplicationSettings.get_solo")
    @patch("api.utils.application_email.settings.SITE_NAME", "DC Open Ballcrew", create=True)
    @patch("api.utils.application_email.settings.SITE_BASE_URL", "https://example.com", create=True)
    @patch("api.utils.application_email.settings.SUPPORT_EMAIL", "support@example.com", create=True)
    def test_confirmation_sends_primary_and_additional_addresses_separately(
        self, application_settings_mock, application_get_mock, *_mocks
    ):
        from api.utils.application_email import send_application_confirmation

        application_settings_mock.return_value.send_confirmation_emails = True
        application_get_mock.return_value = SimpleNamespace(
            email="applicant@example.com",
            additional_email="guardian@example.com",
            edit_token="test-token",
        )
        send_application_confirmation(1)
        self.assert_individual_private_delivery(
            ["applicant@example.com", "guardian@example.com"]
        )

    @patch("api.utils.application_email.EmailMultiAlternatives", RecordingEmail)
    @patch("api.utils.application_email.close_old_connections")
    @patch("api.utils.application_email.build_confirmation", return_value=("Subject", "Body", "<p>Body</p>"))
    @patch("api.utils.application_email.get_tryout_slot_info", return_value=[])
    @patch("api.utils.application_email.get_tournament_start_date", return_value=None)
    @patch("api.utils.application_email.BallcrewApplication.objects.get")
    @patch("api.utils.application_email.ApplicationSettings.get_solo")
    @patch("api.utils.application_email.settings.SITE_NAME", "DC Open Ballcrew", create=True)
    @patch("api.utils.application_email.settings.SITE_BASE_URL", "https://example.com", create=True)
    @patch("api.utils.application_email.settings.SUPPORT_EMAIL", "support@example.com", create=True)
    def test_confirmation_deduplicates_same_address_case_insensitively(
        self, application_settings_mock, application_get_mock, *_mocks
    ):
        from api.utils.application_email import send_application_confirmation

        application_settings_mock.return_value.send_confirmation_emails = True
        application_get_mock.return_value = SimpleNamespace(
            email="applicant@example.com",
            additional_email="APPLICANT@example.com",
            edit_token="test-token",
        )
        send_application_confirmation(1)
        self.assert_individual_private_delivery(["applicant@example.com"])


class PrivateRecipientBackendTests(TestCase):
    def setUp(self):
        RecordingEmail.sent = []

    def assert_individual_private_delivery(self, expected):
        self.assertEqual(
            RecordingEmail.sent,
            [([address], [], []) for address in expected],
        )

    def test_backend_rejects_multiple_to_recipients(self):
        from django.core.mail import EmailMessage
        from api.utils.private_email_backend import PrivateRecipientEmailBackend

        message = EmailMessage(
            "Subject",
            "Body",
            to=["one@example.com", "two@example.com"],
        )
        with self.assertRaisesRegex(ValueError, "exactly one To recipient"):
            PrivateRecipientEmailBackend.validate_message(message)

    def test_backend_rejects_cc_and_bcc(self):
        from django.core.mail import EmailMessage
        from api.utils.private_email_backend import PrivateRecipientEmailBackend

        for extra_headers in (
            {"cc": ["copy@example.com"]},
            {"bcc": ["hidden@example.com"]},
        ):
            message = EmailMessage(
                "Subject", "Body", to=["one@example.com"], **extra_headers
            )
            with self.subTest(extra_headers=extra_headers):
                with self.assertRaisesRegex(ValueError, "no CC/BCC"):
                    PrivateRecipientEmailBackend.validate_message(message)

    @patch("api.utils.private_email_backend.SMTPEmailBackend.send_messages")
    def test_backend_allows_one_recipient_and_delegates(self, send_messages):
        from django.core.mail import EmailMessage
        from api.utils.private_email_backend import PrivateRecipientEmailBackend

        message = EmailMessage("Subject", "Body", to=["one@example.com"])
        send_messages.return_value = 1

        result = PrivateRecipientEmailBackend().send_messages([message])

        self.assertEqual(result, 1)
        send_messages.assert_called_once()

    @patch("api.utils.private_email_backend.SMTPEmailBackend.send_messages")
    def test_backend_validates_entire_batch_before_sending(self, send_messages):
        from django.core.mail import EmailMessage
        from api.utils.private_email_backend import PrivateRecipientEmailBackend

        messages = [
            EmailMessage("Safe", "Body", to=["one@example.com"]),
            EmailMessage("Unsafe", "Body", to=["one@example.com", "two@example.com"]),
        ]
        with self.assertRaises(ValueError):
            PrivateRecipientEmailBackend().send_messages(messages)
        send_messages.assert_not_called()

    def test_backend_rejects_comma_separated_addresses_in_one_to_entry(self):
        from django.core.mail import EmailMessage
        from api.utils.private_email_backend import PrivateRecipientEmailBackend

        message = EmailMessage(
            "Subject",
            "Body",
            to=["one@example.com, two@example.com"],
        )
        with self.assertRaisesRegex(ValueError, "exactly one To recipient"):
            PrivateRecipientEmailBackend.validate_message(message)

    @patch("api.utils.application_decision_email.EmailMultiAlternatives", RecordingEmail)
    @patch("api.utils.application_decision_email.render_to_string", return_value="<p>message</p>")
    @patch("api.utils.application_decision_email.ticket_logo_path", return_value=Path("/missing/logo.png"))
    @patch("api.utils.application_decision_email.settings.SITE_NAME", "DC Open Ballcrew", create=True)
    @patch("api.utils.application_decision_email.settings.SITE_BASE_URL", "https://example.com", create=True)
    @patch("api.utils.application_decision_email.settings.SUPPORT_EMAIL", "support@example.com", create=True)
    def test_decision_email_deduplicates_same_address_case_insensitively(
        self, *_mocks
    ):
        from api.utils.application_decision_email import _send_message

        application = SimpleNamespace(
            email="applicant@example.com",
            additional_email="APPLICANT@example.com",
        )
        _send_message(application, "Subject", "Heading", ["Body"], None)
        self.assert_individual_private_delivery(["applicant@example.com"])
