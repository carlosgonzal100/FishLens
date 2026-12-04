from django.http import JsonResponse
from django.views.decorators.http import require_POST

from accounts.views import SIGN_IN_AGAIN, read_json, signed_in_account, text_field

from .fish_chat_service import MAX_QUESTION_CHARS, answer_question, valid_fish_name


@require_POST
def ask(request):
    """User Stories 6.2 (Ask the AI Assistant About Fish) and 6.3 (Ask About an Identified Fish)"""
    # 6.2 is for signed-in users. This also stops strangers from using the API credits.
    if not signed_in_account(request):
        return JsonResponse(SIGN_IN_AGAIN, status=401)

    data = read_json(request)
    if data is None:
        return JsonResponse({"errors": {"form": "The request must be valid JSON."}}, status=400)

    question = text_field(data, "question")
    if not question:
        return JsonResponse({"errors": {"question": "Please type a question."}}, status=400)
    if len(question) > MAX_QUESTION_CHARS:
        return JsonResponse(
            {"errors": {"question": f"Questions can be at most {MAX_QUESTION_CHARS} characters."}},
            status=400,
        )

    # User Story 6.3: the fish the user identified, when they're asking about it.
    fish = data.get("fish")
    if isinstance(fish, str):
        fish = fish.strip()
    if fish in (None, ""):
        fish = None
    elif not valid_fish_name(fish):
        # Refused before Claude is called, so a strange name can't reach the prompt.
        return JsonResponse({"errors": {"fish": "That isn't a valid fish name."}}, status=400)

    return JsonResponse(answer_question(question, fish=fish))
