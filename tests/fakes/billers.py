"""Fake Billers (biller_integration.api.Billers) for M2's payment tests.

Programmable per reference or per biller: PAID, REFUSED, ACCEPTED or TIMEOUT, and the bill
amount for inquiries. Records every call.

    billers = FakeBillers()
    billers.answer("AQUACO", BillerResult.refused("AQUACO_31", "The amount is more than ..."))
    billers.answer_reference("PL-1", BillerResult.timeout())      # hard case 2
    billers.query_answer("PL-1", BillerResult.paid("B-1"))         # later re-query
"""
from decimal import Decimal

from paylink.modules.biller_catalog.api import ServiceInfo
from paylink.modules.biller_integration.api import (
    BillerResult,
    BillInquiry,
    BillNotFound,
    UnsupportedBiller,
)

SUPPORTED = {"ELECTROCO", "AQUACO", "TOPUPNET"}
DEFAULT_ANSWERS = {"TOPUPNET": BillerResult.accepted("TN-FAKE")}


class FakeBillers:
    def __init__(self, supported: set[str] | None = None) -> None:
        self.supported = set(supported or SUPPORTED)
        self._by_biller: dict[str, BillerResult] = dict(DEFAULT_ANSWERS)
        self._by_reference: dict[str, BillerResult] = {}
        self._queries: dict[str, BillerResult] = {}
        self._bills: dict[str, Decimal | None] = {"TOPUPNET": None}
        self.missing_bills: set[str] = set()
        self.calls: list[tuple] = []

    # ---- programming ----
    def answer(self, biller_code: str, result: BillerResult) -> None:
        self._by_biller[biller_code] = result

    def answer_reference(self, reference: str, result: BillerResult) -> None:
        self._by_reference[reference] = result

    def query_answer(self, reference: str, result: BillerResult) -> None:
        self._queries[reference] = result

    def bill(self, biller_code: str, amount_due: Decimal | None) -> None:
        self._bills[biller_code] = amount_due

    # ---- Billers ----
    def _check(self, biller_code: str) -> None:
        if biller_code not in self.supported:
            raise UnsupportedBiller(biller_code)

    def inquire(self, service: ServiceInfo, input_values: dict[str, str]) -> BillInquiry:
        self._check(service.biller_code)
        self.calls.append(("inquire", service.biller_code, dict(input_values)))
        if service.biller_code in self.missing_bills:
            raise BillNotFound(service.biller_code, "NOT_FOUND", "No bill for these inputs.")
        return BillInquiry(self._bills.get(service.biller_code, Decimal("350.00")), "Demo")

    def pay(self, reference: str, service: ServiceInfo, input_values: dict[str, str],
            amount: Decimal) -> BillerResult:
        self._check(service.biller_code)
        self.calls.append(("pay", reference, service.biller_code, amount))
        return self._by_reference.get(
            reference, self._by_biller.get(service.biller_code, BillerResult.paid("FAKE-1"))
        )

    def query(self, reference: str, biller_code: str) -> BillerResult:
        self._check(biller_code)
        self.calls.append(("query", reference, biller_code))
        return self._queries.get(reference, BillerResult.timeout())
