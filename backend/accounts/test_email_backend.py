import json
from unittest.mock import patch
from urllib.error import URLError

from django.core.exceptions import ImproperlyConfigured
from django.core.mail import send_mail
from django.test import SimpleTestCase, override_settings


@override_settings(EMAIL_BACKEND="config.email_backend.ResendEmailBackend",
                   RESEND_API_KEY="test-key-not-real",
                   DEFAULT_FROM_EMAIL="FishLens <no-reply@example.com>")
class ResendEmailBackendTests(SimpleTestCase):
    def send(self, **kwargs):
        return send_mail("Verification", "Test code", None,
                         ["angler@example.com"], **kwargs)

    @patch("config.email_backend.urlopen")
    def test_success(self, urlopen):
        urlopen.return_value.__enter__.return_value.read.return_value = b'{"id":"test-id"}'
        self.assertEqual(self.send(), 1)
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.resend.com/emails")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key-not-real")
        self.assertEqual(json.loads(request.data), {
            "from": "FishLens <no-reply@example.com>", "to": ["angler@example.com"],
            "subject": "Verification", "text": "Test code"})
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 10)

    @patch("config.email_backend.urlopen", side_effect=URLError("provider unavailable"))
    def test_failure(self, urlopen):
        with self.assertRaises(RuntimeError):
            self.send()

    @patch("config.email_backend.urlopen", side_effect=URLError("provider unavailable"))
    def test_silent_failure(self, urlopen):
        self.assertEqual(self.send(fail_silently=True), 0)

    @override_settings(RESEND_API_KEY="")
    @patch("config.email_backend.urlopen")
    def test_missing_key(self, urlopen):
        with self.assertRaises(ImproperlyConfigured):
            self.send()
        urlopen.assert_not_called()

    @override_settings(DEFAULT_FROM_EMAIL="")
    @patch("config.email_backend.urlopen")
    def test_missing_sender(self, urlopen):
        with self.assertRaises(ImproperlyConfigured):
            self.send()
        urlopen.assert_not_called()

    @patch("config.email_backend.urlopen")
    def test_invalid_response(self, urlopen):
        for response in (b'{}', b'[]', b'not json'):
            with self.subTest(response=response):
                urlopen.return_value.__enter__.return_value.read.return_value = response
                with self.assertRaises(RuntimeError):
                    self.send()
