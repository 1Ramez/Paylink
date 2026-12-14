"""Base of the payment_processing branch (empty). Add revisions with --head=payment_processing@head.

Revision ID: payment_processing_0000
Revises:
Create Date: 2026-12-14
"""
from collections.abc import Sequence

revision: str = "payment_processing_0000"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("payment_processing",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
