"""Observer listener for settlement-file events."""
from paylink.events.events import SettlementFileReceived
from paylink.modules.reconciliation.api import PaymentQuery
from paylink.modules.reconciliation.application.reconciler import CsvSettlementReconciler
from paylink.modules.reconciliation.infrastructure.repository import SqlReconciliationRepository
from paylink.shared.db import SessionFactory, unit_of_work


class ReconciliationListener:
    def __init__(self, payment_query: PaymentQuery, session_factory: SessionFactory) -> None:
        self.payment_query = payment_query
        self.session_factory = session_factory

    def handle(self, event: SettlementFileReceived) -> None:
        with unit_of_work(self.session_factory) as session:
            CsvSettlementReconciler(
                self.payment_query, SqlReconciliationRepository(session)
            ).run(event.biller_code, event.business_date, event.file_path)
