import base64
import binascii
import json
import re

from django.contrib.auth.hashers import check_password, make_password
from django.core import signing
from django.db import IntegrityError
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .models import Account, Follow

TOKEN_SALT = "fishlens.accounts.session"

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
    token = signing.dumps(account.username, salt=TOKEN_SALT)
    return JsonResponse({"account": public_account(account), "token": token})


def signed_in_account(request):
    # Reads the token from the Authorization header. Returns the account it
    # belongs to, or None if the token is missing, changed, or faked.
    header = request.headers.get("Authorization", "")
    try:
        username = signing.loads(header.removeprefix("Bearer "), salt=TOKEN_SALT)
    except signing.BadSignature:
        return None
    return Account.objects.filter(username=username).first()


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


# User Story 3.1 - Follow Users

ANGLER_NOT_FOUND = {"errors": {"form": "That angler doesn't exist."}}

# Searches need this many letters, so no one can list every user at once.
MIN_SEARCH_LETTERS = 3
MAX_SEARCH_RESULTS = 10


def find_account(username):
    return Account.objects.filter(username=username.lower()).first()


def angler_card(account):
    # A short summary of another user for lists. No email, and no picture, so
    # lists stay small.
    return {
        "username": account.username,
        "firstName": account.first_name,
        "lastName": account.last_name,
    }


def follow_status(viewer, angler):
    """Where viewer stands with angler: "following" or "none"."""
    if Follow.objects.filter(follower=viewer, following=angler).exists():
        return "following"
    return "none"


def angler_profile(viewer, angler):
    # What one user may see of another user's profile. The email stays on the server.
    return {
        **angler_card(angler),
        "profilePicture": angler.profile_picture or None,
        "followers": angler.follower_links.count(),
        "following": angler.following_links.count(),
        "followStatus": follow_status(viewer, angler),
        "isMe": viewer.pk == angler.pk,
    }


@require_GET
def search_anglers(request):
    """User Story 3.1: find other users by username, so they can be followed."""
    viewer = signed_in_account(request)
    if not viewer:
        return JsonResponse(SIGN_IN_AGAIN, status=401)

    text = request.GET.get("q", "").strip().lower()
    if len(text) < MIN_SEARCH_LETTERS:
        return JsonResponse({"anglers": []})

    # Usernames are saved in lowercase, so this finds "FishFan" too. You never find yourself.
    matches = (
        Account.objects.filter(username__contains=text)
        .exclude(pk=viewer.pk)
        .order_by("username")[:MAX_SEARCH_RESULTS]
    )
    return JsonResponse({"anglers": [angler_card(account) for account in matches]})


@require_GET
def angler(request, username):
    """User Story 3.1: another user's profile and whether you follow them."""
    viewer = signed_in_account(request)
    if not viewer:
        return JsonResponse(SIGN_IN_AGAIN, status=401)

    target = find_account(username)
    if not target:
        return JsonResponse(ANGLER_NOT_FOUND, status=404)
    return JsonResponse({"angler": angler_profile(viewer, target)})


@require_POST
def follow(request, username):
    """User Story 3.1 AC1"""
    # The token decides who is following, so no one can follow on someone else's behalf.
    viewer = signed_in_account(request)
    if not viewer:
        return JsonResponse(SIGN_IN_AGAIN, status=401)

    target = find_account(username)
    if not target:
        return JsonResponse(ANGLER_NOT_FOUND, status=404)
    if target.pk == viewer.pk:
        return JsonResponse({"errors": {"form": "You can't follow yourself."}}, status=400)

    # AC1: the user is followed right away, with no approval.
    # Following again changes nothing, so a double tap can't follow twice.
    if not Follow.objects.filter(follower=viewer, following=target).exists():
        try:
            Follow.objects.create(follower=viewer, following=target)
        except IntegrityError:
            pass  # a second tap saved the same follow at the same moment

    return JsonResponse({"angler": angler_profile(viewer, target)})


@require_POST
def unfollow(request, username):
    """User Story 3.1 AC2"""
    viewer = signed_in_account(request)
    if not viewer:
        return JsonResponse(SIGN_IN_AGAIN, status=401)

    target = find_account(username)
    if not target:
        return JsonResponse(ANGLER_NOT_FOUND, status=404)

    Follow.objects.filter(follower=viewer, following=target).delete()
    return JsonResponse({"angler": angler_profile(viewer, target)})
