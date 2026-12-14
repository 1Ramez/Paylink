"""Base of the reconciliation branch (empty). Add revisions with --head=reconciliation@head.

Revision ID: reconciliation_0000
Revises:
Create Date: 2026-12-14
"""
from collections.abc import Sequence

revision: str = "reconciliation_0000"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("reconciliation",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
