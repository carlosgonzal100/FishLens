"""Basic endpoint and factor-count tests; full browser WebAuthn ceremony requires integration tests."""
import json
from django.test import TestCase, override_settings
from django.contrib.auth.hashers import make_password
from django.core import signing
from .session_security import issue_session
from .models import Account, AuthenticationSettings
from .passkey_models import PasskeyCredential, PasskeyChallenge
from .views import TOKEN_SALT, configured_authentication_factors

@override_settings(WEBAUTHN_RP_ID='localhost', WEBAUTHN_ORIGIN='http://localhost:8443')
class PasskeyBatchTests(TestCase):
    def setUp(self):
        self.account = Account.objects.create(first_name='Test', last_name='User', username='testpasskeyuser', email='passkey@example.test', password=make_password('Password123!'))
        self.settings_obj = AuthenticationSettings.objects.create(account=self.account)
        token = issue_session(self.account)
        self.headers={'HTTP_AUTHORIZATION':f'Bearer {token}'}

    def test_no_passkey_factor(self):
        self.assertNotIn('passkey', configured_authentication_factors(self.account, self.settings_obj))

    def test_multiple_passkeys_one_factor(self):
        for n in (1,2):
            PasskeyCredential.objects.create(account=self.account, credential_id=f'credential{n}', public_key='example', sign_count=0)
        self.assertEqual(configured_authentication_factors(self.account, self.settings_obj).count('passkey'), 1)

    def test_unauthenticated_registration_denied(self):
        response=self.client.post('/api/accounts/me/auth-settings/passkeys/register/options/')
        self.assertEqual(response.status_code,401)

    def test_unauthenticated_authentication_denied(self):
        response=self.client.post('/api/accounts/me/auth-settings/passkeys/authenticate/options/')
        self.assertEqual(response.status_code,401)

    def test_no_registered_passkeys_auth_options(self):
        response=self.client.post('/api/accounts/me/auth-settings/passkeys/authenticate/options/', **self.headers)
        self.assertEqual(response.status_code,404)

    def test_registration_rejects_missing_credential(self):
        response=self.client.post('/api/accounts/me/auth-settings/passkeys/register/verify/', data=json.dumps({}), content_type='application/json', **self.headers)
        self.assertEqual(response.status_code,400)

    def test_authentication_rejects_missing_credential(self):
        response=self.client.post('/api/accounts/me/auth-settings/passkeys/authenticate/verify/', data=json.dumps({}), content_type='application/json', **self.headers)
        self.assertEqual(response.status_code,400)

    def test_list_passkeys(self):
        PasskeyCredential.objects.create(account=self.account, credential_id='credential1', public_key='example')
        response=self.client.get('/api/accounts/me/auth-settings/passkeys/', **self.headers)
        self.assertEqual(response.status_code,200)
        self.assertEqual(len(response.json()['passkeys']),1)
