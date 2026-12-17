"""SqlPaymentActivity: fraud_checks.api.PaymentActivity over the payment table."""
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from paylink.modules.payment_processing.infrastructure.models import PaymentRow

NOT_COUNTED = ("Rejected", "Failed", "Refunded")


class SqlPaymentActivity:
    def __init__(self, session: Session) -> None:
        self.session = session

    def total_today(self, payer_id: UUID, at: datetime) -> Decimal:
        """Today's bill amounts still charged or on hold (UTC day [Guess])."""
        start = datetime.combine(at.astimezone(UTC).date(), time.min, tzinfo=UTC)
        total = self.session.execute(
            select(func.coalesce(func.sum(PaymentRow.bill_amount), 0)).where(
                PaymentRow.payer_id == payer_id, PaymentRow.created_at >= start,
                PaymentRow.created_at < start + timedelta(days=1),
                PaymentRow.state.not_in(NOT_COUNTED))
        ).scalar_one()
        return Decimal(total).quantize(Decimal("0.01"))

    def count_since(self, payer_id: UUID, since: datetime) -> int:
        return self.session.execute(
            select(func.count()).select_from(PaymentRow).where(
                PaymentRow.payer_id == payer_id, PaymentRow.created_at >= since)
        ).scalar_one()
