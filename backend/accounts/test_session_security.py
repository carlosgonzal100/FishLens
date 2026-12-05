from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth.hashers import make_password
from .models import Account, AccountSession
from .session_security import issue_session, digest, revoke_account_sessions

class SessionSecurityTests(TestCase):
    def setUp(self):
        self.account=Account.objects.create(first_name='Test',last_name='User',username='sessiontest',email='session@example.test',password=make_password('Example123!'))
        self.token=issue_session(self.account)
    def get(self, token):
        return self.client.get('/api/accounts/me/',HTTP_AUTHORIZATION='Bearer '+token)
    def test_valid_and_hash_only(self):
        self.assertEqual(self.get(self.token).status_code,200)
        self.assertTrue(AccountSession.objects.filter(token_hash=digest(self.token)).exists())
        self.assertFalse(AccountSession.objects.filter(token_hash=self.token).exists())
    def test_invalid(self):
        self.assertEqual(self.get('x'*43).status_code,401)
    def test_expired(self):
        AccountSession.objects.filter(token_hash=digest(self.token)).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.get(self.token).status_code,401)
    def test_signout_independent_sessions(self):
        other=issue_session(self.account)
        self.assertNotEqual(other,self.token)
        self.assertEqual(self.client.post('/api/accounts/sign-out/',HTTP_AUTHORIZATION='Bearer '+self.token).status_code,200)
        self.assertEqual(self.get(self.token).status_code,401)
        self.assertEqual(self.get(other).status_code,200)
    def test_rename(self):
        self.account.username='renameduser'
        self.account.save(update_fields=['username'])
        self.assertEqual(self.get(self.token).json()['account']['username'],'renameduser')
    def test_revoke_all(self):
        other=issue_session(self.account)
        revoke_account_sessions(self.account)
        self.assertEqual(self.get(self.token).status_code,401)
        self.assertEqual(self.get(other).status_code,401)
    def test_sign_in(self):
        response=self.client.post('/api/accounts/sign-in/',{'username':'sessiontest','password':'Example123!'},content_type='application/json')
        self.assertEqual(response.status_code,200)
        self.assertEqual(self.get(response.json()['token']).status_code,200)
