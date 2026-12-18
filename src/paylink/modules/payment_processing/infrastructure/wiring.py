"""Builds the real collaborators of the payment use cases for one database session."""
from functools import cache
from typing import TYPE_CHECKING

from paylink.events.factory import create_event_bus
from paylink.modules.accounts_wallet.api import wallet_for
from paylink.modules.fees_commissions.api import fees_for, rules_for
from paylink.modules.payment_processing.infrastructure.repository import SqlPaymentRepository
from paylink.shared.clock import SystemClock

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from paylink.events.bus import EventBus


@cache
def event_publisher() -> "EventBus":
    """One bus per process. Who listens to it is wired by the platform (M4)."""
    return create_event_bus()


def results_dependencies(session: "Session", publisher: "EventBus | None" = None) -> tuple:
    """(payments, wallet, fees, publisher, clock) for ApplyBillerResult."""
    return (SqlPaymentRepository(session), wallet_for(session), fees_for(session),
            publisher or event_publisher(), SystemClock())


def pay_bill_for(factory, billers=None, publisher=None, clock=None):
    """The real PayBill: every unit of work opens its own session from `factory`."""
    from contextlib import contextmanager

    from paylink.modules.biller_catalog.api import catalog_for
    from paylink.modules.biller_integration.api import default_billers
    from paylink.modules.fraud_checks.api import fraud_service_for
    from paylink.modules.payment_processing.application.pay_bill import PayBill, PaymentTools
    from paylink.modules.payment_processing.infrastructure.activity import SqlPaymentActivity
    from paylink.modules.payment_processing.infrastructure.requeries import SqlRequeries
    from paylink.shared.db import unit_of_work

    clock = clock or SystemClock()

    @contextmanager
    def tools():
        with unit_of_work(factory) as session:
            activity = SqlPaymentActivity(session)
            yield PaymentTools(
                payments=SqlPaymentRepository(session), catalog=catalog_for(session),
                fees=fees_for(session), wallet=wallet_for(session),
                fraud=fraud_service_for(session, activity), activity=activity,
                requeries=SqlRequeries(session, rules_for(session), clock),
            )

    return PayBill(tools, billers or default_billers(), publisher or event_publisher(), clock)


def requery_runner(factory, billers=None, publisher=None, clock=None):
    """The real RequeryRunner (run it every few seconds from a worker loop)."""
    from contextlib import contextmanager

    from paylink.modules.biller_integration.api import default_billers
    from paylink.modules.payment_processing.application.requery import (
        RequeryRunner,
        RequeryTools,
    )
    from paylink.modules.payment_processing.infrastructure.requeries import SqlRequeries
    from paylink.shared.db import unit_of_work

    clock = clock or SystemClock()

    @contextmanager
    def tools():
        with unit_of_work(factory) as session:
            yield RequeryTools(SqlPaymentRepository(session), wallet_for(session),
                               fees_for(session),
                               SqlRequeries(session, rules_for(session), clock))

    return RequeryRunner(tools, billers or default_billers(), publisher or event_publisher(),
                         clock)
