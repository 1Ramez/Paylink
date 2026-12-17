"""FeesService (the Fees interface) on the database: versioned fee_rule rows, promotions,
commission rate from the business rules."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError

from paylink.modules.biller_catalog.domain.seed import (
    AQUACO_WATER_SERVICE_ID,
    ELECTROCO_SERVICE_ID,
    TOPUPNET_SERVICE_ID,
)
from paylink.modules.fees_commissions.api import (
    BusinessRules,
    FeeQuote,
    FeeRuleNotFound,
    Fees,
    fees_for,
)
from paylink.modules.fees_commissions.application.fees import FeesService
from paylink.modules.fees_commissions.domain.fee_calculator import FeeRule
from paylink.modules.fees_commissions.infrastructure.repository import SqlFeeRepository
from tests.fakes.rules import FakeRulesProvider

pytestmark = pytest.mark.integration
AT = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


def service(session, rate=Decimal("0.40")) -> FeesService:
    return FeesService(SqlFeeRepository(session), FakeRulesProvider(BusinessRules(
        commission_rate=rate)))


def test_fees_for_is_a_fees(db_session):
    assert isinstance(fees_for(db_session), Fees)


@pytest.mark.parametrize(
    ("service_id", "biller", "category", "amount", "fee"),
    [(ELECTROCO_SERVICE_ID, "ELECTROCO", "ELECTRICITY", "350.00", "2.50"),
     (AQUACO_WATER_SERVICE_ID, "AQUACO", "WATER", "120.50", "2.50"),
     (TOPUPNET_SERVICE_ID, "TOPUPNET", "MOBILE", "200.00", "3.00")],
)
def test_seeded_rules_give_the_section_2_6_fees(db_session, service_id, biller, category,
                                               amount, fee):
    quote = service(db_session).quote(service_id, biller, category, Decimal(amount), AT)
    assert isinstance(quote, FeeQuote)
    assert (quote.fee, quote.total, quote.rule_version, quote.promotion_id) == (
        Decimal(fee), Decimal(amount) + Decimal(fee), 1, None
    )


def test_a_new_rule_version_is_used_at_once_without_restart(db_session):
    repo = SqlFeeRepository(db_session)
    fees = service(db_session)
    first = fees.quote(ELECTROCO_SERVICE_ID, "ELECTROCO", "ELECTRICITY", Decimal("100"), AT)
    repo.add_rule_version(ELECTROCO_SERVICE_ID, FeeRule("FIXED", {"amount": "3.00"}),
                          effective_from=AT - timedelta(minutes=1), staff_id=None)
    second = fees.quote(ELECTROCO_SERVICE_ID, "ELECTROCO", "ELECTRICITY", Decimal("100"), AT)
    assert (first.fee, first.rule_version) == (Decimal("2.50"), 1)
    assert (second.fee, second.rule_version) == (Decimal("3.00"), 2)
    assert second.rule_id != first.rule_id


def test_a_future_rule_version_is_not_used_yet(db_session):
    SqlFeeRepository(db_session).add_rule_version(
        ELECTROCO_SERVICE_ID, FeeRule("FIXED", {"amount": "9.00"}),
        effective_from=AT + timedelta(days=1), staff_id=None)
    quote = service(db_session).quote(ELECTROCO_SERVICE_ID, "ELECTROCO", "ELECTRICITY",
                                      Decimal("100"), AT)
    assert quote.fee == Decimal("2.50")


def test_promotion_for_the_biller_gives_zero_fee_and_its_id(db_session):
    promotion_id = SqlFeeRepository(db_session).add_promotion(
        "AQUACO", AT - timedelta(days=1), AT + timedelta(days=1), staff_id=None)
    fees = service(db_session)
    water = fees.quote(AQUACO_WATER_SERVICE_ID, "AQUACO", "WATER", Decimal("120.50"), AT)
    electro = fees.quote(ELECTROCO_SERVICE_ID, "ELECTROCO", "ELECTRICITY", Decimal("10"), AT)
    assert (water.fee, water.total, water.promotion_id) == (
        Decimal("0.00"), Decimal("120.50"), promotion_id)
    assert electro.fee == Decimal("2.50")


def test_service_without_a_rule(db_session):
    with pytest.raises(FeeRuleNotFound) as err:
        service(db_session).quote(uuid4(), "GASCO", "WATER", Decimal("10"), AT)
    assert err.value.http_status == 409


def test_commission_rate_comes_from_the_rules(db_session):
    assert service(db_session).commission_for(Decimal("2.50")) == Decimal("1.00")
    assert service(db_session, Decimal("0.50")).commission_for(Decimal("2.50")) == Decimal("1.25")


def test_fee_rule_rows_are_never_updated(db_session):
    with pytest.raises(DBAPIError):
        db_session.execute(text("UPDATE fee_rule SET version = 99"))


def test_version_is_unique_per_service(db_session):
    with pytest.raises(IntegrityError):
        db_session.execute(text(
            "INSERT INTO fee_rule (id, service_id, version, strategy_type, parameters, "
            "effective_from, created_at) SELECT gen_random_uuid(), service_id, 1, 'FIXED', "
            "'{\"amount\": \"1\"}', now(), now() FROM fee_rule WHERE service_id = :s"
        ), {"s": ELECTROCO_SERVICE_ID})


def test_promotion_end_must_be_after_start(db_session):
    with pytest.raises(IntegrityError):
        SqlFeeRepository(db_session).add_promotion("AQUACO", AT, AT, staff_id=None)


def test_models_match_the_migrated_schema(connection):
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext

    from paylink.modules.fees_commissions.infrastructure.models import Base

    owned = set(Base.metadata.tables)

    def table_of(change):
        if isinstance(change, list):
            return change[0][2]
        obj = change[1]
        return getattr(obj, "name", None) if change[0].endswith("_table") else obj.table.name

    diff = [c for c in compare_metadata(MigrationContext.configure(connection), Base.metadata)
            if table_of(c) in owned]
    assert diff == []
