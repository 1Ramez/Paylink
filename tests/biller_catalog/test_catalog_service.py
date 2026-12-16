from decimal import Decimal
from uuid import uuid4

import pytest

from paylink.modules.biller_catalog.application.catalog_service import CatalogService
from paylink.modules.biller_catalog.domain.entities import Biller, Service, ServiceCategory
from paylink.shared.errors import DomainError


class BillerRepo:
    def __init__(self, biller):
        self.biller = biller

    def get(self, biller_id):
        return self.biller if biller_id == self.biller.id else None

    def list_active(self):
        return [self.biller] if self.biller.active else []

    def list_all(self):
        return [self.biller]

    def save(self, biller):
        self.biller = biller


class ServiceRepo:
    def __init__(self, services=None):
        self.services = {service.id: service for service in (services or [])}

    def get(self, service_id):
        return self.services.get(service_id)

    def list_active_by_biller(self, biller_id):
        return [s for s in self.services.values() if s.biller_id == biller_id and s.active]

    def list_all_by_biller(self, biller_id):
        return [s for s in self.services.values() if s.biller_id == biller_id]

    def save(self, service):
        self.services[service.id] = service


def make_service(biller_id, **overrides):
    values = dict(
        id=uuid4(), biller_id=biller_id, code="POWER", name="Electricity",
        category=ServiceCategory.ELECTRICITY, min_amount=Decimal("5.00"),
        max_amount=Decimal("100.00"), active=True,
    )
    values.update(overrides)
    return Service(**values)


def setup_catalog(biller_active=True):
    biller = Biller(uuid4(), "ELECTROCO", "ElectroCo", biller_active)
    service = make_service(biller.id)
    billers, services = BillerRepo(biller), ServiceRepo([service])
    return CatalogService(billers, services), biller, service, services


def test_get_service_returns_frozen_public_contract_shape():
    catalog, biller, service, _ = setup_catalog()
    info = catalog.get_service(service.id)
    assert (info.service_id, info.biller_code, info.category) == (
        service.id, biller.code, "ELECTRICITY"
    )
    assert info.min_amount == Decimal("5.00")
    assert info.max_amount == Decimal("100.00")
    assert info.active is True


def test_disabled_biller_is_hidden_from_customer_service_listing():
    catalog, biller, service, _ = setup_catalog(biller_active=False)
    assert catalog.list_services_for_biller(biller.id) == []
    admin_services = catalog.list_services_for_biller(biller.id, include_inactive=True)
    assert admin_services[0].service_id == service.id


def test_create_service_rejects_inverted_amount_range():
    catalog, biller, _, _ = setup_catalog()
    with pytest.raises(DomainError) as error:
        catalog.add_service(
            biller.id, "BAD", "Bad range", "ELECTRICITY",
            Decimal("20.00"), Decimal("10.00"),
        )
    assert error.value.code == "INVALID_AMOUNT_RANGE"


def test_update_service_rejects_inverted_amount_range_without_saving():
    catalog, _, service, repo = setup_catalog()
    with pytest.raises(DomainError) as error:
        catalog.update_service(service.id, min_amount=Decimal("101.00"))
    assert error.value.code == "INVALID_AMOUNT_RANGE"
    assert repo.get(service.id).min_amount == Decimal("5.00")


def test_update_service_accepts_valid_amount_range():
    catalog, _, service, _ = setup_catalog()
    catalog.update_service(service.id, min_amount=Decimal("10.00"), max_amount=Decimal("200.00"))
    updated = catalog.get_service(service.id)
    assert updated.min_amount == Decimal("10.00")
    assert updated.max_amount == Decimal("200.00")
