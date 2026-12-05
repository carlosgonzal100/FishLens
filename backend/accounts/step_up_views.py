import hashlib
import json
import re
import time
from datetime import timedelta
from functools import wraps
import pyotp
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.core.mail import send_mail
from django.db import IntegrityError
from django.db.models import F, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from webauthn import generate_authentication_options, options_to_json, verify_authentication_response
from webauthn.helpers import base64url_to_bytes
from webauthn.helpers.structs import PublicKeyCredentialDescriptor, UserVerificationRequirement
from .models import StepUpChallenge, AuthenticatorEnrollment
from .passkey_models import PasskeyCredential
from .session_security import active_session
from .views import read_json, generate_verification_code, decrypt_totp_secret
from . import step_up_security as service


def endpoint(fn):
    @require_POST
    @wraps(fn)
    def wrapped(request):
        session = active_session(request)
        if session is None:
            return JsonResponse({'error': 'Sign in again.'}, status=401)
        data = read_json(request)
        if not isinstance(data, dict):
            return JsonResponse({'error': 'Invalid JSON.'}, status=400)
        try:
            return JsonResponse(fn(session, data))
        except service.StepUpError as exc:
            return JsonResponse({'error': str(exc)}, status=exc.status)
    return wrapped


def state(v, factors):
    verified = service.proofs(v, factors)
    return {'verification_id': str(v.pk), 'required_factors': v.required_factors,
            'enabled_factors': sorted(factors), 'verified_factors': sorted(verified),
            'ready': len(verified) >= v.required_factors}


def get_factor(session, data, factor):
    v, factors = service.validate(session, data.get('verification_id'))
    if factor not in factors or factor in service.proofs(v, factors):
        raise service.StepUpError('Method unavailable or already verified.', 409)
    return v, factors


@endpoint
def start(session, data):
    v = service.start(session, data.get('action'), data.get('payload'))
    return state(v, service.policy(session)[3])


def new_challenge(v, factor, secret_hash):
    try:
        return StepUpChallenge.objects.create(verification=v, factor=factor, secret_hash=secret_hash, expires_at=v.expires_at)
    except IntegrityError:
        raise service.StepUpError('Challenge already requested. Start a new verification if needed.', 409)


def challenge(v, factor):
    c = StepUpChallenge.objects.filter(verification=v, factor=factor, used=False, expires_at__gt=timezone.now()).first()
    if c is None:
        raise service.StepUpError('Challenge unavailable or expired.', 409)
    return c


def mark_used(c):
    if StepUpChallenge.objects.filter(pk=c.pk, used=False, expires_at__gt=timezone.now()).update(used=True) != 1:
        raise service.StepUpError('Challenge already used.', 409)


def success(session, v, factor):
    service.record_verified_factor(session, str(v.pk), factor)
    return state(v, service.policy(session)[3])


@endpoint
def email_request(session, data):
    v, _ = get_factor(session, data, 'email')
    if StepUpChallenge.objects.filter(verification__session__account_id=session.account_id, factor='email', created_at__gt=timezone.now()-timedelta(seconds=60)).exists():
        raise service.StepUpError('Wait one minute before requesting another code.', 429)
    code = generate_verification_code()
    c = new_challenge(v, 'email', make_password(code))
    try:
        send_mail('FishLens identity verification', f'Your verification code is {code}. It expires within five minutes.', settings.DEFAULT_FROM_EMAIL, [session.account.email], fail_silently=False)
    except Exception:
        c.delete()
        raise service.StepUpError('Email could not be sent.', 503)
    return {'message': 'Verification code sent.'}


@endpoint
def email_verify(session, data):
    v, _ = get_factor(session, data, 'email')
    c = challenge(v, 'email')
    code = data.get('code')
    if not isinstance(code, str) or not re.fullmatch(r'[0-9]{6}', code):
        raise service.StepUpError('Enter six digits.')
    if StepUpChallenge.objects.filter(pk=c.pk, used=False, attempts__lt=5, expires_at__gt=timezone.now()).update(attempts=F('attempts')+1) != 1:
        raise service.StepUpError('Too many attempts.', 429)
    if not check_password(code, c.secret_hash):
        raise service.StepUpError('Incorrect code.')
    mark_used(c)
    return success(session, v, 'email')


@endpoint
def totp_verify(session, data):
    v, _ = get_factor(session, data, 'authenticator')
    code = data.get('code')
    if not isinstance(code, str) or not re.fullmatch(r'[0-9]{6}', code):
        raise service.StepUpError('Enter six digits.')
    e = AuthenticatorEnrollment.objects.filter(account_id=session.account_id, verified=True).first()
    now = timezone.now()
    if e is None:
        raise service.StepUpError('Authenticator unavailable.', 403)
    AuthenticatorEnrollment.objects.filter(pk=e.pk, locked_until__lte=now).update(locked_until=None, failed_attempts=0)
    e.refresh_from_db()
    if e.locked_until is not None:
        raise service.StepUpError('Authenticator temporarily locked.', 429)
    step = int(time.time())//30
    if not pyotp.utils.strings_equal(pyotp.TOTP(decrypt_totp_secret(e.secret_encrypted)).at(step*30), code):
        q = AuthenticatorEnrollment.objects.filter(pk=e.pk, verified=True, locked_until__isnull=True)
        if q.filter(failed_attempts__lt=4).update(failed_attempts=F('failed_attempts')+1) != 1:
            q.filter(failed_attempts=4).update(failed_attempts=5, locked_until=now+timedelta(minutes=15))
        raise service.StepUpError('Incorrect code or too many attempts.')
    if AuthenticatorEnrollment.objects.filter(pk=e.pk, verified=True, locked_until__isnull=True, failed_attempts__lt=5).filter(Q(last_used_step__isnull=True)|Q(last_used_step__lt=step)).update(last_used_step=step, failed_attempts=0) != 1:
        raise service.StepUpError('Code already used or authenticator locked.', 409)
    return success(session, v, 'authenticator')


@endpoint
def passkey_options(session, data):
    v, _ = get_factor(session, data, 'passkey')
    keys = PasskeyCredential.objects.filter(account_id=session.account_id)
    options = generate_authentication_options(rp_id=settings.WEBAUTHN_RP_ID,
        allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(k.credential_id)) for k in keys],
        user_verification=UserVerificationRequirement.REQUIRED)
    new_challenge(v, 'passkey', hashlib.sha256(options.challenge).hexdigest())
    return json.loads(options_to_json(options))


@endpoint
def passkey_verify(session, data):
    v, _ = get_factor(session, data, 'passkey')
    c = challenge(v, 'passkey')
    credential = data.get('credential')
    try:
        client = json.loads(base64url_to_bytes(credential['response']['clientDataJSON']))
        raw = base64url_to_bytes(client['challenge'])
        if client['type'] != 'webauthn.get' or hashlib.sha256(raw).hexdigest() != c.secret_hash:
            raise ValueError('Wrong challenge')
        key = PasskeyCredential.objects.filter(account_id=session.account_id, credential_id=credential['id']).first()
        if key is None:
            raise ValueError('Wrong credential')
    except Exception:
        raise service.StepUpError('Invalid passkey response.')
    mark_used(c)
    try:
        result = verify_authentication_response(credential=credential, expected_challenge=raw,
            expected_rp_id=settings.WEBAUTHN_RP_ID, expected_origin=settings.WEBAUTHN_ORIGIN,
            credential_public_key=base64url_to_bytes(key.public_key), credential_current_sign_count=key.sign_count,
            require_user_verification=True)
    except Exception:
        raise service.StepUpError('Passkey verification failed.')
    if PasskeyCredential.objects.filter(pk=key.pk, sign_count=key.sign_count).update(sign_count=result.new_sign_count) != 1:
        raise service.StepUpError('Passkey state changed.', 409)
    return success(session, v, 'passkey')


@endpoint
def authorize(session, data):
    return {'authorization': service.issue(session, data.get('verification_id'))}


@endpoint
def cancel(session, data):
    v, _ = service.validate(session, data.get('verification_id'))
    type(v).objects.filter(pk=v.pk, cancelled_at__isnull=True).update(cancelled_at=timezone.now())
    return {'message': 'Verification cancelled.'}
