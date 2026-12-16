"""Factory Method + Decorator: one integration class per biller creates its adapter, and every
adapter is wrapped with the 10 s timeout (from the business rules) and logging."""
import logging
from dataclasses import replace
from decimal import Decimal

import pytest

from paylink.modules.biller_catalog.domain.seed import ELECTROCO_SERVICE_ID
from paylink.modules.biller_integration.api import (
    BillerResult,
    BillerResultStatus,
    Billers,
    BillerTimeout,
    BillerUnavailable,
    UnsupportedBiller,
)
from paylink.modules.biller_integration.application.billers import BillerService
from paylink.modules.biller_integration.application.decorators import (
    LoggingGateway,
    TimeoutGateway,
)
from paylink.modules.biller_integration.application.gateway import (
    BillerConnectionError,
    BillerSettings,
    IntegrationRegistry,
)
from paylink.modules.fees_commissions.api import BusinessRules
from tests.biller_integration.stubs import StubGateway, StubIntegration
from tests.fakes.catalog import FakeCatalog
from tests.fakes.rules import FakeRulesProvider

ELECTRO = FakeCatalog().get_service(ELECTROCO_SERVICE_ID)
STUB = replace(ELECTRO, biller_code="STUBCO", service_code="STUB_SERVICE")
SETTINGS = {"STUBCO": BillerSettings("STUBCO", "http://stub")}


def service_with(gateway: StubGateway, timeout: float = 1.0) -> BillerService:
    StubIntegration.gateway = gateway
    registry = IntegrationRegistry([StubIntegration], SETTINGS)
    rules = FakeRulesProvider(BusinessRules(biller_timeout_seconds=timeout))
    return BillerService(registry, rules)


def test_biller_service_is_a_billers():
    assert isinstance(service_with(StubGateway()), Billers)


def test_pay_goes_to_the_gateway_of_the_services_biller():
    gateway = StubGateway(BillerResult.paid("B-77"))
    result = service_with(gateway).pay("PL-1", STUB, {"meter_number": "1"}, Decimal("10.00"))
    assert result == BillerResult(BillerResultStatus.PAID, None, None, "B-77")
    assert gateway.calls == [("pay", "PL-1", "STUB_SERVICE", {"meter_number": "1"},
                              Decimal("10.00"))]


def test_unsupported_biller_is_refused_before_any_call():
    with pytest.raises(UnsupportedBiller) as err:
        service_with(StubGateway()).pay("PL-1", ELECTRO, {}, Decimal("10.00"))
    assert err.value.http_status == 404


def test_registry_builds_each_gateway_once_and_wraps_it():
    StubIntegration.gateway = StubGateway()
    registry = IntegrationRegistry([StubIntegration], SETTINGS)
    gateway = registry.gateway("STUBCO", timeout_seconds=lambda: 1.0)
    assert isinstance(gateway, LoggingGateway)
    assert isinstance(gateway.inner, TimeoutGateway)
    assert registry.gateway("STUBCO", timeout_seconds=lambda: 1.0) is gateway
    assert registry.biller_codes() == ["STUBCO"]


def test_two_integrations_for_one_biller_is_a_configuration_error():
    with pytest.raises(ValueError):
        IntegrationRegistry([StubIntegration, StubIntegration], SETTINGS)


def test_slow_pay_becomes_timeout_and_the_timeout_comes_from_the_rules():
    gateway = StubGateway(delay=0.5)
    result = service_with(gateway, timeout=0.1).pay("PL-2", STUB, {}, Decimal("10.00"))
    assert result.status == BillerResultStatus.TIMEOUT
    assert result.code == "BILLER_TIMEOUT"


def test_slow_query_becomes_timeout():
    result = service_with(StubGateway(delay=0.5), timeout=0.1).query("PL-2", "STUBCO")
    assert result.status == BillerResultStatus.TIMEOUT


def test_slow_inquiry_raises_biller_timeout():
    with pytest.raises(BillerTimeout) as err:
        service_with(StubGateway(delay=0.5), timeout=0.1).inquire(STUB, {})
    assert err.value.http_status == 504


def test_pay_that_never_reached_the_biller_is_refused_so_the_hold_can_be_released():
    gateway = StubGateway(error=BillerConnectionError("connection refused"))
    result = service_with(gateway).pay("PL-3", STUB, {}, Decimal("10.00"))
    assert (result.status, result.code) == (BillerResultStatus.REFUSED, "BILLER_UNREACHABLE")


def test_unexpected_error_during_pay_is_unknown_not_refused():
    result = service_with(StubGateway(error=RuntimeError("boom"))).pay(
        "PL-4", STUB, {}, Decimal("10.00")
    )
    assert result.status == BillerResultStatus.TIMEOUT
    assert result.code == "BILLER_ERROR"


def test_inquiry_on_a_down_biller_is_unavailable():
    with pytest.raises(BillerUnavailable) as err:
        service_with(StubGateway(error=BillerConnectionError("down"))).inquire(STUB, {})
    assert err.value.http_status == 503


def test_logging_gateway_logs_the_call_and_the_result(caplog):
    with caplog.at_level(logging.INFO, logger="paylink.billers"):
        service_with(StubGateway()).pay("PL-5", STUB, {}, Decimal("10.00"))
    assert any("STUBCO pay PL-5 -> PAID" in m for m in caplog.messages)


def test_result_constructors():
    assert BillerResult.refused("E12", "Amount above bill").status == BillerResultStatus.REFUSED
    assert BillerResult.accepted("T-1").is_final is False
    assert BillerResult.paid().is_final is True
    with pytest.raises(ValueError):
        BillerResult(BillerResultStatus.REFUSED, None, None)
