"""LedgerWallet: the real Wallet (api.py) on top of the double-entry ledger.

Money flow of one payment (brief section 2.2, 350.00 bill + 2.50 fee):
    HOLD     debit WALLET_AVAILABLE 352.50 / credit WALLET_HELD    352.50
    CAPTURE  debit WALLET_HELD      352.50 / credit BILLER_PAYABLE 352.50
    FEE      debit BILLER_PAYABLE     2.50 / credit FEE_INCOME       2.50
    RELEASE  debit WALLET_HELD      352.50 / credit WALLET_AVAILABLE 352.50  (failed payment)
    COMMISSION debit FEE_INCOME       1.00 / credit agent WALLET_AVAILABLE 1.00 (agent payment)
Each posting gets an audit record and an audit link in the same transaction (NFR-02).
"""
from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from paylink.modules.accounts_wallet.api import (
    AccountNotFound,
    HoldAlreadyFinal,
    HoldNotCaptured,
    HoldNotFound,
    InsufficientFunds,
)
from paylink.modules.accounts_wallet.application.ports import (
    AccountRepository,
    AlreadyPosted,
    AuditLogger,
    CommissionBook,
    Ledger,
    PostedTransaction,
    WalletAccounts,
)
from paylink.modules.accounts_wallet.domain.audit import FINANCIAL_MOVEMENT, AuditActor
from paylink.modules.accounts_wallet.domain.ledger import LedgerPosting
from paylink.shared.clock import Clock, SystemClock
from paylink.shared.errors import DomainError
from paylink.shared.money import to_money


class InvalidCommission(DomainError):
    def __init__(self, ref: str, amount: Decimal, fee: Decimal) -> None:
        super().__init__("INVALID_COMMISSION",
                         "The commission must be more than 0.00 and at most the fee.", 400,
                         {"ref": ref, "amount": str(amount), "fee": str(fee)})


def post_audited(
    ledger: Ledger, audit: AuditLogger, actor: AuditActor, posting: LedgerPosting,
    action: str, reason: str, *, biller_code: str | None = None,
) -> UUID:
    """Post the transaction, write its audit record and link them. Raises AlreadyPosted."""
    transaction_id = ledger.post(posting, biller_code=biller_code)
    audit_id = audit.record(
        actor, FINANCIAL_MOVEMENT, action, reason, "ledger_transaction", transaction_id
    )
    ledger.link_audit(audit_id, transaction_id)
    return transaction_id


class LedgerWallet:
    def __init__(
        self, ledger: Ledger, audit: AuditLogger, actor: AuditActor, *,
        accounts: AccountRepository | None = None, commissions: CommissionBook | None = None,
        commission_rate: Callable[[], Decimal] | None = None, clock: Clock | None = None,
    ) -> None:
        self._ledger = ledger
        self._audit = audit
        self._actor = actor
        self._accounts = accounts
        self._commissions = commissions
        self._commission_rate = commission_rate or (lambda: Decimal("0.40"))
        self._clock = clock or SystemClock()

    def hold(
        self, ref: str, payer_id: UUID, amount: Decimal, *, biller_code: str | None = None
    ) -> None:
        amount = to_money(amount)
        if self._ledger.find("HOLD", ref):
            return
        # Lock the payer's wallet row: concurrent holds on this wallet wait here, then see the
        # committed result of the previous one (READ COMMITTED takes a new snapshot per query).
        wallet = self._ledger.wallet_accounts(payer_id, lock=True)
        if wallet is None:
            raise AccountNotFound(payer_id)
        if self._ledger.find("HOLD", ref):
            return
        available = self._ledger.balance(wallet.available_id)
        if amount > available:
            raise InsufficientFunds(amount, available)
        posting = LedgerPosting.transfer(
            "HOLD", ref, f"Hold for payment {ref}",
            debit=wallet.available_id, credit=wallet.held_id, amount=amount,
        )
        self._post(posting, "WALLET_HOLD", f"Funds held for payment {ref}", biller_code)

    def capture(self, ref: str) -> None:
        hold, wallet = self._locked_hold(ref)
        if self._ledger.find("CAPTURE", ref):
            return
        if self._ledger.find("RELEASE", ref):
            raise HoldAlreadyFinal(ref, "released")
        if not hold.biller_code:
            raise DomainError(
                "HOLD_WITHOUT_BILLER", "The hold has no biller_code to pay.", 409, {"ref": ref}
            )
        payable = self._ledger.biller_payable_account(hold.biller_code)
        posting = LedgerPosting.transfer(
            "CAPTURE", ref, f"Payment {ref} completed, payable to {hold.biller_code}",
            debit=wallet.held_id, credit=payable, amount=hold.amount,
        )
        self._post(posting, "WALLET_CAPTURE", f"Payment {ref} completed by the biller")

    def release(self, ref: str) -> None:
        _, wallet = self._locked_hold(ref)
        if self._ledger.find("RELEASE", ref):
            return
        if self._ledger.find("CAPTURE", ref):
            raise HoldAlreadyFinal(ref, "captured")
        hold = self._ledger.find("HOLD", ref)
        posting = LedgerPosting.transfer(
            "RELEASE", ref, f"Hold for payment {ref} released",
            debit=wallet.held_id, credit=wallet.available_id, amount=hold.amount,
        )
        self._post(posting, "WALLET_RELEASE", f"Payment {ref} failed, held amount returned")

    def credit_fee_income(self, ref: str, fee: Decimal) -> None:
        fee = to_money(fee)
        if self._ledger.find("FEE", ref):
            return
        if not self._ledger.find("HOLD", ref):
            raise HoldNotFound(ref)
        capture = self._ledger.find("CAPTURE", ref)
        if capture is None:
            raise HoldNotCaptured(ref)
        if fee == 0:
            return  # promotion: no fee, nothing to post
        if fee < 0 or fee > capture.amount:
            raise DomainError(
                "INVALID_FEE", "The fee must be between 0.00 and the captured amount.", 400,
                {"ref": ref, "fee": str(fee)},
            )
        hold = self._ledger.find("HOLD", ref)
        posting = LedgerPosting.transfer(
            "FEE", ref, f"Service fee of payment {ref}",
            debit=self._ledger.biller_payable_account(hold.biller_code),
            credit=self._ledger.system_account("FEE_INCOME"), amount=fee,
        )
        self._post(posting, "FEE_INCOME", f"Fee income recorded for payment {ref}")

    def credit_commission(self, agent_id: UUID, ref: str, amount: Decimal) -> None:
        """FR-17: the agent's share of the fee, from FEE_INCOME to the agent's available
        balance, once per payment. Only after capture and fee income (US-08 AC6-7)."""
        amount = to_money(amount)
        if self._ledger.find("COMMISSION", ref):
            return
        if not self._ledger.find("HOLD", ref):
            raise HoldNotFound(ref)
        if not self._ledger.find("CAPTURE", ref):
            raise HoldNotCaptured(ref)
        fee = self._ledger.find("FEE", ref)
        if fee is None:
            raise DomainError("FEE_NOT_RECORDED",
                              "The fee of this payment is not recorded yet.", 409, {"ref": ref})
        if amount <= 0 or amount > fee.amount:
            raise InvalidCommission(ref, amount, fee.amount)
        self._ensure_agent(agent_id)
        wallet = self._ledger.wallet_accounts(agent_id, lock=True)
        if wallet is None:
            raise AccountNotFound(agent_id)
        posting = LedgerPosting.transfer(
            "COMMISSION", ref, f"Agent commission for payment {ref}",
            debit=self._ledger.system_account("FEE_INCOME"), credit=wallet.available_id,
            amount=amount,
        )
        try:
            transaction_id = post_audited(
                self._ledger, self._audit, self._actor, posting, "AGENT_COMMISSION",
                f"Commission credited to agent {agent_id} for payment {ref}",
            )
        except AlreadyPosted:
            return  # a concurrent call with the same ref won
        if self._commissions is not None:
            rate = (amount / fee.amount).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
            configured = self._commission_rate()
            # Snapshot the configured rate; fall back to the real ratio if the caller paid a
            # different share (for example a rounding of a tiny fee).
            if (fee.amount * configured).quantize(Decimal("0.01"), ROUND_HALF_UP) == amount:
                rate = configured
            self._commissions.record_paid(agent_id, ref, amount, rate, transaction_id,
                                          self._clock.now())

    def _ensure_agent(self, user_id: UUID) -> None:
        if self._accounts is None:
            return
        account = self._accounts.get(user_id)
        if account is None:
            raise AccountNotFound(user_id)
        if account.user_type != "AGENT":
            raise DomainError("NOT_AN_AGENT", "Only an agent earns a commission.", 409,
                              {"user_id": str(user_id)})

    def _locked_hold(self, ref: str) -> tuple[PostedTransaction, WalletAccounts]:
        hold = self._ledger.find("HOLD", ref)
        if hold is None or hold.wallet_id is None:
            raise HoldNotFound(ref)
        return hold, self._ledger.wallet_accounts_by_wallet(hold.wallet_id, lock=True)

    def _post(
        self, posting: LedgerPosting, action: str, reason: str, biller_code: str | None = None
    ) -> None:
        try:
            post_audited(
                self._ledger, self._audit, self._actor, posting, action, reason,
                biller_code=biller_code,
            )
        except AlreadyPosted:
            pass  # a concurrent call with the same ref won: idempotent, nothing to do
