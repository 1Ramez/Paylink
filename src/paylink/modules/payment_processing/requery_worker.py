"""Re-query worker: `python -m paylink.modules.payment_processing.requery_worker`.

Runs due re-query commands every REQUERY_POLL_SECONDS (default 5). Several workers can run at
once: commands are claimed with SKIP LOCKED.
"""
import logging
import os
import time

from paylink.modules.payment_processing.infrastructure.wiring import requery_runner
from paylink.shared.db import get_session_factory


def main() -> None:  # pragma: no cover - process loop
    logging.basicConfig(level=logging.INFO)
    runner = requery_runner(get_session_factory())
    pause = float(os.environ.get("REQUERY_POLL_SECONDS", "5"))
    while True:
        try:
            runner.run_due()
        except Exception:
            logging.getLogger("paylink.payments.requery").exception("re-query round failed")
        time.sleep(pause)


if __name__ == "__main__":  # pragma: no cover
    main()
