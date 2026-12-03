import re


SCORER_FAILURE_LIMIT = 3
JEFF_CONTEXT_MAX_CHARS = 240


def shorten_jeff_question(reply: str) -> str:
    normalized = " ".join(reply.split())
    questions = re.findall(r"[^?]*\?", normalized)
    if not questions:
        return ""

    question = questions[-1].rsplit(". ", 1)[-1].strip(" -*•")
    if len(question) > JEFF_CONTEXT_MAX_CHARS:
        question = question[:JEFF_CONTEXT_MAX_CHARS - 3].rsplit(" ", 1)[0].rstrip(" ,;:.?") + "..."
    return question


def next_scorer_failure(current_failures: int) -> tuple[int, bool, int]:
    attempt = max(0, current_failures) + 1
    if attempt >= SCORER_FAILURE_LIMIT:
        return 0, True, attempt
    return attempt, False, attempt
