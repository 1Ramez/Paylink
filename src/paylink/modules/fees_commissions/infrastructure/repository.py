"""SqlFeeRepository: latest effective rule version per service, promotions per biller."""
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from paylink.modules.fees_commissions.domain.fee_calculator import FeeRule, Promotion
from paylink.modules.fees_commissions.infrastructure.models import FeeRuleRow, PromotionRow


class SqlFeeRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def rule_for(self, service_id: UUID, at: datetime) -> FeeRule | None:
        row = self.session.scalar(
            select(FeeRuleRow)
            .where(FeeRuleRow.service_id == service_id, FeeRuleRow.effective_from <= at)
            .order_by(FeeRuleRow.version.desc())
            .limit(1)
        )
        if row is None:
            return None
        return FeeRule(row.strategy_type, row.parameters, row.id, row.version, row.service_id)

    def promotions_for(self, biller_code: str, at: datetime) -> list[Promotion]:
        rows = self.session.scalars(select(PromotionRow).where(
            PromotionRow.biller_code == biller_code, PromotionRow.active.is_(True),
            PromotionRow.start_at <= at, PromotionRow.end_at > at,
        ))
        return [Promotion(r.biller_code, r.start_at, r.end_at, r.active, r.id) for r in rows]

    def add_rule_version(self, service_id: UUID, rule: FeeRule, effective_from: datetime,
                         staff_id: UUID | None) -> FeeRule:
        """Insert version + 1 (rows are never updated). Locks the service's rules first so two
        admins cannot create the same version."""
        self.session.execute(
            select(FeeRuleRow.id).where(FeeRuleRow.service_id == service_id).with_for_update()
        )
        latest = self.session.scalar(
            select(func.max(FeeRuleRow.version)).where(FeeRuleRow.service_id == service_id)
        ) or 0
        row = FeeRuleRow(
            id=uuid4(), service_id=service_id, version=latest + 1,
            strategy_type=rule.strategy_type, parameters=dict(rule.parameters),
            effective_from=effective_from, created_by_staff_id=staff_id,
            created_at=datetime.now(UTC),
        )
        self.session.add(row)
        self.session.flush()
        return FeeRule(row.strategy_type, row.parameters, row.id, row.version, service_id)

    def add_promotion(self, biller_code: str, start_at: datetime, end_at: datetime,
                      staff_id: UUID | None) -> UUID:
        row = PromotionRow(id=uuid4(), biller_code=biller_code, start_at=start_at, end_at=end_at,
                           active=True, created_by_staff_id=staff_id,
                           created_at=datetime.now(UTC))
        self.session.add(row)
        self.session.flush()
        return row.id

    def all_rules(self) -> list[FeeRuleRow]:
        return list(self.session.execute(
            select(FeeRuleRow).order_by(FeeRuleRow.service_id, FeeRuleRow.version)).scalars())

    def set_promotion_active(self, promotion_id: UUID, active: bool) -> PromotionRow | None:
        row = self.session.get(PromotionRow, promotion_id, with_for_update=True)
        if row is not None:
            row.active = active
            self.session.flush()
        return row
