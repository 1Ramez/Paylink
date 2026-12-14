"""Base of the fraud_checks branch (empty). Add revisions with --head=fraud_checks@head.

Revision ID: fraud_checks_0000
Revises:
Create Date: 2026-12-14
"""
from collections.abc import Sequence

revision: str = "fraud_checks_0000"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("fraud_checks",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
