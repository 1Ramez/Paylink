"""Biller Integration errors (shared error shape); api.py re-exports them."""
from paylink.shared.errors import DomainError


class UnsupportedBiller(DomainError):
    def __init__(self, biller_code: str) -> None:
        super().__init__("BILLER_NOT_SUPPORTED", "PayLink has no integration for this biller.",
                         404, {"biller_code": biller_code})


class BillerUnavailable(DomainError):
    def __init__(self, biller_code: str) -> None:
        super().__init__("BILLER_UNAVAILABLE", "The biller cannot be reached right now.", 503,
                         {"biller_code": biller_code})


class BillerTimeout(DomainError):
    def __init__(self, biller_code: str) -> None:
        super().__init__("BILLER_TIMEOUT", "The biller did not answer in time.", 504,
                         {"biller_code": biller_code})


class BillNotFound(DomainError):
    """The biller says there is no bill for these inputs (wrong meter number...)."""

    def __init__(self, biller_code: str, code: str, reason: str) -> None:
        super().__init__("BILL_NOT_FOUND", reason, 404,
                         {"biller_code": biller_code, "biller_error_code": code})


class InvalidCallback(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__("INVALID_CALLBACK", message, 400)
