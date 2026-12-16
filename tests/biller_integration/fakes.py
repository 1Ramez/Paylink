"""In-memory callback log for the callback tests. FakePaymentResults is in tests/fakes."""
from tests.fakes.payment_results import FakePaymentResults

__all__ = ["FakePaymentResults", "InMemoryCallbackLog"]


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
