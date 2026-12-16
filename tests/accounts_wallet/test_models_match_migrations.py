"""The SQLAlchemy models and the Alembic migrations describe the same tables."""
import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from paylink.modules.accounts_wallet.infrastructure.models import Base


def _table_of(change):
    if isinstance(change, list):  # column changes come as a list of tuples
        return change[0][2]
    obj = change[1]
    return getattr(obj, "name", None) if change[0].endswith("_table") else obj.table.name


@pytest.mark.integration
def test_accounts_wallet_models_match_the_migrated_schema(connection):
    context = MigrationContext.configure(connection)
    owned = set(Base.metadata.tables)

    diff = [
        change for change in compare_metadata(context, Base.metadata)
        if _table_of(change) in owned  # other modules' tables and indexes are theirs
    ]

    assert diff == []
