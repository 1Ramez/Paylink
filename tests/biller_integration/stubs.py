"""Programmable in-memory gateways for the integration tests (no HTTP)."""
import time
from decimal import Decimal

from paylink.modules.biller_integration.api import BillerResult, BillInquiry
from paylink.modules.biller_integration.application.gateway import (
    BillerConnectionError,
    BillerGateway,
    BillerIntegration,
    BillerSettings,
)


class StubGateway:
    def __init__(self, result: BillerResult | None = None, delay: float = 0.0,
                 error: Exception | None = None) -> None:
        self.result = result
        self.delay = delay
        self.error = error
        self.calls: list[tuple] = []

    def _act(self, name: str, *args):
        self.calls.append((name, *args))
        time.sleep(self.delay)
        if self.error:
            raise self.error

    def inquire(self, service_code: str, input_values: dict[str, str]) -> BillInquiry:
        self._act("inquire", service_code, input_values)
        return BillInquiry(Decimal("350.00"), "Mona", {"period": "2026-11"})

    def pay(self, reference, service_code, input_values, amount) -> BillerResult:
        self._act("pay", reference, service_code, input_values, amount)
        return self.result or BillerResult.paid("B-1")

    def query(self, reference: str) -> BillerResult:
        self._act("query", reference)
        return self.result or BillerResult.paid("B-1")


class StubIntegration(BillerIntegration):
    biller_code = "STUBCO"
    gateway = StubGateway()

    def create_gateway(self, settings: BillerSettings) -> BillerGateway:
        return self.gateway


__all__ = ["BillerConnectionError", "StubGateway", "StubIntegration"]
