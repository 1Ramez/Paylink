"""Base of the accounts_wallet branch (empty). Add revisions with --head=accounts_wallet@head.

Revision ID: accounts_wallet_0000
Revises:
Create Date: 2026-12-14
"""
from collections.abc import Sequence

revision: str = "accounts_wallet_0000"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = ("accounts_wallet",)
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
