"""NFR-01 (correctness under concurrency), first half of hard case 4, at wallet level.

Every hold runs in its OWN thread, database connection and unit of work, released together by a
barrier. A shared session would run the holds one after another and prove nothing. Sizes come
from decision 5 (50 holds against a wallet that covers 10; the same reference 20 times).
"""
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from paylink.modules.accounts_wallet.infrastructure.models import LedgerTransaction
from paylink.shared.db import unit_of_work
from tests.accounts_wallet.committed import (
    balances,
    committed_factory,
    funded_customer,
    run_concurrent_holds,
)
from tests.accounts_wallet.ledger_checks import assert_ledger_consistent

pytestmark = pytest.mark.integration
__all__ = ["committed_factory"]  # fixture imported for pytest

def test_50_concurrent_holds_against_balance_for_10(committed_factory):
    """NFR-01: 50 holds of 100.00 against 1,000.00 -> exactly 10 succeed, 40 are refused,
    the available balance never goes below 0.00."""
    payer = funded_customer(committed_factory, Decimal("1000.00"))
    refs = [f"PL-C50-{i:02d}-{uuid4().hex[:6]}" for i in range(50)]

    outcomes = run_concurrent_holds(committed_factory, payer, refs, Decimal("100.00"))

    assert outcomes.count("held") == 10
    assert outcomes.count("insufficient") == 40
    assert balances(committed_factory, payer) == (Decimal("0.00"), Decimal("1000.00"))
    with unit_of_work(committed_factory) as session:
        assert_ledger_consistent(session)


def test_same_ref_20_times_holds_once(committed_factory):
    """NFR-01: the same payment reference sent 20 times at once -> exactly 1 HOLD transaction,
    the money is held once, and no call fails."""
    payer = funded_customer(committed_factory, Decimal("1000.00"))
    ref = f"PL-DUP-{uuid4().hex[:8]}"

    outcomes = run_concurrent_holds(committed_factory, payer, [ref] * 20, Decimal("100.00"))

    assert outcomes == ["held"] * 20
    with unit_of_work(committed_factory) as session:
        holds = session.scalar(
            select(func.count()).select_from(LedgerTransaction).where(
                LedgerTransaction.type == "HOLD", LedgerTransaction.reference == ref
            )
        )
        assert holds == 1
        assert_ledger_consistent(session)
    assert balances(committed_factory, payer) == (Decimal("900.00"), Decimal("100.00"))
