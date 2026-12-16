"""Fake Catalog with the seeded ElectroCo, AquaCo and TopUpNet services (in memory).

Payment tests (M2) use it instead of the database. It runs the real domain rules, so the
errors are the same as the real Catalog's.
"""
from copy import deepcopy
from uuid import UUID

from paylink.modules.biller_catalog.application.catalog import CatalogService
from paylink.modules.biller_catalog.domain.entities import Biller
from paylink.modules.biller_catalog.domain.seed_data import seeded_billers


class InMemoryBillerRepository:
    def __init__(self, billers: list[Biller] | None = None) -> None:
        self._billers = {b.id: b for b in (billers if billers is not None else seeded_billers())}

    def get(self, biller_id: UUID) -> Biller | None:
        return deepcopy(self._billers.get(biller_id))

    def get_by_code(self, code: str) -> Biller | None:
        return deepcopy(next((b for b in self._billers.values() if b.code == code), None))

    def find_by_service(self, service_id: UUID) -> Biller | None:
        for biller in self._billers.values():
            if any(s.id == service_id for s in biller.services):
                return deepcopy(biller)
        return None

    def list(self, include_inactive: bool = False) -> list[Biller]:
        billers = sorted(self._billers.values(), key=lambda b: b.code)
        return [deepcopy(b) for b in billers if include_inactive or b.active]

    def save(self, biller: Biller) -> None:
        self._billers[biller.id] = deepcopy(biller)


class FakeCatalog(CatalogService):
    def __init__(self, billers: list[Biller] | None = None) -> None:
        super().__init__(InMemoryBillerRepository(billers))

    def disable_biller(self, code: str) -> None:
        biller = self.billers.get_by_code(code)
        biller.disable()
        self.billers.save(biller)

