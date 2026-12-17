"""Alembic: one branch per module, `alembic upgrade heads` applies all of them."""
import pytest
from alembic.script import ScriptDirectory
from sqlalchemy import text

from paylink.shared.db import MODULES
from tests.conftest import MIGRATION_BRANCHES_TO_APPLY, alembic_config


def test_every_module_has_its_own_branch_and_one_head():
    script = ScriptDirectory.from_config(alembic_config())

    labels = set()
    for revision in script.walk_revisions():
        labels.update(revision.branch_labels or ())
    assert set(MODULES) <= labels
    assert len(script.get_heads()) == len(MODULES)
    assert len(script.get_bases()) == len(MODULES)


def test_notification_and_reconciliation_revisions_depend_on_owner_tables():
    script = ScriptDirectory.from_config(alembic_config())

    notification_dependencies = script.get_revision("notifications_0001").dependencies
    reconciliation_dependencies = script.get_revision("reconciliation_0001").dependencies
    assert notification_dependencies == "payment_processing_0001"
    assert set(reconciliation_dependencies) == {
        "payment_processing_0001",
        "biller_catalog_0001",
    }


@pytest.mark.integration
def test_upgrade_heads_reaches_one_head_per_module(engine):
    script = ScriptDirectory.from_config(alembic_config())

    with engine.connect() as connection:
        applied = set(connection.execute(text("SELECT version_num FROM alembic_version")).scalars())

    expected = {
        script.get_revision(f"{module}@head").revision for module in MIGRATION_BRANCHES_TO_APPLY
    }
    assert applied == expected
