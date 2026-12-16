"""Decorator: responsibilities added around ANY adapter without changing it.

TimeoutGateway enforces the biller timeout (BusinessRules.biller_timeout_seconds, 10 s) once
for every biller instead of repeating it in each adapter, and turns failures into the right
result. LoggingGateway logs every call and its result.
"""
import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from decimal import Decimal

from paylink.modules.biller_integration.application.gateway import (
    BillerConnectionError,
    BillerGateway,
)
from paylink.modules.biller_integration.domain.errors import BillerTimeout, BillerUnavailable
from paylink.modules.biller_integration.domain.result import BillerResult, BillInquiry
from paylink.shared.errors import DomainError

log = logging.getLogger("paylink.billers")
_POOL = ThreadPoolExecutor(max_workers=64, thread_name_prefix="biller")


class TimeoutGateway:
    def __init__(
        self, inner: BillerGateway, biller_code: str, timeout_seconds: Callable[[], float]
    ) -> None:
        self.inner = inner
        self.biller_code = biller_code
        self.timeout_seconds = timeout_seconds

    def _run(self, call, *args):
        return _POOL.submit(call, *args).result(timeout=self.timeout_seconds())

    def inquire(self, service_code: str, input_values: dict[str, str]) -> BillInquiry:
        try:
            return self._run(self.inner.inquire, service_code, input_values)
        except FutureTimeout as exc:
            raise BillerTimeout(self.biller_code) from exc
        except DomainError:
            raise
        except Exception as exc:  # down, or an answer we cannot read
            log.warning("%s inquiry failed: %r", self.biller_code, exc)
            raise BillerUnavailable(self.biller_code) from exc

    def pay(
        self, reference: str, service_code: str, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult:
        return self._result(self.inner.pay, reference, service_code, input_values, amount)

    def query(self, reference: str) -> BillerResult:
        return self._result(self.inner.query, reference)

    def _result(self, call, reference: str, *args) -> BillerResult:
        try:
            return self._run(call, reference, *args)
        except FutureTimeout:
            return BillerResult.timeout()
        except BillerConnectionError:
            # Never reached the biller, so it cannot have taken the money: safe to refuse.
            return BillerResult.refused(
                "BILLER_UNREACHABLE", "The biller could not be reached. No money was taken."
            )
        except Exception as exc:
            # The biller may or may not have the payment: Unknown, never Failed (section 2.5).
            log.exception("%s %s failed for %s", self.biller_code, call.__name__, reference)
            return BillerResult.timeout(
                "BILLER_ERROR", f"The biller gave an unexpected answer ({type(exc).__name__})."
            )


class LoggingGateway:
    def __init__(self, inner: BillerGateway, biller_code: str) -> None:
        self.inner = inner
        self.biller_code = biller_code

    def inquire(self, service_code: str, input_values: dict[str, str]) -> BillInquiry:
        log.info("%s inquire %s", self.biller_code, service_code)
        return self.inner.inquire(service_code, input_values)

    def pay(
        self, reference: str, service_code: str, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult:
        result = self.inner.pay(reference, service_code, input_values, amount)
        log.info("%s pay %s -> %s %s", self.biller_code, reference, result.status,
                 result.code or "")
        return result

    def query(self, reference: str) -> BillerResult:
        result = self.inner.query(reference)
        log.info("%s query %s -> %s %s", self.biller_code, reference, result.status,
                 result.code or "")
        return result
