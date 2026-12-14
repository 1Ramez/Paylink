"""Double-entry postings (class.puml: LedgerTransaction, LedgerEntry).

A posting is checked here, before the database is touched: every line is > 0.00, there is at
least one debit and one credit, and debits equal credits. The database checks it again with a
deferred trigger.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal
from uuid import UUID

from paylink.shared.money import to_money

Direction = Literal["DEBIT", "CREDIT"]
TRANSACTION_TYPES = ("TOPUP", "HOLD", "CAPTURE", "FEE", "RELEASE", "COMMISSION", "REVERSAL")


class UnbalancedPosting(ValueError):
    pass


@dataclass(frozen=True)
class PostingLine:
    account_id: UUID
    direction: Direction
    amount: Decimal


@dataclass(frozen=True)
class LedgerPosting:
    type: str
    reference: str
    description: str
    lines: tuple[PostingLine, ...]

    @staticmethod
    def builder(type_: str, reference: str, description: str) -> "PostingBuilder":
        return PostingBuilder(type_, reference, description)

    @staticmethod
    def transfer(
        type_: str, reference: str, description: str, *, debit: UUID, credit: UUID,
        amount: Decimal | int | str,
    ) -> "LedgerPosting":
        """The common case: one account debited, one credited, same amount."""
        return (
            PostingBuilder(type_, reference, description)
            .debit(debit, amount)
            .credit(credit, amount)
            .build()
        )

    @property
    def amount(self) -> Decimal:
        return sum((line.amount for line in self.lines if line.direction == "DEBIT"), Decimal(0))


@dataclass
class PostingBuilder:
    type: str
    reference: str
    description: str
    _lines: list[PostingLine] = field(default_factory=list)

    def debit(self, account_id: UUID, amount: Decimal | int | str) -> "PostingBuilder":
        self._lines.append(PostingLine(account_id, "DEBIT", to_money(amount)))
        return self

    def credit(self, account_id: UUID, amount: Decimal | int | str) -> "PostingBuilder":
        self._lines.append(PostingLine(account_id, "CREDIT", to_money(amount)))
        return self

    def build(self) -> LedgerPosting:
        if self.type not in TRANSACTION_TYPES:
            raise ValueError(f"unknown ledger transaction type {self.type}")
        if not self.reference or not self.description:
            raise ValueError("a posting needs a reference and a description")
        if any(line.amount <= 0 for line in self._lines):
            raise UnbalancedPosting("every ledger entry must be greater than 0.00")
        debits = [line for line in self._lines if line.direction == "DEBIT"]
        credits = [line for line in self._lines if line.direction == "CREDIT"]
        if not debits or not credits:
            raise UnbalancedPosting("a posting needs at least one debit and one credit")
        if sum(line.amount for line in debits) != sum(line.amount for line in credits):
            raise UnbalancedPosting("debits must equal credits")
        if {line.account_id for line in debits} & {line.account_id for line in credits}:
            raise UnbalancedPosting("an account cannot be debited and credited in one posting")
        return LedgerPosting(self.type, self.reference, self.description, tuple(self._lines))


def signed_balance(normal_side: Direction, *, debits: Decimal, credits: Decimal) -> Decimal:
    """Balance of an account from its entries, positive on its normal side.

    Wallet, payable and income accounts are CREDIT-normal (PayLink owes or earned the money);
    TOPUP_CLEARING is DEBIT-normal (money PayLink receives from the card or the agent).
    """
    return to_money(credits - debits if normal_side == "CREDIT" else debits - credits)
