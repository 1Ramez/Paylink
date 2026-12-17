"""SessionRulesProvider: reads app_setting on every current() call, in the caller's session,
so an admin change applies to the next payment with no restart (FR-24)."""
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from paylink.modules.fees_commissions.api import BusinessRules
from paylink.modules.fees_commissions.application.settings import rules_from
from paylink.modules.fees_commissions.infrastructure.models import AppSettingRow


class SessionRulesProvider:
    def __init__(self, session: Session) -> None:
        self.session = session

    def stored(self) -> dict[str, Any]:
        rows = self.session.execute(select(AppSettingRow).order_by(AppSettingRow.key)).scalars()
        return {row.key: row.value for row in rows}

    def current(self) -> BusinessRules:
        return rules_from(self.stored())

    def set(self, key: str, value: Any, staff_id: UUID | None) -> None:
        row = self.session.get(AppSettingRow, key, with_for_update=True)
        if row is None:
            row = AppSettingRow(key=key)
            self.session.add(row)
        row.value, row.updated_by_staff_id = value, staff_id
        row.updated_at = datetime.now(UTC)
        self.session.flush()
