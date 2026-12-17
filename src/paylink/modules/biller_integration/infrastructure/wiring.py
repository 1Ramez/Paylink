"""Which integration serves which biller. A new biller = its integration class in this list
and its settings (hard case 8); payment code is not touched."""
from functools import lru_cache

from paylink.modules.biller_integration.application.billers import BillerService
from paylink.modules.biller_integration.application.gateway import (
    BillerIntegration,
    IntegrationRegistry,
)
from paylink.modules.biller_integration.infrastructure.aquaco import AquaCoIntegration
from paylink.modules.biller_integration.infrastructure.electroco import ElectroCoIntegration
from paylink.modules.biller_integration.infrastructure.settings import load_settings
from paylink.modules.biller_integration.infrastructure.topupnet import TopUpNetIntegration
from paylink.modules.fees_commissions.api import default_rules_provider

INTEGRATIONS: list[type[BillerIntegration]] = [
    ElectroCoIntegration,
    AquaCoIntegration,
    TopUpNetIntegration,
]


def build_registry() -> IntegrationRegistry:
    return IntegrationRegistry(INTEGRATIONS, load_settings())


@lru_cache(maxsize=1)
def default_biller_service() -> BillerService:
    return BillerService(build_registry(), default_rules_provider())
