"""SqlAccountRepository: app_user, staff_account and wallet rows."""
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import exists, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from paylink.modules.accounts_wallet.application.errors import (
    PhoneAlreadyRegistered,
    TerminalIdAlreadyRegistered,
)
from paylink.modules.accounts_wallet.domain.account import UserAccount
from paylink.modules.accounts_wallet.infrastructure.ledger import wallet_ledger_accounts
from paylink.modules.accounts_wallet.infrastructure.models import AppUser, StaffAccount, WalletRow

_UNIQUE_ERRORS = {
    "app_user_phone_key": PhoneAlreadyRegistered,
    "app_user_terminal_id_key": TerminalIdAlreadyRegistered,
}


class SqlAccountRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, user_id: UUID, *, for_update: bool = False) -> UserAccount | None:
        query = select(AppUser).where(AppUser.id == user_id)
        if for_update:
            query = query.with_for_update()
        row = self._session.scalar(query)
        return _to_domain(row) if row else None

    def phone_exists(self, phone: str) -> bool:
        return bool(self._session.scalar(select(exists().where(AppUser.phone == phone))))

    def terminal_id_exists(self, terminal_id: str) -> bool:
        query = select(exists().where(AppUser.terminal_id == terminal_id))
        return bool(self._session.scalar(query))

    def add(self, account: UserAccount) -> None:
        """Insert the user, its wallet and the wallet's two ledger accounts.

        A savepoint turns a lost uniqueness race into 409 instead of breaking the transaction.
        """
        try:
            with self._session.begin_nested():
                self._session.add(_to_row(account))
                self._session.flush()
                wallet_id = uuid4()
                self._session.add(
                    WalletRow(id=wallet_id, user_id=account.id, created_at=account.created_at)
                )
                self._session.flush()
                self._session.add_all(wallet_ledger_accounts(wallet_id))
                self._session.flush()
        except IntegrityError as exc:
            constraint = getattr(getattr(exc.orig, "diag", None), "constraint_name", None)
            if constraint in _UNIQUE_ERRORS:
                raise _UNIQUE_ERRORS[constraint]() from exc
            raise

    def set_blocked_until(self, user_id: UUID, until: datetime | None) -> None:
        self._session.execute(
            update(AppUser).where(AppUser.id == user_id).values(blocked_until=until)
        )

    def set_status(self, user_id: UUID, status: str) -> None:
        values = {"status": status}
        if status == "ACTIVE":
            values["blocked_until"] = None  # unblocking also ends a velocity block
        self._session.execute(update(AppUser).where(AppUser.id == user_id).values(**values))

    def set_verification_level(self, user_id: UUID, level: str) -> None:
        self._session.execute(
            update(AppUser).where(AppUser.id == user_id).values(verification_level=level))

    def staff_is_active(self, staff_id: UUID) -> bool:
        query = select(exists().where(StaffAccount.id == staff_id, StaffAccount.active.is_(True)))
        return bool(self._session.scalar(query))

    def wallet_id(self, user_id: UUID) -> UUID | None:
        return self._session.scalar(select(WalletRow.id).where(WalletRow.user_id == user_id))


def _to_row(account: UserAccount) -> AppUser:
    return AppUser(
        id=account.id, user_type=account.user_type, name=account.name, phone=account.phone,
        status=account.status, blocked_until=account.blocked_until,
        verification_level=account.verification_level, terminal_id=account.terminal_id,
        push_token=account.push_token, created_at=account.created_at,
    )


def _to_domain(row: AppUser) -> UserAccount:
    return UserAccount(
        id=row.id, user_type=row.user_type, name=row.name, phone=row.phone, status=row.status,
        blocked_until=row.blocked_until, verification_level=row.verification_level,
        terminal_id=row.terminal_id, push_token=row.push_token, created_at=row.created_at,
    )
