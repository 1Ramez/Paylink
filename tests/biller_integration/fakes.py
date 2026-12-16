"""Fake of M2's PaymentResults (payment_processing/api.py, planned shape) for the callback
tests. Records every call; a final payment answers "ignored" like the real one will."""
from dataclasses import dataclass, field


@dataclass
class FakePaymentResults:
    calls: list[tuple[str, str, str, str | None, str | None]] = field(default_factory=list)
    final: set[str] = field(default_factory=set)

    def apply_biller_result(self, reference, outcome, source, code, reason):
        self.calls.append((reference, outcome, source, code, reason))
        if reference in self.final:
            return "ignored"
        self.final.add(reference)
        return "applied"


class InMemoryCallbackLog:
    """Same behaviour as SqlCallbackLog: the first callback per (biller, reference) wins."""

    def __init__(self) -> None:
        self.first: dict[tuple[str, str], dict] = {}
        self.duplicates: dict[tuple[str, str], int] = {}

    def record_first(self, biller_code, reference, result, payload, received_at) -> bool:
        key = (biller_code, reference)
        if key in self.first:
            self.duplicates[key] = self.duplicates.get(key, 0) + 1
            return False
        self.first[key] = {"result": result, "payload": payload, "received_at": received_at}
        return True
