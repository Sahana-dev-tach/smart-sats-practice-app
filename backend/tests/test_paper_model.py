
from backend.app.database.models import Paper


def test_paper_table_name():
    assert Paper.__tablename__ == "papers"


def test_paper_required_columns():
    columns = Paper.__table__.columns

    assert "id" in columns
    assert "title" in columns
    assert "subject" in columns
    assert "year" in columns
    assert "paper_number" in columns
    assert "file_path" in columns
    assert "verification_status" in columns


def test_paper_title_is_required():
    title_column = Paper.__table__.columns["title"]

    assert title_column.nullable is False


def test_paper_verification_default():
    status_column = Paper.__table__.columns["verification_status"]

    assert status_column.default.arg == "pending_review"
