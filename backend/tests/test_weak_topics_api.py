"""
Tests for topic tagging and weak-topic tracking (Milestone 2, step 6).

Test paper: question 1 (1 mark, answer 71), question 2 (1 mark, answer 896),
question 3 (2 marks, answer 19648). Topics are created and attached through
the API:
    Subtraction    -> questions 1 and 2
    Place value    -> question 1
    Multiplication -> question 3
"""

import uuid

import pytest

from backend.app.database.models import Question, Topic
from backend.app.services.weak_topics import needs_improvement
from backend.tests.practice_helpers import (  # noqa: F401  (db is a fixture)
    client,
    db,
    make_paper,
    make_student,
    start_session,
)

ANSWERS = {"1": ["71"], "2": ["896"], "3": ["19648"]}
TOPIC_PREFIX = "Test topic "
CORRECT = {"1": "71", "2": "896", "3": "19648"}


@pytest.fixture
def topics_db(db):
    """The usual test database session, also removing test topics afterwards."""
    yield db
    db.rollback()
    db.query(Topic).filter(Topic.name.startswith(TOPIC_PREFIX)).delete(synchronize_session=False)
    db.commit()


def create_topic(name: str, **extra):
    return client.post("/topics", json={"name": TOPIC_PREFIX + name, **extra})


def tag(question_id, topic_ids):
    return client.put(
        f"/questions/{question_id}/topics",
        json={"topic_ids": [str(topic_id) for topic_id in topic_ids]},
    )


@pytest.fixture
def setup(topics_db) -> dict:
    """A student, a tagged published paper and the topic ids."""
    db = topics_db
    student = make_student(db)
    paper = make_paper(db, accepted_answers=ANSWERS)
    questions = {q.question_number: q.id for q in paper.questions}

    topic_ids = {
        name: create_topic(name).json()["id"]
        for name in ("Subtraction", "Place value", "Multiplication")
    }
    assert tag(questions["1"], [topic_ids["Subtraction"], topic_ids["Place value"]]).status_code == 200
    assert tag(questions["2"], [topic_ids["Subtraction"]]).status_code == 200
    assert tag(questions["3"], [topic_ids["Multiplication"]]).status_code == 200

    return {"db": db, "student": student, "paper": paper, "questions": questions, "topics": topic_ids}


def take_exam(setup, answers: dict[str, str]) -> str:
    """Start a session, answer, submit; return the session id."""
    session = start_session(setup["student"].id, setup["paper"].id).json()
    for number, text in answers.items():
        client.put(
            f"/practice-sessions/{session['id']}/answers/{setup['questions'][number]}",
            json={"answer_text": text},
        )
    response = client.post(
        f"/practice-sessions/{session['id']}/submit", json={"confirm_incomplete": True}
    )
    assert response.status_code == 200
    return session["id"]


def session_report(session_id) -> dict:
    response = client.get(f"/practice-sessions/{session_id}/weak-topics")
    assert response.status_code == 200, response.text
    return response.json()


def topic(report, name) -> dict:
    return next(t for t in report["topics"] if t["topic_name"] == TOPIC_PREFIX + name)


# --- The weak-topic rule ---------------------------------------------------------------


@pytest.mark.parametrize(
    "percentage, answers, expected",
    [
        (0.0, 2, True),
        (59.9, 5, True),
        (60.0, 5, False),   # exactly 60% is not weak
        (100.0, 3, False),
        (0.0, 1, False),    # one answer is not enough evidence
        (50.0, 2, True),
    ],
)
def test_needs_improvement_rule(percentage, answers, expected):
    assert needs_improvement(percentage, answers) is expected


# --- One session ---------------------------------------------------------------------------


def test_weak_topic_from_incorrect_answers(setup):
    session_id = take_exam(setup, {"1": "70", "2": "800", "3": "19648"})

    report = session_report(session_id)

    assert report["weak_topics"] == [TOPIC_PREFIX + "Subtraction"]
    assert topic(report, "Subtraction") == {
        "topic_id": setup["topics"]["Subtraction"],
        "topic_name": TOPIC_PREFIX + "Subtraction",
        "answers_marked": 2,
        "incorrect_count": 2,
        "marks_available": 2,
        "marks_awarded": 0,
        "percentage": 0.0,
        "needs_improvement": True,
    }
    # Only one answer on place value: low score but not enough evidence.
    assert topic(report, "Place value")["percentage"] == 0.0
    assert topic(report, "Place value")["needs_improvement"] is False
    assert topic(report, "Multiplication")["percentage"] == 100.0
    assert topic(report, "Multiplication")["needs_improvement"] is False


def test_topics_sorted_weakest_first(setup):
    report = session_report(take_exam(setup, {"1": "70", "2": "800", "3": "19648"}))

    assert [t["topic_name"] for t in report["topics"]] == [
        TOPIC_PREFIX + "Place value",     # 0.0
        TOPIC_PREFIX + "Subtraction",     # 0.0
        TOPIC_PREFIX + "Multiplication",  # 100.0
    ]


def test_no_weak_topics_when_all_correct(setup):
    report = session_report(take_exam(setup, CORRECT))

    assert report["weak_topics"] == []
    assert all(t["percentage"] == 100.0 for t in report["topics"])
    assert all(t["incorrect_count"] == 0 for t in report["topics"])


def test_half_marks_is_weak(setup):
    report = session_report(take_exam(setup, {"1": "71", "2": "800", "3": "19648"}))

    assert topic(report, "Subtraction")["percentage"] == 50.0
    assert topic(report, "Subtraction")["incorrect_count"] == 1
    assert report["weak_topics"] == [TOPIC_PREFIX + "Subtraction"]


def test_unanswered_questions_count_as_incorrect(setup):
    report = session_report(take_exam(setup, {"3": "19648"}))

    assert topic(report, "Subtraction")["incorrect_count"] == 2
    assert topic(report, "Subtraction")["needs_improvement"] is True


def test_wrong_two_mark_question(setup):
    report = session_report(take_exam(setup, {"1": "71", "2": "896", "3": "1"}))

    assert topic(report, "Multiplication")["marks_available"] == 2
    assert topic(report, "Multiplication")["marks_awarded"] == 0
    # A single question is not enough to flag the topic.
    assert topic(report, "Multiplication")["needs_improvement"] is False


def test_untagged_questions_are_counted(setup):
    tag(setup["questions"]["3"], [])

    report = session_report(take_exam(setup, CORRECT))

    assert report["untagged_question_count"] == 1
    assert TOPIC_PREFIX + "Multiplication" not in [t["topic_name"] for t in report["topics"]]


def test_unmarked_answers_are_skipped(setup):
    question = setup["db"].get(Question, setup["questions"]["2"])
    question.mark_scheme.verification_status = "pending_review"
    setup["db"].commit()

    report = session_report(take_exam(setup, {"1": "70", "2": "800", "3": "19648"}))

    # Question 2 was not marked, so only question 1 counts for subtraction.
    assert topic(report, "Subtraction")["answers_marked"] == 1
    assert topic(report, "Subtraction")["needs_improvement"] is False


def test_session_report_before_submission(setup):
    session = start_session(setup["student"].id, setup["paper"].id).json()

    response = client.get(f"/practice-sessions/{session['id']}/weak-topics")

    assert response.status_code == 409


def test_session_report_unknown_session(topics_db):
    assert client.get(f"/practice-sessions/{uuid.uuid4()}/weak-topics").status_code == 404


# --- All of a student's sessions ------------------------------------------------------------


def test_student_report_combines_sessions(setup):
    take_exam(setup, {"1": "70", "2": "800", "3": "19648"})   # subtraction 0/2
    take_exam(setup, CORRECT)                                  # subtraction 2/2
    start_session(setup["student"].id, setup["paper"].id)      # in progress: ignored

    response = client.get(f"/students/{setup['student'].id}/weak-topics")

    assert response.status_code == 200
    report = response.json()
    assert report["sessions_included"] == 2
    assert topic(report, "Subtraction")["answers_marked"] == 4
    assert topic(report, "Subtraction")["marks_awarded"] == 2
    assert topic(report, "Subtraction")["percentage"] == 50.0
    assert report["weak_topics"] == [TOPIC_PREFIX + "Place value", TOPIC_PREFIX + "Subtraction"]


def test_student_improves_over_time(setup):
    take_exam(setup, {"1": "70", "2": "800", "3": "19648"})
    for _ in range(3):
        take_exam(setup, CORRECT)

    report = client.get(f"/students/{setup['student'].id}/weak-topics").json()

    # Subtraction: 6 of 8 marks = 75%, no longer weak.
    assert topic(report, "Subtraction")["percentage"] == 75.0
    assert report["weak_topics"] == []


def test_student_without_sessions(setup):
    report = client.get(f"/students/{setup['student'].id}/weak-topics").json()

    assert report["sessions_included"] == 0
    assert report["topics"] == []
    assert report["weak_topics"] == []


def test_student_report_unknown_student(topics_db):
    assert client.get(f"/students/{uuid.uuid4()}/weak-topics").status_code == 404


# --- Topic management ---------------------------------------------------------------------


def test_create_and_list_topics(topics_db):
    parent = create_topic("Number")
    child = create_topic("Fractions", parent_id=parent.json()["id"])

    assert parent.status_code == 201
    assert child.status_code == 201
    assert child.json()["parent_id"] == parent.json()["id"]
    assert child.json()["subject"] == "Maths"

    names = [t["name"] for t in client.get("/topics", params={"subject": "Maths"}).json()]
    assert TOPIC_PREFIX + "Number" in names
    assert TOPIC_PREFIX + "Fractions" in names


def test_duplicate_topic_name_is_refused(topics_db):
    create_topic("Decimals")

    response = client.post("/topics", json={"name": TOPIC_PREFIX.upper() + "DECIMALS"})

    assert response.status_code == 409


def test_topic_with_unknown_parent(topics_db):
    response = create_topic("Orphan", parent_id=str(uuid.uuid4()))

    assert response.status_code == 409


def test_topic_name_required(topics_db):
    assert client.post("/topics", json={"name": ""}).status_code == 422


def test_tagging_replaces_topics(setup):
    response = tag(setup["questions"]["1"], [setup["topics"]["Multiplication"]])

    assert response.status_code == 200
    assert [t["name"] for t in response.json()["topics"]] == [TOPIC_PREFIX + "Multiplication"]


def test_tagging_ignores_repeated_ids(setup):
    topic_id = setup["topics"]["Subtraction"]

    response = tag(setup["questions"]["1"], [topic_id, topic_id])

    assert len(response.json()["topics"]) == 1


def test_tagging_with_unknown_topic_changes_nothing(setup):
    response = tag(setup["questions"]["2"], [setup["topics"]["Place value"], uuid.uuid4()])

    assert response.status_code == 404
    setup["db"].expire_all()
    question = setup["db"].get(Question, setup["questions"]["2"])
    assert [t.name for t in question.topics] == [TOPIC_PREFIX + "Subtraction"]


def test_tagging_unknown_question(setup):
    assert tag(uuid.uuid4(), [setup["topics"]["Subtraction"]]).status_code == 404


def test_tagging_keeps_question_published(setup):
    tag(setup["questions"]["1"], [setup["topics"]["Multiplication"]])

    setup["db"].expire_all()
    question = setup["db"].get(Question, setup["questions"]["1"])
    assert question.verification_status == "published"
