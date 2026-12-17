"""SqlRequeries: stores and claims re-query commands in payment_requery."""
from datetime import timedelta
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from paylink.modules.fees_commissions.api import RulesProvider
from paylink.modules.payment_processing.application.requery import RequeryCommand
from paylink.modules.payment_processing.infrastructure.models import PaymentRequeryRow, PaymentRow
from paylink.shared.clock import Clock


class SqlRequeries:
    def __init__(self, session: Session, rules: RulesProvider, clock: Clock) -> None:
        self.session, self.rules, self.clock = session, rules, clock

    def schedule(self, reference: str, biller_code: str, attempt: int = 1) -> bool:
        """Add attempt `attempt` after its delay; False when every attempt was used."""
        delays = self.rules.current().requery_delays_minutes
        if attempt > len(delays):
            return False
        payment_id = self.session.execute(
            select(PaymentRow.id).where(PaymentRow.reference == reference)).scalar_one()
        self.session.add(PaymentRequeryRow(
            id=uuid4(), payment_id=payment_id, attempt=attempt, status="PENDING",
            due_at=self.clock.now() + timedelta(minutes=delays[attempt - 1])))
        self.session.flush()
        return True

    def claim_due(self, limit: int) -> list[RequeryCommand]:
        """Mark due commands RUNNING (SKIP LOCKED: two runners never take the same one).
        Commands of payments that are no longer Unknown are CANCELLED."""
        not_unknown = select(PaymentRow.id).where(PaymentRow.state != "Unknown")
        self.session.execute(
            update(PaymentRequeryRow)
            .where(PaymentRequeryRow.status == "PENDING",
                   PaymentRequeryRow.payment_id.in_(not_unknown))
            .values(status="CANCELLED"))
        rows = self.session.execute(
            select(PaymentRequeryRow, PaymentRow.reference, PaymentRow.biller_code)
            .join(PaymentRow, PaymentRow.id == PaymentRequeryRow.payment_id)
            .where(PaymentRequeryRow.status == "PENDING",
                   PaymentRequeryRow.due_at <= self.clock.now())
            .order_by(PaymentRequeryRow.due_at).limit(limit)
            .with_for_update(of=PaymentRequeryRow, skip_locked=True)
        ).all()
        for row, _, _ in rows:
            row.status = "RUNNING"
        self.session.flush()
        return [RequeryCommand(row.id, reference, biller_code, row.attempt)
                for row, reference, biller_code in rows]

    def finish(self, command_id: UUID, status: str) -> None:
        row = self.session.get(PaymentRequeryRow, command_id)
        row.status, row.executed_at = status, self.clock.now()
        self.session.flush()
