"""Who did something, for the audit log (er.puml: actor shape CHECK)."""
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

ActorType = Literal["CUSTOMER", "AGENT", "STAFF", "SYSTEM"]
ActionType = Literal["FINANCIAL_MOVEMENT", "ADMINISTRATIVE"]

FINANCIAL_MOVEMENT: ActionType = "FINANCIAL_MOVEMENT"
ADMINISTRATIVE: ActionType = "ADMINISTRATIVE"


@dataclass(frozen=True)
class AuditActor:
    actor_type: ActorType
    user_id: UUID | None = None
    staff_id: UUID | None = None

    def __post_init__(self) -> None:
        user_actor = self.actor_type in ("CUSTOMER", "AGENT")
        if user_actor != (self.user_id is not None):
            raise ValueError("CUSTOMER and AGENT actors need user_id, others must not have it")
        if (self.actor_type == "STAFF") != (self.staff_id is not None):
            raise ValueError("STAFF actors need staff_id, others must not have it")

    @classmethod
    def system(cls) -> "AuditActor":
        return cls("SYSTEM")

    @classmethod
    def customer(cls, user_id: UUID) -> "AuditActor":
        return cls("CUSTOMER", user_id=user_id)

    @classmethod
    def agent(cls, user_id: UUID) -> "AuditActor":
        return cls("AGENT", user_id=user_id)

    @classmethod
    def staff(cls, staff_id: UUID) -> "AuditActor":
        return cls("STAFF", staff_id=staff_id)
