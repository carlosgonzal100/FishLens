import base64
import binascii
import json
import re
import time

import pyotp

from django.db.models import Q
from .totp_encryption import decrypt_totp_secret


from django.contrib.auth.hashers import check_password, make_password
from .session_security import issue_session, active_session
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from django.db.models import F
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from .email_verification import (
    generate_verification_code,
    hash_verification_code,
    verify_code_hash,
)

from .models import (
    Account,
    AuthenticationSettings,
    EmailVerificationChallenge,
    AuthenticatorEnrollment,
)

from .totp_encryption import encrypt_totp_secret
from .totp_utils import (
    generate_totp_secret,
    generate_totp_setup_uri,
)

TOKEN_SALT = "fishlens.accounts.session"
AUTHENTICATOR_SETUP_TTL = timedelta(minutes=10)

# Used when a username doesn't exist, so a wrong username takes about as long
# to check as a wrong password.
UNUSED_PASSWORD_HASH = make_password("not-a-real-account")


def read_json(request):
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def text_field(data, name, strip=True):
    value = data.get(name)
    if not isinstance(value, str):
        return ""
    return value.strip() if strip else value


def public_account(account):
    # The password hash never leaves the server.
    return {
        "firstName": account.first_name,
        "lastName": account.last_name,
        "email": account.email,
        "username": account.username,
        "profilePicture": account.profile_picture or None,
    }


# Letters only, from any language: \w without digits and underscores.
VALID_NAME = re.compile(r"[^\W\d_]{3,20}")


def name_errors(first_name, last_name, required=False):
    # User Stories 1.2 and 2.3: a first or last name must be 3 to 20 letters.
    # With required=True, an empty name breaks the rule too.
    errors = {}
    if (first_name or required) and not VALID_NAME.fullmatch(first_name):
        errors["firstName"] = "First name must contain 3 to 20 letters only."
    if (last_name or required) and not VALID_NAME.fullmatch(last_name):
        errors["lastName"] = "Last name must contain 3 to 20 letters only."
    return errors


def registration_errors(first_name, last_name, email, username, password):
    # The same rules as src/screens/RegisterScreen.tsx (User Story 1.2).
    errors = {}

    if not all([first_name, last_name, email, username, password]):
        errors["form"] = "All fields are required."

    errors.update(name_errors(first_name, last_name))

    if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        errors["email"] = "Email must have a valid format."

    if username and not 8 <= len(username) <= 16:
        errors["username"] = "Username must contain between 8 and 16 characters."

    if password:
        has_letter = re.search(r"[^\W\d_]", password)
        has_number = re.search(r"[0-9]", password)
        has_special = re.search(r"[^\w\s]|_", password)
        if len(password) < 8 or not (has_letter and has_number and has_special):
            errors["password"] = (
                "Password must contain at least 8 characters, including one letter, "
                "one number, and one special character."
            )

    return errors


@require_POST
def register(request):
    data = read_json(request)
    if data is None:
        return JsonResponse({"errors": {"form": "The request must be valid JSON."}}, status=400)

    first_name = text_field(data, "firstName")
    last_name = text_field(data, "lastName")
    email = text_field(data, "email").lower()
    username = text_field(data, "username").lower()
    password = text_field(data, "password", strip=False)

    errors = registration_errors(first_name, last_name, email, username, password)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    in_use = {"errors": {"form": "Username or email is already in use."}}
    if Account.objects.filter(email=email).exists() or Account.objects.filter(username=username).exists():
        return JsonResponse(in_use, status=409)

    try:
        account = Account.objects.create(
            first_name=first_name,
            last_name=last_name,
            email=email,
            username=username,
            password=make_password(password),
        )
    except IntegrityError:
        # Someone else registered the same username or email at the same moment.
        return JsonResponse(in_use, status=409)

    return JsonResponse({"account": public_account(account)}, status=201)


@require_POST
def sign_in(request):
    data = read_json(request)
    if data is None:
        return JsonResponse({"errors": {"form": "The request must be valid JSON."}}, status=400)

    username = text_field(data, "username").lower()
    password = text_field(data, "password", strip=False)

    account = Account.objects.filter(username=username).first()
    stored_hash = account.password if account else UNUSED_PASSWORD_HASH
    password_matches = check_password(password, stored_hash)

    # The same message either way, as User Story 1.3 requires.
    if not account or not password_matches:
        return JsonResponse({"errors": {"form": "Incorrect username or password"}}, status=401)

    # The token proves who is signed in on later requests. It is signed with
    # DJANGO_SECRET_KEY, so it can't be faked or changed to another username.
    token = issue_session(account)
    return JsonResponse({"account": public_account(account), "token": token})


def signed_in_account(request):
    session = active_session(request)
    if session is None:
        return None
    return Account.objects.filter(pk=session.account_id).first()


@require_POST
def sign_out(request):
    session = active_session(request)
    if session is not None:
        from .models import AccountSession
        AccountSession.objects.filter(pk=session.pk, revoked_at__isnull=True).update(revoked_at=timezone.now())
    return JsonResponse({"message": "Signed out."})


SIGN_IN_AGAIN = {"errors": {"form": "Please sign in again."}}


@require_GET
def me(request):
    account = signed_in_account(request)
    if not account:
        return JsonResponse(SIGN_IN_AGAIN, status=401)

    return JsonResponse({"account": public_account(account)})


@require_POST
def update_name(request):
    """User Story 2.3 - Edit Profile Information"""
    # The token decides whose name changes, so users can only edit their own.
    account = signed_in_account(request)
    if not account:
        return JsonResponse(SIGN_IN_AGAIN, status=401)

    data = read_json(request)
    if data is None:
        return JsonResponse({"errors": {"form": "The request must be valid JSON."}}, status=400)

    first_name = text_field(data, "firstName")
    last_name = text_field(data, "lastName")

    # AC: a name that breaks the rule is not saved, and the user is told the rule.
    errors = name_errors(first_name, last_name, required=True)
    if errors:
        return JsonResponse({"errors": errors}, status=400)

    # AC: a valid name is saved.
    account.first_name = first_name
    account.last_name = last_name
    account.save(update_fields=["first_name", "last_name"])
    return JsonResponse({"account": public_account(account)})



TRUST_REQUIREMENTS = {"Lenient": 1, "Moderate": 2, "Strict": 3}


def configured_authentication_factors(account, auth_settings):
    """Count configured methods, not individual credentials.

    Passkeys are deliberately excluded until server-side WebAuthn is implemented.
    """
    factors = []
    if auth_settings.email_verified:
        factors.append("email")
    if (auth_settings.authenticator_verified and
            AuthenticatorEnrollment.objects.filter(account=account, verified=True).exists()):
        factors.append("authenticator")
    from .passkey_models import PasskeyCredential
    if PasskeyCredential.objects.filter(account=account).exists():
        factors.append("passkey")
    return factors


@require_GET
def get_authentication_settings(request):
    account = signed_in_account(request)
    if account is None:
        return JsonResponse({"error": "Authentication required."}, status=401)

    auth_settings, _ = AuthenticationSettings.objects.get_or_create(account=account)
    factors = configured_authentication_factors(account, auth_settings)
    return JsonResponse({
        "trust_level": auth_settings.trust_level,
        "enabled_factors": factors,
        "required_factors": TRUST_REQUIREMENTS[auth_settings.trust_level],
    })


@require_POST
def update_authentication_trust_level(request):
    """Set trust policy only when enough methods are already enrolled."""
    account = signed_in_account(request)
    if account is None:
        return JsonResponse({"error": "Authentication required."}, status=401)

    data = read_json(request)
    if data is None or not isinstance(data.get("trust_level"), str):
        return JsonResponse({"error": "A valid trust_level is required."}, status=400)
    level = data["trust_level"]
    if level not in TRUST_REQUIREMENTS:
        return JsonResponse({"error": "Choose Lenient, Moderate, or Strict."}, status=400)

    auth_settings, _ = AuthenticationSettings.objects.get_or_create(account=account)
    factors = configured_authentication_factors(account, auth_settings)
    required = TRUST_REQUIREMENTS[level]
    if len(factors) < required:
        return JsonResponse({
            "error": "Not enough configured authentication methods for this trust level.",
            "enabled_factors": factors,
            "configured_count": len(factors),
            "required_factors": required,
        }, status=409)

    if level == auth_settings.trust_level:
        return JsonResponse({"trust_level": level, "enabled_factors": factors, "required_factors": required})
    from .auth_change_guard import guard
    denied = guard(request, 'change_trust_level', {'trust_level': level})
    if denied is not None:
        return denied
    # Restrict the update to this authenticated account's settings record.
    AuthenticationSettings.objects.filter(pk=auth_settings.pk, account=account).update(trust_level=level)
    return JsonResponse({
        "trust_level": level,
        "enabled_factors": factors,
        "required_factors": required,
    })


@require_POST
def request_email_verification(request):
    account = signed_in_account(request)

    if account is None:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    from .auth_change_guard import guard
    denied = guard(request, 'add_factor', {'factor': 'email'}, check_only=True, bootstrap=True)
    if denied is not None:
        return denied

    # Never accept a destination email address from the request body.
    # Always use the email already associated with this account.

    now = timezone.now()

    # Limit requests to one every 60 seconds.
    recent_challenge = (
        EmailVerificationChallenge.objects
        .filter(
            account=account,
            created_at__gte=now - timedelta(seconds=60),
        )
        .first()
    )

    if recent_challenge:
        return JsonResponse(
            {"error": "Please wait before requesting another code."},
            status=429,
        )

    code = generate_verification_code()

    challenge = EmailVerificationChallenge.objects.create(
        account=account,
        code_hash=hash_verification_code(code),
        expires_at=now + timedelta(minutes=10),
    )

    try:
        send_mail(
            subject="FishLens Email Verification",
            message=(
                f"Your FishLens verification code is: {code}\n\n"
                "This code expires in 10 minutes."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[account.email],
            fail_silently=False,
        )
    except Exception:
        challenge.delete()

        return JsonResponse(
            {"error": "Unable to send verification email."},
            status=503,
        )

    return JsonResponse({
        "message": "Verification code sent.",
        "expires_in_seconds": 600,
    })

@require_POST
def verify_email_verification(request):
    account = signed_in_account(request)

    if account is None:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    from .auth_change_guard import guard
    denied = guard(request, 'add_factor', {'factor': 'email'}, check_only=True, bootstrap=True)
    if denied is not None:
        return denied

    data = read_json(request)

    if data is None:
        return JsonResponse(
            {"error": "Valid JSON is required."},
            status=400,
        )

    code = text_field(data, "code")

    if not re.fullmatch(r"[0-9]{6}", code):
        return JsonResponse(
            {"error": "Code must contain exactly six digits."},
            status=400,
        )

    challenge = (
        EmailVerificationChallenge.objects
        .filter(account=account)
        .order_by("-created_at", "-pk")
        .first()
    )

    if challenge is None:
        return JsonResponse(
            {"error": "No active verification challenge."},
            status=400,
        )

    if challenge.used:
        return JsonResponse(
            {"error": "Verification code has already been used."},
            status=400,
        )

    if challenge.expires_at <= timezone.now():
        return JsonResponse(
            {"error": "Verification code has expired."},
            status=400,
        )

    if challenge.attempts >= 5:
        return JsonResponse(
            {"error": "Too many incorrect attempts."},
            status=429,
        )

    if not verify_code_hash(code, challenge.code_hash):
        updated = (
            EmailVerificationChallenge.objects
            .filter(
                pk=challenge.pk,
                used=False,
                attempts__lt=5,
                expires_at__gt=timezone.now(),
            )
            .update(attempts=F("attempts") + 1)
        )

        if updated != 1:
            return JsonResponse(
                {"error": "Verification challenge is no longer valid."},
                status=429,
            )

        return JsonResponse(
            {"error": "Incorrect verification code."},
            status=400,
        )

    from .auth_change_guard import guard
    denied = guard(request, 'add_factor', {'factor': 'email'}, check_only=False, bootstrap=True)
    if denied is not None:
        return denied

    updated = (
        EmailVerificationChallenge.objects
        .filter(
            pk=challenge.pk,
            used=False,
            attempts__lt=5,
            expires_at__gt=timezone.now(),
        )
        .update(used=True)
    )

    if updated != 1:
        return JsonResponse(
            {"error": "Verification code is no longer valid."},
            status=400,
        )

    auth_settings, created = AuthenticationSettings.objects.get_or_create(
        account=account
    )

    auth_settings.email_verified = True
    auth_settings.save(update_fields=["email_verified"])

    return JsonResponse({
        "message": "Email verification successful.",
        "email_verified": True,
    })


@require_POST
def start_authenticator_enrollment(request):
    """Begin Google Authenticator setup for a signed-in user."""

    account = signed_in_account(request)

    if account is None:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    from .auth_change_guard import guard
    denied = guard(request, 'add_factor', {'factor': 'authenticator'}, check_only=True, bootstrap=True)
    if denied is not None:
        return denied

    # Do not replace an already-active authenticator.
    enrollment = AuthenticatorEnrollment.objects.filter(
        account=account
    ).first()

    if enrollment and enrollment.verified:
        return JsonResponse(
            {"error": "An authenticator is already configured."},
            status=409,
        )

    
    # A pending enrollment expires after 10 minutes. Never replace an active
    # or unexpired enrollment: doing so would bypass its attempt limits.
    now = timezone.now()
    if enrollment and not enrollment.verified:
        if enrollment.locked_until and enrollment.locked_until > now:
            return JsonResponse({"error": "Authenticator setup is locked. Try again after the lockout expires."}, status=429)
        if enrollment.created_at > now - AUTHENTICATOR_SETUP_TTL:
            return JsonResponse(
                {"error": "Authenticator setup is already pending. Complete it before starting another."},
                status=409,
            )

    secret = generate_totp_secret()
    encrypted_secret = encrypt_totp_secret(secret)

    if enrollment:
        # Claim only the expired pending enrollment; competing requests cannot
        # both replace the secret.
        updated = AuthenticatorEnrollment.objects.filter(
            pk=enrollment.pk,
            verified=False,
            created_at__lte=now - AUTHENTICATOR_SETUP_TTL,
        ).filter(Q(locked_until__isnull=True) | Q(locked_until__lte=now)).update(
            secret_encrypted=encrypted_secret,
            created_at=now,
            verified=False,
            last_used_step=None,
            failed_attempts=0,
            locked_until=None,
        )
        if updated != 1:
            return JsonResponse({"error": "Authenticator setup changed. Please retry."}, status=409)
    else:
        try:
            AuthenticatorEnrollment.objects.create(
                account=account,
                secret_encrypted=encrypted_secret,
                created_at=now,
            )
        except IntegrityError:
            return JsonResponse({"error": "Authenticator setup already exists."}, status=409)

    # This URI will eventually be converted into a QR code.
    setup_uri = generate_totp_setup_uri(
        secret,
        account.username,
    )

    return JsonResponse(
        {
            "message": "Authenticator setup started.",
            "setup_uri": setup_uri,
            "verified": False,
        },
        status=201,
    )

@require_POST
def verify_authenticator_enrollment(request):
    """Verify a TOTP code and activate Google Authenticator."""

    account = signed_in_account(request)

    if account is None:
        return JsonResponse(
            {"error": "Authentication required."},
            status=401,
        )

    from .auth_change_guard import guard
    denied = guard(request, 'add_factor', {'factor': 'authenticator'}, check_only=True, bootstrap=True)
    if denied is not None:
        return denied

    data = read_json(request)

    if not isinstance(data, dict):
        return JsonResponse(
            {"error": "Invalid request body."},
            status=400,
        )

    code = data.get("code")

    if not isinstance(code, str) or not re.fullmatch(r"[0-9]{6}", code):
        return JsonResponse(
            {"error": "Enter a valid six-digit code."},
            status=400,
        )

    enrollment = AuthenticatorEnrollment.objects.filter(
        account=account
    ).first()

    if enrollment is None:
        return JsonResponse(
            {"error": "Start authenticator setup first."},
            status=404,
        )

    if enrollment.verified:
        return JsonResponse(
            {"error": "Authenticator is already active."},
            status=409,
        )

    # Setup codes must be verified before the enrollment expires.
    if enrollment.created_at <= timezone.now() - AUTHENTICATOR_SETUP_TTL:
        return JsonResponse(
            {"error": "Authenticator setup expired. Start a new setup."},
            status=410,
        )
    
    # Block verification during an active lockout.
    now = timezone.now()

    if enrollment.locked_until and enrollment.locked_until > now:
        return JsonResponse(
            {
                "error": (
                    "Too many incorrect attempts. "
                    "Try again after the lockout expires."
                )
            },
            status=429,
        )

    # A completed lockout permits a fresh set of attempts.
    if enrollment.locked_until and enrollment.locked_until <= now:
        AuthenticatorEnrollment.objects.filter(
            pk=enrollment.pk,
            verified=False,
            locked_until__lte=now,
        ).update(
            failed_attempts=0,
            locked_until=None,
        )
        enrollment.refresh_from_db()


    # Decrypt the stored secret only when verification is needed.
    secret = decrypt_totp_secret(enrollment.secret_encrypted)

    # Find the matching 30-second TOTP time step.
    current_step = int(time.time()) // 30
    matching_step = None

    for step in (current_step,):
        candidate = pyotp.TOTP(secret).at(step * 30)

        if pyotp.utils.strings_equal(candidate, code):
            matching_step = step
            break

    
    if matching_step is None:
        # Count the incorrect attempt in the database.
        updated = (
            AuthenticatorEnrollment.objects
            .filter(
                pk=enrollment.pk,
                verified=False,
                failed_attempts__lt=4,
                locked_until__isnull=True,
            )
            .update(failed_attempts=F("failed_attempts") + 1)
        )

        if updated == 1:
            return JsonResponse(
                {"error": "Incorrect or expired authenticator code."},
                status=400,
            )

        # The fifth incorrect attempt starts a 15-minute lockout.
        locked = (
            AuthenticatorEnrollment.objects
            .filter(
                pk=enrollment.pk,
                verified=False,
                failed_attempts=4,
                locked_until__isnull=True,
            )
            .update(
                failed_attempts=5,
                locked_until=timezone.now() + timedelta(minutes=15),
            )
        )

        if locked == 1:
            return JsonResponse(
                {
                    "error": (
                        "Too many incorrect attempts. "
                        "Authenticator setup is locked for 15 minutes."
                    )
                },
                status=429,
            )

        return JsonResponse(
            {"error": "Verification is unavailable. Please retry later."},
            status=429,
        )


   
    from .auth_change_guard import guard
    denied = guard(request, 'add_factor', {'factor': 'authenticator'}, check_only=False, bootstrap=True)
    if denied is not None:
        return denied

    # Activate only if the enrollment is still eligible.
    updated = (
        AuthenticatorEnrollment.objects
        .filter(
            pk=enrollment.pk,
            verified=False,
            failed_attempts__lt=5,
            locked_until__isnull=True,
            created_at__gt=timezone.now() - AUTHENTICATOR_SETUP_TTL,
        )
        .filter(
            Q(last_used_step__isnull=True)
            | Q(last_used_step__lt=matching_step)
        )
        .update(
            verified=True,
            last_used_step=matching_step,
        )
    )


    if updated != 1:
        return JsonResponse(
            {"error": "Authenticator code already used or setup changed."},
            status=409,
        )

    # Update the authentication settings shown by the frontend.
    settings_obj, _ = AuthenticationSettings.objects.get_or_create(
        account=account
    )

    settings_obj.authenticator_verified = True
    settings_obj.save(
        update_fields=["authenticator_verified"]
    )

    return JsonResponse(
        {
            "message": "Google Authenticator activated successfully.",
            "authenticator_verified": True,
        }
    )


@require_POST
def remove_authentication_factor(request):
    account = signed_in_account(request)
    if account is None:
        return JsonResponse(SIGN_IN_AGAIN, status=401)
    data = read_json(request) or {}
    factor = data.get('factor')
    if factor not in ('email', 'authenticator', 'passkey'):
        return JsonResponse({'error': 'Invalid factor.'}, status=400)
    from .passkey_models import PasskeyCredential, PasskeyChallenge
    from .auth_change_guard import guard
    from .models import StepUpVerification
    auth, _ = AuthenticationSettings.objects.get_or_create(account=account)
    factors = configured_authentication_factors(account, auth)
    if factor not in factors:
        return JsonResponse({'error': 'Factor not configured.'}, status=409)
    payload = {'factor': factor}
    keys = PasskeyCredential.objects.filter(account=account)
    target = None
    if factor == 'passkey':
        key_id = data.get('credential_id')
        if not isinstance(key_id, str):
            return JsonResponse({'error': 'Credential ID required.'}, status=400)
        target = keys.filter(credential_id=key_id)
        if not target.exists():
            return JsonResponse({'error': 'Passkey not found.'}, status=404)
        payload['credential_id'] = key_id
    loses_factor = factor != 'passkey' or keys.count() == 1
    if len(factors) - int(loses_factor) < TRUST_REQUIREMENTS[auth.trust_level]:
        return JsonResponse({'error': 'Lower your trust level before removing this method.'}, status=409)
    denied = guard(request, 'remove_factor', payload)
    if denied is not None:
        return denied
    if factor == 'email':
        auth.email_verified = False
        auth.save(update_fields=['email_verified'])
        EmailVerificationChallenge.objects.filter(account=account).delete()
    elif factor == 'authenticator':
        auth.authenticator_verified = False
        auth.save(update_fields=['authenticator_verified'])
        AuthenticatorEnrollment.objects.filter(account=account).delete()
    else:
        target.delete()
        PasskeyChallenge.objects.filter(account=account).delete()
    # The serialized wrapper invalidates outstanding proofs using session IDs.
    return JsonResponse({'message': 'Authentication method removed.'})

from .auth_change_serial import serialized
update_authentication_trust_level = serialized(None, None)(update_authentication_trust_level)
remove_authentication_factor = serialized(None, None)(remove_authentication_factor)
request_email_verification = serialized('email', 'start')(request_email_verification)
verify_email_verification = serialized('email', 'verify')(verify_email_verification)
start_authenticator_enrollment = serialized('authenticator', 'start')(start_authenticator_enrollment)
verify_authenticator_enrollment = serialized('authenticator', 'verify')(verify_authenticator_enrollment)

# User Story 2.2: pictures arrive already shrunk to 256x256 by the app, so a
# real one is far smaller than this limit.
PICTURE_PREFIX = "data:image/jpeg;base64,"
MAX_PICTURE_BYTES = 200 * 1024
JPEG_START = b"\xff\xd8\xff"  # the first bytes of every JPEG file


def picture_error(picture):
    # Never trust what the app sends: check that it really is a JPEG and small
    # enough, instead of trusting the label on it.
    not_a_jpeg = "The picture must be a JPEG image."
    if not isinstance(picture, str) or not picture.startswith(PICTURE_PREFIX):
        return not_a_jpeg
    try:
        data = base64.b64decode(picture.removeprefix(PICTURE_PREFIX), validate=True)
    except (binascii.Error, ValueError):
        return not_a_jpeg
    if not data.startswith(JPEG_START):
        return not_a_jpeg
    if len(data) > MAX_PICTURE_BYTES:
        return "The picture is too large."
    return None


@require_POST
def update_picture(request):
    """User Story 2.2 - Manage Profile Picture"""
    # The token decides whose picture changes, so users can only change their own.
    account = signed_in_account(request)
    if not account:
        return JsonResponse(SIGN_IN_AGAIN, status=401)

    data = read_json(request)
    if data is None:
        return JsonResponse({"errors": {"form": "The request must be valid JSON."}}, status=400)

    picture = data.get("picture")
    error = picture_error(picture)
    if error:
        return JsonResponse({"errors": {"form": error}}, status=400)

    # AC: the new image becomes the profile picture.
    account.profile_picture = picture
    account.save(update_fields=["profile_picture"])
    return JsonResponse({"account": public_account(account)})
