"""create delivery_issues table

Revision ID: 001_create_delivery_issues
Revises:
Create Date: 2026-05-21
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001_create_delivery_issues"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "delivery_issues",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("gmail_message_id", sa.String(length=255), nullable=False),
        sa.Column("sender_email", sa.String(length=320), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tracking_id", sa.String(length=100), nullable=True),
        sa.Column("customer_name", sa.String(length=255), nullable=True),
        sa.Column("issue_category", sa.String(length=50), nullable=False),
        sa.Column("summary", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("gmail_message_id"),
    )
    op.create_index("ix_delivery_issues_issue_category", "delivery_issues", ["issue_category"])
    op.create_index("ix_delivery_issues_received_at", "delivery_issues", ["received_at"])


def downgrade() -> None:
    op.drop_index("ix_delivery_issues_received_at", table_name="delivery_issues")
    op.drop_index("ix_delivery_issues_issue_category", table_name="delivery_issues")
    op.drop_table("delivery_issues")
