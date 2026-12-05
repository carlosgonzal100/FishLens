import math
from datetime import date
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods
from django.utils import timezone
from .models import Account, Catch, Follow
from .views import signed_in_account, find_account, angler_card, read_json
from .sensitive_views import protected


def error(message, status=400):
    return JsonResponse({"error": message}, status=status)


def serialize(c):
    return {"id": str(c.pk), "species": c.species, "weightLb": c.weight_lb,
            "location": c.location, "caughtAt": c.caught_at.isoformat()}


def records(account):
    return [serialize(c) for c in Catch.objects.filter(account_id=account.pk).order_by("-caught_at", "-created_at", "-pk")]


def allowed(viewer, target):
    return viewer.pk == target.pk or not target.is_private or Follow.objects.filter(
        follower_id=viewer.pk, following_id=target.pk, status=Follow.Status.ACCEPTED).exists()


@protected
def create(session, account, data):
    species, location, weight, caught = (data.get(k) for k in ("species", "location", "weightLb", "caughtAt"))
    if not isinstance(species, str) or not 1 <= len(species.strip()) <= 120:
        return error("Enter a fish species.")
    if not isinstance(location, str) or not 1 <= len(location.strip()) <= 200:
        return error("Enter a location.")
    if type(weight) not in (int, float) or not 0 < weight <= 1000000 or not math.isfinite(weight):
        return error("Enter a positive weight in pounds.")
    try:
        day = date.fromisoformat(caught)
        if day.isoformat() != caught or day > timezone.localdate():
            raise ValueError()
    except (TypeError, ValueError):
        return error("Enter a valid catch date that is not in the future.")
    c = Catch.objects.create(account=account, species=species.strip(), location=location.strip(), weight_lb=weight, caught_at=day)
    return JsonResponse({"catch": serialize(c)}, status=201)


@require_http_methods(["GET", "POST"])
def own(request):
    if request.method == "POST":
        return create(request)
    viewer = signed_in_account(request)
    if viewer is None:
        return error("Sign in again.", 401)
    return JsonResponse({"catches": records(viewer)})


@require_GET
def angler_catches(request, username):
    viewer = signed_in_account(request)
    if viewer is None:
        return error("Sign in again.", 401)
    target = find_account(username)
    if target is None:
        return error("Angler not found.", 404)
    if not allowed(viewer, target):
        return error("Fishing activity is private.", 403)
    return JsonResponse({"angler": angler_card(target), "catches": records(target)})


@require_GET
def timeline(request):
    viewer = signed_in_account(request)
    if viewer is None:
        return error("Sign in again.", 401)
    ids = list(Follow.objects.filter(follower_id=viewer.pk, status=Follow.Status.ACCEPTED).values_list("following_id", flat=True))
    owners = {a.pk: a for a in Account.objects.filter(pk__in=ids)}
    items = []
    for c in Catch.objects.filter(account_id__in=list(owners)).order_by("-caught_at", "-created_at", "-pk"):
        target = owners[c.account_id]
        if Follow.objects.filter(follower_id=viewer.pk, following_id=target.pk, status=Follow.Status.ACCEPTED).exists():
            items.append({**serialize(c), "angler": angler_card(target)})
    return JsonResponse({"catches": items})


@require_GET
def compare(request, username):
    viewer = signed_in_account(request)
    if viewer is None:
        return error("Sign in again.", 401)
    target = find_account(username)
    if target is None:
        return error("Angler not found.", 404)
    if not allowed(viewer, target):
        return error("Fishing activity is private.", 403)
    return JsonResponse({"mine": {"angler": angler_card(viewer), "catches": records(viewer)},
                         "other": {"angler": angler_card(target), "catches": records(target)}})
