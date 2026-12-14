"""Errors of the accounts use cases (shared error shape)."""
from paylink.shared.errors import DomainError


class PhoneAlreadyRegistered(DomainError):
    def __init__(self) -> None:
        super().__init__(
            "PHONE_ALREADY_REGISTERED", "This phone number is already registered.", 409
        )


class TerminalIdAlreadyRegistered(DomainError):
    def __init__(self) -> None:
        super().__init__(
            "TERMINAL_ID_ALREADY_REGISTERED", "This terminal id is already registered.", 409
        )


class StaffNotFound(DomainError):
    def __init__(self) -> None:
        super().__init__(
            "STAFF_NOT_FOUND", "X-User-Id is not an active staff account.", 403
        )
