"""Hard case 3 (brief 2.7) at the biller level: AquaCo refuses with an error code.

Required: the payment becomes Failed, the hold is released and the customer gets an SMS with a
clear reason. Biller Integration's part, tested here: the refusal comes back as REFUSED (never
TIMEOUT, so Payment Processing may release the hold) with AquaCo's code and a reason a customer
can read. The Failed state, the release and the SMS are Payment Processing's (M2) and
Notifications' (M4) part of the same hard case.
"""
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from mock_billers import aquaco
from paylink.modules.biller_catalog.domain.seed import AQUACO_WATER_SERVICE_ID
from paylink.modules.biller_integration.api import BillerResultStatus
from paylink.modules.biller_integration.application.billers import BillerService
from paylink.modules.biller_integration.application.gateway import (
    BillerSettings,
    IntegrationRegistry,
)
from paylink.modules.biller_integration.infrastructure.aquaco import (
    AquaCoAdapter,
    AquaCoIntegration,
)
from tests.fakes.catalog import FakeCatalog
from tests.fakes.rules import FakeRulesProvider

WATER = FakeCatalog().get_service(AQUACO_WATER_SERVICE_ID)
INPUTS = {"account_number": "AQ123456"}


@pytest.fixture
def mock(monkeypatch):
    monkeypatch.setenv("AQUACO_LATENCY_MS", "0")
    return TestClient(aquaco.create_app())


@pytest.fixture
def billers(mock):
    class MockAquaCo(AquaCoIntegration):
        def create_gateway(self, settings):
            return AquaCoAdapter(mock)

    registry = IntegrationRegistry([MockAquaCo], {"AQUACO": BillerSettings("AQUACO", "x")})
    return BillerService(registry, FakeRulesProvider())


def test_aquaco_refuses_a_payment_above_the_bill(billers):
    result = billers.pay("PL-HC3-1", WATER, INPUTS, Decimal("500.00"))
    assert result.status == BillerResultStatus.REFUSED
    assert result.code == "AQUACO_31"
    assert result.reason == "The amount is more than your AquaCo water bill."


def test_aquaco_refuses_with_an_injected_error_code(billers, mock):
    mock.post("/_control", json={"mode": "refuse", "code": "40"})
    result = billers.pay("PL-HC3-2", WATER, INPUTS, Decimal("120.50"))
    assert (result.status, result.code) == (BillerResultStatus.REFUSED, "AQUACO_40")
    assert "suspended" in result.reason
    assert billers.query("PL-HC3-2", "AQUACO").code == "AQUACO_40"
