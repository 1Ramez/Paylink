"""Each adapter speaks its biller's protocol (against the mock billers) and answers with the
common BillerResult / BillInquiry (US-18, FR-15)."""
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient

from mock_billers import aquaco, electroco, topupnet
from paylink.modules.biller_integration.api import (
    BillerResult,
    BillerResultStatus,
    BillNotFound,
)
from paylink.modules.biller_integration.application.gateway import (
    BillerConnectionError,
    BillerGateway,
    BillerSettings,
)
from paylink.modules.biller_integration.infrastructure.aquaco import (
    AquaCoAdapter,
    AquaCoIntegration,
)
from paylink.modules.biller_integration.infrastructure.electroco import (
    ElectroCoAdapter,
    ElectroCoIntegration,
)
from paylink.modules.biller_integration.infrastructure.settings import load_settings
from paylink.modules.biller_integration.infrastructure.topupnet import (
    TopUpNetAdapter,
    TopUpNetIntegration,
)
from paylink.modules.biller_integration.infrastructure.wiring import INTEGRATIONS

METER = {"meter_number": "12345678"}
WATER = {"account_number": "AQ123456"}
PHONE = {"phone_number": "01012345678"}


@pytest.fixture
def electro():
    mock = TestClient(electroco.create_app())
    return ElectroCoAdapter(mock), mock


@pytest.fixture
def aqua(monkeypatch):
    monkeypatch.setenv("AQUACO_LATENCY_MS", "0")
    mock = TestClient(aquaco.create_app())
    return AquaCoAdapter(mock), mock


@pytest.fixture
def topup():
    mock = TestClient(topupnet.create_app(callback_delay_s=-1))
    return TopUpNetAdapter(mock, callback_url="http://app/callbacks/topupnet"), mock


# ---------------- ElectroCo (REST JSON) ----------------


def test_electroco_inquiry(electro):
    adapter, _ = electro
    bill = adapter.inquire("ELECTRICITY_BILL", METER)
    assert bill.amount_due == Decimal("350.00")
    assert bill.customer_name == "Demo Customer"


def test_electroco_unknown_meter_is_bill_not_found(electro):
    with pytest.raises(BillNotFound) as err:
        electro[0].inquire("ELECTRICITY_BILL", {"meter_number": "11110000"})
    assert err.value.details["biller_error_code"] == "E404"


def test_electroco_pay_is_confirmed_at_once_and_query_agrees(electro):
    adapter, _ = electro
    result = adapter.pay("PL-E1", "ELECTRICITY_BILL", METER, Decimal("350.00"))
    assert result.status == BillerResultStatus.PAID
    assert result.biller_reference.startswith("EC-")
    assert adapter.query("PL-E1") == result


def test_electroco_refusal_carries_code_and_reason(electro):
    adapter, mock = electro
    mock.post("/_control", json={"mode": "refuse", "code": "E500"})
    result = adapter.pay("PL-E2", "ELECTRICITY_BILL", METER, Decimal("10.00"))
    assert (result.status, result.code) == (BillerResultStatus.REFUSED, "ELECTROCO_E500")
    assert result.reason


def test_electroco_query_of_a_payment_it_never_got_is_refused(electro):
    result = electro[0].query("PL-NEVER")
    assert (result.status, result.code) == (BillerResultStatus.REFUSED, "NOT_FOUND_AT_BILLER")


def test_down_biller_means_not_received(electro):
    adapter, mock = electro
    mock.post("/_control", json={"mode": "down"})
    with pytest.raises(BillerConnectionError):
        adapter.pay("PL-E3", "ELECTRICITY_BILL", METER, Decimal("10.00"))


# ---------------- AquaCo (SOAP-style XML) ----------------


def test_aquaco_inquiry(aqua):
    assert aqua[0].inquire("WATER_BILL", WATER).amount_due == Decimal("120.50")


def test_aquaco_unknown_account(aqua):
    with pytest.raises(BillNotFound) as err:
        aqua[0].inquire("WATER_BILL", {"account_number": "AQ990000"})
    assert err.value.details["biller_error_code"] == "AQUACO_10"


def test_aquaco_pay_and_query(aqua):
    adapter, _ = aqua
    result = adapter.pay("PL-A1", "WATER_BILL", WATER, Decimal("120.50"))
    assert result.status == BillerResultStatus.PAID
    assert adapter.query("PL-A1").status == BillerResultStatus.PAID


def test_aquaco_refuses_above_the_bill_with_a_clear_reason(aqua):
    result = aqua[0].pay("PL-A2", "WATER_BILL", WATER, Decimal("500.00"))
    assert result == BillerResult.refused(
        "AQUACO_31", "The amount is more than your AquaCo water bill."
    )
    assert aqua[0].query("PL-A2").status == BillerResultStatus.REFUSED
    assert aqua[0].query("PL-A9").code == "NOT_FOUND_AT_BILLER"


# ---------------- TopUpNet (async) ----------------


def test_topupnet_inquiry_checks_the_number(topup):
    bill = topup[0].inquire("MOBILE_TOPUP", PHONE)
    assert bill.amount_due is None
    with pytest.raises(BillNotFound):
        topup[0].inquire("MOBILE_TOPUP", {"phone_number": "01012345999"})


def test_topupnet_pay_is_accepted_then_query_follows_the_final_result(topup):
    adapter, mock = topup
    result = adapter.pay("PL-T1", "MOBILE_TOPUP", PHONE, Decimal("50.00"))
    assert result.status == BillerResultStatus.ACCEPTED
    assert mock.get("/_callbacks").json()[0]["url"] == "http://app/callbacks/topupnet"
    assert adapter.query("PL-T1").status == BillerResultStatus.PAID
    assert adapter.query("PL-T9").code == "NOT_FOUND_AT_BILLER"


# ---------------- configuration ----------------


def test_settings_come_from_the_environment():
    settings = load_settings({"ELECTROCO_URL": "http://electroco:9000",
                              "TOPUPNET_CALLBACK_URL": "http://app:8000/callbacks/topupnet"})
    assert settings["ELECTROCO"].base_url == "http://electroco:9000"
    assert settings["AQUACO"].base_url == "http://localhost:9002"
    assert settings["TOPUPNET"].options["callback_url"] == "http://app:8000/callbacks/topupnet"


@pytest.mark.parametrize(
    ("integration", "adapter"),
    [(ElectroCoIntegration, ElectroCoAdapter), (AquaCoIntegration, AquaCoAdapter),
     (TopUpNetIntegration, TopUpNetAdapter)],
)
def test_each_integration_creates_its_own_adapter(integration, adapter):
    settings = load_settings({})[integration.biller_code]
    created = integration().create_gateway(settings)
    assert isinstance(created, adapter) and isinstance(created, BillerGateway)
    assert isinstance(created.client, httpx.Client)
    assert str(created.client.base_url).rstrip("/") == settings.base_url


def test_wiring_registers_the_three_live_billers():
    assert sorted(i.biller_code for i in INTEGRATIONS) == ["AQUACO", "ELECTROCO", "TOPUPNET"]


def test_real_connection_failure_is_not_received():
    adapter = ElectroCoIntegration().create_gateway(BillerSettings("ELECTROCO",
                                                                   "http://127.0.0.1:1"))
    with pytest.raises(BillerConnectionError):
        adapter.pay("PL-X", "ELECTRICITY_BILL", METER, Decimal("10.00"))


def test_default_billers_is_the_wired_biller_service():
    from paylink.modules.biller_integration.api import Billers, default_billers

    billers = default_billers()
    assert isinstance(billers, Billers)
    assert billers.registry.biller_codes() == ["AQUACO", "ELECTROCO", "TOPUPNET"]
