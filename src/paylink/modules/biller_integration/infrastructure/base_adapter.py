"""Base adapter with common timeout and error handling (Decorator pattern for timeout/error mapping)."""
import logging
from decimal import Decimal
from functools import wraps
from typing import Any, Callable, TypeVar

import httpx

from paylink.modules.biller_integration.domain.result import (
    BillerResult,
    BillerResultStatus,
    InquiryResult,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")


def with_timeout_and_error_handling(
    operation: str,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator for timeout and error handling in biller adapters.

    Applies the rules from CLAUDE.md:
    - ConnectError -> REFUSED BILLER_UNAVAILABLE
    - Timeout, 5xx, bad response -> TIMEOUT (payment goes Unknown)
    """

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(self: "BaseHttpAdapter", *args: Any, **kwargs: Any) -> T:
            try:
                return func(self, *args, **kwargs)
            except httpx.ConnectError as e:
                logger.warning(
                    f"{self.biller_code} {operation} connection failed: {e}",
                    extra={"biller_code": self.biller_code, "operation": operation},
                )
                return _error_result(self.biller_code, operation, unavailable=True)  # type: ignore
            except httpx.TimeoutException as e:
                logger.warning(
                    f"{self.biller_code} {operation} timeout: {e}",
                    extra={"biller_code": self.biller_code, "operation": operation},
                )
                return _error_result(self.biller_code, operation)  # type: ignore
            except httpx.HTTPStatusError as e:
                if e.response.status_code >= 500:
                    logger.warning(
                        f"{self.biller_code} {operation} server error: {e.response.status_code}",
                        extra={"biller_code": self.biller_code, "operation": operation},
                    )
                    return _error_result(self.biller_code, operation)  # type: ignore
                raise
            except Exception as e:
                logger.exception(
                    f"{self.biller_code} {operation} unexpected error: {e}",
                    extra={"biller_code": self.biller_code, "operation": operation},
                )
                return _error_result(self.biller_code, operation)  # type: ignore

        return wrapper

    return decorator


def _error_result(biller_code: str, operation: str, unavailable: bool = False) -> BillerResult | InquiryResult:
    """Build the operation's public result type for a transport failure."""
    if unavailable:
        code = "BILLER_UNAVAILABLE"
        reason = f"{biller_code} is currently unavailable. Please try again later."
        status = BillerResultStatus.REFUSED
    else:
        code = "TIMEOUT"
        reason = f"{biller_code} did not respond in time. Please try again later."
        status = BillerResultStatus.TIMEOUT

    if operation == "inquiry":
        return InquiryResult(
            success=False, bill_amount=None, details=None, code=code, reason=reason
        )
    return BillerResult(status=status, code=code, reason=reason)


class BaseHttpAdapter:
    """Base class for HTTP-based biller adapters.

    Provides common functionality:
    - HTTP client with configured timeout
    - Error handling decorators
    - Logging
    """

    def __init__(self, biller_code: str, base_url: str, timeout: int = 10) -> None:
        self._biller_code = biller_code
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._client: httpx.Client | None = None

    @property
    def biller_code(self) -> str:
        return self._biller_code

    @property
    def client(self) -> httpx.Client:
        """Lazy HTTP client initialization."""
        if self._client is None:
            self._client = httpx.Client(
                base_url=self._base_url,
                timeout=self._timeout,
            )
        return self._client

    def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            self._client.close()
            self._client = None
