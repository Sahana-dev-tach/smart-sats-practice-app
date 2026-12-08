"""
Tests for saving answers during a practice session (Milestone 2, step 2).
"""

import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from backend.app.database.database import SessionLocal
from backend.app.database.models import PracticeSession, Student, StudentAnswer
from backend.tests.practice_helpers import (  # noqa: F401  (db is a fixture)
    TEST_STUDENT_NAME,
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
    session["paper"] = paper
    return session


def save(session_id, question_id, body):
    return client.put(f"/practice-sessions/{session_id}/answers/{question_id}", json=body)


def saved_answers(session_id) -> list[StudentAnswer]:
    """Read the answers straight from PostgreSQL with a fresh session."""
    with SessionLocal() as fresh_db:
        return fresh_db.scalars(
            select(StudentAnswer).where(StudentAnswer.session_id == uuid.UUID(session_id))
        ).all()


def complete_session(db, session_id) -> None:
    session = db.get(PracticeSession, uuid.UUID(session_id))
    session.status = "completed"
    db.commit()


# --- Saving and updating answers -----------------------------------------------


def test_save_answer(session_data):
    question_id = session_data["question_ids"]["1"]

    response = save(session_data["id"], question_id, {"answer_text": "71"})

    assert response.status_code == 200
    assert response.json() == {
        "question_id": question_id,
        "question_number": "1",
        "answer_text": "71",
    }

    answers = saved_answers(session_data["id"])
    assert len(answers) == 1
    assert answers[0].answer_text == "71"
    assert answers[0].marks_awarded is None
    assert answers[0].submitted_at is None


def test_update_answer_keeps_one_record(session_data):
    question_id = session_data["question_ids"]["1"]

    save(session_data["id"], question_id, {"answer_text": "70"})
    response = save(session_data["id"], question_id, {"answer_text": "71"})

    assert response.status_code == 200
    answers = saved_answers(session_data["id"])
    assert len(answers) == 1
    assert answers[0].answer_text == "71"


def test_answer_is_trimmed(session_data):
    response = save(session_data["id"], session_data["question_ids"]["1"], {"answer_text": "  71 "})

    assert response.json()["answer_text"] == "71"


@pytest.mark.parametrize("cleared", [{"answer_text": ""}, {"answer_text": "   "}, {"answer_text": None}])
def test_clearing_an_answer(session_data, cleared):
    question_id = session_data["question_ids"]["1"]
    save(session_data["id"], question_id, {"answer_text": "71"})

    response = save(session_data["id"], question_id, cleared)

    assert response.status_code == 200
    assert response.json()["answer_text"] is None
    assert saved_answers(session_data["id"])[0].answer_text is None


def test_student_cannot_set_marks(session_data):
    save(
        session_data["id"],
        session_data["question_ids"]["1"],
        {"answer_text": "5", "marks_awarded": 1},
    )

    assert saved_answers(session_data["id"])[0].marks_awarded is None


def test_answers_are_kept_per_session(db, session_data):
    other_student = make_student(db)
    other_session = start_session(other_student.id, session_data["paper"].id).json()
    question_id = session_data["question_ids"]["1"]

    save(session_data["id"], question_id, {"answer_text": "71"})
    save(other_session["id"], question_id, {"answer_text": "99"})

    assert saved_answers(session_data["id"])[0].answer_text == "71"
    assert saved_answers(other_session["id"])[0].answer_text == "99"


# --- Invalid input --------------------------------------------------------------


def test_answer_too_long(session_data):
    response = save(session_data["id"], session_data["question_ids"]["1"], {"answer_text": "1" * 201})

    assert response.status_code == 422


def test_answer_must_be_text(session_data):
    response = save(session_data["id"], session_data["question_ids"]["1"], {"answer_text": 71})

    assert response.status_code == 422


def test_invalid_ids(session_data):
    response = save("not-a-uuid", "also-not", {"answer_text": "71"})

    assert response.status_code == 422


# --- Missing records ---------------------------------------------------------------


def test_unknown_session(session_data):
    response = save(uuid.uuid4(), session_data["question_ids"]["1"], {"answer_text": "71"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Practice session not found."


def test_unknown_question(session_data):
    response = save(session_data["id"], uuid.uuid4(), {"answer_text": "71"})

    assert response.status_code == 404
    assert response.json()["detail"] == "Question is not part of this practice session."


def test_question_from_another_paper(db, session_data):
    other_paper = make_paper(db)
    other_question = next(q for q in other_paper.questions if q.question_number == "1")

    response = save(session_data["id"], other_question.id, {"answer_text": "71"})

    assert response.status_code == 404
    assert saved_answers(session_data["id"]) == []


def test_rejected_question_cannot_be_answered(session_data):
    rejected = next(q for q in session_data["paper"].questions if q.question_number == "4")

    response = save(session_data["id"], rejected.id, {"answer_text": "71"})

    assert response.status_code == 404


# --- Locking ---------------------------------------------------------------------------


def test_answers_cannot_change_after_submission(db, session_data):
    question_id = session_data["question_ids"]["1"]
    save(session_data["id"], question_id, {"answer_text": "71"})
    complete_session(db, session_data["id"])

    response = save(session_data["id"], question_id, {"answer_text": "72"})

    assert response.status_code == 409
    assert "submitted" in response.json()["detail"]
    assert saved_answers(session_data["id"])[0].answer_text == "71"


def test_new_answers_cannot_be_added_after_submission(db, session_data):
    complete_session(db, session_data["id"])

    response = save(session_data["id"], session_data["question_ids"]["2"], {"answer_text": "896"})

    assert response.status_code == 409
    assert saved_answers(session_data["id"]) == []


def test_timed_session_within_time_limit(db):
    student, paper = make_student(db), make_paper(db)
    session = start_session(student.id, paper.id, mode="timed", time_limit_minutes=30).json()

    response = save(session["id"], session["questions"][0]["id"], {"answer_text": "71"})

    assert response.status_code == 200


def test_timed_session_after_time_limit(db):
    student, paper = make_student(db), make_paper(db)
    session = start_session(student.id, paper.id, mode="timed", time_limit_minutes=30).json()

    # Pretend the session started 31 minutes ago.
    saved_session = db.get(PracticeSession, uuid.UUID(session["id"]))
    saved_session.started_at = saved_session.started_at - timedelta(minutes=31)
    db.commit()

    response = save(session["id"], session["questions"][0]["id"], {"answer_text": "71"})

    assert response.status_code == 409
    assert "Time is up" in response.json()["detail"]
    assert saved_answers(session["id"]) == []


# --- Answer sheet --------------------------------------------------------------------


def test_answer_sheet_lists_every_question(session_data):
    save(session_data["id"], session_data["question_ids"]["2"], {"answer_text": "896"})

    response = client.get(f"/practice-sessions/{session_data['id']}/answers")

    assert response.status_code == 200
    sheet = response.json()
    assert sheet["status"] == "in_progress"
    assert sheet["question_count"] == 3
    assert sheet["answered_count"] == 1
    assert [(a["question_number"], a["answer_text"]) for a in sheet["answers"]] == [
        ("1", None),
        ("2", "896"),
        ("3", None),
    ]


def test_answer_sheet_is_readable_after_submission(db, session_data):
    save(session_data["id"], session_data["question_ids"]["1"], {"answer_text": "71"})
    complete_session(db, session_data["id"])

    sheet = client.get(f"/practice-sessions/{session_data['id']}/answers").json()

    assert sheet["status"] == "completed"
    assert sheet["answers"][0]["answer_text"] == "71"


def test_answer_sheet_unknown_session(db):
    response = client.get(f"/practice-sessions/{uuid.uuid4()}/answers")

    assert response.status_code == 404


def test_answers_are_removed_with_the_student(db, session_data):
    """Cleanup check: deleting a student removes sessions and answers."""
    save(session_data["id"], session_data["question_ids"]["1"], {"answer_text": "71"})

    db.query(Student).filter(Student.name == TEST_STUDENT_NAME).delete(synchronize_session=False)
    db.commit()

    assert saved_answers(session_data["id"]) == []
