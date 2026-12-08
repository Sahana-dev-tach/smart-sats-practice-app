"""add time limit to practice sessions

Revision ID: 5274d11c6809
Revises: b7be2d1719fc
Create Date: 2026-12-08

A timed practice session needs to know how long it lasts so that the end
time can be shown and enforced. Papers have different durations (KS2
arithmetic is 30 minutes, reasoning is 40), so the limit is stored on the
session. Untimed sessions have no limit.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "5274d11c6809"
down_revision: Union[str, Sequence[str], None] = "b7be2d1719fc"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "practice_sessions",
        sa.Column("time_limit_minutes", sa.Integer(), nullable=True),
    )
    op.create_check_constraint(
        "check_practice_session_time_limit",
        "practice_sessions",
        "(mode = 'timed' AND time_limit_minutes IS NOT NULL "
        "AND time_limit_minutes > 0) "
        "OR (mode = 'untimed' AND time_limit_minutes IS NULL)",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "check_practice_session_time_limit", "practice_sessions", type_="check"
    )
    op.drop_column("practice_sessions", "time_limit_minutes")
