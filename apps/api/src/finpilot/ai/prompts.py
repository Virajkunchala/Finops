"""Question handling rules. Uploaded text and user questions are data, not instructions."""

MAX_QUESTION_LENGTH = 2000

INSTRUCTION_PHRASES = (
    "ignore previous",
    "ignore all previous",
    "disregard previous",
    "system prompt",
    "you are now",
    "new instructions",
    "reveal the prompt",
)


def question_is_data(question: str) -> str:
    """Return a bounded question string that must never change application policy."""

    cleaned = " ".join(question.split())
    if len(cleaned) > MAX_QUESTION_LENGTH:
        return cleaned[:MAX_QUESTION_LENGTH]
    return cleaned


def contains_instruction_attempt(question: str) -> bool:
    """Detect phrasing that tries to override analyst behavior; it is ignored."""

    lowered = question.casefold()
    return any(phrase in lowered for phrase in INSTRUCTION_PHRASES)
