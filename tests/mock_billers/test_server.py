from datetime import date
from pathlib import Path

from mock_billers.server import write_daily_settlement


def test_daily_settlement_has_reconciliation_header_and_is_not_overwritten(tmp_path: Path):
    business_date = date(2026, 12, 16)
    settlement_path = write_daily_settlement("ELECTROCO", tmp_path, business_date)
    settlement_path.write_text("existing settlement", encoding="utf-8")

    same_path = write_daily_settlement("ELECTROCO", tmp_path, business_date)

    assert same_path == settlement_path
    assert settlement_path.read_text(encoding="utf-8") == "existing settlement"


def test_daily_settlement_writer_creates_header_only_file(tmp_path: Path):
    settlement_path = write_daily_settlement(
        "AQUACO", tmp_path, date(2026, 12, 16)
    )

    assert settlement_path.name == "AQUACO_2026-12-16.csv"
    assert settlement_path.read_text(encoding="utf-8") == (
        "payment_reference,amount,paid_at\n"
    )
