"""Admin endpoints for business rules (FR-24), fee rules and promotions (FR-23). Role ADMIN;
every change writes an ADMINISTRATIVE audit record with the reason in the same transaction."""
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated, Any
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, model_validator

from paylink.modules.accounts_wallet.api import audit_for
from paylink.modules.fees_commissions.application.settings import parse, to_json
from paylink.modules.fees_commissions.domain.fee_calculator import FeeRule
from paylink.modules.fees_commissions.infrastructure.repository import SqlFeeRepository
from paylink.modules.fees_commissions.infrastructure.settings import SessionRulesProvider
from paylink.shared.auth import Actor, Role, require_role
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work
from paylink.shared.errors import DomainError

router = APIRouter(prefix="/admin", tags=["admin"])
Factory = Annotated[SessionFactory, Depends(get_session_factory)]
Admin = Annotated[Actor, Depends(require_role(Role.ADMIN))]


def setting_id(key: str) -> UUID:
    """audit_log.resource_id is a uuid; a setting is named by its key, so use a stable uuid5."""
    return uuid5(NAMESPACE_URL, f"paylink:app_setting:{key}")


class Setting(BaseModel):
    key: str
    value: Any


class SettingChange(BaseModel):
    value: Any
    reason: str = Field(min_length=1, max_length=500)


class FeeRuleRequest(BaseModel):
    service_id: UUID
    strategy_type: str
    parameters: dict[str, Any]
    reason: str = Field(min_length=1, max_length=500)


class FeeRuleResponse(BaseModel):
    id: UUID
    service_id: UUID
    version: int
    strategy_type: str
    parameters: dict[str, Any]
    effective_from: datetime


class PromotionRequest(BaseModel):
    biller_code: str = Field(min_length=1, max_length=50)
    start_at: datetime
    end_at: datetime
    reason: str = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def ends_after_start(self) -> "PromotionRequest":
        if self.end_at <= self.start_at:
            raise ValueError("end_at must be after start_at")
        return self


class PromotionChange(BaseModel):
    active: bool
    reason: str = Field(min_length=1, max_length=500)


class PromotionResponse(BaseModel):
    id: UUID
    biller_code: str
    start_at: datetime
    end_at: datetime
    active: bool


@router.get("/settings")
def list_settings(actor: Admin, factory: Factory) -> list[Setting]:
    with unit_of_work(factory) as session:
        stored = SessionRulesProvider(session).stored()
    return [Setting(key=k, value=v) for k, v in stored.items()]


@router.put("/settings/{key}")
def change_setting(key: str, body: SettingChange, actor: Admin, factory: Factory) -> Setting:
    value = to_json(parse(key, body.value))
    with unit_of_work(factory) as session:
        SessionRulesProvider(session).set(key, value, actor.user_id)
        audit_for(session, actor).record("SETTING_CHANGED", f"{key}={value}: {body.reason}",
                                         "app_setting", setting_id(key))
    return Setting(key=key, value=value)


@router.get("/fee-rules")
def list_fee_rules(actor: Admin, factory: Factory) -> list[FeeRuleResponse]:
    with unit_of_work(factory) as session:
        rows = SqlFeeRepository(session).all_rules()
        return [FeeRuleResponse(id=r.id, service_id=r.service_id, version=r.version,
                                strategy_type=r.strategy_type, parameters=r.parameters,
                                effective_from=r.effective_from) for r in rows]


@router.post("/fee-rules", status_code=status.HTTP_201_CREATED)
def add_fee_rule(body: FeeRuleRequest, actor: Admin, factory: Factory) -> FeeRuleResponse:
    """A new version of the service's rule, in force from now; older versions stay as they were
    (payments keep the version they used)."""
    try:
        rule = FeeRule(body.strategy_type, body.parameters)
        rule.strategy.calculate(Decimal("100.00"))
    except Exception as error:  # unknown strategy or parameters it cannot use
        raise DomainError("INVALID_FEE_RULE", f"The fee rule is not valid: {error}", 422,
                          {"strategy_type": body.strategy_type}) from error
    now = datetime.now(UTC)
    with unit_of_work(factory) as session:
        saved = SqlFeeRepository(session).add_rule_version(body.service_id, rule, now,
                                                           actor.user_id)
        audit_for(session, actor).record(
            "FEE_RULE_ADDED", f"version {saved.version}: {body.reason}", "fee_rule", saved.id)
    return FeeRuleResponse(id=saved.id, service_id=body.service_id, version=saved.version,
                           strategy_type=saved.strategy_type, parameters=dict(saved.parameters),
                           effective_from=now)


@router.post("/promotions", status_code=status.HTTP_201_CREATED)
def add_promotion(body: PromotionRequest, actor: Admin, factory: Factory) -> PromotionResponse:
    with unit_of_work(factory) as session:
        promotion_id = SqlFeeRepository(session).add_promotion(
            body.biller_code, body.start_at, body.end_at, actor.user_id)
        audit_for(session, actor).record("PROMOTION_ADDED", body.reason, "promotion",
                                         promotion_id)
    return PromotionResponse(id=promotion_id, biller_code=body.biller_code,
                             start_at=body.start_at, end_at=body.end_at, active=True)


@router.patch("/promotions/{promotion_id}")
def change_promotion(promotion_id: UUID, body: PromotionChange, actor: Admin,
                     factory: Factory) -> PromotionResponse:
    with unit_of_work(factory) as session:
        row = SqlFeeRepository(session).set_promotion_active(promotion_id, body.active)
        if row is None:
            raise DomainError("PROMOTION_NOT_FOUND", "No such promotion.", 404,
                              {"promotion_id": str(promotion_id)})
        audit_for(session, actor).record("PROMOTION_CHANGED", body.reason, "promotion",
                                         promotion_id)
        return PromotionResponse(id=row.id, biller_code=row.biller_code, start_at=row.start_at,
                                 end_at=row.end_at, active=row.active)
