"""Base of the biller_integration branch (empty). Add revisions with --head=biller_integration@head.

Revision ID: biller_integration_0000
Revises:
Create Date: 2026-12-14
"""
from collections.abc import Sequence

revision: str = "biller_integration_0000"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("biller_integration",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
