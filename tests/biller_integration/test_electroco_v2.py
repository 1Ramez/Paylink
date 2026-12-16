"""ElectroCo API v2 change request (work item 16): new field names, amounts in piasters and
signed requests, absorbed by the ElectroCo integration only. Same BillerResult as v1."""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from mock_billers import electroco
from paylink.modules.biller_integration.api import BillerResultStatus, BillNotFound
from paylink.modules.biller_integration.application.gateway import BillerSettings
from paylink.modules.biller_integration.infrastructure.electroco import (
    ElectroCoAdapter,
    ElectroCoIntegration,
)
from paylink.modules.biller_integration.infrastructure.electroco_v2 import (
    ElectroCoV2Adapter,
    piasters,
    pounds,
)

METER = {"meter_number": "12345678"}


@pytest.fixture
def mock():
    return TestClient(electroco.create_app(secret="v2-secret"))


@pytest.fixture
def adapter(mock):
    return ElectroCoV2Adapter(mock, secret="v2-secret")


def test_amount_conversion_is_exact():
    assert piasters(Decimal("350.00")) == 35000
    assert piasters(Decimal("0.01")) == 1
    assert pounds(35050) == Decimal("350.50")
    with pytest.raises(ValueError):
        piasters(Decimal("1.005"))


def test_v2_inquiry_returns_pounds(adapter):
    assert adapter.inquire("ELECTRICITY_BILL", METER).amount_due == Decimal("350.00")


def test_v2_unknown_meter(adapter):
    with pytest.raises(BillNotFound):
        adapter.inquire("ELECTRICITY_BILL", {"meter_number": "11110000"})


def test_v2_pay_sends_piasters_and_query_agrees(adapter, mock):
    result = adapter.pay("PL-V2-1", "ELECTRICITY_BILL", METER, Decimal("352.50"))
    assert result.status == BillerResultStatus.PAID
    settled = mock.get(f"/_settlements/{mock.app.state.mock.payments['PL-V2-1'].paid_at.date()}")
    assert "PL-V2-1,352.50" in settled.text
    assert adapter.query("PL-V2-1").status == BillerResultStatus.PAID
    assert adapter.query("PL-NONE").code == "NOT_FOUND_AT_BILLER"


def test_v2_refusal(adapter, mock):
    mock.post("/_control", json={"mode": "refuse", "code": "E501"})
    result = adapter.pay("PL-V2-2", "ELECTRICITY_BILL", METER, Decimal("10.00"))
    assert (result.status, result.code) == (BillerResultStatus.REFUSED, "ELECTROCO_E501")


def test_a_wrong_secret_is_refused_by_electroco(mock):
    wrong = ElectroCoV2Adapter(mock, secret="nope")
    with pytest.raises(Exception, match="signature"):
        wrong.inquire("ELECTRICITY_BILL", METER)


def test_configuration_picks_the_api_version():
    v1 = BillerSettings("ELECTROCO", "http://e", {"api_version": "v1", "secret": "s"})
    v2 = BillerSettings("ELECTROCO", "http://e", {"api_version": "v2", "secret": "s"})
    assert isinstance(ElectroCoIntegration().create_gateway(v1), ElectroCoAdapter)
    assert isinstance(ElectroCoIntegration().create_gateway(v2), ElectroCoV2Adapter)
