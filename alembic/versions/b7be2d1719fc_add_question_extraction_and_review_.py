"""add question extraction and review fields

Revision ID: b7be2d1719fc
Revises: 48079149bb1d
Create Date: 2026-12-08

Adds the fields needed to review questions extracted from a PDF:
- extracted_text: the original machine-extracted text, kept unchanged
  so corrections made by an administrator can be compared with it.
- bbox: where the question is on its PDF page, for visual checking.
- extraction_confidence / extraction_warnings: why a question needs care.
- show_your_method: whether the question asks pupils to show working.
- verified_at / published_at: when the question was approved/published.

Also makes marks nullable, because a marks label that cannot be found in
the PDF must not be invented; an administrator enters it instead.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "b7be2d1719fc"
down_revision: Union[str, Sequence[str], None] = "48079149bb1d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "questions",
        sa.Column(
            "show_your_method",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column("questions", sa.Column("extracted_text", sa.Text(), nullable=True))
    op.add_column(
        "questions",
        sa.Column("bbox", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "questions",
        sa.Column("extraction_confidence", sa.String(length=20), nullable=True),
    )
    op.add_column(
        "questions",
        sa.Column(
            "extraction_warnings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "questions",
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "questions",
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.alter_column("questions", "marks", existing_type=sa.Integer(), nullable=True)

    op.create_check_constraint(
        "check_question_verification_status",
        "questions",
        "verification_status IN "
        "('pending_review', 'verified', 'rejected', 'published')",
    )
    op.create_check_constraint(
        "check_question_marks_positive",
        "questions",
        "marks IS NULL OR marks > 0",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("check_question_marks_positive", "questions", type_="check")
    op.drop_constraint(
        "check_question_verification_status", "questions", type_="check"
    )

    # Questions without marks cannot satisfy NOT NULL, so remove them first.
    op.execute("DELETE FROM questions WHERE marks IS NULL")
    op.alter_column("questions", "marks", existing_type=sa.Integer(), nullable=False)

    op.drop_column("questions", "published_at")
    op.drop_column("questions", "verified_at")
    op.drop_column("questions", "extraction_warnings")
    op.drop_column("questions", "extraction_confidence")
    op.drop_column("questions", "bbox")
    op.drop_column("questions", "extracted_text")
    op.drop_column("questions", "show_your_method")
