from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from django.core import mail
from django.test import override_settings
from .models import Account, AccountSession, AuthenticationSettings, StepUpVerification, StepUpAuthorization
from .session_security import issue_session, digest
from . import step_up_security as s

@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class StepUpSecurityTests(TestCase):
    def setUp(self):
        self.account = Account.objects.create(first_name='Test', last_name='User', username='stepupuser', email='stepup@example.test', password='unused')
        AuthenticationSettings.objects.create(account=self.account, email_verified=True)
        self.token = issue_session(self.account)
        self.session = AccountSession.objects.get(token_hash=digest(self.token))
        self.payload = {'username':'newusername'}
        self.v = s.start(self.session, 'change_username', self.payload)
    def post(self, route, data):
        return self.client.post('/api/accounts/me/step-up/'+route+'/', data, content_type='application/json', HTTP_AUTHORIZATION='Bearer '+self.token)
    def proof(self):
        s.record_verified_factor(self.session, str(self.v.pk), 'email')
    def test_no_proof(self):
        with self.assertRaises(s.StepUpError): s.issue(self.session, str(self.v.pk))
    def test_single_use_and_binding(self):
        self.proof()
        token = s.issue(self.session, str(self.v.pk))
        self.assertTrue(StepUpAuthorization.objects.filter(token_hash=digest(token)).exists())
        with self.assertRaises(s.StepUpError): s.consume(self.session, token, 'delete_account', {})
        with self.assertRaises(s.StepUpError): s.consume(self.session, token, 'change_username', {'username':'different'})
        s.consume(self.session, token, 'change_username', self.payload)
        with self.assertRaises(s.StepUpError): s.consume(self.session, token, 'change_username', self.payload)
    def test_other_session(self):
        other = AccountSession.objects.get(token_hash=digest(issue_session(self.account)))
        with self.assertRaises(s.StepUpError): s.validate(other, str(self.v.pk))
    def test_expired(self):
        StepUpVerification.objects.filter(pk=self.v.pk).update(expires_at=timezone.now()-timedelta(seconds=1))
        with self.assertRaises(s.StepUpError): self.proof()
    def test_revoked(self):
        AccountSession.objects.filter(pk=self.session.pk).update(revoked_at=timezone.now())
        with self.assertRaises(s.StepUpError): self.proof()
    def test_duplicate_factor(self):
        self.proof(); self.proof()
        self.assertEqual(self.v.factor_proofs.count(), 1)
    def test_unconfigured_factor(self):
        with self.assertRaises(s.StepUpError): s.record_verified_factor(self.session, str(self.v.pk), 'passkey')
    def test_email_flow(self):
        import re
        data = {'verification_id':str(self.v.pk)}
        self.assertEqual(self.post('email/request', data).status_code, 200)
        code = re.search(r'\b[0-9]{6}\b', mail.outbox[-1].body).group()
        self.assertEqual(self.post('email/verify', {**data,'code':code}).status_code, 200)
        self.assertEqual(self.post('authorize', data).status_code, 200)
        self.assertEqual(self.post('authorize', data).status_code, 409)
    def test_cancel(self):
        self.assertEqual(self.post('cancel', {'verification_id':str(self.v.pk)}).status_code, 200)
        with self.assertRaises(s.StepUpError): self.proof()
