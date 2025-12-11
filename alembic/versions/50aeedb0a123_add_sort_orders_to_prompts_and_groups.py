"""Add sort_order and favorite_order columns to prompts and groups

Revision ID: 50aeedb0a123
Revises: 44ebe9145836
Create Date: 2025-12-09 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "50aeedb0a123"
down_revision: Union[str, Sequence[str], None] = "44ebe9145836"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("prompts", sa.Column("sort_order", sa.Integer(), nullable=True))
    op.add_column("prompts", sa.Column("favorite_order", sa.Integer(), nullable=True))
    op.add_column("groups", sa.Column("sort_order", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("groups", "sort_order")
    op.drop_column("prompts", "favorite_order")
    op.drop_column("prompts", "sort_order")
