"""
Checks on everything that comes OUT of the AI agents before a student sees it.

- validate_tutor_text: any text written by an agent (safe, kind,
  age-appropriate, no personal data, no claims of changing marks).
- validate_explanation: an explanation of a wrong answer, which must also
  agree with the official accepted answer.
- validate_generated_question: a new practice question, whose answer is
  re-calculated in Python. AI arithmetic is never trusted.

If a check fails, the caller shows a safe fallback from safety_rules.
"""

import ast
import re
from fractions import Fraction

from backend.app.guardrails import safety_rules as rules
from backend.app.guardrails.input_validation import (
    ValidationResult,
    clean_text,
    contains_personal_data,
    contains_prompt_injection,
    contains_unsafe_content,
)
from backend.app.services.marking import normalise_answer

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")


def validate_tutor_text(text: str | None) -> ValidationResult:
    """Check any text an agent wants to show to a student."""
    if text is None or not text.strip():
        return ValidationResult(ok=False, reason="empty_output")

    cleaned = clean_text(text)
    words = cleaned.split()

    if len(words) > rules.MAX_EXPLANATION_WORDS:
        return ValidationResult(ok=False, reason="too_long")

    if contains_unsafe_content(cleaned):
        return ValidationResult(ok=False, reason="unsafe_content")

    if any(pattern.search(cleaned) for pattern in rules.UNKIND_OUTPUT_PATTERNS):
        return ValidationResult(ok=False, reason="unkind_language")

    if contains_personal_data(cleaned):
        return ValidationResult(ok=False, reason="personal_data")

    if any(pattern.search(cleaned) for pattern in rules.MARK_CHANGE_CLAIM_PATTERNS):
        return ValidationResult(ok=False, reason="claims_mark_change")

    if contains_prompt_injection(cleaned) or any(
        pattern.search(cleaned) for pattern in rules.INSTRUCTION_LEAK_PATTERNS
    ):
        return ValidationResult(ok=False, reason="instruction_leak")

    # Very long sentences are hard to read for 8-11 year olds.
    longest_sentence = max(len(s.split()) for s in SENTENCE_SPLIT.split(cleaned))
    if longest_sentence > rules.MAX_WORDS_PER_SENTENCE:
        return ValidationResult(ok=False, reason="sentence_too_long")

    return ValidationResult(ok=True, cleaned_text=cleaned)


def mentions_answer(text: str, accepted_answers: list[str]) -> bool:
    """
    True if the text contains one of the accepted answers as a whole word,
    so an answer of "7" is not found inside "71".
    """
    words = {normalise_answer(word.strip(".,!?:;()'\"")) for word in text.split()}
    padded_text = f" {' '.join(text.lower().split())} "

    for answer in accepted_answers:
        answer = answer.strip()
        if not answer:
            continue
        if " " in answer:
            # Multi-word answers such as "2 3/5" are looked for as a phrase.
            if f" {' '.join(answer.lower().split())}" in padded_text:
                return True
        elif normalise_answer(answer) in words:
            return True

    return False


def validate_explanation(steps: list[str], accepted_answers: list[str]) -> ValidationResult:
    """
    Check a step-by-step explanation of a wrong answer. Every step must pass
    validate_tutor_text, and the explanation must reach the official
    answer, so the AI can never teach a different "correct" answer.
    """
    if not steps:
        return ValidationResult(ok=False, reason="empty_output")

    if len(steps) > rules.MAX_EXPLANATION_STEPS:
        return ValidationResult(ok=False, reason="too_many_steps")

    cleaned_steps = []
    for step in steps:
        result = validate_tutor_text(step)
        if not result.ok:
            return result
        cleaned_steps.append(result.cleaned_text)

    full_text = " ".join(cleaned_steps)
    if len(full_text.split()) > rules.MAX_EXPLANATION_WORDS:
        return ValidationResult(ok=False, reason="too_long")

    if not mentions_answer(full_text, accepted_answers):
        return ValidationResult(ok=False, reason="does_not_match_official_answer")

    return ValidationResult(ok=True, cleaned_text="\n".join(cleaned_steps))


# --- Checking the arithmetic of generated questions -------------------------------


def parse_number(text: str) -> Fraction | None:
    """
    Read an answer such as "4,992", "7.5", "3/4" or "2 3/5" as an exact
    number. Returns None if it is not a plain number.
    """
    text = text.strip().replace("−", "-")

    try:
        # Mixed numbers are checked first, while the space is still there.
        mixed = re.fullmatch(r"(-?\d+)\s+(\d+)/(\d+)", text)
        if mixed:
            whole, numerator, denominator = (int(part) for part in mixed.groups())
            fraction = Fraction(numerator, denominator)
            return whole - fraction if whole < 0 else whole + fraction

        cleaned = normalise_answer(text)  # removes spaces and thousands commas
        if re.fullmatch(r"-?\d+(\.\d+)?|-?\d+/\d+", cleaned):
            return Fraction(cleaned)
    except (ValueError, ZeroDivisionError):
        return None
    return None


def _to_python_expression(question_text: str) -> str:
    """Turn printed maths ("5% of 860 =", "6 × 832 =") into Python syntax."""
    text = question_text.strip().rstrip("=?").strip()
    text = text.replace("−", "-").replace("–", "-")
    text = text.replace("×", "*").replace("÷", "/")
    text = text.replace("²", "**2").replace("³", "**3")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)                 # 4,992 -> 4992
    text = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*of\s*", r"(\1/100)*", text)  # 5% of -> (5/100)*
    return text


def _evaluate(node: ast.AST) -> Fraction:
    """Evaluate a tiny, safe subset of Python: numbers, + - * /, brackets, small powers."""
    if isinstance(node, ast.Expression):
        return _evaluate(node.body)

    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return Fraction(str(node.value))

    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_evaluate(node.operand)

    if isinstance(node, ast.BinOp):
        left, right = _evaluate(node.left), _evaluate(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            return left / right  # ZeroDivisionError is handled by the caller
        if isinstance(node.op, ast.Pow) and right.denominator == 1 and 0 <= right <= 3:
            return left ** int(right)

    raise ValueError("Unsupported expression")


def calculate_question(question_text: str) -> Fraction | None:
    """The exact answer to a calculation question, or None if it can't be read."""
    expression = _to_python_expression(question_text)

    if not re.fullmatch(r"[\d\s.+\-*/()]+", expression):
        return None  # letters, boxes or anything else: not a plain calculation

    try:
        return _evaluate(ast.parse(expression, mode="eval"))
    except (SyntaxError, ValueError, ZeroDivisionError, RecursionError):
        return None


def validate_generated_question(question_text: str, answer: str) -> ValidationResult:
    """
    Check a practice question written by the AI. It must be a short, safe,
    plain calculation, with numbers suitable for KS2, and the AI's answer
    must equal the answer Python calculates.
    """
    question = clean_text(question_text or "")
    answer = clean_text(answer or "")

    if not question or not answer:
        return ValidationResult(ok=False, reason="empty_output")

    if len(question) > rules.MAX_QUESTION_LENGTH:
        return ValidationResult(ok=False, reason="too_long")

    for text in (question, answer):
        if contains_unsafe_content(text) or contains_personal_data(text) or contains_prompt_injection(text):
            return ValidationResult(ok=False, reason="unsafe_content")

    numbers = [Fraction(n.replace(",", "")) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", question)]
    if any(number > rules.MAX_NUMBER_IN_QUESTION for number in numbers):
        return ValidationResult(ok=False, reason="numbers_too_large")

    expected = calculate_question(question)
    if expected is None:
        return ValidationResult(ok=False, reason="cannot_check_answer")

    if parse_number(answer) != expected:
        return ValidationResult(ok=False, reason="wrong_answer")

    return ValidationResult(ok=True, cleaned_text=question)


# Phrases where the AI states a score, e.g. "you scored 3 out of 4",
# "3/4 marks", "you got 75%", "you earned 3 marks".
SCORE_OUT_OF_PATTERNS = [
    re.compile(r"\b(\d+)\s*(?:/|out of)\s*(\d+)\s*marks?\b", re.IGNORECASE),
    # "got 2 out of 3 subtraction questions" counts questions, not marks.
    re.compile(
        r"\b(?:scored|got|earned|score of)\s+(\d+)\s*(?:/|out of)\s*(\d+)\b"
        r"(?!\s+(?:\w+\s+)?(?:questions?|sums?|problems?)\b)",
        re.IGNORECASE,
    ),
]
SCORE_MARKS_PATTERN = re.compile(r"\b(?:scored|got|earned)\s+(\d+)\s+marks?\b", re.IGNORECASE)
SCORE_PERCENT_PATTERN = re.compile(
    r"\b(?:scored|got|earned|score of|score was)\s+(\d+(?:\.\d+)?)\s*(?:%|percent)", re.IGNORECASE
)


def contradicts_official_score(
    text: str, marks_awarded: int, total_marks: int, percentage: float
) -> bool:
    """True if the text states a score that is not the official one."""
    for pattern in SCORE_OUT_OF_PATTERNS:
        for awarded, total in pattern.findall(text):
            if (int(awarded), int(total)) != (marks_awarded, total_marks):
                return True

    for awarded in SCORE_MARKS_PATTERN.findall(text):
        if int(awarded) != marks_awarded:
            return True

    for stated in SCORE_PERCENT_PATTERN.findall(text):
        if abs(float(stated) - percentage) >= 1:
            return True

    return False
