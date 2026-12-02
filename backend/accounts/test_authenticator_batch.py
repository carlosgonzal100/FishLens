"""Regression tests for authenticator enrollment.

Place at backend/accounts/test_authenticator_batch.py.
Run ONLY against an isolated disposable TEST database.
"""
from datetime import timedelta
from unittest.mock import patch

import pyotp
from django.contrib.auth.hashers import make_password
from .session_security import issue_session
from django.test import TestCase
from django.utils import timezone

from .models import Account, AuthenticationSettings, AuthenticatorEnrollment
from .views import TOKEN_SALT


class AuthenticatorEnrollmentTests(TestCase):
    def setUp(self):
        self.account = Account.objects.create(
            first_name="FishLens", last_name="Tester",
            username="batchtest01", email="batchtest01@example.com",
            password=make_password("Password123!"),
        )
        self.headers = {
            "HTTP_AUTHORIZATION": "Bearer " + issue_session(self.account)
        }
        self.start_url = "/api/accounts/me/auth-settings/authenticator/start/"
        self.verify_url = "/api/accounts/me/auth-settings/authenticator/verify/"
        self.secret = pyotp.random_base32()
        self.patches = [
            patch("accounts.views.generate_totp_secret", return_value=self.secret),
            patch("accounts.views.encrypt_totp_secret", side_effect=lambda value: value),
            patch("accounts.views.decrypt_totp_secret", side_effect=lambda value: value),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def start(self):
        return self.client.post(self.start_url, data={"current_password":"Password123!"}, content_type="application/json", **self.headers)

    def verify(self, code):
        return self.client.post(
            self.verify_url, data={"code": code,"current_password":"Password123!"},
            content_type="application/json", **self.headers,
        )

    def valid_code(self):
        return pyotp.TOTP(self.secret).now()

    def wrong_code(self):
        correct = self.valid_code()
        return "000000" if correct != "000000" else "111111"

    def test_unauthorized_requests_rejected(self):
        self.assertEqual(self.client.post(self.start_url).status_code, 401)
        self.assertEqual(self.client.post(self.verify_url).status_code, 401)

    def test_start_and_prevent_repeated_pending_setup(self):
        self.assertEqual(self.start().status_code, 201)
        self.assertEqual(self.start().status_code, 409)

    def test_valid_code_activates_once(self):
        self.start()
        self.assertEqual(self.verify(self.valid_code()).status_code, 200)
        enrollment = AuthenticatorEnrollment.objects.get(account=self.account)
        self.assertTrue(enrollment.verified)
        self.assertTrue(AuthenticationSettings.objects.get(account=self.account).authenticator_verified)
        self.assertIn(self.verify(self.valid_code()).status_code, (403,409))

    def test_five_incorrect_codes_trigger_lockout(self):
        self.start()
        for _ in range(4):
            self.assertEqual(self.verify(self.wrong_code()).status_code, 400)
        self.assertEqual(self.verify(self.wrong_code()).status_code, 429)
        enrollment = AuthenticatorEnrollment.objects.get(account=self.account)
        self.assertEqual(enrollment.failed_attempts, 5)
        self.assertGreater(enrollment.locked_until, timezone.now())
        self.assertEqual(self.verify(self.valid_code()).status_code, 429)
        self.assertEqual(self.start().status_code, 429)

    def test_expired_setup_rejected_and_can_restart(self):
        self.start()
        AuthenticatorEnrollment.objects.filter(account=self.account).update(
            created_at=timezone.now() - timedelta(minutes=11)
        )
        self.assertIn(self.verify(self.valid_code()).status_code, (409,410))
        self.assertEqual(self.start().status_code, 201)
        enrollment = AuthenticatorEnrollment.objects.get(account=self.account)
        self.assertEqual(enrollment.failed_attempts, 0)
        self.assertFalse(enrollment.verified)

    def test_expired_lockout_recovers_through_new_setup(self):
        self.start()
        AuthenticatorEnrollment.objects.filter(account=self.account).update(
            created_at=timezone.now() - timedelta(minutes=20),
            failed_attempts=5,
            locked_until=timezone.now() - timedelta(seconds=1),
        )
        self.assertEqual(self.start().status_code, 201)
        enrollment = AuthenticatorEnrollment.objects.get(account=self.account)
        self.assertEqual(enrollment.failed_attempts, 0)
        self.assertIsNone(enrollment.locked_until)
