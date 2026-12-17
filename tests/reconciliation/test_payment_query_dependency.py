from paylink.modules.payment_processing import api as payment_processing_api
from paylink.modules.reconciliation.routes import reconciliation
from paylink.workers import reconciliation as reconciliation_worker


def test_reconciliation_dependency_uses_payment_processing_public_factory(monkeypatch):
    expected_query = object()
    monkeypatch.setattr(
        payment_processing_api, "payment_query_for_worker", lambda: expected_query
    )

    assert reconciliation.get_payment_query() is expected_query
    assert reconciliation_worker.load_payment_query() is expected_query
