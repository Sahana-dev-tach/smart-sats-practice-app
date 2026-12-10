"""
Add a small, published sample maths paper so the app can be tried out.

Usage:
    uv run python -m scripts.seed_sample_data

The questions are original KS2-style arithmetic questions written for this
project (not copied from an official paper). Every answer is worked out by
Python below, never typed by hand, so the mark scheme cannot contain a
typing mistake.

Running the script again does nothing if the sample paper already exists.
It never changes any other paper, question or mark scheme.
"""

from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.database.database import SessionLocal, engine
from backend.app.database.models import MarkScheme, Paper, Question, Topic

SAMPLE_PAPER_TITLE = "Sample Arithmetic Paper (Smart SATs Practice)"

F = Fraction  # short name used in the question list below

# Each question: (text, answer, marks, question type, topic, show method,
#                 extra accepted answers).
# Answers are Python values: whole numbers, Decimals or Fractions.
# Divisions use exact Fractions, so a sum that does not divide exactly
# would show up as a fraction instead of being silently rounded.
SAMPLE_QUESTIONS = [
    ("347 + 568 =", 347 + 568, 1, "addition", "Addition", False, []),
    ("1,000 − 463 =", 1000 - 463, 1, "subtraction", "Subtraction", False, []),
    ("6,205 − 1,378 =", 6205 - 1378, 1, "subtraction", "Subtraction", False, []),
    ("48 × 7 =", 48 * 7, 1, "multiplication", "Multiplication", False, []),
    ("15 × 100 =", 15 * 100, 1, "multiplication", "Multiplication", False, []),
    ("936 ÷ 4 =", F(936, 4), 1, "division", "Division", False, []),
    ("4,500 ÷ 100 =", F(4500, 100), 1, "division", "Division", False, []),
    ("3.6 + 2.75 =", Decimal("3.6") + Decimal("2.75"), 1, "decimals", "Decimals", False, []),
    ("10 − 4.38 =", Decimal("10") - Decimal("4.38"), 1, "decimals", "Decimals", False, []),
    ("25% of 360 =", F(25, 100) * 360, 1, "percentages", "Percentages", False, []),
    ("2/5 + 1/5 =", F(2, 5) + F(1, 5), 1, "fractions", "Fractions", False, []),
    ("3/4 − 1/8 =", F(3, 4) - F(1, 8), 1, "fractions", "Fractions", False, ["10/16"]),
    ("1/3 of 210 =", F(1, 3) * 210, 1, "fractions", "Fractions", False, []),
    ("236 × 24", 236 * 24, 2, "long_multiplication", "Multiplication", True, []),
    ("864 ÷ 32", F(864, 32), 2, "long_division", "Division", True, []),
]


def answer_as_text(answer) -> str:
    """Write a Python answer the way a pupil would: 915, 6.35 or 3/5."""
    if isinstance(answer, Fraction):
        if answer.denominator == 1:
            return str(answer.numerator)
        return f"{answer.numerator}/{answer.denominator}"
    return str(answer)


def get_or_create_topic(db: Session, name: str) -> Topic:
    topic = db.scalars(
        select(Topic).where(func.lower(Topic.name) == name.lower(), Topic.subject == "Maths")
    ).first()
    if topic is None:
        topic = Topic(name=name, subject="Maths")
        db.add(topic)
    return topic


def build_sample_paper(db: Session) -> Paper:
    """The published sample paper with verified mark schemes (not yet saved)."""
    now = datetime.now(timezone.utc)
    topics = {}  # one Topic per name, shared by all its questions

    paper = Paper(
        title=SAMPLE_PAPER_TITLE,
        subject="Maths",
        year=2026,
        paper_number=1,
        source_name="Smart SATs Practice sample data",
        licence="Original sample questions written for this project",
        attribution="Sample questions for trying out the app. Not an official STA paper.",
        file_path="sample-data/no-pdf",
        verification_status="published",
    )

    for number, (text, answer, marks, question_type, topic_name, show_method, extra) in enumerate(
        SAMPLE_QUESTIONS, start=1
    ):
        question = Question(
            question_number=str(number),
            question_text=text,
            question_type=question_type,
            marks=marks,
            page_number=1,
            order_index=number,
            show_your_method=show_method,
            verification_status="published",
            verified_at=now,
            published_at=now,
        )
        if topic_name not in topics:
            topics[topic_name] = get_or_create_topic(db, topic_name)
        question.topics = [topics[topic_name]]
        question.mark_scheme = MarkScheme(
            accepted_answers=[answer_as_text(answer), *extra],
            marking_guidance=[],
            verification_status="verified",
            verified_at=now,
        )
        paper.questions.append(question)

    return paper


def seed_sample_data(db: Session) -> bool:
    """Add the sample paper. Returns False if it was already there."""
    existing = db.scalars(select(Paper).where(Paper.title == SAMPLE_PAPER_TITLE)).first()
    if existing is not None:
        return False

    db.add(build_sample_paper(db))
    db.commit()
    return True


if __name__ == "__main__":
    engine.echo = False  # keep the output short

    with SessionLocal() as session:
        if seed_sample_data(session):
            print(f"Added '{SAMPLE_PAPER_TITLE}' with {len(SAMPLE_QUESTIONS)} published questions.")
        else:
            print(f"'{SAMPLE_PAPER_TITLE}' already exists. Nothing was changed.")
