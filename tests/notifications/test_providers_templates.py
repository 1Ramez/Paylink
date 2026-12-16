import logging

import pytest

from paylink.modules.notifications.domain.templates import MESSAGE_TEMPLATES
from paylink.modules.notifications.infrastructure.providers import (
    MockPushProvider,
    MockSmsProvider,
    ProviderDown,
)


def test_sms_provider_defaults_to_logging_success(caplog, monkeypatch):
    monkeypatch.delenv("SMS_PROVIDER_MODE", raising=False)

    with caplog.at_level(logging.INFO):
        MockSmsProvider().send("+201000000000", "hello")

    assert "Mock SMS to +201000000000: hello" in caplog.text


def test_sms_provider_down_mode_raises_provider_down(monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER_MODE", "down")

    with pytest.raises(ProviderDown):
        MockSmsProvider().send("+201000000000", "hello")


def test_sms_provider_flaky_mode_fails_every_second_call(monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER_MODE", "flaky")
    provider = MockSmsProvider()

    provider.send("+201000000000", "first")
    with pytest.raises(ProviderDown):
        provider.send("+201000000000", "second")
    provider.send("+201000000000", "third")


def test_push_provider_logs_without_using_sms_mode(caplog, monkeypatch):
    monkeypatch.setenv("SMS_PROVIDER_MODE", "down")

    with caplog.at_level(logging.INFO):
        MockPushProvider().send("push-token", "hello")

    assert "Mock push to push-token: hello" in caplog.text


def test_english_templates_include_reference_amount_and_failure_reason():
    templates = MESSAGE_TEMPLATES["en"]

    assert "{reference}" in templates["PAYMENT_COMPLETED"]
    assert "{amount}" in templates["PAYMENT_COMPLETED"]
    assert "{reference}" in templates["PAYMENT_FAILED"]
    assert "{amount}" in templates["PAYMENT_FAILED"]
    assert "{reason}" in templates["PAYMENT_FAILED"]
