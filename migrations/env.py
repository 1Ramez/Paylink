"""Alembic environment shared by all module branches.

The database URL is, in order: the `sqlalchemy.url` set by the caller (tests), then the
DATABASE_URL environment variable (paylink.config). target_metadata is the list of every
module's own metadata, so autogenerate sees each module's tables.
"""
import importlib
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

from paylink import config as app_config
from paylink.shared.db import MODULES, make_engine

config = context.config
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)


def module_metadata() -> list:
    metadata = []
    for module in MODULES:
        try:
            models = importlib.import_module(f"paylink.modules.{module}.infrastructure.models")
        except ModuleNotFoundError as exc:
            if exc.name and exc.name.startswith(f"paylink.modules.{module}"):
                continue
            raise
        metadata.append(models.Base.metadata)
    return metadata


target_metadata = module_metadata()


def database_url() -> str:
    return config.get_main_option("sqlalchemy.url") or app_config.DATABASE_URL


def run_migrations_offline() -> None:
    context.configure(url=database_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = make_engine(database_url(), poolclass=pool.NullPool)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
