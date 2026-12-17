"""PayBill facade (M2 Step 5, seq-pay.puml): idempotency, catalog, fee, fraud, hold, biller call
outside the transaction, then capture or release; events only after the commit."""
from decimal import Decimal
from uuid import uuid4

import pytest

from paylink.events.events import PaymentCompleted, PaymentFailed, PaymentUnknown
from paylink.modules.accounts_wallet.api import AccountInfo
from paylink.modules.biller_catalog.domain.seed import (
    ELECTROCO_SERVICE_ID,
    TOPUPNET_SERVICE_ID,
)
from paylink.modules.biller_integration.api import BillerResult
from paylink.modules.fraud_checks.application.chain import default_chain
from paylink.modules.payment_processing.application.pay_bill import (
    IdempotencyKeyReused,
    PayBill,
    PaymentTools,
)
from paylink.shared.auth import Actor, Role
from paylink.shared.clock import FixedClock
from paylink.shared.errors import DomainError
from tests.fakes.accounts import FakeAccounts
from tests.fakes.billers import FakeBillers
from tests.fakes.catalog import FakeCatalog
from tests.fakes.event_publisher import FakeEventPublisher
from tests.fakes.fees import FakeFees
from tests.fakes.payments import InMemoryPayments, in_memory_uow
from tests.fakes.rules import FakeRulesProvider
from tests.fakes.wallet import FakeWallet
from tests.payment_processing.test_apply_biller_result import AT

METER = {"meter_number": "12345678"}


class Requeries:
    def __init__(self) -> None:
        self.scheduled: list[str] = []

    def schedule(self, reference: str, biller_code: str) -> None:
        self.scheduled.append(reference)


class World:
    def __init__(self, balance="1000.00") -> None:
        self.customer, self.agent = uuid4(), uuid4()
        self.payments = InMemoryPayments()
        self.wallet = FakeWallet({self.customer: Decimal(balance)})
        self.accounts = FakeAccounts()
        self.accounts.add_account(AccountInfo(self.agent, "AGENT", "ACTIVE", None, None,
                                              Decimal("30000.00")))
        self.billers, self.publisher, self.requeries = FakeBillers(), FakeEventPublisher(), \
            Requeries()
        self.catalog, self.fees, clock = FakeCatalog(), FakeFees(), FixedClock(AT)
        rules = FakeRulesProvider()

        def tools(payments):
            return PaymentTools(
                payments=payments, catalog=self.catalog, fees=self.fees, wallet=self.wallet,
                fraud=default_chain(self.accounts, payments, rules, clock), activity=payments,
                requeries=self.requeries,
            )

        self.pay_bill = PayBill(in_memory_uow(self.payments, tools), self.billers,
                                self.publisher, clock)

    def pay(self, key=None, service=ELECTROCO_SERVICE_ID, amount="350.00", actor=None,
            customer_id=None, inputs=None):
        return self.pay_bill.execute(
            actor or Actor(self.customer, Role.CUSTOMER), key or uuid4().hex, service,
            inputs or METER, Decimal(amount), customer_id)

    def wallet_calls(self):
        return [c[0] for c in self.wallet.calls]


@pytest.fixture
def world():
    return World()


def test_happy_path_completes_and_charges_bill_plus_fee(world):
    outcome = world.pay()
    assert (outcome.state, outcome.status_code) == ("Completed", 201)
    assert (outcome.bill_amount, outcome.fee_amount, outcome.total_amount) == (
        Decimal("350.00"), Decimal("2.50"), Decimal("352.50"))
    assert world.wallet_calls() == ["hold", "capture", "credit_fee_income"]
    assert world.wallet.available(world.customer) == Decimal("647.50")
    [event] = world.publisher.published
    assert isinstance(event, PaymentCompleted)
    stored = world.payments.committed[outcome.reference]
    assert [c.to_state for c in stored.history] == [
        "Initiated", "FundsHeld", "SentToBiller", "Completed"]


def test_refused_payment_is_refunded_with_the_billers_reason(world):
    world.billers.answer("ELECTROCO", BillerResult.refused("EC_404", "Meter not found."))
    outcome = world.pay()
    assert (outcome.state, outcome.status_code) == ("Refunded", 201)
    assert outcome.message == "Meter not found."
    assert "release" in world.wallet_calls()
    assert world.wallet.available(world.customer) == Decimal("1000.00")
    [event] = world.publisher.published
    assert isinstance(event, PaymentFailed) and event.reason == "Meter not found."


def test_timeout_leaves_the_money_held_and_schedules_requeries(world):
    world.billers.answer("ELECTROCO", BillerResult.timeout())
    outcome = world.pay()
    assert (outcome.state, outcome.status_code) == ("Unknown", 202)
    assert outcome.message == "Your payment is being processed"
    assert "release" not in world.wallet_calls()
    assert world.wallet.held(world.customer) == Decimal("352.50")
    assert isinstance(world.publisher.published[0], PaymentUnknown)
    assert world.requeries.scheduled == [outcome.reference]


def test_accepted_stays_sent_to_biller(world):
    outcome = world.pay(service=TOPUPNET_SERVICE_ID, amount="50.00",
                        inputs={"phone_number": "01012345678"})
    assert (outcome.state, outcome.status_code) == ("SentToBiller", 202)
    assert world.publisher.published == []


def test_fraud_rejection_holds_nothing(world):
    outcome = world.pay(amount="10000.01")
    assert (outcome.state, outcome.status_code) == ("Rejected", 201)
    assert outcome.message.startswith("The amount is above")
    assert world.wallet.calls == [] and world.billers.calls == []


def test_insufficient_funds_is_rejected():
    world = World(balance="100.00")
    outcome = world.pay()
    assert (outcome.state, outcome.message) == ("Rejected", "Insufficient funds in the wallet.")
    assert world.billers.calls == []


def test_same_key_same_request_replays_without_paying_again(world):
    first = world.pay(key="k1")
    second = world.pay(key="k1")
    assert second == first
    assert [c for c in world.billers.calls if c[0] == "pay"] == [
        ("pay", first.reference, "ELECTROCO", Decimal("350.00"))]


def test_same_key_other_request_is_refused(world):
    world.pay(key="k1")
    with pytest.raises(IdempotencyKeyReused):
        world.pay(key="k1", amount="351.00")


def test_agent_pays_for_a_customer_and_earns_the_commission_on_completion(world):
    outcome = world.pay(actor=Actor(world.agent, Role.AGENT), customer_id=world.customer)
    assert outcome.state == "Completed"
    assert world.wallet.commissions[outcome.reference] == (world.agent, Decimal("1.00"))


@pytest.mark.parametrize("answer", [BillerResult.refused("X", "No."), BillerResult.timeout()])
def test_no_commission_unless_completed(world, answer):
    world.billers.answer("ELECTROCO", answer)
    world.pay(actor=Actor(world.agent, Role.AGENT), customer_id=world.customer)
    assert world.wallet.commissions == {}


def test_agent_must_name_the_customer_and_staff_cannot_pay(world):
    with pytest.raises(DomainError) as error:
        world.pay(actor=Actor(world.agent, Role.AGENT))
    assert error.value.http_status == 422
    with pytest.raises(DomainError) as error:
        world.pay(actor=Actor(uuid4(), Role.SUPPORT))
    assert error.value.http_status == 403


def test_disabled_service_creates_no_payment(world):
    world.catalog.disable_biller("ELECTROCO")
    with pytest.raises(DomainError) as error:
        world.pay()
    assert error.value.code == "SERVICE_DISABLED"
    assert world.payments.committed == {}


def test_events_are_not_published_if_the_commit_fails(world):
    def broken_commit():
        raise RuntimeError("database down")

    world.payments.commit = broken_commit
    with pytest.raises(RuntimeError):
        world.pay()
    assert world.publisher.published == []

