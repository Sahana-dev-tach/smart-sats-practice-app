from backend.app.database.models import Topic, Question
from backend.app.database.models.associations import question_topics


def test_topic_table_name():
    assert Topic.__tablename__ == "topics"


def test_topic_required_columns():
    columns = Topic.__table__.columns

    assert "id" in columns
    assert "name" in columns
    assert "subject" in columns
    assert "parent_id" in columns


def test_topic_name_is_required():
    name_column = Topic.__table__.columns["name"]

    assert name_column.nullable is False


def test_topic_parent_foreign_key():
    parent_id_column = Topic.__table__.columns["parent_id"]

    foreign_key = list(parent_id_column.foreign_keys)[0]

    assert foreign_key.target_fullname == "topics.id"


def test_topic_parent_child_relationship():
    assert Topic.parent.property.back_populates == "children"
    assert Topic.children.property.back_populates == "parent"


def test_question_topic_relationship():
    assert Question.topics.property.secondary.name == "question_topics"
    assert Topic.questions.property.secondary.name == "question_topics"


def test_question_topics_association_columns():
    columns = question_topics.columns

    assert "question_id" in columns
    assert "topic_id" in columns


def test_topic_subject_default():
    subject_column = Topic.__table__.columns["subject"]

    assert subject_column.default.arg == "Maths"
