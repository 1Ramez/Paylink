"""FakeCatalog (used by M2's payment tests) behaves like the real Catalog interface."""
from decimal import Decimal
from uuid import uuid4

import pytest

from paylink.modules.biller_catalog.api import (
    AmountOutOfRange,
    Catalog,
    InvalidServiceInputs,
    ServiceDisabled,
    ServiceInfo,
    ServiceNotFound,
)
from paylink.modules.biller_catalog.domain.seed import (
    AQUACO_WATER_SERVICE_ID,
    ELECTROCO_SERVICE_ID,
    TOPUPNET_SERVICE_ID,
)
from tests.fakes.catalog import FakeCatalog


def test_fake_catalog_is_a_catalog():
    assert isinstance(FakeCatalog(), Catalog)


@pytest.mark.parametrize(
    ("service_id", "biller_code", "category", "field"),
    [
        (ELECTROCO_SERVICE_ID, "ELECTROCO", "ELECTRICITY", "meter_number"),
        (AQUACO_WATER_SERVICE_ID, "AQUACO", "WATER", "account_number"),
        (TOPUPNET_SERVICE_ID, "TOPUPNET", "MOBILE", "phone_number"),
    ],
)
def test_seeded_services(service_id, biller_code, category, field):
    info = FakeCatalog().get_service(service_id)
    assert isinstance(info, ServiceInfo)
    assert (info.biller_code, info.category, info.active) == (biller_code, category, True)
    assert [f.name for f in info.input_fields] == [field]


def test_unknown_service():
    with pytest.raises(ServiceNotFound):
        FakeCatalog().get_service(uuid4())


def test_validate_payment_checks_state_inputs_and_amount():
    catalog = FakeCatalog()
    ok = catalog.validate_payment(ELECTROCO_SERVICE_ID, {"meter_number": "12345678"}, Decimal("350"))
    assert ok.biller_code == "ELECTROCO"
    with pytest.raises(InvalidServiceInputs):
        catalog.validate_payment(ELECTROCO_SERVICE_ID, {}, Decimal("350"))
    with pytest.raises(AmountOutOfRange):
        catalog.validate_payment(ELECTROCO_SERVICE_ID, {"meter_number": "12345678"}, Decimal("1"))
    catalog.disable_biller("ELECTROCO")
    assert catalog.get_service(ELECTROCO_SERVICE_ID).active is False
    with pytest.raises(ServiceDisabled):
        catalog.validate_payment(ELECTROCO_SERVICE_ID, {"meter_number": "12345678"}, Decimal("350"))
