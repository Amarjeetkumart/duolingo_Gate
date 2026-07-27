"""lesson engine fields

Revision ID: b72e4d9c1a3c
Revises: e477a28f946e
Create Date: 2026-07-21 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b72e4d9c1a3c"
down_revision: Union[str, Sequence[str], None] = "e477a28f946e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "lessons",
        sa.Column("title", sa.String(length=255), nullable=False, server_default=sa.text("'Untitled Lesson'")),
    )
    op.add_column(
        "lessons",
        sa.Column("question_count", sa.Integer(), nullable=False, server_default=sa.text("10")),
    )
    op.add_column(
        "questions",
        sa.Column("order_index", sa.Integer(), nullable=False, server_default=sa.text("1")),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("questions", "order_index")
    op.drop_column("lessons", "question_count")
    op.drop_column("lessons", "title")
