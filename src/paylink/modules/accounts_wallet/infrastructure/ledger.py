"""SqlLedger: the Ledger port on PostgreSQL. Balances are always sums of ledger_entry rows."""
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import case, func, insert, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from paylink.modules.accounts_wallet.application.ports import (
    AlreadyPosted,
    HistoryItem,
    PostedTransaction,
    WalletAccounts,
)
from paylink.modules.accounts_wallet.domain.ledger import LedgerPosting, signed_balance
from paylink.modules.accounts_wallet.infrastructure.models import (
    AuditLogLedgerLink,
    LedgerAccount,
    LedgerEntry,
    LedgerTransaction,
    WalletRow,
)
from paylink.shared.clock import Clock, SystemClock

SYSTEM_ACCOUNT_IDS = {
    "FEE_INCOME": UUID("00000000-0000-4000-8000-00000000fee1"),
    "TOPUP_CLEARING": UUID("00000000-0000-4000-8000-0000000070c1"),
}


def wallet_ledger_accounts(wallet_id: UUID) -> list[LedgerAccount]:
    """The two ledger accounts every wallet gets at registration."""
    return [
        LedgerAccount(
            id=uuid4(), code=f"WALLET:{wallet_id}:{kind}", account_type=f"WALLET_{kind}",
            normal_side="CREDIT", wallet_id=wallet_id,
        )
        for kind in ("AVAILABLE", "HELD")
    ]


class SqlLedger:
    def __init__(self, session: Session, clock: Clock | None = None) -> None:
        self._session = session
        self._clock = clock or SystemClock()

    # ----- accounts -----
    def wallet_accounts(self, user_id: UUID, *, lock: bool = False) -> WalletAccounts | None:
        query = select(WalletRow.id).where(WalletRow.user_id == user_id)
        if lock:
            query = query.with_for_update()
        wallet_id = self._session.scalar(query)
        return self._accounts_of(wallet_id) if wallet_id else None

    def wallet_accounts_by_wallet(self, wallet_id: UUID, *, lock: bool = False) -> WalletAccounts:
        if lock:
            self._session.execute(
                select(WalletRow.id).where(WalletRow.id == wallet_id).with_for_update()
            )
        return self._accounts_of(wallet_id)

    def _accounts_of(self, wallet_id: UUID) -> WalletAccounts:
        rows = self._session.execute(
            select(LedgerAccount.account_type, LedgerAccount.id, WalletRow.user_id)
            .join(WalletRow, WalletRow.id == LedgerAccount.wallet_id)
            .where(LedgerAccount.wallet_id == wallet_id)
        ).all()
        by_type = {row.account_type: row.id for row in rows}
        return WalletAccounts(
            wallet_id, rows[0].user_id, by_type["WALLET_AVAILABLE"], by_type["WALLET_HELD"]
        )

    def system_account(self, account_type: str) -> UUID:
        return SYSTEM_ACCOUNT_IDS[account_type]

    def biller_payable_account(self, biller_code: str) -> UUID:
        code = f"BILLER:{biller_code}:PAYABLE"
        self._session.execute(
            pg_insert(LedgerAccount)
            .values(
                id=uuid4(), code=code, account_type="BILLER_PAYABLE", normal_side="CREDIT",
                biller_code=biller_code,
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
        return self._session.scalar(select(LedgerAccount.id).where(LedgerAccount.code == code))

    def balance(self, account_id: UUID) -> Decimal:
        normal_side = self._session.scalar(
            select(LedgerAccount.normal_side).where(LedgerAccount.id == account_id)
        )
        debits, credits = self._session.execute(
            select(
                func.coalesce(
                    func.sum(case((LedgerEntry.direction == "DEBIT", LedgerEntry.amount))), 0
                ),
                func.coalesce(
                    func.sum(case((LedgerEntry.direction == "CREDIT", LedgerEntry.amount))), 0
                ),
            ).where(LedgerEntry.account_id == account_id)
        ).one()
        return signed_balance(normal_side, debits=Decimal(debits), credits=Decimal(credits))

    # ----- transactions -----
    def find(self, type_: str, reference: str) -> PostedTransaction | None:
        txn = self._session.scalar(
            select(LedgerTransaction).where(
                LedgerTransaction.type == type_, LedgerTransaction.reference == reference
            )
        )
        if txn is None:
            return None
        rows = self._session.execute(
            select(LedgerEntry.direction, LedgerEntry.amount, LedgerAccount.wallet_id)
            .join(LedgerAccount, LedgerAccount.id == LedgerEntry.account_id)
            .where(LedgerEntry.transaction_id == txn.id)
        ).all()
        amount = sum((row.amount for row in rows if row.direction == "DEBIT"), Decimal("0.00"))
        wallet_id = next((row.wallet_id for row in rows if row.wallet_id), None)
        return PostedTransaction(
            txn.id, txn.type, txn.reference, amount, wallet_id, txn.biller_code
        )

    def post(self, posting: LedgerPosting, *, biller_code: str | None = None) -> UUID:
        now = self._clock.now()
        transaction_id = uuid4()
        try:
            with self._session.begin_nested():
                self._session.execute(
                    insert(LedgerTransaction).values(
                        id=transaction_id, type=posting.type, reference=posting.reference,
                        description=posting.description, biller_code=biller_code,
                        created_at=now, posted_at=now,
                    )
                )
                self._session.execute(
                    insert(LedgerEntry),
                    [
                        {
                            "id": uuid4(), "transaction_id": transaction_id,
                            "account_id": line.account_id, "direction": line.direction,
                            "amount": line.amount,
                        }
                        for line in posting.lines
                    ],
                )
        except IntegrityError as exc:
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            if constraint == "ledger_transaction_type_ref_key":
                raise AlreadyPosted(posting.type, posting.reference) from exc
            raise
        return transaction_id

    def link_audit(self, audit_id: int, transaction_id: UUID) -> None:
        self._session.execute(
            insert(AuditLogLedgerLink).values(
                audit_id=audit_id, ledger_transaction_id=transaction_id
            )
        )

    def history(self, wallet: WalletAccounts, limit: int, offset: int) -> list[HistoryItem]:
        rows = self._session.execute(
            select(
                LedgerTransaction.id, LedgerTransaction.type, LedgerTransaction.reference,
                LedgerTransaction.description, LedgerTransaction.posted_at,
                LedgerAccount.account_type, LedgerEntry.direction, LedgerEntry.amount,
            )
            .join(LedgerEntry, LedgerEntry.transaction_id == LedgerTransaction.id)
            .join(LedgerAccount, LedgerAccount.id == LedgerEntry.account_id)
            .where(LedgerAccount.wallet_id == wallet.wallet_id)
            .order_by(LedgerTransaction.posted_at.desc(), LedgerEntry.id)
            .limit(limit)
            .offset(offset)
        ).all()
        return [
            HistoryItem(
                transaction_id=row.id, type=row.type, reference=row.reference,
                description=row.description,
                account=row.account_type.removeprefix("WALLET_"), direction=row.direction,
                amount=row.amount, posted_at=row.posted_at,
            )
            for row in rows
        ]
