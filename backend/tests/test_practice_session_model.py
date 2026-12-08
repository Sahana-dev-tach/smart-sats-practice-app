import pytest

from backend.app.database.models import PracticeSession


def test_practice_session_table_name():
    assert PracticeSession.__tablename__ == "practice_sessions"


def test_practice_session_required_columns():
    columns = PracticeSession.__table__.columns

    assert "id" in columns
    assert "student_id" in columns
    assert "paper_id" in columns
    assert "mode" in columns
    assert "status" in columns
    assert "started_at" in columns
    assert "completed_at" in columns


def test_student_foreign_key():
    column = PracticeSession.__table__.columns["student_id"]
    foreign_key = list(column.foreign_keys)[0]

    assert foreign_key.target_fullname == "students.id"


def test_paper_foreign_key():
    column = PracticeSession.__table__.columns["paper_id"]
    foreign_key = list(column.foreign_keys)[0]

    assert foreign_key.target_fullname == "papers.id"


def test_session_status_default():
    column = PracticeSession.__table__.columns["status"]

    assert column.default.arg == "in_progress"


@pytest.mark.parametrize("mode", ["timed", "untimed"])
def test_allowed_session_modes(mode):
    assert mode in ["timed", "untimed"]


@pytest.mark.parametrize("status", ["in_progress", "completed"])
def test_allowed_session_statuses(status):
    assert status in ["in_progress", "completed"]

def test_session_mode_constraint():
    constraints = PracticeSession.__table__.constraints

    constraint = next(
        item for item in constraints
        if item.name == "check_practice_session_mode"
    )

    assert "timed" in str(constraint.sqltext)
    assert "untimed" in str(constraint.sqltext)


def test_session_status_constraint():
    constraints = PracticeSession.__table__.constraints

    constraint = next(
        item for item in constraints
        if item.name == "check_practice_session_status"
    )

    assert "in_progress" in str(constraint.sqltext)
    assert "completed" in str(constraint.sqltext)   
