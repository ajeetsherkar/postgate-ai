"""add publish job dispatch lease

Revision ID: a41c9d7e2b60
Revises: d9bbb8a824e9
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "a41c9d7e2b60"
down_revision: Union[str, Sequence[str], None] = "d9bbb8a824e9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "publish_jobs",
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("publish_jobs", "dispatched_at")
