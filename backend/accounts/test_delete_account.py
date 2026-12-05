from datetime import timedelta
from django.test import TestCase
from django.contrib.auth.hashers import make_password
from django.utils import timezone
from .models import (Account, AccountSession, AuthenticationSettings, StepUpVerification,
    StepUpAuthorization, StepUpFactorProof, AuthenticationChangeLock, PasskeyCredential)
from .models import Follow, Catch
from .session_security import issue_session
from . import step_up_security as service


class DeleteAccountTests(TestCase):
    def setUp(self):
        self.a = Account.objects.create(first_name='Test', last_name='User', username='deleteuser', email='delete@example.com', password=make_password('Oldpass1!'))
        AuthenticationSettings.objects.create(account=self.a, email_verified=True)
        self.headers = {'HTTP_AUTHORIZATION': 'Bearer ' + issue_session(self.a)}
        self.session = AccountSession.objects.get(account=self.a)

    def proof(self, action='delete_account', payload=None):
        v = service.start(self.session, action, {'confirmed': True} if payload is None else payload)
        service.record_verified_factor(self.session, str(v.pk), 'email')
        return service.issue(self.session, str(v.pk))

    def post(self, data, headers=None):
        return self.client.post('/api/accounts/me/sensitive/delete/', data, content_type='application/json', **(self.headers if headers is None else headers))

    def test_unauthenticated(self):
        self.assertEqual(self.post({'confirmed': True}, {}).status_code, 401)

    def test_missing_proof(self):
        self.assertEqual(self.post({'confirmed': True}).status_code, 403)
        self.assertTrue(Account.objects.filter(pk=self.a.pk).exists())

    def test_confirmation_required(self):
        token = self.proof()
        self.assertEqual(self.post({'confirmed': 'true', 'authorization': token}).status_code, 400)
        self.assertTrue(Account.objects.filter(pk=self.a.pk).exists())

    def test_wrong_action(self):
        self.assertEqual(self.post({'confirmed': True, 'authorization': self.proof('change_username', {'value': 'otheruser'})}).status_code, 403)

    def test_wrong_payload(self):
        self.assertEqual(self.post({'confirmed': True, 'authorization': self.proof(payload={'confirmed': False})}).status_code, 403)

    def test_other_session(self):
        response = self.post({'confirmed': True, 'authorization': self.proof()}, {'HTTP_AUTHORIZATION': 'Bearer ' + issue_session(self.a)})
        self.assertIn(response.status_code, (403, 409))
        self.assertTrue(Account.objects.filter(pk=self.a.pk).exists())

    def test_expired(self):
        token = self.proof()
        StepUpAuthorization.objects.all().update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.post({'confirmed': True, 'authorization': token}).status_code, 403)

    def test_cancelled(self):
        token = self.proof()
        StepUpVerification.objects.filter(session=self.session).update(cancelled_at=timezone.now())
        self.assertIn(self.post({'confirmed': True, 'authorization': token}).status_code, (403, 409))
        self.assertTrue(Account.objects.filter(pk=self.a.pk).exists())

    def test_delete_and_cleanup(self):
        other = Account.objects.create(first_name='Other', last_name='User', username='otheruser', email='other@example.com', password='unused')
        Follow.objects.create(follower=self.a, following=other)
        Follow.objects.create(follower=other, following=self.a, status=Follow.Status.REQUESTED)
        other_headers = {'HTTP_AUTHORIZATION': 'Bearer ' + issue_session(other)}
        second = {'HTTP_AUTHORIZATION': 'Bearer ' + issue_session(self.a)}
        PasskeyCredential.objects.create(account=self.a, credential_id='test-key', public_key='test-key')
        Catch.objects.create(account=self.a, species="Bass", weight_lb=2, location="Lake", caught_at=timezone.localdate())
        keep = Catch.objects.create(account=other, species="Bass", weight_lb=3, location="Lake", caught_at=timezone.localdate())
        token = self.proof()
        self.assertEqual(self.post({'confirmed': True, 'authorization': token}).status_code, 200)
        self.assertFalse(Catch.objects.filter(account_id=self.a.pk).exists())
        self.assertTrue(Catch.objects.filter(pk=keep.pk).exists())
        self.assertFalse(Account.objects.filter(pk=self.a.pk).exists())
        for model in (AuthenticationSettings, AccountSession, PasskeyCredential, AuthenticationChangeLock):
            self.assertFalse(model.objects.filter(account_id=self.a.pk).exists())
        self.assertFalse(StepUpVerification.objects.filter(session_id=self.session.pk).exists())
        self.assertFalse(Follow.objects.filter(follower_id=self.a.pk).exists())
        self.assertFalse(Follow.objects.filter(following_id=self.a.pk).exists())
        self.assertFalse(StepUpAuthorization.objects.exists())
        self.assertFalse(StepUpFactorProof.objects.exists())
        self.assertEqual(self.post({'confirmed': True, 'authorization': token}).status_code, 401)
        self.assertEqual(self.client.get('/api/accounts/me/', **second).status_code, 401)
        self.assertEqual(self.client.get('/api/accounts/me/', **other_headers).status_code, 200)
        self.assertEqual(self.client.post('/api/accounts/sign-in/', {'username':'deleteuser','password':'Oldpass1!'}, content_type='application/json').status_code, 401)
