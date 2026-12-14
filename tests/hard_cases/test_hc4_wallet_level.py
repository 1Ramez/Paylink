"""Hard case 4 (brief section 2.7) at wallet level, NFR-01.

Two payments from the same wallet arrive at the same moment and the balance covers only one:
one succeeds, the other is rejected, and the balance never goes negative. The end-to-end version
through Payment Processing comes in M1 Step 9, after M2's payment flow.
"""
from decimal import Decimal
from uuid import uuid4

import pytest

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


def test_two_payments_race_for_a_balance_that_covers_one(committed_factory):
    payer = funded_customer(committed_factory, Decimal("352.50"))
    refs = [f"PL-HC4-A-{uuid4().hex[:6]}", f"PL-HC4-B-{uuid4().hex[:6]}"]

    outcomes = run_concurrent_holds(committed_factory, payer, refs, Decimal("352.50"))

    assert sorted(outcomes) == ["held", "insufficient"]
    available, held = balances(committed_factory, payer)
    assert available == Decimal("0.00")
    assert held == Decimal("352.50")
    with unit_of_work(committed_factory) as session:
        assert_ledger_consistent(session)
