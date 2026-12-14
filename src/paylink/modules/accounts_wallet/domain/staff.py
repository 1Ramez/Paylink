"""Seeded staff accounts for the demo (auth stub: send these ids as X-User-Id).

The seed migration (accounts_wallet_0001) inserts the same ids; a test checks they match.
"""
from uuid import UUID

SEED_ADMIN_ID = UUID("11111111-1111-4111-8111-111111111111")
SEED_SUPPORT_ID = UUID("22222222-2222-4222-8222-222222222222")
