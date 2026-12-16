"""Biller result types: common internal format for all biller responses."""
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class BillerResultStatus(StrEnum):
    """Possible statuses for a biller operation result.

    PAID: Biller confirmed payment success
    REFUSED: Biller explicitly refused the payment
    ACCEPTED: Biller accepted the request but final result pending (async billers)
    TIMEOUT: Biller did not respond in time, or connection/server error
    """

    PAID = "PAID"
    REFUSED = "REFUSED"
    ACCEPTED = "ACCEPTED"
    TIMEOUT = "TIMEOUT"


@dataclass(frozen=True)
class BillerResult:
    """Common result format for all biller operations.

    status: PAID, REFUSED, ACCEPTED, or TIMEOUT
    code: biller-specific code (e.g., error code)
    reason: human-readable message (becomes SMS text for customer)
    """

    status: BillerResultStatus
    code: str
    reason: str


@dataclass(frozen=True)
class InquiryResult:
    """Result of a bill inquiry.

    success: True if inquiry succeeded
    bill_amount: amount owed (only if success)
    details: additional biller-specific info
    code: error code (if not success)
    reason: human-readable message
    """

    success: bool
    bill_amount: Decimal | None
    details: dict | None
    code: str
    reason: str
