"""
Tests for practice session results (Milestone 2, step 5).

The test paper has question 1 (1 mark, answer 71), question 2 (1 mark,
answer 896) and question 3 (2 marks, answer 19648): 4 marks in total.
"""

import uuid

import pytest

from backend.app.database.models import Question
from backend.app.services.marking import METHOD_MARK_NOTE, NO_MARK_SCHEME_NOTE
from backend.tests.practice_helpers import (  # noqa: F401  (db is a fixture)
    client,
    db,
    make_paper,
    make_student,
    start_session,
)

ANSWERS = {"1": ["71"], "2": ["896"], "3": ["19648", "19,648"]}


@pytest.fixture
def session_data(db) -> dict:
    student = make_student(db)
    paper = make_paper(db, accepted_answers=ANSWERS)
    question_2 = next(q for q in paper.questions if q.question_number == "2")
    question_2.mark_scheme.marking_guidance = ["Accept 896 only."]
    db.commit()
    session = start_session(student.id, paper.id).json()
    session["question_ids"] = {q["question_number"]: q["id"] for q in session["questions"]}
    return session


def take_exam(session_data, answers: dict[str, str]) -> dict:
    """Answer some questions, submit, and return the results."""
    for number, text in answers.items():
        client.put(
            f"/practice-sessions/{session_data['id']}/answers/{session_data['question_ids'][number]}",
            json={"answer_text": text},
        )
    response = client.post(
        f"/practice-sessions/{session_data['id']}/submit",
        json={"confirm_incomplete": True},
    )
    assert response.status_code == 200, response.text

    response = client.get(f"/practice-sessions/{session_data['id']}/results")
    assert response.status_code == 200, response.text
    return response.json()


def question(results, number) -> dict:
    return next(q for q in results["questions"] if q["question_number"] == number)


# --- Totals and percentage ----------------------------------------------------------


def test_all_correct(session_data):
    results = take_exam(session_data, {"1": "71", "2": "896", "3": "19648"})

    assert results["total_marks"] == 4
    assert results["marks_awarded"] == 4
    assert results["percentage"] == 100.0
    assert results["marking_complete"] is True
    assert results["unmarked_marks"] == 0
    assert results["correct_count"] == 3
    assert results["incorrect_count"] == 0
    assert results["unanswered_count"] == 0


def test_mixed_results(session_data):
    results = take_exam(session_data, {"1": "71", "2": "897", "3": "19,648"})

    assert results["marks_awarded"] == 3
    assert results["percentage"] == 75.0
    assert results["correct_count"] == 2
    assert results["incorrect_count"] == 1


def test_wrong_two_mark_question(session_data):
    results = take_exam(session_data, {"1": "71", "2": "896", "3": "19548"})

    assert results["marks_awarded"] == 2
    assert results["percentage"] == 50.0
    assert question(results, "3")["marks_awarded"] == 0
    assert question(results, "3")["notes"] == [METHOD_MARK_NOTE]


def test_all_wrong(session_data):
    results = take_exam(session_data, {"1": "1", "2": "2", "3": "3"})

    assert results["marks_awarded"] == 0
    assert results["percentage"] == 0.0
    assert results["incorrect_count"] == 3


def test_unanswered_questions(session_data):
    results = take_exam(session_data, {"2": "896"})

    assert results["marks_awarded"] == 1
    assert results["percentage"] == 25.0
    assert results["unanswered_count"] == 2
    assert question(results, "1")["answer_text"] is None
    assert question(results, "1")["marks_awarded"] == 0
    assert question(results, "1")["is_correct"] is False


# --- Question-level results ----------------------------------------------------------


def test_question_level_details(session_data):
    results = take_exam(session_data, {"1": "71", "2": "897", "3": "19648"})

    assert [q["question_number"] for q in results["questions"]] == ["1", "2", "3"]

    assert question(results, "2") == {
        "question_id": session_data["question_ids"]["2"],
        "question_number": "2",
        "question_text": "904 − 8 =",
        "question_type": "subtraction",
        "answer_text": "897",
        "marks_available": 1,
        "marks_awarded": 0,
        "is_correct": False,
        "accepted_answers": ["896"],
        "marking_guidance": ["Accept 896 only."],
        "notes": [],
    }
    assert question(results, "3")["marks_available"] == 2
    assert question(results, "3")["marks_awarded"] == 2
    assert question(results, "3")["accepted_answers"] == ["19648", "19,648"]


def test_rejected_question_is_not_in_results(session_data):
    results = take_exam(session_data, {"1": "71"})

    assert results["question_count"] == 3
    assert "4" not in [q["question_number"] for q in results["questions"]]


def test_session_details_in_results(session_data):
    results = take_exam(session_data, {"1": "71"})

    assert results["session_id"] == session_data["id"]
    assert results["paper_title"] == session_data["paper_title"]
    assert results["mode"] == "untimed"
    assert results["completed_at"] is not None


# --- Questions that could not be marked ---------------------------------------------


def test_unmarked_question_is_reported_not_hidden(db, session_data):
    unverified = db.get(Question, uuid.UUID(session_data["question_ids"]["2"]))
    unverified.mark_scheme.verification_status = "pending_review"
    db.commit()

    results = take_exam(session_data, {"1": "71", "2": "896", "3": "19648"})

    # Total still counts the unmarked question; it is not silently dropped.
    assert results["total_marks"] == 4
    assert results["marks_awarded"] == 3
    assert results["percentage"] == 75.0
    assert results["marking_complete"] is False
    assert results["unmarked_marks"] == 1
    assert question(results, "2")["marks_awarded"] is None
    assert question(results, "2")["is_correct"] is None
    assert question(results, "2")["notes"] == [NO_MARK_SCHEME_NOTE]
    # An unverified answer key is never shown to students.
    assert question(results, "2")["accepted_answers"] == []


# --- Stability -----------------------------------------------------------------------------


def test_results_do_not_change_when_mark_scheme_is_edited_later(db, session_data):
    before = take_exam(session_data, {"1": "71", "2": "896", "3": "19648"})

    edited = db.get(Question, uuid.UUID(session_data["question_ids"]["1"]))
    edited.mark_scheme.accepted_answers = ["70"]
    db.commit()

    after = client.get(f"/practice-sessions/{session_data['id']}/results").json()

    assert after["marks_awarded"] == before["marks_awarded"] == 4
    assert question(after, "1")["marks_awarded"] == 1


def test_results_are_the_same_each_time(session_data):
    first = take_exam(session_data, {"1": "71", "2": "8"})

    second = client.get(f"/practice-sessions/{session_data['id']}/results").json()

    assert first == second


# --- Not available yet / missing records ------------------------------------------------


def test_no_results_before_submission(session_data):
    response = client.get(f"/practice-sessions/{session_data['id']}/results")

    assert response.status_code == 409
    assert "submitted" in response.json()["detail"]


def test_results_for_unknown_session(db):
    response = client.get(f"/practice-sessions/{uuid.uuid4()}/results")

    assert response.status_code == 404


def test_results_invalid_session_id(db):
    assert client.get("/practice-sessions/not-a-uuid/results").status_code == 422
