from datetime import date
from decimal import Decimal
from uuid import UUID

from paylink.events.bus import EventPublisher
from paylink.modules.notifications.api import Accounts, Contact
from paylink.modules.reconciliation.api import PaymentQuery, PaymentView
from tests.events.samples import completed
from tests.fakes.accounts import DEFAULT_CONTACT, FakeAccounts
from tests.fakes.event_publisher import FakeEventPublisher
from tests.fakes.payment_query import FakePaymentQuery


def test_fake_event_publisher_records_events_and_satisfies_the_interface():
    fake = FakeEventPublisher()
    event = completed()

    fake.publish(event)

    assert isinstance(fake, EventPublisher)
    assert fake.published == [event]


def test_fake_accounts_returns_a_known_contact_or_the_default():
    user = UUID("00000000-0000-0000-0000-000000000009")
    fake = FakeAccounts()
    fake.add(user, Contact(phone="+201111111111", push_token="token-9"))

    assert isinstance(fake, Accounts)
    assert fake.get_contact(user).push_token == "token-9"
    assert fake.get_contact(UUID(int=5)) == DEFAULT_CONTACT


def test_fake_payment_query_returns_the_payments_of_that_biller_and_day():
    day = date(2026, 1, 1)
    payment = PaymentView(
        reference="PL-0001",
        state="Completed",
        amount=Decimal("352.50"),
        payment_id=UUID("00000000-0000-4000-8000-000000000001"),
    )
    fake = FakePaymentQuery()
    fake.add("ELECTROCO", day, payment)

    assert isinstance(fake, PaymentQuery)
    assert fake.payments_for_day("ELECTROCO", day) == [payment]
    assert fake.payments_for_day("AQUACO", day) == []
    assert fake.payments_for_day("ELECTROCO", date(2026, 1, 2)) == []
