from decimal import Decimal

import httpx
import pytest

from paylink.modules.biller_integration.domain.result import (
    BillerResult,
    BillerResultStatus,
    InquiryResult,
)
from paylink.modules.biller_integration.infrastructure.aquaco import AquaCoAdapter
from paylink.modules.biller_integration.infrastructure.aquaco import AquaCoAdapter
from paylink.modules.biller_integration.infrastructure.electroco import ElectroCoAdapter


def adapter_with_response(adapter, handler):
    adapter._client = httpx.Client(
        transport=httpx.MockTransport(handler), base_url="http://biller.test"
    )
    return adapter


def test_inquiry_connection_error_returns_inquiry_result():
    def handler(_request):
        raise httpx.ConnectError("connection refused")

    adapter = adapter_with_response(ElectroCoAdapter("http://biller.test"), handler)
    result = adapter.inquire("POWER", {"meter_number": "1234567890"})
    assert isinstance(result, InquiryResult)
    assert result.success is False
    assert result.code == "BILLER_UNAVAILABLE"
    adapter.close()


def test_inquiry_server_error_returns_inquiry_result_timeout():
    def handler(_request):
        return httpx.Response(503, request=_request)

    adapter = adapter_with_response(ElectroCoAdapter("http://biller.test"), handler)
    result = adapter.inquire("POWER", {"meter_number": "1234567890"})
    assert isinstance(result, InquiryResult)
    assert result.success is False
    assert result.code == "TIMEOUT"
    adapter.close()


def test_payment_server_error_returns_timeout_result():
    def handler(request):
        return httpx.Response(503, request=request)

    adapter = adapter_with_response(ElectroCoAdapter("http://biller.test"), handler)
    result = adapter.pay("PAY-1", "POWER", {"meter_number": "1234567890"}, Decimal("10.00"))
    assert isinstance(result, BillerResult)
    assert result.status == BillerResultStatus.TIMEOUT
    adapter.close()


def test_aquaco_overpayment_maps_to_clear_refusal():
    body = (
        b"<?xml version='1.0'?><Envelope><Body><Response><Success>false</Success>"
        b"<ErrorCode>OVERPAYMENT</ErrorCode></Response></Body></Envelope>"
    )

    def handler(request):
        return httpx.Response(
            200, content=body, headers={"Content-Type": "application/xml"}, request=request
        )

    adapter = adapter_with_response(AquaCoAdapter("http://biller.test"), handler)
    result = adapter.pay(
        "PAY-2", "WATER", {"account_number": "WA12345678"}, Decimal("200.00")
    )
    assert result.status == BillerResultStatus.REFUSED
    assert result.code == "OVERPAYMENT"
    assert "exceeds the bill amount" in result.reason
    adapter.close()


def test_aquaco_refusal_inquiry_returns_inquiry_result():
    body = (
        b"<Envelope><Body><Response><Success>false</Success>"
        b"<ErrorCode>INVALID_ACCOUNT</ErrorCode></Response></Body></Envelope>"
    )

    def handler(request):
        return httpx.Response(200, content=body, request=request)

    adapter = adapter_with_response(AquaCoAdapter("http://biller.test"), handler)
    result = adapter.inquire("WATER", {"account_number": "WA00000000"})
    assert isinstance(result, InquiryResult)
    assert result.success is False
    assert result.code == "INVALID_ACCOUNT"
    adapter.close()


def test_adapter_factory_reads_timeout_from_rules_provider():
    from paylink.modules.biller_integration.application.adapter_factory import (
        AdapterFactory,
        BillerSettings,
    )

    class Rules:
        def current(self):
            class Current:
                biller_timeout_seconds = 7
            return Current()

    factory = AdapterFactory(
        BillerSettings(electroco_url="http://biller.test", timeout_seconds=99),
        rules_provider=Rules(),
    )
    adapter = factory.get_adapter("ELECTROCO")
    assert adapter._timeout == 7
    adapter.close()


def test_inquiry_timeout_returns_inquiry_result_not_payment_result():
    def handler(request):
        raise httpx.ReadTimeout("provider timed out", request=request)

    adapter = adapter_with_response(ElectroCoAdapter("http://biller.test"), handler)
    result = adapter.inquire("POWER", {"meter_number": "1234567890"})
    assert isinstance(result, InquiryResult)
    assert result.success is False
    assert result.code == "TIMEOUT"
    adapter.close()


def test_malformed_inquiry_response_maps_to_inquiry_timeout():
    def handler(request):
        return httpx.Response(200, content=b"not-json", request=request)

    adapter = adapter_with_response(ElectroCoAdapter("http://biller.test"), handler)
    result = adapter.inquire("POWER", {"meter_number": "1234567890"})
    assert isinstance(result, InquiryResult)
    assert result.success is False
    assert result.code == "TIMEOUT"
    adapter.close()


def test_factory_selects_and_caches_supported_adapters():
    from paylink.modules.biller_integration.application.adapter_factory import (
        AdapterFactory,
        BillerSettings,
        UnsupportedBillerError,
    )

    factory = AdapterFactory(BillerSettings())
    for code, expected in (
        ("ELECTROCO", ElectroCoAdapter),
        ("AQUACO", AquaCoAdapter),
    ):
        adapter = factory.get_adapter(code)
        assert isinstance(adapter, expected)
        assert factory.get_adapter(code) is adapter
        adapter.close()

    with pytest.raises(UnsupportedBillerError):
        factory.get_adapter("UNKNOWN")


def test_electroco_piasters_conversion_is_exact_decimal_to_integer():
    from paylink.modules.biller_integration.infrastructure.electroco import _egp_to_piasters

    assert _egp_to_piasters(Decimal("10.01")) == 1001
