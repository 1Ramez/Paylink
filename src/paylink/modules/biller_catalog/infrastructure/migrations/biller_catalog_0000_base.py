"""Base of the biller_catalog branch (empty). Add revisions with --head=biller_catalog@head.

Revision ID: biller_catalog_0000
Revises:
Create Date: 2026-12-14
"""
from collections.abc import Sequence

revision: str = "biller_catalog_0000"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("biller_catalog",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
