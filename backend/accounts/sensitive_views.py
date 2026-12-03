import re
from datetime import timedelta
from functools import wraps
from django.conf import settings
from django.core.mail import send_mail
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import (Account, AccountSession, AuthenticationChangeLock, PendingEmailChange,
                     StepUpVerification, EmailVerificationChallenge)
from .session_security import active_session, revoke_account_sessions
from .views import read_json, public_account, registration_errors
from .email_verification import generate_verification_code, hash_verification_code, verify_code_hash
from . import step_up_security as service


def error(message, status=400):
    return JsonResponse({'error': message}, status=status)


def protected(fn):
    @require_POST
    @wraps(fn)
    def wrapped(request):
        session = active_session(request)
        if session is None:
            return error('Sign in again.', 401)
        data = read_json(request)
        if data is None:
            return error('Invalid JSON.')
        try:
            lock = AuthenticationChangeLock.objects.create(account_id=session.account_id)
        except IntegrityError:
            return error('Another account change is in progress.', 409)
        try:
            session = active_session(request)
            if session is None:
                return error('Sign in again.', 401)
            return fn(session, session.account, data)
        except service.StepUpError as exc:
            return error(str(exc), exc.status)
        except IntegrityError:
            return error('That account information is already in use.', 409)
        finally:
            lock.delete()
    return wrapped


def invalidate(account):
    ids = list(AccountSession.objects.filter(account_id=account.pk).values_list('pk', flat=True))
    StepUpVerification.objects.filter(session_id__in=ids, cancelled_at__isnull=True).exclude(action='bootstrap_attempt').update(cancelled_at=timezone.now())
    PendingEmailChange.objects.filter(account_id=account.pk).delete()


def authorize(session, data, action, value):
    return service.consume(session, data.get('authorization'), action, {'value': value})


@protected
def username(session, account, data):
    value = data.get('value')
    if not isinstance(value, str) or value != value.strip().lower() or not 8 <= len(value) <= 16:
        return error('Username must contain 8 to 16 characters and be normalized.')
    authorize(session, data, 'change_username', value)
    if Account.objects.filter(username=value).exclude(pk=account.pk).exists():
        return error('Username already in use.', 409)
    Account.objects.filter(pk=account.pk).update(username=value)
    account.username = value
    invalidate(account)
    return JsonResponse({'account': public_account(account)})


@protected
def password(session, account, data):
    value = data.get('value')
    if not isinstance(value, str) or not 8 <= len(value) <= 256 or registration_errors('Test','User','test@example.com','testuser',value).get('password'):
        return error('Password needs 8 to 256 characters, a letter, a number and a special character.')
    authorize(session, data, 'change_password', value)
    Account.objects.filter(pk=account.pk).update(password=make_password(value))
    revoke_account_sessions(account)
    invalidate(account)
    return JsonResponse({'message': 'Password changed. Sign in again.'})


@protected
def email_request(session, account, data):
    value = data.get('value')
    if not isinstance(value, str) or len(value)>254 or value != value.strip().lower():
        return error('Enter a valid email address.')
    try:
        validate_email(value)
    except ValidationError:
        return error('Enter a valid email address.')
    v = authorize(session, data, 'change_email', value)
    if Account.objects.filter(email=value).exists():
        return error('Email already in use.', 409)
    now = timezone.now()
    if PendingEmailChange.objects.filter(account=account, created_at__gt=now-timedelta(seconds=60)).exists():
        return error('Wait 60 seconds before requesting another code.', 429)
    code = generate_verification_code()
    pending, _ = PendingEmailChange.objects.update_or_create(account=account, defaults={
        'session':session, 'verification':v, 'old_email':account.email, 'new_email':value,
        'code_hash':hash_verification_code(code), 'created_at':now,
        'expires_at':min(session.expires_at,now+timedelta(minutes=10)), 'attempts':0})
    try:
        send_mail('FishLens: verify your new email', 'Your verification code is '+code,
                  settings.DEFAULT_FROM_EMAIL, [value], fail_silently=False)
    except Exception:
        pending.delete()
        return error('Unable to send verification email. Start again.',503)
    return JsonResponse({'message':'Code sent to new email.', 'expires_in_seconds':600})


@protected
def email_verify(session, account, data):
    code = data.get('code')
    if not isinstance(code,str) or not re.fullmatch(r'[0-9]{6}',code):
        return error('Enter a six-digit code.')
    p = PendingEmailChange.objects.filter(account=account,session=session,expires_at__gt=timezone.now()).first()
    if p is None or p.old_email != account.email:
        return error('Email change expired or belongs to another session.',409)
    _, trust, required, factors = service.policy(session)
    v = p.verification
    if v.cancelled_at is not None or v.trust_level != trust or v.required_factors != required or len(service.proofs(v,factors)) < required:
        return error('Authentication policy changed. Start again.',409)
    if p.attempts >= 5:
        return error('Too many incorrect codes. Start again.',429)
    p.attempts += 1
    p.save(update_fields=['attempts'])
    if not verify_code_hash(code,p.code_hash):
        return error('Incorrect verification code.')
    if Account.objects.filter(email=p.new_email).exists():
        return error('Email already in use.',409)
    Account.objects.filter(pk=account.pk).update(email=p.new_email)
    account.email = p.new_email
    EmailVerificationChallenge.objects.filter(account=account).delete()
    invalidate(account)
    return JsonResponse({'account':public_account(account)})


@protected
def delete_account(session, account, data):
    if data.get('confirmed') is not True:
        return error('Explicit deletion confirmation is required.')
    service.consume(session, data.get('authorization'), 'delete_account', {'confirmed': True})
    # Revoke access before removing the account and its dependent records.
    revoke_account_sessions(account)
    account.delete()
    return JsonResponse({'message': 'Account deleted.'})
