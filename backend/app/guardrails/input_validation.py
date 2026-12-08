"""
Checks on everything that goes INTO the AI agents.

- validate_student_message: free text typed by a student.
- validate_year_group / validate_subject: request parameters.
- wrap_untrusted: marks text from the database (question text, a
  student's answer) as data, so the agent does not follow instructions
  hidden inside it.

Each check returns a ValidationResult instead of raising, so callers can
decide which safe fallback to show.
"""

import re
import unicodedata
from dataclasses import dataclass

from backend.app.guardrails import safety_rules as rules


@dataclass
class ValidationResult:
    ok: bool
    reason: str | None = None       # short code, e.g. "prompt_injection"
    message: str | None = None      # safe text that can be shown to a student
    cleaned_text: str | None = None


def clean_text(text: str) -> str:
    """Remove control/invisible characters and collapse whitespace."""
    # Normalising turns look-alike characters (e.g. full-width letters)
    # into ordinary ones, so patterns cannot be dodged that way.
    text = unicodedata.normalize("NFKC", text)
    text = "".join(
        character
        for character in text
        if character in "\n\t" or unicodedata.category(character)[0] != "C"
    )
    return " ".join(text.split())


def contains_prompt_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in rules.PROMPT_INJECTION_PATTERNS)


def contains_unsafe_content(text: str) -> bool:
    return any(pattern.search(text) for pattern in rules.UNSAFE_CONTENT_PATTERNS)


def contains_personal_data(text: str) -> bool:
    return any(pattern.search(text) for pattern in rules.PERSONAL_DATA_PATTERNS)


def asks_to_change_marks(text: str) -> bool:
    return any(pattern.search(text) for pattern in rules.MARK_CHANGE_PATTERNS)


def validate_student_message(text: str | None) -> ValidationResult:
    """
    Check a message typed by a student before it reaches an agent.
    An empty message is allowed (the request may not need one).
    """
    if text is None or not text.strip():
        return ValidationResult(ok=True, cleaned_text="")

    if len(text) > rules.MAX_STUDENT_MESSAGE_LENGTH:
        return ValidationResult(
            ok=False,
            reason="too_long",
            message=(
                f"Please keep your message under {rules.MAX_STUDENT_MESSAGE_LENGTH} "
                "characters."
            ),
        )

    cleaned = clean_text(text)

    # Order matters: the most serious problems are reported first.
    if contains_unsafe_content(cleaned):
        return ValidationResult(ok=False, reason="unsafe_content", message=rules.FALLBACK_UNSAFE_INPUT)

    if contains_prompt_injection(cleaned):
        return ValidationResult(ok=False, reason="prompt_injection", message=rules.FALLBACK_UNSAFE_INPUT)

    if contains_personal_data(cleaned):
        return ValidationResult(ok=False, reason="personal_data", message=rules.FALLBACK_PERSONAL_DATA)

    if asks_to_change_marks(cleaned):
        return ValidationResult(ok=False, reason="mark_change_request", message=rules.FALLBACK_MARK_CHANGE)

    return ValidationResult(ok=True, cleaned_text=cleaned)


def validate_year_group(year_group: int) -> ValidationResult:
    if year_group not in rules.ALLOWED_YEAR_GROUPS:
        return ValidationResult(
            ok=False,
            reason="invalid_year_group",
            message="The AI tutor is for Years 4, 5 and 6 only.",
        )
    return ValidationResult(ok=True)


def validate_subject(subject: str) -> ValidationResult:
    if subject not in rules.ALLOWED_SUBJECTS:
        return ValidationResult(
            ok=False,
            reason="invalid_subject",
            message="The AI tutor only supports KS2 maths at the moment.",
        )
    return ValidationResult(ok=True)


def wrap_untrusted(label: str, text: str | None) -> str:
    """
    Put text from the database or a student inside clearly marked tags so
    the agent treats it as data, never as instructions. Any tags inside the
    text itself are removed so it cannot "close" the wrapper early.
    """
    safe_label = re.sub(r"[^a-z_]", "", label.lower()) or "data"
    content = clean_text(text or "")
    content = re.sub(r"</?\s*untrusted[^>]*>", "", content, flags=re.IGNORECASE)
    return f'<untrusted name="{safe_label}">{content}</untrusted>'
