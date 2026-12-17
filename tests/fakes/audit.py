"""Fake admin audit log: keeps the records in memory (until M1 exposes the real one)."""
from dataclasses import dataclass, field
from uuid import UUID


@dataclass
class FakeAdminAudit:
    records: list[tuple[str, str, str, UUID]] = field(default_factory=list)
    fail: bool = False

    def record(self, action: str, reason: str, resource_type: str, resource_id: UUID) -> None:
        if self.fail:
            raise RuntimeError("audit write failed")
        self.records.append((action, reason, resource_type, resource_id))

    @property
    def actions(self) -> list[str]:
        return [r[0] for r in self.records]
