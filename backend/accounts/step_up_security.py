"""Internal step-up service. Never accept a client assertion of factor success."""
import json
import secrets
from datetime import timedelta
from django.db import IntegrityError
from django.utils import timezone
from django.utils.crypto import salted_hmac, constant_time_compare
from .models import (AccountSession, AuthenticationSettings, StepUpVerification,
                     StepUpFactorProof, StepUpAuthorization)
from .session_security import digest
from .views import configured_authentication_factors, TRUST_REQUIREMENTS

ACTIONS = {'change_username', 'change_email', 'change_password', 'delete_account',
           'change_trust_level', 'remove_factor', 'add_factor'}

class StepUpError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def request_digest(action, payload):
    if not isinstance(action, str) or action not in ACTIONS or not isinstance(payload, dict):
        raise StepUpError('Invalid action or payload.')
    try:
        value = json.dumps([action, payload], sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)
    except (ValueError, TypeError):
        raise StepUpError('Invalid payload.')
    if len(value) > 4096:
        raise StepUpError('Payload too large.')
    return salted_hmac('fishlens.stepup.request.v1', value, algorithm='sha256').hexdigest()


def policy(session):
    live = AccountSession.objects.filter(pk=session.pk, revoked_at__isnull=True, expires_at__gt=timezone.now()).first()
    if live is None:
        raise StepUpError('Sign in again.', 401)
    auth, _ = AuthenticationSettings.objects.get_or_create(account=live.account)
    required = TRUST_REQUIREMENTS.get(auth.trust_level)
    factors = set(configured_authentication_factors(live.account, auth))
    if required is None or len(factors) < required:
        raise StepUpError('Configure enough authentication methods first.', 409)
    return live, auth.trust_level, required, factors


def start(session, action, payload):
    live, trust, required, factors = policy(session)
    binding = request_digest(action, payload)
    now = timezone.now()
    if StepUpVerification.objects.filter(session__account_id=live.account_id, created_at__gt=now-timedelta(minutes=5)).count() >= 10:
        raise StepUpError('Too many verification requests. Try again later.', 429)
    return StepUpVerification.objects.create(session=live, action=action, request_digest=binding,
        trust_level=trust, required_factors=required, expires_at=min(live.expires_at, now+timedelta(minutes=10 if action == "add_factor" else 5)))


def validate(session, verification_id):
    live, trust, required, factors = policy(session)
    # Avoid passing malformed ObjectIds into the MongoDB ORM.
    if not isinstance(verification_id, str) or len(verification_id) != 24 or any(c not in '0123456789abcdefABCDEF' for c in verification_id):
        raise StepUpError('Invalid verification ID.')
    v = StepUpVerification.objects.filter(pk=verification_id, session=live, cancelled_at__isnull=True, expires_at__gt=timezone.now()).first()
    if v is None or v.trust_level != trust or v.required_factors != required:
        raise StepUpError('Verification expired or policy changed.', 409)
    return v, factors


def proofs(v, factors):
    return set(v.factor_proofs.values_list('factor', flat=True)) & factors


def record_verified_factor(session, verification_id, factor):
    v, factors = validate(session, verification_id)
    if factor not in factors:
        raise StepUpError('Method is not configured.', 403)
    StepUpFactorProof.objects.get_or_create(verification=v, factor=factor)
    return v


def issue(session, verification_id):
    v, factors = validate(session, verification_id)
    if len(proofs(v, factors)) < v.required_factors:
        raise StepUpError('More verification required.', 403)
    token = secrets.token_urlsafe(32)
    try:
        StepUpAuthorization.objects.create(verification=v, token_hash=digest(token),
            expires_at=min(v.expires_at, timezone.now()+timedelta(minutes=10 if v.action == "add_factor" else 2)))
    except IntegrityError:
        raise StepUpError('Authorization already issued; start again.', 409)
    return token


def consume(session, token, action, payload, *, check_only=False):
    if not isinstance(token, str) or len(token) != 43 or not token.isascii():
        raise StepUpError('Invalid authorization.', 403)
    a = StepUpAuthorization.objects.filter(token_hash=digest(token), consumed_at__isnull=True, expires_at__gt=timezone.now()).first()
    if a is None:
        raise StepUpError('Authorization expired or already used.', 403)
    v, factors = validate(session, str(a.verification_id))
    if v.action != action or not constant_time_compare(v.request_digest, request_digest(action, payload)) or len(proofs(v, factors)) < v.required_factors:
        raise StepUpError('Authorization does not match this action.', 403)
    if check_only:
        return v
    if StepUpAuthorization.objects.filter(pk=a.pk, consumed_at__isnull=True, expires_at__gt=timezone.now()).update(consumed_at=timezone.now()) != 1:
        raise StepUpError('Authorization already used.', 403)
    return v
