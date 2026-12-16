"""InquireBill (FR-8, US-17): what the customer will pay before paying.

Order: the catalog checks the service and inputs (no biller call for bad inputs), the biller
says what is owed, the catalog checks the amount range, Fees gives the fee (promotions
included), total = amount + fee with exact decimals.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from uuid import UUID

from paylink.modules.biller_catalog.api import Catalog
from paylink.modules.biller_integration.api import Billers
from paylink.modules.fees_commissions.api import Fees
from paylink.shared.clock import Clock
from paylink.shared.errors import DomainError
from paylink.shared.money import to_money


class AmountRequired(DomainError):
    def __init__(self) -> None:
        super().__init__("AMOUNT_REQUIRED",
                         "This service has no bill: give the amount you want to pay.", 400)


@dataclass(frozen=True)
class BillQuote:
    service_id: UUID
    biller_code: str
    category: str
    bill_amount: Decimal
    fee: Decimal
    total: Decimal
    promotion_applied: bool
    customer_name: str | None
    details: dict[str, str] = field(default_factory=dict)


class InquireBill:
    def __init__(self, catalog: Catalog, billers: Billers, fees: Fees, clock: Clock) -> None:
        self.catalog = catalog
        self.billers = billers
        self.fees = fees
        self.clock = clock

    def execute(
        self, service_id: UUID, input_values: dict[str, str], amount: Decimal | None = None
    ) -> BillQuote:
        service = self.catalog.get_service(service_id)
        self.catalog.validate_payment(service_id, input_values, service.min_amount)
        bill = self.billers.inquire(service, input_values)
        chosen = bill.amount_due if bill.amount_due is not None else amount
        if chosen is None:
            raise AmountRequired()
        chosen = to_money(chosen)
        self.catalog.validate_payment(service_id, input_values, chosen)
        quote = self.fees.quote(service_id, service.biller_code, service.category, chosen,
                                self.clock.now())
        return BillQuote(
            service_id=service_id, biller_code=service.biller_code, category=service.category,
            bill_amount=chosen, fee=quote.fee, total=quote.total,
            promotion_applied=quote.promotion_id is not None,
            customer_name=bill.customer_name, details=dict(bill.details),
        )
