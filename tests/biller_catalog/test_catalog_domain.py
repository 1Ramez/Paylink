"""Biller Catalog domain rules (FR-6, FR-7): services, amounts and required input fields."""
from decimal import Decimal
from uuid import uuid4

import pytest

from paylink.modules.biller_catalog.api import (
    AmountOutOfRange,
    InvalidServiceInputs,
    ServiceDisabled,
)
from paylink.modules.biller_catalog.domain.entities import (
    Biller,
    InputField,
    Service,
    ServiceCategory,
)

METER = InputField("meter_number", "Meter number", r"^[0-9]{8,12}$", True)
NOTE = InputField("note", "Note", None, False)


def service(**changes) -> Service:
    values = dict(
        id=uuid4(),
        biller_id=uuid4(),
        code="ELEC_BILL",
        name="Electricity bill",
        category=ServiceCategory.ELECTRICITY,
        min_amount=Decimal("5.00"),
        max_amount=Decimal("10000.00"),
        active=True,
        input_fields=(METER, NOTE),
    )
    values.update(changes)
    return Service(**values)


def test_amounts_are_money_and_min_must_not_exceed_max():
    assert service(min_amount=Decimal("5")).min_amount == Decimal("5.00")
    with pytest.raises(ValueError):
        service(min_amount=Decimal("20.00"), max_amount=Decimal("10.00"))


def test_codes_are_upper_snake_case():
    with pytest.raises(ValueError):
        service(code="elec bill")
    with pytest.raises(ValueError):
        Biller(id=uuid4(), code="Electro Co", name="ElectroCo", active=True)


def test_input_field_names_are_unique_per_service():
    with pytest.raises(ValueError):
        service(input_fields=(METER, METER))


def test_accepts_amounts_between_min_and_max_inclusive():
    s = service()
    assert s.accepts(Decimal("5.00"))
    assert s.accepts(Decimal("10000.00"))
    assert not s.accepts(Decimal("4.99"))
    assert not s.accepts(Decimal("10000.01"))


def test_check_amount_raises_with_the_limits():
    with pytest.raises(AmountOutOfRange) as err:
        service().check_amount(Decimal("1.00"))
    assert err.value.code == "AMOUNT_OUT_OF_RANGE"
    assert err.value.details == {"amount": "1.00", "min_amount": "5.00", "max_amount": "10000.00"}


def test_validate_inputs_accepts_required_fields_that_match_the_pattern():
    assert service().validate_inputs({"meter_number": "12345678"}) == {"meter_number": "12345678"}


def test_validate_inputs_lists_every_problem_field():
    with pytest.raises(InvalidServiceInputs) as err:
        service().validate_inputs({"meter_number": "12AB", "colour": "red"})
    assert err.value.code == "INVALID_SERVICE_INPUTS"
    assert err.value.details == {
        "fields": {"meter_number": "does not match the required format", "colour": "unknown field"}
    }


def test_missing_required_field_is_reported():
    with pytest.raises(InvalidServiceInputs) as err:
        service().validate_inputs({})
    assert err.value.details == {"fields": {"meter_number": "required"}}


def test_optional_field_may_be_missing_or_present():
    values = {"meter_number": "12345678", "note": "home"}
    assert service().validate_inputs(values) == values


def test_disabled_service_or_disabled_biller_cannot_be_paid():
    with pytest.raises(ServiceDisabled):
        service(active=False).ensure_payable(biller_active=True)
    with pytest.raises(ServiceDisabled):
        service().ensure_payable(biller_active=False)
    service().ensure_payable(biller_active=True)


def test_biller_disable_keeps_its_services():
    s = service()
    biller = Biller(id=s.biller_id, code="ELECTROCO", name="ElectroCo", active=True, services=[s])
    biller.disable()
    assert biller.active is False
    assert biller.services == [s]


def test_biller_add_service_refuses_a_duplicate_code():
    s = service()
    biller = Biller(id=s.biller_id, code="ELECTROCO", name="ElectroCo", active=True)
    biller.add_service(s)
    with pytest.raises(ValueError):
        biller.add_service(service(biller_id=s.biller_id))
