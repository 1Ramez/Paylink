"""Behaviour every Wallet implementation must have (FakeWallet now, LedgerWallet later).

Each check takes a factory `make(balance) -> (wallet, payer_id)` that returns a wallet in which
payer_id has `balance` available. The checks use only the Wallet protocol, so the same functions
run against the fake (tests/contracts/test_fakes_contracts.py) and the real ledger
(tests/accounts_wallet/test_ledger_wallet.py).
"""
from collections.abc import Callable
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from paylink.modules.accounts_wallet.api import (
    HoldAlreadyFinal,
    HoldNotFound,
    InsufficientFunds,
    Wallet,
)

WalletFactory = Callable[[Decimal], tuple[Wallet, UUID]]


def ref() -> str:
    return f"PL-{uuid4().hex[:12]}"


def check_is_a_wallet(make: WalletFactory) -> None:
    wallet, _ = make(Decimal("0.00"))
    assert isinstance(wallet, Wallet)


def check_hold_more_than_available_raises(make: WalletFactory) -> None:
    wallet, payer = make(Decimal("100.00"))

    with pytest.raises(InsufficientFunds):
        wallet.hold(ref(), payer, Decimal("100.01"), biller_code="ELECTROCO")


def check_hold_of_exact_balance_succeeds(make: WalletFactory) -> None:
    wallet, payer = make(Decimal("352.50"))

    wallet.hold(ref(), payer, Decimal("352.50"), biller_code="ELECTROCO")

    with pytest.raises(InsufficientFunds):
        wallet.hold(ref(), payer, Decimal("0.01"), biller_code="ELECTROCO")


def check_hold_is_idempotent_by_ref(make: WalletFactory) -> None:
    wallet, payer = make(Decimal("100.00"))
    same = ref()

    wallet.hold(same, payer, Decimal("60.00"), biller_code="ELECTROCO")
    wallet.hold(same, payer, Decimal("60.00"), biller_code="ELECTROCO")

    # Only one hold took money: 40.00 is still available.
    wallet.hold(ref(), payer, Decimal("40.00"), biller_code="ELECTROCO")
    with pytest.raises(InsufficientFunds):
        wallet.hold(ref(), payer, Decimal("0.01"), biller_code="ELECTROCO")


def check_release_returns_the_money(make: WalletFactory) -> None:
    wallet, payer = make(Decimal("100.00"))
    first = ref()
    wallet.hold(first, payer, Decimal("100.00"), biller_code="ELECTROCO")

    wallet.release(first)
    wallet.release(first)  # idempotent

    wallet.hold(ref(), payer, Decimal("100.00"), biller_code="ELECTROCO")


def check_capture_keeps_the_money_out_of_the_wallet(make: WalletFactory) -> None:
    wallet, payer = make(Decimal("100.00"))
    paid = ref()
    wallet.hold(paid, payer, Decimal("100.00"), biller_code="ELECTROCO")

    wallet.capture(paid)
    wallet.capture(paid)  # idempotent
    wallet.credit_fee_income(paid, Decimal("2.50"))
    wallet.credit_fee_income(paid, Decimal("2.50"))  # idempotent

    with pytest.raises(InsufficientFunds):
        wallet.hold(ref(), payer, Decimal("0.01"), biller_code="ELECTROCO")


def check_release_after_capture_is_refused(make: WalletFactory) -> None:
    wallet, payer = make(Decimal("100.00"))
    paid = ref()
    wallet.hold(paid, payer, Decimal("50.00"), biller_code="ELECTROCO")
    wallet.capture(paid)

    with pytest.raises(HoldAlreadyFinal):
        wallet.release(paid)


def check_capture_after_release_is_refused(make: WalletFactory) -> None:
    wallet, payer = make(Decimal("100.00"))
    failed = ref()
    wallet.hold(failed, payer, Decimal("50.00"), biller_code="ELECTROCO")
    wallet.release(failed)

    with pytest.raises(HoldAlreadyFinal):
        wallet.capture(failed)


def check_unknown_ref_raises_hold_not_found(make: WalletFactory) -> None:
    wallet, _ = make(Decimal("10.00"))

    with pytest.raises(HoldNotFound):
        wallet.capture("PL-unknown")
    with pytest.raises(HoldNotFound):
        wallet.release("PL-unknown")


WALLET_CONTRACT = [
    check_is_a_wallet,
    check_hold_more_than_available_raises,
    check_hold_of_exact_balance_succeeds,
    check_hold_is_idempotent_by_ref,
    check_release_returns_the_money,
    check_capture_keeps_the_money_out_of_the_wallet,
    check_release_after_capture_is_refused,
    check_capture_after_release_is_refused,
    check_unknown_ref_raises_hold_not_found,
]
