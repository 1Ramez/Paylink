from datetime import date
from pathlib import Path
from threading import Event, Thread
from time import sleep

from paylink.events.events import SettlementFileReceived
from paylink.workers.settlement_watcher import (
    publish_new_files,
    settlement_event,
    watch_forever,
)
from tests.fakes.event_publisher import FakeEventPublisher


def test_settlement_event_parses_biller_code_and_business_date(tmp_path: Path):
    path = tmp_path / "electroco_2026-12-15.csv"
    path.write_text("payment_reference,amount,paid_at\n", encoding="utf-8")

    assert settlement_event(path) == SettlementFileReceived(
        "ELECTROCO", date(2026, 12, 15), str(path)
    )


def test_publish_new_files_ignores_invalid_names_and_already_seen_files(tmp_path: Path):
    valid = tmp_path / "aquaco_2026-12-15.csv"
    valid.write_text("payment_reference,amount,paid_at\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("not a settlement file", encoding="utf-8")
    (tmp_path / "ELECTROCO_2026-13-40.csv").write_text("bad date", encoding="utf-8")
    publisher = FakeEventPublisher()
    seen: set[str] = set()

    assert publish_new_files(tmp_path, publisher, seen) == 1
    assert publisher.published == [
        SettlementFileReceived("AQUACO", date(2026, 12, 15), str(valid))
    ]
    assert publish_new_files(tmp_path, publisher, seen) == 0


def test_watch_forever_publishes_new_files_until_stopped(tmp_path: Path):
    path = tmp_path / "topupnet_2026-12-15.csv"
    path.write_text("payment_reference,amount,paid_at\n", encoding="utf-8")
    publisher = FakeEventPublisher()
    stop = Event()
    thread = Thread(target=watch_forever, args=(tmp_path, publisher, 0.01, stop))
    thread.start()
    try:
        for _ in range(100):
            if publisher.published:
                break
            sleep(0.01)
    finally:
        stop.set()
        thread.join(timeout=2)

    assert publisher.published == [
        SettlementFileReceived("TOPUPNET", date(2026, 12, 15), str(path))
    ]
