"""
Tests for submitting an exam and locking the session (Milestone 2, step 3).
"""

import uuid
from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from backend.app.database.database import SessionLocal
from backend.app.database.models import PracticeSession, StudentAnswer
from backend.tests.practice_helpers import (  # noqa: F401  (db is a fixture)
    client,
    db,
    make_paper,
    make_student,
    start_session,
)


@pytest.fixture
def session_data(db) -> dict:
    """An untimed session on a published paper with questions 1-3."""
    student, paper = make_student(db), make_paper(db)
    session = start_session(student.id, paper.id).json()
    session["question_ids"] = {q["question_number"]: q["id"] for q in session["questions"]}
    session["student"], session["paper"] = student, paper
    return session


def save(session_id, question_id, answer_text):
    return client.put(
        f"/practice-sessions/{session_id}/answers/{question_id}",
        json={"answer_text": answer_text},
    )


def submit(session_id, body=None):
    return client.post(f"/practice-sessions/{session_id}/submit", json=body)


def answer_all(session_data):
    for number, answer in {"1": "71", "2": "896", "3": "19648"}.items():
        save(session_data["id"], session_data["question_ids"][number], answer)


def load_from_database(session_id):
    """The session and its answers, read with a fresh database session."""
    with SessionLocal() as fresh_db:
        session = fresh_db.get(PracticeSession, uuid.UUID(session_id))
        answers = fresh_db.scalars(
            select(StudentAnswer).where(StudentAnswer.session_id == session.id)
        ).all()
        return session, answers


def make_expired_timed_session(db) -> dict:
    student, paper = make_student(db), make_paper(db)
    session = start_session(student.id, paper.id, mode="timed", time_limit_minutes=30).json()
    saved_session = db.get(PracticeSession, uuid.UUID(session["id"]))
    saved_session.started_at = saved_session.started_at - timedelta(minutes=31)
    db.commit()
    return session


# --- Successful submission ---------------------------------------------------------


def test_submit_fully_answered_exam(session_data):
    answer_all(session_data)

    response = submit(session_data["id"])

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "completed"
    assert result["question_count"] == 3
    assert result["answered_count"] == 3
    assert result["unanswered_question_numbers"] == []
    assert result["submitted_after_time_limit"] is False

    session, answers = load_from_database(session_data["id"])
    assert session.status == "completed"
    assert session.completed_at == datetime.fromisoformat(result["completed_at"])
    assert len(answers) == 3
    assert all(answer.submitted_at == session.completed_at for answer in answers)
    # Answers are marked on submission. The test paper only accepts
    # "secret-answer", so these all score 0 (see test_marking_api.py).
    assert all(answer.marks_awarded == 0 for answer in answers)


def test_session_shows_as_completed(session_data):
    answer_all(session_data)
    submit(session_data["id"])

    session = client.get(f"/practice-sessions/{session_data['id']}").json()
    sheet = client.get(f"/practice-sessions/{session_data['id']}/answers").json()

    assert session["status"] == "completed"
    assert session["completed_at"] is not None
    assert sheet["status"] == "completed"
    assert sheet["answered_count"] == 3


# --- Incomplete submissions ---------------------------------------------------------


def test_incomplete_exam_needs_confirmation(session_data):
    save(session_data["id"], session_data["question_ids"]["2"], "896")

    response = submit(session_data["id"])

    assert response.status_code == 409
    assert "1, 3" in response.json()["detail"]

    # Nothing was locked or stamped.
    session, answers = load_from_database(session_data["id"])
    assert session.status == "in_progress"
    assert session.completed_at is None
    assert [answer.submitted_at for answer in answers] == [None]


def test_confirm_incomplete_false_is_the_same_as_no_confirmation(session_data):
    response = submit(session_data["id"], {"confirm_incomplete": False})

    assert response.status_code == 409


def test_submit_incomplete_exam_when_confirmed(session_data):
    save(session_data["id"], session_data["question_ids"]["2"], "896")

    response = submit(session_data["id"], {"confirm_incomplete": True})

    assert response.status_code == 200
    assert response.json()["answered_count"] == 1
    assert response.json()["unanswered_question_numbers"] == ["1", "3"]

    # Unanswered questions get blank answer records, so the whole paper
    # can be marked.
    session, answers = load_from_database(session_data["id"])
    assert session.status == "completed"
    texts = sorted((answer.answer_text or "") for answer in answers)
    assert texts == ["", "", "896"]
    assert all(answer.submitted_at is not None for answer in answers)


def test_submit_with_no_answers_when_confirmed(session_data):
    response = submit(session_data["id"], {"confirm_incomplete": True})

    assert response.status_code == 200
    assert response.json()["answered_count"] == 0
    assert len(load_from_database(session_data["id"])[1]) == 3


def test_cleared_answer_counts_as_unanswered(session_data):
    answer_all(session_data)
    save(session_data["id"], session_data["question_ids"]["3"], "")

    response = submit(session_data["id"])

    assert response.status_code == 409
    assert "3" in response.json()["detail"]


# --- Locking after submission ---------------------------------------------------------


def test_cannot_submit_twice(session_data):
    answer_all(session_data)
    first = submit(session_data["id"]).json()

    response = submit(session_data["id"], {"confirm_incomplete": True})

    assert response.status_code == 409
    assert "already been submitted" in response.json()["detail"]
    session, _ = load_from_database(session_data["id"])
    assert session.completed_at == datetime.fromisoformat(first["completed_at"])


def test_answers_locked_after_submission(session_data):
    answer_all(session_data)
    submit(session_data["id"])

    change = save(session_data["id"], session_data["question_ids"]["1"], "70")

    assert change.status_code == 409
    sheet = client.get(f"/practice-sessions/{session_data['id']}/answers").json()
    assert sheet["answers"][0]["answer_text"] == "71"


def test_new_session_can_start_after_submission(session_data):
    answer_all(session_data)
    submit(session_data["id"])

    response = start_session(session_data["student"].id, session_data["paper"].id)

    assert response.status_code == 201
    assert response.json()["status"] == "in_progress"


# --- Timed sessions ---------------------------------------------------------------------


def test_timed_session_within_limit_still_needs_confirmation(db):
    student, paper = make_student(db), make_paper(db)
    session = start_session(student.id, paper.id, mode="timed", time_limit_minutes=30).json()

    response = submit(session["id"])

    assert response.status_code == 409


def test_timed_session_after_limit_submits_without_confirmation(db):
    session = make_expired_timed_session(db)

    response = submit(session["id"])

    assert response.status_code == 200
    assert response.json()["submitted_after_time_limit"] is True
    assert response.json()["status"] == "completed"


# --- Invalid input and missing records ----------------------------------------------------


def test_unknown_session(db):
    response = submit(uuid.uuid4(), {"confirm_incomplete": True})

    assert response.status_code == 404


def test_invalid_session_id(db):
    assert submit("not-a-uuid").status_code == 422


def test_invalid_confirmation_value(session_data):
    response = submit(session_data["id"], {"confirm_incomplete": "maybe"})

    assert response.status_code == 422
