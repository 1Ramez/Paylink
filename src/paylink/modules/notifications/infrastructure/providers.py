"""Logging-only SMS and push providers for local development."""

import logging
import os

from paylink.modules.notifications.application.commands import ChannelProviderError

logger = logging.getLogger(__name__)
_SMS_MODES = frozenset({"ok", "down", "flaky"})


class ProviderDown(ChannelProviderError):
    """The mock provider simulates an unavailable delivery service."""


class MockSmsProvider:
    def __init__(self, mode: str | None = None) -> None:
        self.mode = (mode or os.getenv("SMS_PROVIDER_MODE", "ok")).strip().lower()
        if self.mode not in _SMS_MODES:
            raise ValueError(f"SMS_PROVIDER_MODE must be one of {sorted(_SMS_MODES)}")
        self._calls = 0

    def send(self, destination: str, body: str) -> None:
        self._calls += 1
        logger.info("Mock SMS to %s: %s", destination, body)
        if self.mode == "down" or (self.mode == "flaky" and self._calls % 2 == 0):
            raise ProviderDown("SMS provider is unavailable")


class MockPushProvider:
    def send(self, destination: str, body: str) -> None:
        logger.info("Mock push to %s: %s", destination, body)
