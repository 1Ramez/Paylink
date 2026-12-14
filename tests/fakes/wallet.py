"""Fake Wallet: in-memory available and held balances per user, idempotent by ref."""
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from paylink.modules.accounts_wallet.api import (
    HoldAlreadyFinal,
    HoldNotCaptured,
    HoldNotFound,
    InsufficientFunds,
)
from paylink.shared.money import to_money

ZERO = Decimal("0.00")


@dataclass
class _Hold:
    payer_id: UUID
    amount: Decimal
    biller_code: str | None
    state: str = "HELD"  # HELD, CAPTURED or RELEASED


class FakeWallet:
    def __init__(self, balances: dict[UUID, Decimal] | None = None) -> None:
        self._available: dict[UUID, Decimal] = {
            user: to_money(amount) for user, amount in (balances or {}).items()
        }
        self._held: dict[UUID, Decimal] = {}
        self.holds: dict[str, _Hold] = {}
        self.fee_income: dict[str, Decimal] = {}
        self.commissions: dict[str, tuple[UUID, Decimal]] = {}
        self.calls: list[tuple] = []

    # --- helpers for tests ---
    def available(self, user_id: UUID) -> Decimal:
        return self._available.get(user_id, ZERO)

    def held(self, user_id: UUID) -> Decimal:
        return self._held.get(user_id, ZERO)

    def top_up(self, user_id: UUID, amount: Decimal) -> None:
        self._available[user_id] = self.available(user_id) + to_money(amount)

    # --- Wallet protocol ---
    def hold(
        self, ref: str, payer_id: UUID, amount: Decimal, *, biller_code: str | None = None
    ) -> None:
        self.calls.append(("hold", ref, payer_id, amount))
        if ref in self.holds:
            return
        amount = to_money(amount)
        if amount > self.available(payer_id):
            raise InsufficientFunds(amount, self.available(payer_id))
        self._available[payer_id] = self.available(payer_id) - amount
        self._held[payer_id] = self.held(payer_id) + amount
        self.holds[ref] = _Hold(payer_id, amount, biller_code)

    def capture(self, ref: str) -> None:
        self.calls.append(("capture", ref))
        hold = self._settle(ref, "CAPTURED")
        if hold:
            self._held[hold.payer_id] -= hold.amount

    def release(self, ref: str) -> None:
        self.calls.append(("release", ref))
        hold = self._settle(ref, "RELEASED")
        if hold:
            self._held[hold.payer_id] -= hold.amount
            self._available[hold.payer_id] += hold.amount

    def credit_fee_income(self, ref: str, fee: Decimal) -> None:
        self.calls.append(("credit_fee_income", ref, fee))
        hold = self.holds.get(ref)
        if hold is None:
            raise HoldNotFound(ref)
        if hold.state != "CAPTURED":
            raise HoldNotCaptured(ref)
        self.fee_income.setdefault(ref, to_money(fee))

    def credit_commission(self, agent_id: UUID, ref: str, amount: Decimal) -> None:
        self.calls.append(("credit_commission", agent_id, ref, amount))
        if ref in self.commissions:
            return
        self.commissions[ref] = (agent_id, to_money(amount))
        self.top_up(agent_id, amount)

    def _settle(self, ref: str, new_state: str) -> _Hold | None:
        """Return the hold if it moves to new_state now, None if it already did."""
        hold = self.holds.get(ref)
        if hold is None:
            raise HoldNotFound(ref)
        if hold.state == new_state:
            return None
        if hold.state != "HELD":
            raise HoldAlreadyFinal(ref, hold.state)
        hold.state = new_state
        return hold
