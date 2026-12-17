"""Request and response bodies of the catalog endpoints. Money is a string with 2 decimals."""
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from paylink.modules.biller_catalog.domain.entities import (
    Biller,
    InputField,
    Service,
    ServiceCategory,
)

CODE = r"^[A-Z][A-Z0-9_]{1,49}$"


class InputFieldBody(BaseModel):
    name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,49}$", examples=["meter_number"])
    label: str = Field(min_length=1, max_length=100)
    pattern: str | None = Field(default=None, max_length=200, examples=["[0-9]{8,12}"])
    required: bool = True

    def to_domain(self) -> InputField:
        return InputField(self.name, self.label, self.pattern, self.required)


class ServiceResponse(BaseModel):
    id: UUID
    code: str
    name: str
    category: ServiceCategory
    min_amount: Decimal
    max_amount: Decimal
    active: bool
    input_fields: list[InputFieldBody]

    @classmethod
    def of(cls, s: Service) -> "ServiceResponse":
        return cls(
            id=s.id, code=s.code, name=s.name, category=s.category, min_amount=s.min_amount,
            max_amount=s.max_amount, active=s.active,
            input_fields=[InputFieldBody(name=f.name, label=f.label, pattern=f.pattern,
                                         required=f.required) for f in s.input_fields],
        )


class ServiceDetailResponse(ServiceResponse):
    biller_id: UUID
    biller_code: str
    biller_name: str


class BillerResponse(BaseModel):
    id: UUID
    code: str
    name: str
    active: bool
    services: list[ServiceResponse]

    @classmethod
    def of(cls, b: Biller, only_active: bool = False) -> "BillerResponse":
        services = [s for s in b.services if s.active or not only_active]
        return cls(id=b.id, code=b.code, name=b.name, active=b.active,
                   services=[ServiceResponse.of(s) for s in services])


class NewBillerRequest(BaseModel):
    code: str = Field(pattern=CODE, examples=["GASCO"])
    name: str = Field(min_length=1, max_length=100)


class UpdateBillerRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    active: bool | None = None


class NewServiceRequest(BaseModel):
    code: str = Field(pattern=CODE, examples=["GAS_BILL"])
    name: str = Field(min_length=1, max_length=100)
    category: ServiceCategory
    min_amount: Decimal = Field(gt=0, decimal_places=2, examples=["5.00"])
    max_amount: Decimal = Field(gt=0, decimal_places=2, examples=["10000.00"])
    input_fields: list[InputFieldBody] = Field(min_length=1)
    active: bool = True


class UpdateServiceRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    min_amount: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    max_amount: Decimal | None = Field(default=None, gt=0, decimal_places=2)
    active: bool | None = None
    input_fields: list[InputFieldBody] | None = Field(default=None, min_length=1)
