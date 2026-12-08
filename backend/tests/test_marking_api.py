"""
Database tests: answers are marked automatically when an exam is submitted
(Milestone 2, step 4).
"""

import uuid

import pytest
from sqlalchemy import select

from backend.app.database.database import SessionLocal
from backend.app.database.models import Question, StudentAnswer
from backend.tests.practice_helpers import (  # noqa: F401  (db is a fixture)
    client,
    db,
    make_paper,
    make_student,
    start_session,
)

# Question 1: 456 − 385 (1 mark), 2: 904 − 8 (1 mark), 3: 614 × 32 (2 marks)
ANSWERS = {"1": ["71"], "2": ["896"], "3": ["19648"]}


@pytest.fixture
def session_data(db) -> dict:
    student = make_student(db)
    paper = make_paper(db, accepted_answers=ANSWERS)
    session = start_session(student.id, paper.id).json()
    session["question_ids"] = {q["question_number"]: q["id"] for q in session["questions"]}
    session["paper"] = paper
    return session


def answer(session_data, number, text):
    response = client.put(
        f"/practice-sessions/{session_data['id']}/answers/{session_data['question_ids'][number]}",
        json={"answer_text": text},
    )
    assert response.status_code == 200


def submit(session_data, confirm_incomplete=False):
    response = client.post(
        f"/practice-sessions/{session_data['id']}/submit",
        json={"confirm_incomplete": confirm_incomplete},
    )
    assert response.status_code == 200, response.text


def marks_in_database(session_data) -> dict[str, int | None]:
    """Question number -> marks_awarded, read with a fresh session."""
    with SessionLocal() as fresh_db:
        rows = fresh_db.execute(
            select(Question.question_number, StudentAnswer.marks_awarded)
            .join(StudentAnswer, StudentAnswer.question_id == Question.id)
            .where(StudentAnswer.session_id == uuid.UUID(session_data["id"]))
        ).all()
        return dict(rows)


def test_all_correct(session_data):
    answer(session_data, "1", "71")
    answer(session_data, "2", "896")
    answer(session_data, "3", "19648")

    submit(session_data)

    assert marks_in_database(session_data) == {"1": 1, "2": 1, "3": 2}


def test_mixed_answers(session_data):
    answer(session_data, "1", "71")
    answer(session_data, "2", "897")       # wrong
    answer(session_data, "3", "19,648")    # correct, written with a comma

    submit(session_data)

    assert marks_in_database(session_data) == {"1": 1, "2": 0, "3": 2}


def test_unanswered_questions_score_zero(session_data):
    answer(session_data, "2", "896")

    submit(session_data, confirm_incomplete=True)

    assert marks_in_database(session_data) == {"1": 0, "2": 1, "3": 0}


def test_no_marks_before_submission(session_data):
    answer(session_data, "1", "71")

    assert marks_in_database(session_data) == {"1": None}


def test_question_without_verified_mark_scheme_is_left_for_an_admin(db, session_data):
    question = db.get(Question, uuid.UUID(session_data["question_ids"]["2"]))
    question.mark_scheme.verification_status = "pending_review"
    db.commit()

    answer(session_data, "1", "71")
    answer(session_data, "2", "896")
    answer(session_data, "3", "19648")
    submit(session_data)

    assert marks_in_database(session_data) == {"1": 1, "2": None, "3": 2}


def test_marks_cannot_change_after_submission(session_data):
    answer(session_data, "1", "70")
    submit(session_data, confirm_incomplete=True)

    response = client.put(
        f"/practice-sessions/{session_data['id']}/answers/{session_data['question_ids']['1']}",
        json={"answer_text": "71"},
    )

    assert response.status_code == 409
    assert marks_in_database(session_data)["1"] == 0
