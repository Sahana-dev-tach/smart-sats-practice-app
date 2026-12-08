
from backend.app.database.models import Paper, Question


def test_question_table_name():
    assert Question.__tablename__ == "questions"


def test_question_required_columns():
    columns = Question.__table__.columns

    assert "id" in columns
    assert "paper_id" in columns
    assert "question_number" in columns
    assert "question_text" in columns
    assert "marks" in columns
    assert "order_index" in columns
    assert "verification_status" in columns


def test_question_paper_foreign_key():
    paper_id_column = Question.__table__.columns["paper_id"]

    foreign_key = list(paper_id_column.foreign_keys)[0]

    assert foreign_key.target_fullname == "papers.id"


def test_question_verification_default():
    status_column = Question.__table__.columns["verification_status"]

    assert status_column.default.arg == "pending_review"


def test_paper_question_relationship():
    assert Paper.questions.property.back_populates == "paper"
    assert Question.paper.property.back_populates == "questions"
