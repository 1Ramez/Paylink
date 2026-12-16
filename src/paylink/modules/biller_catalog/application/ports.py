"""Ports of the catalog use cases (implemented in infrastructure/, faked in tests)."""
from typing import Protocol
from uuid import UUID

from paylink.modules.biller_catalog.domain.entities import Biller


class BillerRepository(Protocol):
    def get(self, biller_id: UUID) -> Biller | None: ...

    def get_by_code(self, code: str) -> Biller | None: ...

    def find_by_service(self, service_id: UUID) -> Biller | None:
        """The biller (with all its services) that owns this service."""
        ...

    def list(self, include_inactive: bool = False) -> list[Biller]: ...

    def save(self, biller: Biller) -> None:
        """Insert or update the biller and its services (and their input fields)."""
        ...


class AdminAuditLog(Protocol):
    """Writes one ADMINISTRATIVE audit record in the caller's transaction (FR-25).

    The actor is bound when the log is created. Implemented by M1's audit log.
    """

    def record(self, action: str, reason: str, resource_type: str, resource_id: UUID) -> None: ...
