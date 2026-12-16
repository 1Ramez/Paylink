"""Ports (interfaces) for the biller_catalog module."""
from typing import Protocol
from uuid import UUID

from paylink.modules.biller_catalog.domain.entities import Biller, Service


class BillerRepository(Protocol):
    """Repository for billers."""

    def get(self, biller_id: UUID) -> Biller | None:
        """Get a biller by ID."""
        ...

    def get_by_code(self, code: str) -> Biller | None:
        """Get a biller by code."""
        ...

    def list_active(self) -> list[Biller]:
        """List all active billers."""
        ...

    def list_all(self) -> list[Biller]:
        """List all billers (including inactive)."""
        ...

    def save(self, biller: Biller) -> None:
        """Save a biller."""
        ...


class ServiceRepository(Protocol):
    """Repository for services."""

    def get(self, service_id: UUID) -> Service | None:
        """Get a service by ID."""
        ...

    def get_by_code(self, biller_id: UUID, code: str) -> Service | None:
        """Get a service by biller ID and service code."""
        ...

    def list_active_by_biller(self, biller_id: UUID) -> list[Service]:
        """List all active services for a biller."""
        ...

    def list_all_by_biller(self, biller_id: UUID) -> list[Service]:
        """List all services for a biller (including inactive)."""
        ...

    def save(self, service: Service) -> None:
        """Save a service."""
        ...
