"""Base of the notifications branch (empty). Add revisions with --head=notifications@head.

Revision ID: notifications_0000
Revises:
Create Date: 2026-12-14
"""
from collections.abc import Sequence

revision: str = "notifications_0000"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("notifications",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
