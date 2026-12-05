"""Run only against the isolated FishLensTest cluster."""
import json
from django.core import signing
from .session_security import issue_session
from django.test import TestCase
from .models import Account, AuthenticationSettings, AuthenticatorEnrollment
from .views import TOKEN_SALT


class TrustLevelTests(TestCase):
    def setUp(self):
        self.account = Account.objects.create(first_name="Trust", last_name="Tester", email="trust@example.com", username="trusttest01", password="not-used")
        self.settings = AuthenticationSettings.objects.create(account=self.account)
        self.url = "/api/accounts/me/auth-settings/trust-level/"
        self.headers = {"HTTP_AUTHORIZATION": "Bearer " + issue_session(self.account)}

    def set_level(self, level, headers=None, authorization=None):
        return self.client.post(self.url, data=json.dumps({"trust_level": level, "authorization": authorization}), content_type="application/json", **(self.headers if headers is None else headers))

    def test_requires_authentication(self):
        self.assertEqual(self.set_level("Lenient", {}).status_code, 401)

    def test_rejects_invalid_level(self):
        self.assertEqual(self.set_level("Ultra").status_code, 400)

    def test_default_lenient_and_zero_factors(self):
        self.assertEqual(self.client.get("/api/accounts/me/auth-settings/", **self.headers).json()["trust_level"], "Lenient")
        self.assertEqual(self.set_level("Moderate").status_code, 409)

    def test_email_only_allows_lenient_not_moderate(self):
        self.settings.email_verified = True
        self.settings.save(update_fields=["email_verified"])
        self.assertEqual(self.set_level("Lenient").status_code, 200)
        self.assertEqual(self.set_level("Moderate").status_code, 409)

    def test_two_factors_allow_moderate_but_not_strict(self):
        self.settings.email_verified = True
        self.settings.authenticator_verified = True
        self.settings.save(update_fields=["email_verified", "authenticator_verified"])
        AuthenticatorEnrollment.objects.create(account=self.account, secret_encrypted="test-placeholder", verified=True)
        self.assertEqual(self.set_level("Moderate").status_code, 403)
        from .models import AccountSession
        from . import step_up_security as service
        session = AccountSession.objects.get(account=self.account)
        v = service.start(session, 'change_trust_level', {'trust_level':'Moderate'})
        service.record_verified_factor(session, str(v.pk), 'email')
        token = service.issue(session, str(v.pk))
        self.assertEqual(self.set_level("Moderate", authorization=token).status_code, 200)
        self.assertEqual(self.set_level("Strict").status_code, 409)
        self.settings.refresh_from_db()
        self.assertEqual(self.settings.trust_level, "Moderate")

    def test_unverified_authenticator_does_not_count(self):
        self.settings.email_verified = True
        self.settings.authenticator_verified = True
        self.settings.save(update_fields=["email_verified", "authenticator_verified"])
        AuthenticatorEnrollment.objects.create(account=self.account, secret_encrypted="test-placeholder", verified=False)
        self.assertEqual(self.set_level("Moderate").status_code, 409)
