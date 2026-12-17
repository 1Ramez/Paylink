"""Bill inquiry (FR-8, US-17): amount from the biller, fee from Fees, total = amount + fee."""
from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from paylink.main import app
from paylink.modules.biller_catalog.api import InvalidServiceInputs, ServiceDisabled
from paylink.modules.biller_catalog.domain.seed import (
    AQUACO_WATER_SERVICE_ID,
    ELECTROCO_SERVICE_ID,
    TOPUPNET_SERVICE_ID,
)
from paylink.modules.biller_integration.api import BillerUnavailable, BillNotFound
from paylink.modules.biller_integration.application.inquiry import (
    AmountRequired,
    InquireBill,
)
from paylink.modules.biller_integration.routes.dependencies import get_billers, get_fees_factory
from paylink.shared.clock import FixedClock
from paylink.shared.db import get_session_factory
from tests.biller_integration.stubs import StubGateway
from tests.fakes.catalog import FakeCatalog
from tests.fakes.fees import FakeFees

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


class FakeBillersForInquiry:
    def __init__(self, gateway: StubGateway, amount_due=Decimal("350.00")) -> None:
        self.gateway = gateway
        self.amount_due = amount_due

    def inquire(self, service, input_values):
        bill = self.gateway.inquire(service.service_code, input_values)
        return type(bill)(self.amount_due, bill.customer_name, bill.details)


def inquire(gateway=None, amount_due=Decimal("350.00"), catalog=None, fees=None):
    billers = FakeBillersForInquiry(gateway or StubGateway(), amount_due)
    return InquireBill(catalog or FakeCatalog(), billers, fees or FakeFees(), FixedClock(NOW))


def test_electricity_bill_shows_amount_fee_and_total():
    quote = inquire().execute(ELECTROCO_SERVICE_ID, {"meter_number": "12345678"})
    assert (quote.bill_amount, quote.fee, quote.total) == (
        Decimal("350.00"), Decimal("2.50"), Decimal("352.50")
    )
    assert (quote.biller_code, quote.category, quote.customer_name) == (
        "ELECTROCO", "ELECTRICITY", "Mona"
    )


def test_top_up_uses_the_amount_the_customer_chose():
    quote = inquire(amount_due=None).execute(
        TOPUPNET_SERVICE_ID, {"phone_number": "01012345678"}, Decimal("200.00")
    )
    assert (quote.bill_amount, quote.fee, quote.total) == (
        Decimal("200.00"), Decimal("3.00"), Decimal("203.00")
    )


def test_top_up_without_an_amount_is_refused():
    with pytest.raises(AmountRequired):
        inquire(amount_due=None).execute(TOPUPNET_SERVICE_ID, {"phone_number": "01012345678"})


def test_promotion_makes_the_fee_zero():
    fees = FakeFees(promotion=("AQUACO", datetime(2026, 12, 1, tzinfo=UTC),
                               datetime(2026, 12, 31, tzinfo=UTC)))
    quote = inquire(fees=fees, amount_due=Decimal("120.50")).execute(
        AQUACO_WATER_SERVICE_ID, {"account_number": "AQ123456"}
    )
    assert (quote.fee, quote.total, quote.promotion_applied) == (
        Decimal("0.00"), Decimal("120.50"), True
    )


def test_inputs_are_checked_before_the_biller_is_called():
    gateway = StubGateway()
    with pytest.raises(InvalidServiceInputs):
        inquire(gateway).execute(ELECTROCO_SERVICE_ID, {"meter_number": "abc"})
    assert gateway.calls == []


def test_disabled_service_cannot_be_inquired():
    catalog = FakeCatalog()
    catalog.disable_biller("ELECTROCO")
    with pytest.raises(ServiceDisabled):
        inquire(catalog=catalog).execute(ELECTROCO_SERVICE_ID, {"meter_number": "12345678"})


def _returning(value):
    def dependency():
        return value

    return dependency


# ---------------- endpoint ----------------

@pytest.mark.integration
class TestInquiryEndpoint:
    @pytest.fixture
    def client(self, session_factory):
        app.dependency_overrides[get_session_factory] = lambda: session_factory
        app.dependency_overrides[get_fees_factory] = lambda: (lambda session: FakeFees())
        app.dependency_overrides[get_billers] = lambda: FakeBillersForInquiry(StubGateway())
        yield TestClient(app)
        app.dependency_overrides.clear()

    HEADERS = {"X-User-Id": str(uuid4()), "X-Role": "CUSTOMER"}

    def test_inquiry(self, client):
        response = client.post("/inquiries", headers=self.HEADERS, json={
            "service_id": str(ELECTROCO_SERVICE_ID), "input_values": {"meter_number": "12345678"},
        })
        assert response.status_code == 200
        body = response.json()
        assert (body["bill_amount"], body["fee"], body["total"], body["currency"]) == (
            "350.00", "2.50", "352.50", "EGP"
        )

    def test_bad_inputs_are_400_with_the_fields(self, client):
        response = client.post("/inquiries", headers=self.HEADERS, json={
            "service_id": str(ELECTROCO_SERVICE_ID), "input_values": {"meter_number": "x"},
        })
        assert response.status_code == 400
        assert response.json()["error"]["details"]["fields"] == {
            "meter_number": "does not match the required format"
        }

    def test_biller_errors_keep_their_status(self, client):
        class Failing:
            def __init__(self, error):
                self.error = error

            def inquire(self, service, input_values):
                raise self.error

        for error, status in [(BillNotFound("ELECTROCO", "E404", "no bill"), 404),
                              (BillerUnavailable("ELECTROCO"), 503)]:
            failing = Failing(error)  # no default argument: FastAPI deep-copies those
            app.dependency_overrides[get_billers] = _returning(failing)
            response = client.post("/inquiries", headers=self.HEADERS, json={
                "service_id": str(ELECTROCO_SERVICE_ID),
                "input_values": {"meter_number": "12345678"},
            })
            assert response.status_code == status

    def test_inquiry_with_the_real_fee_rules(self, session_factory):
        app.dependency_overrides[get_session_factory] = lambda: session_factory
        app.dependency_overrides[get_billers] = _returning(
            FakeBillersForInquiry(StubGateway(), amount_due=None)
        )
        try:
            response = TestClient(app).post("/inquiries", headers=self.HEADERS, json={
                "service_id": str(TOPUPNET_SERVICE_ID),
                "input_values": {"phone_number": "01012345678"}, "amount": "50.00",
            })
        finally:
            app.dependency_overrides.clear()
        assert response.status_code == 200
        assert (response.json()["fee"], response.json()["total"]) == ("1.00", "51.00")
