"""Catalog persistence: tables, seed rows, repository round-trip and the real Catalog."""
from decimal import Decimal
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from paylink.modules.biller_catalog.api import Catalog, ServiceDisabled, catalog_for
from paylink.modules.biller_catalog.domain.entities import (
    Biller,
    InputField,
    Service,
    ServiceCategory,
)
from paylink.modules.biller_catalog.domain.seed import (
    AQUACO_WATER_SERVICE_ID,
    ELECTROCO_BILLER_ID,
    ELECTROCO_SERVICE_ID,
    TOPUPNET_SERVICE_ID,
)
from paylink.modules.biller_catalog.infrastructure.models import Base
from paylink.modules.biller_catalog.infrastructure.repository import SqlBillerRepository

pytestmark = pytest.mark.integration


def new_biller(code: str = "GASCO") -> Biller:
    biller_id = uuid4()
    biller = Biller(biller_id, code, "GasCo", True)
    biller.add_service(Service(
        uuid4(), biller_id, "GAS_BILL", "Gas bill", ServiceCategory.WATER,
        Decimal("10.00"), Decimal("500.00"), True,
        (InputField("customer_code", "Customer code", r"G[0-9]{5}", True),
         InputField("note", "Note", None, False)),
    ))
    return biller


def _table_of(change) -> str | None:
    if isinstance(change, list):  # column modifications come grouped
        return change[0][2]
    obj = change[1]
    return getattr(obj, "name", None) if change[0].endswith("_table") else obj.table.name


def test_models_match_the_migrated_schema(connection):
    context = MigrationContext.configure(connection)
    owned = set(Base.metadata.tables)
    diff = [
        change for change in compare_metadata(context, Base.metadata)
        if _table_of(change) in owned
    ]
    assert diff == []


def test_three_live_billers_are_seeded(db_session):
    billers = SqlBillerRepository(db_session).list()
    seeded = {b.code: [s.id for s in b.services] for b in billers}
    assert seeded["ELECTROCO"] == [ELECTROCO_SERVICE_ID]
    assert seeded["AQUACO"] == [AQUACO_WATER_SERVICE_ID]
    assert seeded["TOPUPNET"] == [TOPUPNET_SERVICE_ID]


def test_save_and_load_keeps_services_and_field_order(db_session):
    repo = SqlBillerRepository(db_session)
    biller = new_biller()
    repo.save(biller)
    db_session.expunge_all()

    loaded = repo.get_by_code("GASCO")
    assert loaded == biller
    assert [f.name for f in loaded.services[0].input_fields] == ["customer_code", "note"]
    assert repo.get(biller.id) == biller
    assert repo.find_by_service(biller.services[0].id) == biller


def test_save_updates_and_removes_input_fields(db_session):
    repo = SqlBillerRepository(db_session)
    biller = new_biller()
    repo.save(biller)
    biller.name = "GasCo Egypt"
    biller.services[0].input_fields = (InputField("customer_code", "Code", None, True),)
    biller.services[0].max_amount = Decimal("900.00")
    repo.save(biller)
    db_session.expunge_all()

    loaded = repo.get(biller.id)
    assert loaded.name == "GasCo Egypt"
    assert loaded.services[0].max_amount == Decimal("900.00")
    assert loaded.services[0].input_fields == (InputField("customer_code", "Code", None, True),)


def test_list_hides_disabled_billers_unless_asked(db_session):
    repo = SqlBillerRepository(db_session)
    biller = new_biller()
    biller.disable()
    repo.save(biller)
    assert "GASCO" not in [b.code for b in repo.list()]
    assert "GASCO" in [b.code for b in repo.list(include_inactive=True)]


def test_biller_code_is_unique(db_session):
    repo = SqlBillerRepository(db_session)
    repo.save(new_biller())
    with pytest.raises(IntegrityError):
        repo.save(new_biller())
        db_session.flush()


def test_database_refuses_min_above_max(db_session):
    with pytest.raises(IntegrityError):
        db_session.execute(text(
            "UPDATE service SET min_amount = 50000 WHERE id = :id"
        ), {"id": ELECTROCO_SERVICE_ID})


def test_real_catalog_reads_the_database(db_session):
    catalog = catalog_for(db_session)
    assert isinstance(catalog, Catalog)
    info = catalog.get_service(ELECTROCO_SERVICE_ID)
    assert (info.biller_id, info.category, info.active) == (
        ELECTROCO_BILLER_ID, "ELECTRICITY", True
    )
    repo = SqlBillerRepository(db_session)
    electroco = repo.get(ELECTROCO_BILLER_ID)
    electroco.disable()
    repo.save(electroco)
    with pytest.raises(ServiceDisabled):
        catalog.validate_payment(ELECTROCO_SERVICE_ID, {"meter_number": "12345678"}, Decimal("10"))
