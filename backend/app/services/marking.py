"""
Deterministic marking of student answers.

Marks come only from the verified mark scheme entered by an administrator.
No AI is used, and an answer is never "probably right": it either matches
an accepted answer after the simple clean-up below, or it scores 0.

Clean-up applied to both the student's answer and each accepted answer:
- spaces are ignored               "4 992"  -> "4992"
- capital letters are ignored      "Ten"    -> "ten"
- thousands commas are ignored     "4,992"  -> "4992" (only real thousands
                                   groups, so "1,5" is NOT read as "15")
- trailing decimal zeros ignored   "7.50"   -> "7.5", "7.0" -> "7"
- a typed minus sign "−" is read as "-"

Anything else (for example "2/4" for "1/2") only scores if the mark scheme
lists it as an accepted answer.

Answers are all-or-nothing. Long multiplication and long division can earn
1 mark for a correct method in the official scheme, but working is not
captured, so that method mark is reported as "not assessed" instead.
"""

import re

THOUSANDS_PATTERN = re.compile(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$")
DECIMAL_PATTERN = re.compile(r"^-?\d+\.\d+$")

METHOD_MARK_NOTE = (
    "This question can award a mark for a correct formal method. Working "
    "is not captured, so the method mark was not assessed."
)
NO_MARK_SCHEME_NOTE = (
    "This question has no verified mark scheme, so it was not marked. "
    "An administrator needs to mark it."
)


def normalise_answer(answer: str) -> str:
    """Clean an answer so that equivalent ways of writing it match."""
    text = answer.strip().lower().replace("−", "-")
    text = "".join(text.split())  # remove all spaces

    if THOUSANDS_PATTERN.fullmatch(text):
        text = text.replace(",", "")

    if DECIMAL_PATTERN.fullmatch(text):
        text = text.rstrip("0").rstrip(".")

    return text


def is_accepted(answer_text: str | None, accepted_answers: list[str]) -> bool:
    """True when the answer matches one of the accepted answers."""
    if answer_text is None or not answer_text.strip():
        return False

    student_answer = normalise_answer(answer_text)
    return any(
        student_answer == normalise_answer(accepted)
        for accepted in accepted_answers
        if accepted.strip()
    )


def mark_answer(question, answer_text: str | None) -> dict:
    """
    Mark one answer against the question's verified mark scheme.

    Returns {"marks_awarded", "is_correct", "notes"}. marks_awarded is None
    when the question cannot be marked automatically.
    """
    mark_scheme = question.mark_scheme

    if mark_scheme is None or mark_scheme.verification_status != "verified":
        return {"marks_awarded": None, "is_correct": None, "notes": [NO_MARK_SCHEME_NOTE]}

    if is_accepted(answer_text, mark_scheme.accepted_answers):
        return {"marks_awarded": question.marks, "is_correct": True, "notes": []}

    notes = []
    if question.marks > 1:
        notes.append(METHOD_MARK_NOTE)

    return {"marks_awarded": 0, "is_correct": False, "notes": notes}
