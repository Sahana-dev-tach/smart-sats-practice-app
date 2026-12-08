"""
Shared setup for practice session tests: a test student, a published paper
created directly in PostgreSQL, and a helper to start a session.

Use the `db` fixture by importing it into the test module:
    from backend.tests.practice_helpers import db  # noqa: F401
"""

import pytest
from fastapi.testclient import TestClient

from backend.app.database.database import SessionLocal, get_db
from backend.app.database.models import MarkScheme, Paper, Question, Student
from backend.app.main import app

client = TestClient(app)

TEST_PAPER_TITLE = "Practice Session Test Paper"
TEST_STUDENT_NAME = "Practice Session Test Student"


@pytest.fixture
def db():
    session = SessionLocal()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db

    yield session

    session.rollback()
    # Deleting students removes their practice sessions (ON DELETE CASCADE);
    # papers can only be deleted once no session refers to them.
    session.query(Student).filter(Student.name == TEST_STUDENT_NAME).delete(
        synchronize_session=False
    )
    session.query(Paper).filter(Paper.title == TEST_PAPER_TITLE).delete(
        synchronize_session=False
    )
    session.commit()
    session.close()
    app.dependency_overrides.pop(get_db, None)


def make_student(db) -> Student:
    student = Student(name=TEST_STUDENT_NAME, year_group=6)
    db.add(student)
    db.commit()
    return student


def make_paper(
    db,
    published: bool = True,
    question_status: str = "published",
    accepted_answers: dict[str, list[str]] | None = None,
) -> Paper:
    """
    A paper with questions 1-3 (published) and question 4 (rejected).
    Questions are added out of order to check the session sorts them.
    accepted_answers maps question numbers to their accepted answers;
    by default every question only accepts "secret-answer".
    """
    paper = Paper(
        title=TEST_PAPER_TITLE,
        subject="Maths",
        year=2025,
        paper_number=1,
        file_path="data/uploads/test.pdf",
        verification_status="published" if published else "pending_review",
    )
    questions = [
        Question(question_number="2", question_text="904 − 8 =", marks=1, order_index=2,
                 question_type="subtraction", verification_status=question_status),
        Question(question_number="1", question_text="456 − 385 =", marks=1, order_index=1,
                 question_type="subtraction", verification_status=question_status),
        Question(question_number="3", question_text="614 × 32", marks=2, order_index=3,
                 question_type="long_multiplication", show_your_method=True,
                 verification_status=question_status),
        Question(question_number="4", question_text="Turn over", marks=1, order_index=4,
                 verification_status="rejected"),
    ]
    for question in questions:
        answers = (accepted_answers or {}).get(question.question_number, ["secret-answer"])
        question.mark_scheme = MarkScheme(
            accepted_answers=answers,
            marking_guidance=[],
            verification_status="verified",
        )
    paper.questions = questions
    db.add(paper)
    db.commit()
    return paper


def start_session(student_id, paper_id, mode="untimed", time_limit_minutes=None):
    body = {"student_id": str(student_id), "paper_id": str(paper_id), "mode": mode}
    if time_limit_minutes is not None:
        body["time_limit_minutes"] = time_limit_minutes
    return client.post("/practice-sessions", json=body)
