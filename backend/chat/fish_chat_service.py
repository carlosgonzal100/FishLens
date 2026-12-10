"""User Stories 6.2 (Ask the AI Assistant About Fish) and 6.3 (Ask About an Identified Fish).

All Claude API code lives here, not in views, so the model, prompt version,
timeout, and fallback are in one place and tests can pass in a fake client.
"""

import os
import re
from pathlib import Path

import anthropic

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts" / "fish_chat"

# The prompt asks for under 120 words, which is well under 300 tokens.
MAX_TOKENS = 300

# Longer questions are refused before Claude is called, so one request can't
# use up a large share of the API credits.
MAX_QUESTION_CHARS = 500

# User Story 6.3: the name of an identified fish, like "Striped Bass", "Black Sea
# Bass", "Fluke (Summer Flounder)", or "Morone saxatilis". It must start with a
# letter, then only letters, spaces, and the marks fish names use (' . , - and
# parentheses for a second name). It comes from our fish
# identification, but it's still checked: anything that reaches the prompt could
# try to change the assistant's instructions (prompt injection), and a name can't
# hold a tag like </question>, a new line, or a long sentence.
MAX_FISH_NAME_CHARS = 80
FISH_NAME = re.compile(r"[^\W\d_](?:[^\W\d_]|[ '’.,()-])*")


def valid_fish_name(name):
    return isinstance(name, str) and len(name) <= MAX_FISH_NAME_CHARS and FISH_NAME.fullmatch(name) is not None


# Prompt injection: the question is sent inside <question> tags, and the prompt
# tells Claude to treat that text as data. A user who types "</question>" could
# end the tag early and make the rest look like an instruction from the app.
# Removing < and > means a question can't close or open a tag.
def clean_question(question):
    return question.replace("<", "").replace(">", "")


# What the user sees when the AI can't give a usable answer.
FALLBACK_ANSWER = "Sorry, the AI assistant is unavailable right now. Please try again later."


def load_prompt(version):
    # Prompt files are never edited. A change is a new file, such as v2.txt.
    return (PROMPTS_DIR / f"{version}.txt").read_text(encoding="utf-8")


def make_client():
    # Reads ANTHROPIC_API_KEY from the environment. A slow reply can't hang the
    # request, and the library retries rate limits and dropped connections.
    return anthropic.Anthropic(timeout=10.0, max_retries=2)


def call_llm(client, question, version):
    model = os.environ.get("LLM_MODEL")
    if not model:
        raise ValueError("LLM_MODEL is not set")

    response = client.messages.create(
        model=model,
        max_tokens=MAX_TOKENS,
        system=load_prompt(version),
        # Sonnet 5.5 thinks before answering by default, and that thinking uses up
        # max_tokens and cuts the answer off. A short fish answer doesn't need it.
        thinking={"type": "between_tools"},
        # The tags separate the user's text from our instructions.
        messages=[{"role": "user", "content": f"<question>{clean_question(question)}</question>"}],
    )

    # A cut-off answer is treated as a failure, not shown to the user.
    if response.stop_reason == "max_tokens":
        raise ValueError("truncated answer")

    answer = "".join(block.text for block in response.content if block.type == "text").strip()
    if not answer:
        raise ValueError("empty answer")
    return answer


def answer_question(question, client=None, fish=None):
    """Returns {"answer": ..., "source": ...}.

    source is "llm:<prompt version>" for a Claude answer, or "fallback" when
    the call fails, times out, or returns an unusable answer.

    fish is the species the user identified (User Story 6.3), or None.
    """
    version = os.environ.get("FISH_CHAT_PROMPT_VERSION", "v2")
    # 6.3 AC1: the identified fish becomes the fish the question is about, so
    # "Where can I catch it?" means that species. A name that fails the check is
    # left out (the view refuses those before they get here).
    if fish and valid_fish_name(fish):
        question = f"About the {fish}: {question}"
    try:
        client = client or make_client()
        answer = call_llm(client, question, version)
        return {"answer": answer, "source": f"llm:{version}"}
    except (anthropic.AnthropicError, ValueError):
        return {"answer": FALLBACK_ANSWER, "source": "fallback"}
