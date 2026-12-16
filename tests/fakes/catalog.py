"""Fake Catalog for testing.

Provides a programmable catalog implementation for unit tests.
"""
from decimal import Decimal
from typing import Any
from uuid import UUID

from paylink.modules.biller_catalog.api import ServiceInfo
from paylink.modules.biller_catalog.domain.entities import (
    InvalidServiceInput,
    ServiceNotFound,
)
from paylink.modules.biller_catalog.domain.seed_ids import (
    AQUACO_CODE,
    AQUACO_WATER_SERVICE_ID,
    ELECTROCO_CODE,
    ELECTROCO_ELECTRICITY_SERVICE_ID,
    NETCO_CODE,
    NETCO_INTERNET_SERVICE_ID,
    TOPUPNET_CODE,
    TOPUPNET_MOBILE_SERVICE_ID,
)


class FakeCatalog:
    """Fake catalog for testing.

    Provides default services for the four billers.
    Can be customized per test.
    """

    def __init__(self) -> None:
        self._services: dict[UUID, ServiceInfo] = {}
        self._setup_defaults()

    def _setup_defaults(self) -> None:
        """Set up default services matching the seed data."""
        self._services[ELECTROCO_ELECTRICITY_SERVICE_ID] = ServiceInfo(
            service_id=ELECTROCO_ELECTRICITY_SERVICE_ID,
            biller_code=ELECTROCO_CODE,
            category="ELECTRICITY",
            input_fields=[
                {
                    "name": "meter_number",
                    "label": "Meter Number",
                    "pattern": "^[0-9]{10}$",
                    "required": True,
                }
            ],
            min_amount=Decimal("5.00"),
            max_amount=Decimal("10000.00"),
            active=True,
        )

        self._services[AQUACO_WATER_SERVICE_ID] = ServiceInfo(
            service_id=AQUACO_WATER_SERVICE_ID,
            biller_code=AQUACO_CODE,
            category="WATER",
            input_fields=[
                {
                    "name": "account_number",
                    "label": "Account Number",
                    "pattern": "^[A-Z]{2}[0-9]{8}$",
                    "required": True,
                }
            ],
            min_amount=Decimal("5.00"),
            max_amount=Decimal("10000.00"),
            active=True,
        )

        self._services[TOPUPNET_MOBILE_SERVICE_ID] = ServiceInfo(
            service_id=TOPUPNET_MOBILE_SERVICE_ID,
            biller_code=TOPUPNET_CODE,
            category="MOBILE",
            input_fields=[
                {
                    "name": "phone_number",
                    "label": "Phone Number",
                    "pattern": "^01[0-9]{9}$",
                    "required": True,
                }
            ],
            min_amount=Decimal("5.00"),
            max_amount=Decimal("10000.00"),
            active=True,
        )

        self._services[NETCO_INTERNET_SERVICE_ID] = ServiceInfo(
            service_id=NETCO_INTERNET_SERVICE_ID,
            biller_code=NETCO_CODE,
            category="INTERNET",
            input_fields=[
                {
                    "name": "subscription_id",
                    "label": "Subscription ID",
                    "pattern": "^NET[0-9]{7}$",
                    "required": True,
                }
            ],
            min_amount=Decimal("5.00"),
            max_amount=Decimal("10000.00"),
            active=True,
        )

    def add_service(self, service: ServiceInfo) -> None:
        """Add or replace a service."""
        self._services[service.service_id] = service

    def disable_service(self, service_id: UUID) -> None:
        """Disable a service."""
        if service_id in self._services:
            old = self._services[service_id]
            self._services[service_id] = ServiceInfo(
                service_id=old.service_id,
                biller_code=old.biller_code,
                category=old.category,
                input_fields=old.input_fields,
                min_amount=old.min_amount,
                max_amount=old.max_amount,
                active=False,
            )

    def get_service(self, service_id: UUID) -> ServiceInfo:
        """Get service by ID. Raises ServiceNotFound if not found."""
        if service_id not in self._services:
            raise ServiceNotFound(service_id)
        return self._services[service_id]

    def get_service_for_payment(self, service_id: UUID) -> ServiceInfo:
        """Get service, raising if disabled."""
        from paylink.modules.biller_catalog.domain.entities import ServiceDisabled

        service = self.get_service(service_id)
        if not service.active:
            raise ServiceDisabled(service_id)
        return service

    def validate_inputs(self, service_id: UUID, inputs: dict[str, Any]) -> None:
        """Validate inputs for a service."""
        import re

        service = self.get_service(service_id)
        for field in service.input_fields:
            value = inputs.get(field["name"])
            if field["required"] and not value:
                raise InvalidServiceInput(
                    f"Missing required field: {field['label']}",
                    {"field": field["name"]},
                )
            if value and field["pattern"]:
                if not re.match(field["pattern"], str(value)):
                    raise InvalidServiceInput(
                        f"Invalid format for {field['label']}",
                        {"field": field["name"], "pattern": field["pattern"]},
                    )
