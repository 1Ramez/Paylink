"""FakeBillers (for M2) behaves like the real Billers interface."""
from decimal import Decimal

import pytest

from paylink.modules.biller_catalog.domain.seed import (
    AQUACO_WATER_SERVICE_ID,
    ELECTROCO_SERVICE_ID,
    TOPUPNET_SERVICE_ID,
)
from paylink.modules.biller_integration.api import (
    BillerResult,
    BillerResultStatus,
    Billers,
    UnsupportedBiller,
)
from tests.fakes.billers import FakeBillers
from tests.fakes.catalog import FakeCatalog

CATALOG = FakeCatalog()


def test_fake_is_a_billers():
    assert isinstance(FakeBillers(), Billers)


def test_defaults_paid_and_topupnet_accepted():
    billers = FakeBillers()
    electro = CATALOG.get_service(ELECTROCO_SERVICE_ID)
    topup = CATALOG.get_service(TOPUPNET_SERVICE_ID)
    assert billers.pay("PL-1", electro, {}, Decimal("1")).status == BillerResultStatus.PAID
    assert billers.pay("PL-2", topup, {}, Decimal("1")).status == BillerResultStatus.ACCEPTED
    assert billers.inquire(topup, {}).amount_due is None
    assert billers.query("PL-1", "ELECTROCO").status == BillerResultStatus.TIMEOUT


def test_programmed_answers():
    billers = FakeBillers()
    water = CATALOG.get_service(AQUACO_WATER_SERVICE_ID)
    billers.answer("AQUACO", BillerResult.refused("AQUACO_31", "too much"))
    billers.answer_reference("PL-9", BillerResult.timeout())
    billers.query_answer("PL-9", BillerResult.paid())
    assert billers.pay("PL-8", water, {}, Decimal("1")).code == "AQUACO_31"
    assert billers.pay("PL-9", water, {}, Decimal("1")).status == BillerResultStatus.TIMEOUT
    assert billers.query("PL-9", "AQUACO").status == BillerResultStatus.PAID
    with pytest.raises(UnsupportedBiller):
        FakeBillers(supported={"ELECTROCO"}).pay("PL-7", water, {}, Decimal("1"))


def test_fake_payment_results_is_a_payment_results():
    from paylink.modules.payment_processing.api import PaymentResults
    from tests.fakes.payment_results import FakePaymentResults

    assert isinstance(FakePaymentResults(), PaymentResults)
