"""Database plumbing: engine, sessions and the unit of work.

Each module declares its OWN DeclarativeBase so it has its own metadata and its own Alembic
branch, for example in src/paylink/modules/accounts_wallet/infrastructure/models.py:

    from sqlalchemy.orm import DeclarativeBase

    class Base(DeclarativeBase):
        pass

    class Wallet(Base):
        __tablename__ = "wallet"
        ...

migrations/env.py collects Base.metadata from every module that has infrastructure/models.py.
"""
import os
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from paylink import config

MODULES = (
    "accounts_wallet",
    "fees_commissions",
    "biller_catalog",
    "biller_integration",
    "payment_processing",
    "fraud_checks",
    "notifications",
    "reconciliation",
)

SessionFactory = Callable[[], Session]


def sqlalchemy_url(url: str) -> str:
    """Use the psycopg 3 driver for plain postgresql:// URLs (Docker and .env use that form)."""
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


def make_engine(url: str | None = None, **kwargs) -> Engine:
    return create_engine(sqlalchemy_url(url or config.DATABASE_URL), pool_pre_ping=True, **kwargs)


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """The application engine, created on first use so importing the app needs no database.

    DB_POOL_SIZE and DB_MAX_OVERFLOW (per process) size the pool; keep
    workers x (size + overflow) under PostgreSQL's max_connections (100 by default)."""
    return make_engine(pool_size=int(os.environ.get("DB_POOL_SIZE", "5")),
                       max_overflow=int(os.environ.get("DB_MAX_OVERFLOW", "10")))


@lru_cache(maxsize=1)
def _default_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def get_session_factory() -> SessionFactory:
    """FastAPI dependency. Tests override it to run each test in a rolled-back transaction."""
    return _default_factory()


@contextmanager
def unit_of_work(factory: SessionFactory | None = None) -> Iterator[Session]:
    """One business transaction: commit if the block succeeds, roll back on any exception.

    Everything done with the yielded session (money movement, state change, audit record)
    commits together or not at all.
    """
    session = (factory or get_session_factory())()
    try:
        yield session
        session.commit()
    except BaseException:
        session.rollback()
        raise
    finally:
        session.close()
