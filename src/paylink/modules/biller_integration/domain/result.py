"""What a biller answered, in PayLink's own words (the common result of every adapter)."""
from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum


class BillerResultStatus(StrEnum):
    PAID = "PAID"          # biller confirmed: the payment can complete
    REFUSED = "REFUSED"    # biller refused (or never got it): the hold can be released
    ACCEPTED = "ACCEPTED"  # biller took it and will call back later (TopUpNet)
    TIMEOUT = "TIMEOUT"    # no clear answer in time: the payment is Unknown


@dataclass(frozen=True)
class BillerResult:
    """code and reason are set for REFUSED and TIMEOUT. reason is safe to show the customer."""

    status: BillerResultStatus
    code: str | None
    reason: str | None
    biller_reference: str | None = None

    def __post_init__(self) -> None:
        if self.status == BillerResultStatus.REFUSED and not self.code:
            raise ValueError("a REFUSED result needs the biller's error code")

    @property
    def is_final(self) -> bool:
        return self.status in (BillerResultStatus.PAID, BillerResultStatus.REFUSED)

    @classmethod
    def paid(cls, biller_reference: str | None = None) -> "BillerResult":
        return cls(BillerResultStatus.PAID, None, None, biller_reference)

    @classmethod
    def refused(cls, code: str, reason: str, biller_reference: str | None = None
                ) -> "BillerResult":
        return cls(BillerResultStatus.REFUSED, code, reason, biller_reference)

    @classmethod
    def accepted(cls, biller_reference: str | None = None) -> "BillerResult":
        return cls(BillerResultStatus.ACCEPTED, None, None, biller_reference)

    @classmethod
    def timeout(cls, code: str = "BILLER_TIMEOUT",
                reason: str = "The biller did not answer in time; the payment is being checked."
                ) -> "BillerResult":
        return cls(BillerResultStatus.TIMEOUT, code, reason)


@dataclass(frozen=True)
class BillInquiry:
    """What the customer owes. details holds extra biller data (period, due date...)."""

    amount_due: Decimal | None  # None: the customer chooses the amount (mobile top-up)
    customer_name: str | None = None
    details: dict[str, str] = field(default_factory=dict)
