"""SMTP backend that enforces one visible recipient per outgoing email."""

from django.core.mail.backends.smtp import EmailBackend as SMTPEmailBackend


class PrivateRecipientEmailBackend(SMTPEmailBackend):
    """Reject any email with a shared To, CC, or BCC recipient list.

    Multiple EmailMessage objects may still be sent in one backend call; each
    message must independently have exactly one address in To and no CC/BCC.
    Validate the whole batch before SMTP sends anything to avoid partial leaks.
    """

    @staticmethod
    def validate_message(message):
        to = list(getattr(message, "to", None) or [])
        cc = list(getattr(message, "cc", None) or [])
        bcc = list(getattr(message, "bcc", None) or [])

        if len(to) != 1 or cc or bcc:
            raise ValueError(
                "Email privacy policy requires exactly one To recipient and no CC/BCC."
            )

    def send_messages(self, email_messages):
        messages = list(email_messages or [])
        for message in messages:
            self.validate_message(message)
        return super().send_messages(messages)
