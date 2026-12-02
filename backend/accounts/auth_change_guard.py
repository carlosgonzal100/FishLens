from django.contrib.auth.hashers import check_password
from django.http import JsonResponse
from .session_security import active_session
from . import step_up_security as service
from .views import read_json, configured_authentication_factors
from .models import AuthenticationSettings, StepUpVerification
from django.utils import timezone
from datetime import timedelta

def guard(request, action, payload, *, check_only=False, bootstrap=False):
    session = active_session(request)
    if session is None:
        return JsonResponse({'error': 'Sign in again.'}, status=401)
    data = read_json(request) or {}
    auth, _ = AuthenticationSettings.objects.get_or_create(account=session.account)
    factors = configured_authentication_factors(session.account, auth)
    if bootstrap and not factors and auth.trust_level == 'Lenient':
        if getattr(request, '_bootstrap_checked', False):
            return None
        recent = StepUpVerification.objects.filter(session__account_id=session.account_id, action='bootstrap_attempt', created_at__gt=timezone.now()-timedelta(minutes=15))
        if recent.count() >= 5:
            return JsonResponse({'error': 'Too many password attempts. Try again in 15 minutes.'}, status=429)
        password = data.get('current_password')
        if isinstance(password, str) and check_password(password, session.account.password):
            request._bootstrap_checked = True
            return None
        if isinstance(password, str):
            StepUpVerification.objects.create(session=session, action='bootstrap_attempt', request_digest='0'*64, trust_level='Lenient', required_factors=1, expires_at=timezone.now()+timedelta(minutes=15))
        return JsonResponse({'error': 'Current password required for first enrollment.'}, status=403)
    try:
        service.consume(session, data.get('authorization'), action, payload, check_only=check_only)
    except service.StepUpError as exc:
        return JsonResponse({'error': str(exc)}, status=exc.status)
    return None
