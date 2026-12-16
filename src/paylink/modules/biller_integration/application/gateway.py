"""Adapter + Factory Method.

BillerGateway is the one interface every biller adapter offers (Adapter). Each biller has a
BillerIntegration subclass whose create_gateway() builds its own adapter (Factory Method), so
payment code never names a concrete adapter. Adding a biller = one new subclass + its settings
(hard case 8); nothing else changes.
"""
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Protocol, runtime_checkable

from paylink.modules.biller_integration.domain.errors import UnsupportedBiller
from paylink.modules.biller_integration.domain.result import BillerResult, BillInquiry


class BillerConnectionError(Exception):
    """The request never reached the biller (connection refused, DNS...): it was not received."""


class BillerProtocolError(Exception):
    """The biller answered something we cannot understand."""


@runtime_checkable
class BillerGateway(Protocol):
    def inquire(self, service_code: str, input_values: dict[str, str]) -> BillInquiry:
        """Raise BillNotFound when the biller has no bill for these inputs."""
        ...

    def pay(
        self, reference: str, service_code: str, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult: ...

    def query(self, reference: str) -> BillerResult: ...


@dataclass(frozen=True)
class BillerSettings:
    """Where a biller lives and its credentials (from the environment, see settings.py)."""

    biller_code: str
    base_url: str
    options: Mapping[str, str] = field(default_factory=dict)


class BillerIntegration(ABC):
    """Creator of the Factory Method. One subclass per biller (or per biller API version)."""

    biller_code: str

    @abstractmethod
    def create_gateway(self, settings: BillerSettings) -> BillerGateway:
        """The factory method: build this biller's adapter."""

    def gateway(
        self, settings: BillerSettings, timeout_seconds: Callable[[], float]
    ) -> BillerGateway:
        """The adapter wrapped with the shared timeout and logging decorators."""
        from paylink.modules.biller_integration.application.decorators import (
            LoggingGateway,
            TimeoutGateway,
        )

        inner = TimeoutGateway(self.create_gateway(settings), self.biller_code, timeout_seconds)
        return LoggingGateway(inner, self.biller_code)


class IntegrationRegistry:
    """Knows which integration serves which biller code; builds each gateway once."""

    def __init__(
        self,
        integrations: Iterable[type[BillerIntegration]],
        settings: Mapping[str, BillerSettings],
    ) -> None:
        self._integrations: dict[str, BillerIntegration] = {}
        for cls in integrations:
            if cls.biller_code in self._integrations:
                raise ValueError(f"two integrations for biller {cls.biller_code}")
            self._integrations[cls.biller_code] = cls()
        self._settings = dict(settings)
        self._gateways: dict[str, BillerGateway] = {}

    def biller_codes(self) -> list[str]:
        return sorted(self._integrations)

    def gateway(self, biller_code: str, timeout_seconds: Callable[[], float]) -> BillerGateway:
        if biller_code not in self._gateways:
            integration = self._integrations.get(biller_code)
            settings = self._settings.get(biller_code)
            if integration is None or settings is None:
                raise UnsupportedBiller(biller_code)
            self._gateways[biller_code] = integration.gateway(settings, timeout_seconds)
        return self._gateways[biller_code]
