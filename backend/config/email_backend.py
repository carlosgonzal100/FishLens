import json
from urllib.request import Request, urlopen
from urllib.error import URLError

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.mail.backends.base import BaseEmailBackend


class ResendEmailBackend(BaseEmailBackend):
    """Deliver FishLens plain-text verification emails over HTTPS."""

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        api_key = settings.RESEND_API_KEY
        if not api_key or not settings.DEFAULT_FROM_EMAIL:
            if self.fail_silently:
                return 0
            raise ImproperlyConfigured("Resend email configuration is incomplete.")
        sent = 0
        for message in email_messages:
            if not message.recipients():
                continue
            payload = {
                "from": message.from_email,
                "to": message.recipients(),
                "subject": message.subject,
                "text": message.body,
            }
            request = Request(
                "https://api.resend.com/emails",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Authorization": f"Bearer {api_key}",
                         "Content-Type": "application/json",
                         "User-Agent": "FishLens/1.0"},
                method="POST",
            )
            try:
                with urlopen(request, timeout=10) as response:
                    result = json.loads(response.read())
                if not isinstance(result, dict) or not result.get("id"):
                    raise ValueError("Missing provider message ID")
                sent += 1
            except (URLError, OSError, ValueError):
                if not self.fail_silently:
                    raise RuntimeError("Unable to deliver verification email.") from None
        return sent
