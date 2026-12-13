"""Fake PaymentQuery that returns the payments a test registered."""
from datetime import date

from paylink.modules.reconciliation.api import PaymentView


class FakePaymentQuery:
    def __init__(self) -> None:
        self._payments: dict[tuple[str, date], list[PaymentView]] = {}

    def add(self, biller_code: str, day: date, payment: PaymentView) -> None:
        self._payments.setdefault((biller_code, day), []).append(payment)

    def payments_for_day(self, biller_code: str, day: date) -> list[PaymentView]:
        return list(self._payments.get((biller_code, day), []))
