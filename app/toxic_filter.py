import re

from better_profanity import profanity


FALLBACK_TOXIC_KEYWORDS = {
    "idiot",
    "stupid",
    "hate",
    "kill",
    "dumb",
    "moron",
    "trash",
}


profanity.load_censor_words()


def normalize_text(text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def is_toxic_comment(text: str) -> bool:
    normalized = normalize_text(text)
    if not normalized:
        return False

    library_flagged = profanity.contains_profanity(normalized)
    words = set(normalized.split(" "))
    fallback_flagged = any(keyword in words for keyword in FALLBACK_TOXIC_KEYWORDS)

    return library_flagged or fallback_flagged
