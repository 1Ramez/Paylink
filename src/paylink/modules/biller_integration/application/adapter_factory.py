"""Adapter Factory: creates the right adapter for each biller (Factory Method pattern).

This is the "code before" structure for the Adapter + Factory pattern.
See docs/patterns/adapter-factory.md for the pattern documentation.
"""
from paylink.modules.biller_integration.application.ports import BillerAdapter
from paylink.modules.biller_integration.domain.result import BillerResult, BillerResultStatus


class UnsupportedBillerError(Exception):
    """Raised when no adapter exists for a biller code."""

    def __init__(self, biller_code: str) -> None:
        super().__init__(f"No adapter for biller: {biller_code}")
        self.biller_code = biller_code


class AdapterFactory:
    """Factory for creating biller adapters (Factory Method pattern).

    Usage:
        factory = AdapterFactory(settings)
        adapter = factory.get_adapter("ELECTROCO")
        result = adapter.pay(reference, service_code, inputs, amount)

    Adapters are created lazily and cached for the lifetime of the factory.
    """

    def __init__(self, settings: "BillerSettings | None" = None, rules_provider=None) -> None:
        """Initialize URLs from settings and business numbers from RulesProvider."""
        self._settings = settings or _default_settings()
        if rules_provider is None:
            from paylink.modules.fees_commissions.api import default_rules_provider

            rules_provider = default_rules_provider()
        self._rules_provider = rules_provider
        self._adapters: dict[str, BillerAdapter] = {}

    @property
    def _timeout_seconds(self) -> int:
        return self._rules_provider.current().biller_timeout_seconds

    def get_adapter(self, biller_code: str) -> BillerAdapter:
        """Get or create the adapter for a biller code.

        Raises UnsupportedBillerError if the biller is not supported.
        """
        if biller_code not in self._adapters:
            self._adapters[biller_code] = self._create_adapter(biller_code)
        return self._adapters[biller_code]

    def _create_adapter(self, biller_code: str) -> BillerAdapter:
        """Create an adapter for a biller code (Factory Method).

        This is where the mapping from biller codes to adapter classes lives.
        Adding a new biller means adding a case here and implementing the adapter.
        """
        # Simple if/elif structure - this is intentionally basic for the
        # "code before" commit showing the pattern application
        if biller_code == "ELECTROCO":
            from paylink.modules.biller_integration.infrastructure.electroco import (
                ElectroCoAdapter,
            )
            return ElectroCoAdapter(
                base_url=self._settings.electroco_url,
                timeout=self._timeout_seconds,
            )
        elif biller_code == "AQUACO":
            from paylink.modules.biller_integration.infrastructure.aquaco import (
                AquaCoAdapter,
            )
            return AquaCoAdapter(
                base_url=self._settings.aquaco_url,
                timeout=self._timeout_seconds,
            )
        elif biller_code == "TOPUPNET":
            from paylink.modules.biller_integration.infrastructure.topupnet import (
                TopUpNetAdapter,
            )
            return TopUpNetAdapter(
                base_url=self._settings.topupnet_url,
                timeout=self._timeout_seconds,
                callback_url=self._settings.callback_url,
            )
        elif biller_code == "NETCO":
            # NetCo has no live inquiry (docs/questions-and-decisions.md #12)
            # For now, return a stub that times out
            from paylink.modules.biller_integration.infrastructure.netco import (
                NetCoAdapter,
            )
            return NetCoAdapter(
                timeout=self._timeout_seconds,
            )
        else:
            raise UnsupportedBillerError(biller_code)


class BillerSettings:
    """Settings for biller integrations.

    These come from environment variables in production.
    Business numbers (timeout, etc.) come from RulesProvider.
    """

    def __init__(
        self,
        electroco_url: str = "http://localhost:8001",
        aquaco_url: str = "http://localhost:8002",
        topupnet_url: str = "http://localhost:8003",
        callback_url: str = "http://localhost:8000/callbacks/topupnet",
        timeout_seconds: int | None = None,
    ) -> None:
        self.electroco_url = electroco_url
        self.aquaco_url = aquaco_url
        self.topupnet_url = topupnet_url
        self.callback_url = callback_url
        # Kept as an optional compatibility field; business timeout is read from RulesProvider.
        self.timeout_seconds = timeout_seconds


def _default_settings() -> BillerSettings:
    """Load settings from environment variables."""
    import os

    return BillerSettings(
        electroco_url=os.environ.get("ELECTROCO_URL", "http://localhost:8001"),
        aquaco_url=os.environ.get("AQUACO_URL", "http://localhost:8002"),
        topupnet_url=os.environ.get("TOPUPNET_URL", "http://localhost:8003"),
        callback_url=os.environ.get(
            "PAYLINK_CALLBACK_URL", "http://localhost:8000/callbacks/topupnet"
        ),
        timeout_seconds=None,
    )
