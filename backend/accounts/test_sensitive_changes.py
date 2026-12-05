from django.test import TestCase, override_settings
from django.contrib.auth.hashers import make_password, check_password
from unittest.mock import patch
from .models import Account, AccountSession, AuthenticationSettings, PendingEmailChange
from .session_security import issue_session
from . import step_up_security as service

@override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class SensitiveChangesTests(TestCase):
    def setUp(self):
        self.a=Account.objects.create(first_name='Test',last_name='User',username='testuser',email='old@example.com',password=make_password('Oldpass1!'))
        AuthenticationSettings.objects.create(account=self.a,email_verified=True)
        self.headers={'HTTP_AUTHORIZATION':'Bearer '+issue_session(self.a)}
        self.session=AccountSession.objects.get(account=self.a)
    def proof(self,action,value):
        v=service.start(self.session,action,{'value':value})
        service.record_verified_factor(self.session,str(v.pk),'email')
        return service.issue(self.session,str(v.pk))
    def post(self,path,data,headers=None):
        return self.client.post('/api/accounts/me/sensitive/'+path+'/',data,content_type='application/json',**(self.headers if headers is None else headers))
    def test_unauthenticated(self):
        self.assertEqual(self.post('username',{'value':'newuser1'},{}).status_code,401)
    def test_no_proof(self):
        self.assertEqual(self.post('username',{'value':'newuser1'}).status_code,403)
    def test_username(self):
        token=self.proof('change_username','newuser1')
        self.assertEqual(self.post('username',{'value':'newuser1','authorization':token}).status_code,200)
        self.a.refresh_from_db();self.assertEqual(self.a.username,'newuser1')
        self.assertEqual(self.post('username',{'value':'newuser1','authorization':token}).status_code,403)
    def test_bound_value(self):
        self.assertEqual(self.post('username',{'value':'newuser2','authorization':self.proof('change_username','newuser1')}).status_code,403)
    def test_invalid_username(self):
        self.assertEqual(self.post('username',{'value':'short'}).status_code,400)
    def test_duplicate_username(self):
        Account.objects.create(first_name='Other',last_name='User',username='newuser1',email='other@example.com',password='unused')
        self.assertEqual(self.post('username',{'value':'newuser1','authorization':self.proof('change_username','newuser1')}).status_code,409)
    def request_email(self):
        with patch('accounts.sensitive_views.generate_verification_code',return_value='123456'):
            return self.post('email/request',{'value':'new@example.com','authorization':self.proof('change_email','new@example.com')})
    def test_email_pending_and_confirm(self):
        self.assertEqual(self.request_email().status_code,200)
        self.a.refresh_from_db();self.assertEqual(self.a.email,'old@example.com')
        self.assertEqual(self.post('email/verify',{'code':'000000'}).status_code,400)
        self.assertEqual(self.post('email/verify',{'code':'123456'}).status_code,200)
        self.a.refresh_from_db();self.assertEqual(self.a.email,'new@example.com')
        self.assertFalse(PendingEmailChange.objects.filter(account=self.a).exists())
    def test_email_other_session(self):
        self.assertEqual(self.request_email().status_code,200)
        self.assertEqual(self.post('email/verify',{'code':'123456'},{'HTTP_AUTHORIZATION':'Bearer '+issue_session(self.a)}).status_code,409)
    def test_password(self):
        issue_session(self.a)
        self.assertEqual(self.post('password',{'value':'Newpass1!','authorization':self.proof('change_password','Newpass1!')}).status_code,200)
        self.a.refresh_from_db();self.assertTrue(check_password('Newpass1!',self.a.password))
        self.assertFalse(AccountSession.objects.filter(account=self.a,revoked_at__isnull=True).exists())
    def test_weak_password(self):
        self.assertEqual(self.post('password',{'value':'weak'}).status_code,400)
