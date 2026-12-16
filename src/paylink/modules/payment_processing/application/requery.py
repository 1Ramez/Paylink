"""Re-queries of Unknown payments (US-12, FR-14) as commands (Command pattern).

Each RequeryCommand is one stored attempt. The runner claims due commands in one unit of work,
asks the biller with no transaction open, then applies the answer in another:
PAID or REFUSED -> ApplyBillerResult (exactly once, also against a racing callback);
no answer -> the next attempt (1, 5, 15 minutes from the rules); after the last one the payment
stays Unknown, money held, for reconciliation. An Unknown payment is never refunded here.
"""
import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from paylink.events.bus import EventPublisher
from paylink.modules.biller_integration.api import BillerResult, BillerResultStatus, Billers
from paylink.modules.payment_processing.application.results import ApplyBillerResult
from paylink.shared.clock import Clock

logger = logging.getLogger("paylink.payments.requery")


@dataclass(frozen=True)
class RequeryCommand:
    id: UUID
    reference: str
    biller_code: str
    attempt: int

    def execute(self, billers: Billers) -> BillerResult:
        return billers.query(self.reference, self.biller_code)


@dataclass
class RequeryTools:
    payments: Any
    wallet: Any
    fees: Any
    requeries: Any


class _Collecting:
    def __init__(self) -> None:
        self.events: list[object] = []

    def publish(self, event: object) -> None:
        self.events.append(event)


class RequeryRunner:
    def __init__(self, unit_of_work: Callable[[], AbstractContextManager[RequeryTools]],
                 billers: Billers, publisher: EventPublisher, clock: Clock) -> None:
        self.unit_of_work, self.billers = unit_of_work, billers
        self.publisher, self.clock = publisher, clock

    def run_due(self, limit: int = 50) -> int:
        """Run every due command once; returns how many ran."""
        with self.unit_of_work() as tools:
            commands = tools.requeries.claim_due(limit)
        for command in commands:
            self._run(command, command.execute(self.billers))
        return len(commands)

    def _run(self, command: RequeryCommand, result: BillerResult) -> None:
        events = _Collecting()
        with self.unit_of_work() as tools:
            if result.status in (BillerResultStatus.PAID, BillerResultStatus.REFUSED):
                outcome = "PAID" if result.status == BillerResultStatus.PAID else "REFUSED"
                ApplyBillerResult(tools.payments, tools.wallet, tools.fees, events,
                                  self.clock).apply_biller_result(
                    command.reference, outcome, "requery", result.code, result.reason)
                tools.requeries.finish(command.id, "ANSWERED")
            else:
                tools.requeries.finish(command.id, "NO_ANSWER")
                if not tools.requeries.schedule(command.reference, command.biller_code,
                                                command.attempt + 1):
                    logger.warning("%s is still Unknown after %s re-queries; left for "
                                   "reconciliation", command.reference, command.attempt)
        for event in events.events:
            self.publisher.publish(event)
