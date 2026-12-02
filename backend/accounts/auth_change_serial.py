"""Serialize configuration mutations and bind enrollment to its initiating session."""
from functools import wraps
from datetime import timedelta
from django.db import IntegrityError
from django.http import JsonResponse
from django.utils import timezone
from .models import (
    AccountSession,
    AuthenticationChangeLock,
    StepUpVerification,
    EmailVerificationChallenge,
    AuthenticatorEnrollment,
)
from .session_security import active_session
def request_digest(*args, **kwargs):
    from .step_up_security import request_digest as compute_digest
    return compute_digest(*args, **kwargs)
from .passkey_models import PasskeyChallenge
from .views import read_json
import json, hashlib
from webauthn.helpers import base64url_to_bytes

def fingerprint(session, factor, request, response=None):
    if factor == 'email':
        c = EmailVerificationChallenge.objects.filter(account_id=session.account_id).order_by('-created_at','-pk').first()
        return str(c.pk) if c else None
    if factor == 'authenticator':
        c = AuthenticatorEnrollment.objects.filter(account_id=session.account_id).first()
        return str(c.pk)+':'+c.created_at.isoformat() if c else None
    try:
        raw = json.loads(response.content)['challenge'] if response is not None else json.loads(base64url_to_bytes(read_json(request)['credential']['response']['clientDataJSON']))['challenge']
        return hashlib.sha256(base64url_to_bytes(raw)).hexdigest()
    except (ValueError, KeyError, TypeError, AttributeError):
        return None

def serialized(factor=None, phase=None):
    def decorate(fn):
        @wraps(fn)
        def wrapped(request):
            session = active_session(request)
            if session is None or request.method != 'POST':
                return fn(request)
            try:
                lock = AuthenticationChangeLock.objects.create(account_id=session.account_id)
            except IntegrityError:
                return JsonResponse({'error':'Another authentication change is in progress.'},status=409)
            try:
                if phase == 'verify':
                    key = fingerprint(session,factor,request)
                    if key is not None:
                        binding = request_digest('add_factor',{'factor':factor,'challenge':key})
                        if not StepUpVerification.objects.filter(session=session,action='enrollment_binding',request_digest=binding,expires_at__gt=timezone.now(),cancelled_at__isnull=True).exists():
                            return JsonResponse({'error':'Enrollment belongs to another session or expired. Restart setup.'},status=409)
                response = fn(request)
                if 200 <= response.status_code < 300:
                    if phase == 'start':
                        key = fingerprint(session,factor,request,response)
                        if key is None:
                            return JsonResponse({'error':'Enrollment could not be bound. Restart setup.'},status=409)
                        StepUpVerification.objects.create(session=session,action='enrollment_binding',request_digest=request_digest('add_factor',{'factor':factor,'challenge':key}),trust_level='Lenient',required_factors=1,expires_at=min(session.expires_at,timezone.now()+timedelta(minutes=10)))
                    else:
                        session_ids = list(
                                            AccountSession.objects.filter(
                                             account_id=session.account_id
                                            ).values_list("pk", flat=True)
                        )

                        StepUpVerification.objects.filter(
                            session_id__in=session_ids,
                            cancelled_at__isnull=True,
                        ).exclude(
                            action="bootstrap_attempt"
                        ).update(
                                cancelled_at=timezone.now()
                        )
                return response
            finally:
                lock.delete()
        return wrapped
    return decorate

