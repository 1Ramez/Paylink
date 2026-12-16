"""The three live billers of the brief (section 2.4) with one service each, as domain objects.

Used by the fakes and the demo; the migration inserts the same rows.
"""
from decimal import Decimal

from paylink.modules.biller_catalog.domain.entities import (
    Biller,
    InputField,
    Service,
    ServiceCategory,
)
from paylink.modules.biller_catalog.domain.seed import (
    AQUACO_ACCOUNT_PATTERN,
    AQUACO_BILLER_ID,
    AQUACO_WATER_SERVICE_ID,
    EGYPT_MOBILE_PATTERN,
    ELECTROCO_BILLER_ID,
    ELECTROCO_SERVICE_ID,
    METER_PATTERN,
    TOPUPNET_BILLER_ID,
    TOPUPNET_SERVICE_ID,
)

MIN = Decimal("5.00")
MAX = Decimal("10000.00")
# [Guess] The brief gives no top-up ceiling; 1000.00 EGP keeps demo top-ups realistic.
TOPUP_MAX = Decimal("1000.00")


def seeded_billers() -> list[Biller]:
    return [
        Biller(ELECTROCO_BILLER_ID, "ELECTROCO", "ElectroCo", True, [Service(
            ELECTROCO_SERVICE_ID, ELECTROCO_BILLER_ID, "ELECTRICITY_BILL", "Electricity bill",
            ServiceCategory.ELECTRICITY, MIN, MAX, True,
            (InputField("meter_number", "Meter number", METER_PATTERN, True),),
        )]),
        Biller(AQUACO_BILLER_ID, "AQUACO", "AquaCo", True, [Service(
            AQUACO_WATER_SERVICE_ID, AQUACO_BILLER_ID, "WATER_BILL", "Water bill",
            ServiceCategory.WATER, MIN, MAX, True,
            (InputField("account_number", "Water account number", AQUACO_ACCOUNT_PATTERN, True),),
        )]),
        Biller(TOPUPNET_BILLER_ID, "TOPUPNET", "TopUpNet", True, [Service(
            TOPUPNET_SERVICE_ID, TOPUPNET_BILLER_ID, "MOBILE_TOPUP", "Mobile top-up",
            ServiceCategory.MOBILE, MIN, TOPUP_MAX, True,
            (InputField("phone_number", "Mobile number", EGYPT_MOBILE_PATTERN, True),),
        )]),
    ]
