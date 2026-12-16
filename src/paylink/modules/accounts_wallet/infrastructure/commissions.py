"""SqlCommissionBook: agent_commission rows."""
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from paylink.modules.accounts_wallet.infrastructure.models import AgentCommissionRow


class SqlCommissionBook:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record_paid(
        self, agent_id: UUID, payment_reference: str, amount: Decimal, rate: Decimal,
        ledger_transaction_id: UUID, at: datetime,
    ) -> None:
        self.session.add(AgentCommissionRow(
            id=uuid4(), agent_id=agent_id, payment_reference=payment_reference, amount=amount,
            rate=rate, status="PAID", ledger_transaction_id=ledger_transaction_id,
            created_at=at, paid_at=at,
        ))
        self.session.flush()
