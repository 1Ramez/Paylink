"""Base of the fees_commissions branch (empty). Add revisions with --head=fees_commissions@head.

Revision ID: fees_commissions_0000
Revises:
Create Date: 2026-12-14
"""
from collections.abc import Sequence

revision: str = "fees_commissions_0000"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("fees_commissions",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
