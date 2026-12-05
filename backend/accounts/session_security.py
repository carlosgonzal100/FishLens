import hashlib
import secrets
from datetime import timedelta
from django.utils import timezone
from .models import AccountSession


def digest(token):
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def issue_session(account):
    token = secrets.token_urlsafe(32)
    AccountSession.objects.create(account=account, token_hash=digest(token), expires_at=timezone.now()+timedelta(hours=24))
    return token


def active_session(request):
    header = request.headers.get('Authorization', '')
    if not header.startswith('Bearer '):
        return None
    token = header[7:]
    if len(token) != 43 or not token.isascii():
        return None
    return AccountSession.objects.filter(token_hash=digest(token), revoked_at__isnull=True, expires_at__gt=timezone.now()).first()


def revoke_account_sessions(account):
    return AccountSession.objects.filter(account=account, revoked_at__isnull=True).update(revoked_at=timezone.now())
