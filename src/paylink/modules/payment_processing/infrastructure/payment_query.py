"""SqlPaymentQuery: reconciliation.api.PaymentQuery (written by M4), served by M2."""
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from paylink.modules.payment_processing.infrastructure.models import PaymentRow
from paylink.modules.reconciliation.api import PaymentView
from paylink.shared.db import SessionFactory


class SqlPaymentQuery:
    def __init__(self, session: Session) -> None:
        self.session = session

    def payments_for_day(self, biller_code: str, day: date) -> list[PaymentView]:
        """The biller's payments created on that day (UTC business day). [Guess] on UTC."""
        start = datetime.combine(day, time.min, tzinfo=UTC)
        rows = self.session.execute(
            select(PaymentRow.reference, PaymentRow.state, PaymentRow.bill_amount, PaymentRow.id)
            .where(PaymentRow.biller_code == biller_code,
                   PaymentRow.created_at >= start,
                   PaymentRow.created_at < start + timedelta(days=1))
            .order_by(PaymentRow.created_at, PaymentRow.reference)
        ).all()
        return [PaymentView(r.reference, r.state, r.bill_amount, r.id) for r in rows]


class SessionPaymentQuery:
    """Open and close a database session for each reconciliation query."""

    def __init__(self, session_factory: SessionFactory) -> None:
        self.session_factory = session_factory

    def payments_for_day(self, biller_code: str, day: date) -> list[PaymentView]:
        with self.session_factory() as session:
            return SqlPaymentQuery(session).payments_for_day(biller_code, day)
