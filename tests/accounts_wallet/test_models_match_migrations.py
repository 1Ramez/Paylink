"""The SQLAlchemy models and the Alembic migrations describe the same tables."""
import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext

from paylink.modules.accounts_wallet.infrastructure.models import Base


@pytest.mark.integration
def test_accounts_wallet_models_match_the_migrated_schema(connection):
    context = MigrationContext.configure(connection)
    owned = set(Base.metadata.tables)

    diff = [
        change for change in compare_metadata(context, Base.metadata)
        if not (change[0] == "remove_table" and change[1].name not in owned)
    ]

    assert diff == []
