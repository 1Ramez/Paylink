"""SqlCallbackLog: INSERT ... ON CONFLICT DO NOTHING on (biller_code, reference), so two
identical callbacks arriving at the same moment still store one row."""
from datetime import datetime
from uuid import uuid4

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from paylink.modules.biller_integration.domain.result import BillerResult
from paylink.modules.biller_integration.infrastructure.models import BillerCallbackRow


class SqlCallbackLog:
    def __init__(self, session: Session) -> None:
        self.session = session

    def record_first(
        self, biller_code: str, reference: str, result: BillerResult, payload: dict,
        received_at: datetime,
    ) -> bool:
        inserted = self.session.execute(
            insert(BillerCallbackRow)
            .values(
                id=uuid4(), biller_code=biller_code, reference=reference,
                outcome=result.status.value, code=result.code, reason=result.reason,
                biller_reference=result.biller_reference, payload=payload,
                received_at=received_at, duplicate_count=0,
            )
            .on_conflict_do_nothing(constraint="biller_callback_biller_reference_key")
            .returning(BillerCallbackRow.id)
        ).scalar_one_or_none()
        if inserted is not None:
            return True
        self.session.execute(
            update(BillerCallbackRow)
            .where(BillerCallbackRow.biller_code == biller_code,
                   BillerCallbackRow.reference == reference)
            .values(duplicate_count=BillerCallbackRow.duplicate_count + 1,
                    last_duplicate_at=received_at)
        )
        return False
