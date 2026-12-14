"""Fixtures for accounts_wallet integration tests: API client on the rolled-back connection."""
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from paylink.main import app
from paylink.modules.accounts_wallet.routes.dependencies import get_clock
from paylink.shared.clock import FixedClock
from paylink.shared.db import get_session_factory

NOW = datetime(2026, 12, 15, 10, 0, tzinfo=UTC)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(NOW)


@pytest.fixture
def client(session_factory, clock):
    app.dependency_overrides[get_session_factory] = lambda: session_factory
    app.dependency_overrides[get_clock] = lambda: clock
    yield TestClient(app)
    app.dependency_overrides.clear()
