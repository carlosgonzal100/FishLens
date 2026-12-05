from datetime import timedelta
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone
from .models import Account, AccountSession, StepUpVerification, StepUpFactorProof, StepUpAuthorization
from .session_security import issue_session, digest


class StepUpModelTests(TestCase):
    def setUp(self):
        self.account = Account.objects.create(first_name="Test", last_name="User", username="stepuptest", email="stepup@example.test", password="unused-test-value")
        self.session = AccountSession.objects.get(token_hash=digest(issue_session(self.account)))
        self.verification = StepUpVerification.objects.create(session=self.session, action="change_username", request_digest="a" * 64, trust_level="Moderate", required_factors=2, expires_at=timezone.now()+timedelta(minutes=5))

    def test_session_account_binding(self):
        self.assertEqual(self.verification.session.account_id, self.account.pk)

    def test_pending_defaults(self):
        self.assertIsNone(self.verification.cancelled_at)
        self.assertEqual(self.verification.factor_proofs.count(), 0)
        self.assertFalse(StepUpAuthorization.objects.filter(verification=self.verification).exists())

    def test_distinct_factors(self):
        for factor in ("email", "passkey"):
            StepUpFactorProof.objects.create(verification=self.verification, factor=factor)
        self.assertEqual(self.verification.factor_proofs.count(), 2)

    def test_duplicate_factor_rejected(self):
        StepUpFactorProof.objects.create(verification=self.verification, factor="passkey")
        with self.assertRaises(IntegrityError):
            StepUpFactorProof.objects.create(verification=self.verification, factor="passkey")

    def test_one_authorization_per_verification(self):
        expiry = timezone.now()+timedelta(minutes=2)
        StepUpAuthorization.objects.create(verification=self.verification, token_hash="b"*64, expires_at=expiry)
        with self.assertRaises(IntegrityError):
            StepUpAuthorization.objects.create(verification=self.verification, token_hash="c"*64, expires_at=expiry)

    def test_session_delete_cascades(self):
        StepUpFactorProof.objects.create(verification=self.verification, factor="email")
        StepUpAuthorization.objects.create(verification=self.verification, token_hash="d"*64, expires_at=timezone.now()+timedelta(minutes=2))
        self.session.delete()
        self.assertFalse(StepUpVerification.objects.filter(pk=self.verification.pk).exists())
        self.assertFalse(StepUpFactorProof.objects.filter(verification_id=self.verification.pk).exists())
        self.assertFalse(StepUpAuthorization.objects.filter(verification_id=self.verification.pk).exists())
