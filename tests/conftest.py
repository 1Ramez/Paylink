"""Shared fixtures.

Integration tests (marker `integration`) need PostgreSQL: set TEST_DATABASE_URL, for example
postgresql://paylink:paylink@localhost:5432/paylink_test. Without it they are skipped.
Alembic upgrades run once per test session; each test then runs inside a transaction that is rolled
back, so tests never see each other's data. CI may defer explicitly listed migration branches while
cross-module table dependencies are pending.
"""
import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine
from sqlalchemy.orm import Session, sessionmaker

from paylink.shared.db import MODULES, make_engine, sqlalchemy_url

ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
DEFERRED_MIGRATION_BRANCHES = frozenset(
    branch.strip()
    for branch in os.environ.get("PAYLINK_DEFERRED_MIGRATION_BRANCHES", "").split(",")
    if branch.strip()
)
UNKNOWN_DEFERRED_MIGRATION_BRANCHES = DEFERRED_MIGRATION_BRANCHES - set(MODULES)
if UNKNOWN_DEFERRED_MIGRATION_BRANCHES:
    raise ValueError(
        "Unknown deferred migration branches: "
        f"{sorted(UNKNOWN_DEFERRED_MIGRATION_BRANCHES)}"
    )
MIGRATION_BRANCHES_TO_APPLY = tuple(
    module for module in MODULES if module not in DEFERRED_MIGRATION_BRANCHES
)


def alembic_config(url: str | None = None) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.attributes["configure_logger"] = False
    if url:
        config.set_main_option("sqlalchemy.url", sqlalchemy_url(url).replace("%", "%%"))
    return config


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", "integration: needs PostgreSQL via TEST_DATABASE_URL (skipped when unset)"
    )
    config.addinivalue_line("markers", "slow: takes several seconds (real timeouts)")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if TEST_DATABASE_URL:
        return
    skip = pytest.mark.skip(reason="TEST_DATABASE_URL is not set")
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    if not TEST_DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    config = alembic_config(TEST_DATABASE_URL)
    for branch in MIGRATION_BRANCHES_TO_APPLY:
        command.upgrade(config, f"{branch}@head")
    test_engine = make_engine(TEST_DATABASE_URL)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def connection(engine: Engine) -> Iterator[Connection]:
    """One connection with an outer transaction that is always rolled back."""
    conn = engine.connect()
    outer = conn.begin()
    yield conn
    outer.rollback()
    conn.close()


@pytest.fixture
def session_factory(connection: Connection) -> sessionmaker[Session]:
    """Sessions bound to the test connection: their commit/rollback only touch a SAVEPOINT."""
    return sessionmaker(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )


@pytest.fixture
def db_session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    session = session_factory()
    yield session
    session.close()
