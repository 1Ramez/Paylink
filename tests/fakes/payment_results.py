"""Fake PaymentResults: records calls; "applied" the first time per reference, then "ignored"."""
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
