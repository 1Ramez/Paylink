"""BillerService: the Billers interface of api.py. Picks the biller's gateway and calls it."""
from decimal import Decimal

from paylink.modules.biller_catalog.api import ServiceInfo
from paylink.modules.biller_integration.application.gateway import (
    BillerGateway,
    IntegrationRegistry,
)
from paylink.modules.biller_integration.domain.result import BillerResult, BillInquiry
from paylink.modules.fees_commissions.api import RulesProvider


class BillerService:
    def __init__(self, registry: IntegrationRegistry, rules: RulesProvider) -> None:
        self.registry = registry
        self.rules = rules

    def _gateway(self, biller_code: str) -> BillerGateway:
        return self.registry.gateway(
            biller_code, lambda: self.rules.current().biller_timeout_seconds
        )

    def inquire(self, service: ServiceInfo, input_values: dict[str, str]) -> BillInquiry:
        return self._gateway(service.biller_code).inquire(service.service_code, input_values)

    def pay(
        self, reference: str, service: ServiceInfo, input_values: dict[str, str], amount: Decimal
    ) -> BillerResult:
        return self._gateway(service.biller_code).pay(
            reference, service.service_code, input_values, amount
        )

    def query(self, reference: str, biller_code: str) -> BillerResult:
        return self._gateway(biller_code).query(reference)
