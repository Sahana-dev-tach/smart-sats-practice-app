
from backend.app.database.models import Question, MarkScheme


def test_mark_scheme_table_name():
    assert MarkScheme.__tablename__ == "mark_schemes"


def test_mark_scheme_required_columns():
    columns = MarkScheme.__table__.columns

    assert "id" in columns
    assert "question_id" in columns
    assert "accepted_answers" in columns
    assert "marking_guidance" in columns
    assert "verification_status" in columns
    assert "verified_at" in columns


def test_mark_scheme_question_foreign_key():
    question_id_column = MarkScheme.__table__.columns["question_id"]

    foreign_key = list(question_id_column.foreign_keys)[0]

    assert foreign_key.target_fullname == "questions.id"


def test_mark_scheme_question_id_is_unique():
    question_id_column = MarkScheme.__table__.columns["question_id"]

    assert question_id_column.unique is True


def test_mark_scheme_verification_default():
    status_column = MarkScheme.__table__.columns["verification_status"]

    assert status_column.default.arg == "pending_review"


def test_question_mark_scheme_relationship():
    assert Question.mark_scheme.property.back_populates == "question"
    assert MarkScheme.question.property.back_populates == "mark_scheme"
