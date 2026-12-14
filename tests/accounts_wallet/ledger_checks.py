"""Ledger consistency checks used after integration and concurrency tests (NFR-01, NFR-02)."""
from sqlalchemy import text
from sqlalchemy.orm import Session

UNBALANCED = """
    SELECT count(*) FROM (
        SELECT t.id
        FROM ledger_transaction t LEFT JOIN ledger_entry e ON e.transaction_id = t.id
        GROUP BY t.id
        HAVING coalesce(sum(e.amount) FILTER (WHERE e.direction = 'DEBIT'), 0)
            <> coalesce(sum(e.amount) FILTER (WHERE e.direction = 'CREDIT'), 0)
            OR count(e.id) = 0
    ) unbalanced
"""

WITHOUT_AUDIT = """
    SELECT count(*) FROM ledger_transaction t
    WHERE NOT EXISTS (
        SELECT 1 FROM audit_log_ledger_link l WHERE l.ledger_transaction_id = t.id
    )
"""

AUDIT_WITHOUT_REASON = "SELECT count(*) FROM audit_log WHERE btrim(reason) = ''"


def assert_ledger_consistent(session: Session) -> None:
    """0 unbalanced transactions, 0 transactions without an audit link, 0 empty reasons."""
    assert session.execute(text(UNBALANCED)).scalar_one() == 0
    assert session.execute(text(WITHOUT_AUDIT)).scalar_one() == 0
    assert session.execute(text(AUDIT_WITHOUT_REASON)).scalar_one() == 0
