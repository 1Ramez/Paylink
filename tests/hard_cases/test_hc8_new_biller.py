"""Hard case 8 (brief 2.7, NFR-06): a new biller must be added.

Required: only a new integration and configuration are added; existing modules are unchanged.
Here GasCo is added with: one BillerIntegration subclass (its adapter), its settings, and its
catalog rows through the admin use case. BillerService, the Billers interface, the catalog code
and the other adapters are used as they are.
"""
from decimal import Decimal

from paylink.modules.biller_catalog.application.admin import AddBiller, AddService, NewService
from paylink.modules.biller_catalog.application.catalog import CatalogService
from paylink.modules.biller_catalog.domain.entities import InputField
from paylink.modules.biller_integration.api import BillerResult, BillerResultStatus, BillInquiry
from paylink.modules.biller_integration.application.billers import BillerService
from paylink.modules.biller_integration.application.gateway import (
    BillerIntegration,
    BillerSettings,
    IntegrationRegistry,
)
from paylink.modules.biller_integration.infrastructure.settings import load_settings
from paylink.modules.biller_integration.infrastructure.wiring import INTEGRATIONS
from tests.fakes.audit import FakeAdminAudit
from tests.fakes.catalog import InMemoryBillerRepository
from tests.fakes.rules import FakeRulesProvider


# ---- the only new code: GasCo's adapter and its integration (Factory Method) ----
class GasCoAdapter:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url

    def inquire(self, service_code, input_values):
        return BillInquiry(Decimal("75.00"), "Gas Customer")

    def pay(self, reference, service_code, input_values, amount):
        return BillerResult.paid(f"GAS-{reference}")

    def query(self, reference):
        return BillerResult.paid(f"GAS-{reference}")


class GasCoIntegration(BillerIntegration):
    biller_code = "GASCO"

    def create_gateway(self, settings: BillerSettings) -> GasCoAdapter:
        return GasCoAdapter(settings.base_url)


def test_a_new_biller_needs_only_an_integration_and_configuration():
    # configuration: catalog rows (admin use case) and the biller's settings
    repo = InMemoryBillerRepository()
    biller = AddBiller(repo, FakeAdminAudit()).execute("GASCO", "GasCo")
    service = AddService(repo, FakeAdminAudit()).execute(biller.id, NewService(
        "GAS_BILL", "Gas bill", "WATER", Decimal("10"), Decimal("2000"),
        (InputField("customer_code", "Customer code", r"G[0-9]{5}"),),
    ))
    settings = {**load_settings({}), "GASCO": BillerSettings("GASCO", "http://gasco:9000")}
    billers = BillerService(IntegrationRegistry([*INTEGRATIONS, GasCoIntegration], settings),
                            FakeRulesProvider())

    inputs = {"customer_code": "G12345"}
    gas = CatalogService(repo).validate_payment(service.id, inputs, Decimal("75.00"))

    assert billers.inquire(gas, {"customer_code": "G12345"}).amount_due == Decimal("75.00")
    result = billers.pay("PL-HC8-1", gas, {"customer_code": "G12345"}, Decimal("75.00"))
    assert (result.status, result.biller_reference) == (BillerResultStatus.PAID, "GAS-PL-HC8-1")
    assert billers.registry.biller_codes() == ["AQUACO", "ELECTROCO", "GASCO", "TOPUPNET"]
