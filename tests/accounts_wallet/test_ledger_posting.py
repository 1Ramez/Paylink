"""Unit tests for the double-entry posting builder (no database)."""
from decimal import Decimal
from uuid import uuid4

import pytest

from paylink.modules.accounts_wallet.domain.ledger import (
    LedgerPosting,
    UnbalancedPosting,
    signed_balance,
)

A, B, C = uuid4(), uuid4(), uuid4()


def test_transfer_gives_one_debit_and_one_credit_of_the_same_amount():
    posting = LedgerPosting.transfer("HOLD", "PL-1", "hold", debit=A, credit=B, amount="352.5")

    assert [(line.account_id, line.direction, line.amount) for line in posting.lines] == [
        (A, "DEBIT", Decimal("352.50")),
        (B, "CREDIT", Decimal("352.50")),
    ]


def test_builder_accepts_split_postings_that_balance():
    posting = (
        LedgerPosting.builder("CAPTURE", "PL-2", "split")
        .debit(A, Decimal("352.50"))
        .credit(B, Decimal("350.00"))
        .credit(C, Decimal("2.50"))
        .build()
    )

    assert len(posting.lines) == 3


def test_unbalanced_posting_is_refused():
    builder = LedgerPosting.builder("HOLD", "PL-3", "x").debit(A, Decimal("10.00"))
    builder.credit(B, Decimal("9.99"))

    with pytest.raises(UnbalancedPosting):
        builder.build()


@pytest.mark.parametrize("amount", [Decimal("0.00"), Decimal("-1.00"), Decimal("0.004")])
def test_zero_or_negative_amount_is_refused(amount):
    with pytest.raises(UnbalancedPosting):
        LedgerPosting.transfer("TOPUP", "T-1", "x", debit=A, credit=B, amount=amount)


def test_posting_with_one_side_only_is_refused():
    with pytest.raises(UnbalancedPosting):
        LedgerPosting.builder("TOPUP", "T-2", "x").build()


def test_float_amount_is_refused():
    with pytest.raises(TypeError):
        LedgerPosting.transfer("TOPUP", "T-3", "x", debit=A, credit=B, amount=1.5)


def test_unknown_transaction_type_is_refused():
    with pytest.raises(ValueError):
        LedgerPosting.transfer("GIFT", "T-4", "x", debit=A, credit=B, amount="1.00")


def test_same_account_on_both_sides_is_refused():
    with pytest.raises(UnbalancedPosting):
        LedgerPosting.transfer("TOPUP", "T-5", "x", debit=A, credit=A, amount="1.00")


def test_balance_is_signed_by_the_normal_side():
    assert signed_balance("CREDIT", debits=Decimal("30.00"), credits=Decimal("100.00")) == Decimal(
        "70.00"
    )
    assert signed_balance("DEBIT", debits=Decimal("30.00"), credits=Decimal("100.00")) == Decimal(
        "-70.00"
    )
