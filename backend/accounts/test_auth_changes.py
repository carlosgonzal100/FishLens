from django.test import TestCase
from django.contrib.auth.hashers import make_password
from .models import Account, AuthenticationSettings, AccountSession
from .session_security import issue_session
from . import step_up_security as service

class AuthChangeTests(TestCase):
    def setUp(self):
        self.account = Account.objects.create(first_name='Test', last_name='User', username='batchbtest', email='batchb@example.com', password=make_password('Test-password1!'))
        self.auth = AuthenticationSettings.objects.create(account=self.account)
        self.headers = {'HTTP_AUTHORIZATION': 'Bearer '+issue_session(self.account)}
    def post(self,path,data):
        return self.client.post('/api/accounts/me/auth-settings/'+path+'/',data,content_type='application/json',**self.headers)
    def test_bootstrap_requires_password(self):
        self.assertEqual(self.post('email/request',{}).status_code,403)
        self.assertEqual(self.post('authenticator/start',{'current_password':'wrong'}).status_code,403)
        self.assertEqual(self.post('passkeys/register/options',{}).status_code,403)
    def test_existing_factor_blocks_password_bypass(self):
        self.auth.email_verified=True; self.auth.save()
        self.assertEqual(self.post('authenticator/start',{'current_password':'Test-password1!'}).status_code,403)
        self.assertEqual(self.post('passkeys/register/options',{}).status_code,403)
    def test_cannot_remove_last_factor(self):
        self.auth.email_verified=True; self.auth.save()
        self.assertEqual(self.post('remove',{'factor':'email'}).status_code,409)
    def test_bound_authorization(self):
        self.auth.email_verified=True; self.auth.save()
        session=AccountSession.objects.get(account=self.account)
        v=service.start(session,'add_factor',{'factor':'authenticator'})
        service.record_verified_factor(session,str(v.pk),'email')
        token=service.issue(session,str(v.pk))
        self.assertEqual(self.post('passkeys/register/options',{'authorization':token}).status_code,403)
        service.consume(session,token,'add_factor',{'factor':'authenticator'})
        self.assertEqual(self.post('authenticator/start',{'authorization':token}).status_code,403)

    def test_password_attempt_limit(self):
        for _ in range(5):
            self.assertEqual(self.post('authenticator/start',{'current_password':'wrong'}).status_code,403)
        self.assertEqual(self.post('authenticator/start',{'current_password':'Test-password1!'}).status_code,429)

    def test_configuration_lock(self):
        from .models import AuthenticationChangeLock
        AuthenticationChangeLock.objects.create(account=self.account)
        self.assertEqual(self.post('authenticator/start',{'current_password':'Test-password1!'}).status_code,409)

    def test_enrollment_session_binding(self):
        from unittest.mock import patch
        from django.core import mail
        from django.test import override_settings
        with override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend'):
            with patch('accounts.views.generate_verification_code',return_value='123456'):
                self.assertEqual(self.post('email/request',{'current_password':'Test-password1!'}).status_code,200)
            first=self.headers
            self.headers={'HTTP_AUTHORIZATION':'Bearer '+issue_session(self.account)}
            self.assertEqual(self.post('email/verify',{'current_password':'Test-password1!','code':'123456'}).status_code,409)
            self.headers=first
            self.assertEqual(self.post('email/verify',{'current_password':'Test-password1!','code':'123456'}).status_code,200)
