"""FishLens WebAuthn registration and step-up authentication endpoints.

Requires `webauthn` Python package. Browser sends JSON credential responses
using the standard WebAuthn JSON shape (base64url encoded binary fields).
"""
import hashlib
import json
import secrets
from datetime import timedelta
from django.conf import settings
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from django.db.models import F
from webauthn import (
    generate_registration_options, verify_registration_response,
    generate_authentication_options, verify_authentication_response,
    options_to_json,
)
from webauthn.helpers.structs import (
    PublicKeyCredentialDescriptor, UserVerificationRequirement,
    AuthenticatorSelectionCriteria, ResidentKeyRequirement,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from .models import Account, AuthenticationSettings
from .passkey_models import PasskeyCredential, PasskeyChallenge
from .views import signed_in_account, SIGN_IN_AGAIN, read_json, configured_authentication_factors


def _config():
    return settings.WEBAUTHN_RP_ID, settings.WEBAUTHN_ORIGIN


def _challenge_digest(challenge):
    return hashlib.sha256(challenge).hexdigest()


def _save_challenge(account, purpose, challenge):
    PasskeyChallenge.objects.create(
        account=account, purpose=purpose,
        challenge_hash=_challenge_digest(challenge),
        expires_at=timezone.now() + timedelta(minutes=5),
    )


def _consume_challenge(account, purpose, challenge):
    return PasskeyChallenge.objects.filter(
        account=account, purpose=purpose,
        challenge_hash=_challenge_digest(challenge),
        used=False, expires_at__gt=timezone.now(),
    ).update(used=True) == 1


def _auth(request):
    return signed_in_account(request)


def _json_options(options):
    return JsonResponse(json.loads(options_to_json(options)))


@require_POST
def passkey_register_options(request):
    account = _auth(request)
    if account is None:
        return JsonResponse(SIGN_IN_AGAIN, status=401)
    from .auth_change_guard import guard
    denied = guard(request, 'add_factor', {'factor': 'passkey'}, check_only=True, bootstrap=True)
    if denied is not None:
        return denied
    rp_id, _ = _config()
    existing = list(PasskeyCredential.objects.filter(account=account))
    options = generate_registration_options(
        rp_id=rp_id, rp_name='FishLens',
        user_id=str(account.pk).encode('utf-8'), user_name=account.username,
        exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id)) for p in existing],
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
    )
    _save_challenge(account, 'register', options.challenge)
    return _json_options(options)


@require_POST
def passkey_register_verify(request):
    account = _auth(request)
    if account is None:
        return JsonResponse(SIGN_IN_AGAIN, status=401)
    data = read_json(request)
    if not isinstance(data, dict) or not isinstance(data.get('credential'), dict):
        return JsonResponse({'error': 'A WebAuthn credential is required.'}, status=400)
    credential = data['credential']
    try:
        client_data = json.loads(base64url_to_bytes(credential['response']['clientDataJSON']))
        if client_data.get('type') != 'webauthn.create':
            raise ValueError('Wrong ceremony')
        challenge = base64url_to_bytes(client_data['challenge'])
        if not _consume_challenge(account, 'register', challenge):
            return JsonResponse({'error': 'Challenge expired or already used.'}, status=409)
        rp_id, origin = _config()
        result = verify_registration_response(
            credential=credential, expected_challenge=challenge,
            expected_rp_id=rp_id, expected_origin=origin,
            require_user_verification=True,
        )
        credential_id = bytes_to_base64url(result.credential_id)
        if PasskeyCredential.objects.filter(credential_id=credential_id).exists():
            return JsonResponse({'error': 'Passkey already registered.'}, status=409)
        from .auth_change_guard import guard
        denied = guard(request, 'add_factor', {'factor': 'passkey'}, bootstrap=True)
        if denied is not None:
            return denied
        from django.db import IntegrityError
        try:
            PasskeyCredential.objects.create(
                account=account, credential_id=credential_id,
                public_key=bytes_to_base64url(result.credential_public_key),
                sign_count=result.sign_count,
                label=str(data.get('label') or 'Passkey')[:80],
            )
        except IntegrityError:
            return JsonResponse({'error': 'Passkey already registered.'}, status=409)
    except (KeyError, ValueError, TypeError, json.JSONDecodeError) as exc:
        return JsonResponse({'error': 'Invalid passkey registration response.'}, status=400)
    except Exception as exc:
        # The library can raise WebAuthn-specific verification exceptions.
        return JsonResponse({'error': 'Passkey registration could not be verified.'}, status=400)
    return JsonResponse({'message': 'Passkey registered.', 'credential_id': credential_id}, status=201)


@require_POST
def passkey_auth_options(request):
    account = _auth(request)
    if account is None:
        return JsonResponse(SIGN_IN_AGAIN, status=401)
    credentials = list(PasskeyCredential.objects.filter(account=account))
    if not credentials:
        return JsonResponse({'error': 'No registered passkeys.'}, status=404)
    rp_id, _ = _config()
    options = generate_authentication_options(
        rp_id=rp_id,
        allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id)) for p in credentials],
        user_verification=UserVerificationRequirement.REQUIRED,
    )
    _save_challenge(account, 'authenticate', options.challenge)
    return _json_options(options)


@require_POST
def passkey_auth_verify(request):
    account = _auth(request)
    if account is None:
        return JsonResponse(SIGN_IN_AGAIN, status=401)
    data = read_json(request)
    if not isinstance(data, dict) or not isinstance(data.get('credential'), dict):
        return JsonResponse({'error': 'A WebAuthn credential is required.'}, status=400)
    credential = data['credential']
    try:
        client_data = json.loads(base64url_to_bytes(credential['response']['clientDataJSON']))
        if client_data.get('type') != 'webauthn.get':
            raise ValueError('Wrong ceremony')
        challenge = base64url_to_bytes(client_data['challenge'])
        if not _consume_challenge(account, 'authenticate', challenge):
            return JsonResponse({'error': 'Challenge expired or already used.'}, status=409)
        key = PasskeyCredential.objects.filter(account=account, credential_id=credential.get('id')).first()
        if key is None:
            return JsonResponse({'error': 'Passkey not registered for this account.'}, status=403)
        rp_id, origin = _config()
        result = verify_authentication_response(
            credential=credential, expected_challenge=challenge,
            expected_rp_id=rp_id, expected_origin=origin,
            credential_public_key=base64url_to_bytes(key.public_key),
            credential_current_sign_count=key.sign_count,
            require_user_verification=True,
        )
        # Conditional update prevents a stale counter from overwriting a newer one.
        if PasskeyCredential.objects.filter(pk=key.pk, sign_count=key.sign_count).update(sign_count=result.new_sign_count) != 1:
            return JsonResponse({'error': 'Passkey state changed; retry.'}, status=409)
    except (KeyError, ValueError, TypeError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid passkey authentication response.'}, status=400)
    except Exception:
        return JsonResponse({'error': 'Passkey authentication failed.'}, status=400)
    # IMPORTANT: This endpoint currently reports ceremony success only.
    # A time-limited, action-bound step-up token is needed before sensitive actions.
    return JsonResponse({'verified': True})


@require_GET
def passkey_list(request):
    account = _auth(request)
    if account is None:
        return JsonResponse(SIGN_IN_AGAIN, status=401)
    return JsonResponse({'passkeys': [
        {'id': p.credential_id, 'label': p.label, 'created_at': p.created_at.isoformat()}
        for p in PasskeyCredential.objects.filter(account=account)
    ]})

from .auth_change_serial import serialized
passkey_register_options = serialized("passkey", "start")(passkey_register_options)
passkey_register_verify = serialized("passkey", "verify")(passkey_register_verify)
