"""
Calculated answer suggestions for arithmetic questions.

Typing every answer key by hand is slow and easy to get wrong. For
arithmetic questions Python can work the answer out exactly from the
question text, so the admin screen can pre-fill the answer keys.

These are SUGGESTIONS, never official answers:
- No AI is used. The text is read with a small, strict parser and worked
  out with exact fractions (no rounding).
- Nothing is saved here. An administrator compares each suggestion with
  the official mark scheme, adds any other accepted forms, and saves it.
  Saved answer keys are "pending review" until they are verified, like
  any other answer key.
- Anything the parser does not fully understand gets no suggestion, with
  the reason, so nothing is ever half-read.

Supported, as written in KS2 arithmetic papers:
  456 − 385 =        6 × 832 =        4,104 ÷ 9 =       47.65 + 51.783 =
  2/5 × 5/6 =        3 1/3 × 12 =     5% of 860 =       1/3 of 210 =
  (5² + 3) − 12 ÷ 4 =                 614 × 32          884 ÷ 17
  326 + [ ] = 380    72 ÷ [ ] = 9     [ ] × 233 = 0     (one missing number)
"""

import re
from decimal import Decimal, localcontext
from fractions import Fraction

from backend.app.database.models import Paper, Question
from backend.app.services import marking
from backend.app.services.question_extractor import UNKNOWN_SYMBOL

MISSING = "[ ]"

TOKEN_PATTERN = re.compile(
    r"""
    (?P<mixed>\d+\s+\d+/\d+)                              # 3 1/3
    |(?P<fraction>\d+/\d+)                                # 2/5
    |(?P<number>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)  # 4,104  47.65
    |(?P<power>[²³])
    |(?P<missing>\[\s*\])
    |(?P<of>\bof\b)
    |(?P<symbol>[-−+×÷()%=])
    |(?P<space>\s+)
    """,
    re.VERBOSE | re.IGNORECASE,
)

OPERATOR_NAMES = {"+": "+", "-": "-", "−": "-", "×": "*", "÷": "/", "of": "*"}


class CannotCalculate(Exception):
    """The question text is not a calculation this module can work out."""


# --- Reading the text ------------------------------------------------------

def _tokenise(text: str) -> tuple[list[tuple[str, object]], set[str]]:
    """Split the text into tokens, and note how its numbers are written."""
    tokens = []
    styles = set()
    position = 0

    while position < len(text):
        match = TOKEN_PATTERN.match(text, position)
        if match is None:
            raise CannotCalculate(f'"{text[position:].strip()}" is not part of a calculation.')
        position = match.end()
        kind = match.lastgroup
        value = match.group()

        if kind == "space":
            continue
        if kind == "mixed":
            whole, fraction = value.split()
            numerator, denominator = fraction.split("/")
            tokens.append(("num", int(whole) + _fraction(numerator, denominator)))
            styles.add("fraction")
        elif kind == "fraction":
            numerator, denominator = value.split("/")
            tokens.append(("num", _fraction(numerator, denominator)))
            styles.add("fraction")
        elif kind == "number":
            number = value.replace(",", "")
            tokens.append(("num", Fraction(Decimal(number))))
            if "." in number:
                styles.add("decimal")
        elif kind == "power":
            tokens.append(("pow", 2 if value == "²" else 3))
        elif kind == "missing":
            tokens.append(("x", None))
        elif kind == "of":
            tokens.append(("op", "*"))
        elif value == "%":
            tokens.append(("%", None))
            styles.add("percent")
        elif value in "()":
            tokens.append((value, None))
        elif value == "=":
            tokens.append(("=", None))
        else:
            tokens.append(("op", OPERATOR_NAMES[value]))

    return tokens, styles


def _fraction(numerator: str, denominator: str) -> Fraction:
    if int(denominator) == 0:
        raise CannotCalculate("A fraction has 0 as its denominator.")
    return Fraction(int(numerator), int(denominator))


class _Parser:
    """
    Usual order of operations: brackets, powers, then × and ÷ (and "of"),
    then + and −, each from left to right.

    Nodes: ("num", Fraction), ("x",), ("pow", node, n) or (op, left, right).
    """

    def __init__(self, tokens):
        self.tokens = tokens
        self.position = 0

    def peek(self):
        return self.tokens[self.position] if self.position < len(self.tokens) else (None, None)

    def take(self):
        token = self.peek()
        self.position += 1
        return token

    def expression(self):
        node = self.term()
        while self.peek() in (("op", "+"), ("op", "-")):
            node = (self.take()[1], node, self.term())
        return node

    def term(self):
        node = self.factor()
        while self.peek() in (("op", "*"), ("op", "/")):
            node = (self.take()[1], node, self.factor())
        return node

    def factor(self):
        kind, value = self.take()
        if kind == "num":
            node = ("num", value)
        elif kind == "x":
            node = ("x",)
        elif kind == "(":
            node = self.expression()
            if self.take()[0] != ")":
                raise CannotCalculate("A bracket is not closed.")
        else:
            raise CannotCalculate("The calculation is incomplete.")

        while self.peek()[0] in ("pow", "%"):
            kind, value = self.take()
            node = ("pow", node, value) if kind == "pow" else ("/", node, ("num", Fraction(100)))
        return node


def _parse(tokens) -> object:
    parser = _Parser(tokens)
    node = parser.expression()
    if parser.position != len(tokens):
        raise CannotCalculate("The calculation could not be read completely.")
    return node


# --- Working it out ----------------------------------------------------------

def _has_missing(node) -> bool:
    if node[0] == "x":
        return True
    if node[0] == "num":
        return False
    return any(_has_missing(child) for child in node[1:] if isinstance(child, tuple))


def _evaluate(node) -> Fraction:
    kind = node[0]
    if kind == "num":
        return node[1]
    if kind == "pow":
        return _evaluate(node[1]) ** node[2]
    left, right = _evaluate(node[1]), _evaluate(node[2])
    if kind == "+":
        return left + right
    if kind == "-":
        return left - right
    if kind == "*":
        return left * right
    if right == 0:
        raise CannotCalculate("The calculation divides by 0.")
    return left / right


def _solve(node, target: Fraction) -> Fraction:
    """The missing number that makes `node` equal `target` (it appears once)."""
    kind = node[0]
    if kind == "x":
        return target
    if kind == "pow":
        raise CannotCalculate("A missing number inside a power is not supported.")

    left, right = node[1], node[2]
    if _has_missing(left):
        known = _evaluate(right)
        if kind == "+":
            return _solve(left, target - known)
        if kind == "-":
            return _solve(left, target + known)
        if kind == "*":
            if known == 0:
                raise CannotCalculate("Any number would fit the missing box.")
            return _solve(left, target / known)
        return _solve(left, target * known)

    known = _evaluate(left)
    if kind == "+":
        return _solve(right, target - known)
    if kind == "-":
        return _solve(right, known - target)
    if kind == "*":
        if known == 0:
            raise CannotCalculate("Any number would fit the missing box.")
        return _solve(right, target / known)
    if target == 0:
        raise CannotCalculate("No number fits the missing box.")
    return _solve(right, known / target)


def _count_missing(tokens) -> int:
    return sum(1 for kind, _ in tokens if kind == "x")


# --- Writing the answer --------------------------------------------------------

def _as_decimal(value: Fraction) -> str | None:
    """1/4 -> "0.25"; None when the decimal would never end (1/3)."""
    denominator = value.denominator
    for factor in (2, 5):
        while denominator % factor == 0:
            denominator //= factor
    if denominator != 1:
        return None
    with localcontext() as context:
        context.prec = 60
        decimal = Decimal(value.numerator) / Decimal(value.denominator)
    return format(decimal.normalize(), "f")


def _as_fractions(value: Fraction) -> list[str]:
    """13/12 -> ["1 1/12", "13/12"]; 2/9 -> ["2/9"] (always simplest form)."""
    improper = f"{value.numerator}/{value.denominator}"
    if abs(value) < 1:
        return [improper]
    whole = int(value)  # rounds towards 0, so the remainder keeps the sign
    remainder = abs(value - whole)
    return [f"{whole} {remainder.numerator}/{remainder.denominator}", improper]


def _answer_forms(value: Fraction, styles: set[str], whole_number_division: tuple | None) -> list[str]:
    """The ways a pupil is expected to write the answer, most usual first."""
    if value.denominator == 1:
        return [str(value.numerator)]

    decimal = _as_decimal(value)
    if "fraction" in styles:
        return _as_fractions(value)
    if "decimal" in styles or "percent" in styles:
        return [decimal] if decimal else _as_fractions(value)

    # Whole numbers that do not divide exactly, e.g. 10 ÷ 4.
    forms = []
    if whole_number_division:
        dividend, divisor = whole_number_division
        forms.append(f"{dividend // divisor} r {dividend % divisor}")
    forms.extend(_as_fractions(value))
    if decimal:
        forms.append(decimal)
    return forms


def _whole_number_division(node) -> tuple[int, int] | None:
    """(884, 17) for a question that is just "884 ÷ 17"."""
    if (
        node[0] == "/"
        and node[1][0] == "num"
        and node[2][0] == "num"
        and node[1][1].denominator == 1
        and node[2][1].denominator == 1
        and node[1][1] >= 0
        and node[2][1] > 0
    ):
        return int(node[1][1]), int(node[2][1])
    return None


def calculate_answer(question_text: str) -> list[str]:
    """
    The answer to an arithmetic question, in the forms a pupil may write it.
    Raises CannotCalculate (with the reason) for anything else.
    """
    if UNKNOWN_SYMBOL in question_text:
        raise CannotCalculate(f"Replace the {UNKNOWN_SYMBOL} in the question first.")

    tokens, styles = _tokenise(question_text.strip())
    if not tokens:
        raise CannotCalculate("The question has no calculation.")

    equals = [index for index, (kind, _) in enumerate(tokens) if kind == "="]
    missing = _count_missing(tokens)

    if missing == 0:
        # "456 − 385 =" or "614 × 32" (long multiplication has no "=").
        if equals and equals != [len(tokens) - 1]:
            raise CannotCalculate("Only one calculation, ending with \"=\", can be worked out.")
        node = _parse(tokens[: equals[0]] if equals else tokens)
        return _answer_forms(_evaluate(node), styles, _whole_number_division(node))

    if missing > 1 or len(equals) != 1:
        raise CannotCalculate("Only questions with one missing number and one \"=\" can be worked out.")

    left = _parse(tokens[: equals[0]])
    right = _parse(tokens[equals[0] + 1 :])
    if _has_missing(right):
        left, right = right, left
    return _answer_forms(_solve(left, _evaluate(right)), styles, None)


# --- For the admin screen --------------------------------------------------------

def suggest_answer_keys(paper: Paper) -> list[dict]:
    """
    A calculated answer for every question that is not rejected, or the
    reason there is none. Also says whether a saved answer key would accept
    the calculated answer, to catch typing mistakes in saved keys.
    """
    suggestions = []
    for question in sorted(paper.questions, key=lambda q: q.order_index):
        if question.verification_status == "rejected":
            continue
        suggestions.append(_suggest(question))
    return suggestions


def _suggest(question: Question) -> dict:
    suggestion = {
        "question_id": question.id,
        "question_number": question.question_number,
        "accepted_answers": [],
        "reason": None,
        "saved_key_accepts_calculated": None,
    }
    try:
        suggestion["accepted_answers"] = calculate_answer(question.question_text)
    except (CannotCalculate, ArithmeticError) as exc:
        suggestion["reason"] = str(exc) or "The calculation could not be worked out."
        return suggestion

    if question.mark_scheme is not None:
        suggestion["saved_key_accepts_calculated"] = marking.is_accepted(
            suggestion["accepted_answers"][0], question.mark_scheme.accepted_answers
        )
    return suggestion
