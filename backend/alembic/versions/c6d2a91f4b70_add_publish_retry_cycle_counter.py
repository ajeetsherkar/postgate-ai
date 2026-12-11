"""add publish retry cycle counter

Revision ID: c6d2a91f4b70
Revises: a41c9d7e2b60
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c6d2a91f4b70"
down_revision: Union[str, Sequence[str], None] = "a41c9d7e2b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "publish_jobs",
        sa.Column(
            "retry_cycle_attempts",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
    )


def downgrade() -> None:
    op.drop_column("publish_jobs", "retry_cycle_attempts")
