"""Unit tests for the current callback de-duplication boundary.

These tests do not claim payment-state application is complete: M2's
PaymentResults public API is absent from this repository snapshot.
"""
from paylink.modules.biller_integration.api import BillersService
from paylink.modules.biller_integration.domain.result import BillerResultStatus


def make_service():
    service = BillersService.__new__(BillersService)
    service._processed_callbacks = set()
    return service


def test_first_valid_callback_wins_and_same_result_duplicate_is_ignored():
    service = make_service()
    payload = {"reference": "PAY-100", "status": "SUCCESS", "message": "Paid"}

    first = service.handle_callback("TOPUPNET", payload)
    duplicate = service.handle_callback("TOPUPNET", payload)

    assert first.applied is True
    assert first.status == BillerResultStatus.PAID
    assert duplicate.applied is False
    assert duplicate.duplicate is True


def test_conflicting_later_callback_for_same_reference_is_ignored():
    service = make_service()

    first = service.handle_callback(
        "TOPUPNET", {"reference": "PAY-101", "status": "SUCCESS"}
    )
    conflicting = service.handle_callback(
        "TOPUPNET", {"reference": "PAY-101", "status": "FAILED"}
    )

    assert first.status == BillerResultStatus.PAID
    assert conflicting.applied is False
    assert conflicting.duplicate is True


def test_invalid_callback_does_not_claim_reference():
    service = make_service()
    invalid = service.handle_callback(
        "TOPUPNET", {"reference": "PAY-102", "status": "PENDING"}
    )
    valid = service.handle_callback(
        "TOPUPNET", {"reference": "PAY-102", "status": "FAILED"}
    )
    assert invalid.applied is False
    assert invalid.duplicate is False
    assert valid.applied is True
    assert valid.status == BillerResultStatus.REFUSED
