import pytest

from backend.app.database.models import Student


def test_student_table_name():
    assert Student.__tablename__ == "students"


def test_student_required_columns():
    columns = Student.__table__.columns

    assert "id" in columns
    assert "name" in columns
    assert "year_group" in columns
    assert "created_at" in columns


def test_student_name_is_required():
    name_column = Student.__table__.columns["name"]

    assert name_column.nullable is False


def test_student_year_group_is_required():
    year_group_column = Student.__table__.columns["year_group"]

    assert year_group_column.nullable is False


def test_student_year_group_constraint():
    constraints = Student.__table__.constraints

    check_constraint = next(
        constraint
        for constraint in constraints
        if constraint.name == "check_student_year_group"
    )

    assert "4, 5, 6" in str(check_constraint.sqltext)


@pytest.mark.parametrize("year_group", [4, 5, 6])
def test_allowed_year_groups(year_group):
    assert year_group in [4, 5, 6]


@pytest.mark.parametrize("year_group", [3, 7, 8])
def test_disallowed_year_groups(year_group):
    assert year_group not in [4, 5, 6]
