from backend.app.database.models import StudentAnswer


def test_student_answer_table_name():
    assert StudentAnswer.__tablename__ == "student_answers"


def test_student_answer_required_columns():
    columns = StudentAnswer.__table__.columns

    assert "id" in columns
    assert "session_id" in columns
    assert "question_id" in columns
    assert "answer_text" in columns
    assert "marks_awarded" in columns
    assert "submitted_at" in columns
    assert "created_at" in columns


def test_session_foreign_key():
    column = StudentAnswer.__table__.columns["session_id"]
    foreign_key = list(column.foreign_keys)[0]

    assert foreign_key.target_fullname == "practice_sessions.id"


def test_question_foreign_key():
    column = StudentAnswer.__table__.columns["question_id"]
    foreign_key = list(column.foreign_keys)[0]

    assert foreign_key.target_fullname == "questions.id"


def test_answer_text_is_optional():
    column = StudentAnswer.__table__.columns["answer_text"]

    assert column.nullable is True


def test_marks_awarded_is_optional():
    column = StudentAnswer.__table__.columns["marks_awarded"]

    assert column.nullable is True


def test_submitted_at_is_optional():
    column = StudentAnswer.__table__.columns["submitted_at"]

    assert column.nullable is True

def test_session_question_unique_constraint():
    constraints = StudentAnswer.__table__.constraints

    constraint = next(
        item for item in constraints
        if item.name == "uq_session_question_answer"
    )

    column_names = {
        column.name for column in constraint.columns
    }

    assert column_names == {"session_id", "question_id"}