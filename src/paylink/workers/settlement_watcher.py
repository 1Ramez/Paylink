"""Watch the settlements directory and publish SettlementFileReceived events.

The mock billers write files named ``<BILLER>_<YYYY-MM-DD>.csv`` into the shared volume; this
watcher turns each new file into an event on the broker so the reconciliation worker listens for
settlement files instead of only the synchronous /reconciliation/runs endpoint.
"""
import logging
import re
from datetime import date
from pathlib import Path
from threading import Event

from paylink.events.bus import EventPublisher
from paylink.events.events import SettlementFileReceived

logger = logging.getLogger(__name__)
SETTLEMENT_FILE = re.compile(r"^([A-Za-z0-9]+)_(\d{4}-\d{2}-\d{2})\.csv$")


def settlement_event(path: Path) -> SettlementFileReceived | None:
    """Build the event for a settlement file path, or None when the name has another shape."""
    match = SETTLEMENT_FILE.match(path.name)
    if match is None:
        return None
    try:
        business_date = date.fromisoformat(match.group(2))
    except ValueError:
        return None
    return SettlementFileReceived(match.group(1).upper(), business_date, str(path))


def publish_new_files(directory: Path, publisher: EventPublisher, seen: set[str]) -> int:
    """Publish an event for each new valid settlement file; return how many were published."""
    if not directory.is_dir():
        return 0
    published = 0
    for path in sorted(directory.iterdir()):
        if not path.is_file() or path.name in seen:
            continue
        event = settlement_event(path)
        if event is None:
            continue
        publisher.publish(event)
        seen.add(path.name)
        published += 1
    return published


def watch_forever(
    directory: Path, publisher: EventPublisher, interval_seconds: float = 5.0,
    stop_event: Event | None = None, seen: set[str] | None = None,
) -> None:
    """Poll the directory every `interval_seconds` until `stop_event` is set."""
    stop = stop_event or Event()
    already_seen = seen if seen is not None else set()
    while not stop.is_set():
        try:
            publish_new_files(directory, publisher, already_seen)
        except Exception:
            logger.exception("Settlement file watcher round failed")
        stop.wait(interval_seconds)
