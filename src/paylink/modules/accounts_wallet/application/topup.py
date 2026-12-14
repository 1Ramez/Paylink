"""Use case: put money into a wallet (FR-4). Card top-up by the customer (simulated card) or
cash deposit by an agent. A top-up reference is applied once (decision 2, [Assumption])."""
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from paylink.modules.accounts_wallet.api import AccountNotFound
from paylink.modules.accounts_wallet.application.ports import AuditLogger, Ledger
from paylink.modules.accounts_wallet.application.wallet import post_audited
from paylink.modules.accounts_wallet.domain.audit import AuditActor
from paylink.modules.accounts_wallet.domain.ledger import LedgerPosting
from paylink.shared.errors import DomainError
from paylink.shared.money import to_money


class TopUpReferenceReused(DomainError):
    def __init__(self, reference: str) -> None:
        super().__init__(
            "TOPUP_REFERENCE_REUSED",
            "This top-up reference was already used with a different amount or wallet.", 409,
            {"reference": reference},
        )


@dataclass(frozen=True)
class TopUpResult:
    transaction_id: UUID
    amount: Decimal
    available: Decimal
    held: Decimal
    replayed: bool  # True when the reference was already applied (nothing new was posted)


class TopUpWallet:
    def __init__(self, ledger: Ledger, audit: AuditLogger) -> None:
        self._ledger = ledger
        self._audit = audit

    def card_top_up(self, customer_id: UUID, amount: Decimal, reference: str) -> TopUpResult:
        """Simulated card payment by the customer. The reference is unique per customer."""
        return self._top_up(
            customer_id, amount, reference, f"card:{customer_id}:{reference}",
            AuditActor.customer(customer_id), "WALLET_TOPUP", f"Card top-up {reference}",
        )

    def agent_deposit(
        self, agent_id: UUID, customer_id: UUID, amount: Decimal, reference: str
    ) -> TopUpResult:
        """Cash handed to an agent. The reference is unique per agent.

        [Guess] The cash is booked to TOPUP_CLEARING like a card top-up; the agent's own wallet
        is not debited.
        """
        return self._top_up(
            customer_id, amount, reference, f"cash:{agent_id}:{reference}",
            AuditActor.agent(agent_id), "AGENT_DEPOSIT", f"Cash deposit {reference} by agent",
        )

    def _top_up(
        self, customer_id: UUID, amount: Decimal, reference: str, ledger_ref: str,
        actor: AuditActor, action: str, reason: str,
    ) -> TopUpResult:
        amount = to_money(amount)
        wallet = self._ledger.wallet_accounts(customer_id, lock=True)
        if wallet is None:
            raise AccountNotFound(customer_id)
        existing = self._ledger.find("TOPUP", ledger_ref)
        if existing is not None:
            if existing.amount != amount or existing.wallet_id != wallet.wallet_id:
                raise TopUpReferenceReused(reference)
            return self._result(existing.id, amount, wallet, replayed=True)
        posting = LedgerPosting.transfer(
            "TOPUP", ledger_ref, reason,
            debit=self._ledger.system_account("TOPUP_CLEARING"), credit=wallet.available_id,
            amount=amount,
        )
        transaction_id = post_audited(self._ledger, self._audit, actor, posting, action, reason)
        return self._result(transaction_id, amount, wallet, replayed=False)

    def _result(self, transaction_id, amount, wallet, *, replayed: bool) -> TopUpResult:
        return TopUpResult(
            transaction_id, amount, self._ledger.balance(wallet.available_id),
            self._ledger.balance(wallet.held_id), replayed,
        )
