"""Scheduled reconciliation entry points."""
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Protocol, TypeVar

SettlementPathResolver = Callable[[str, date], str | Path]
ResultT = TypeVar("ResultT")


class Reconciler(Protocol[ResultT]):
    def run(self, biller_code: str, business_date: date, file_path: str) -> ResultT: ...


def run_nightly(
    biller_codes: Sequence[str],
    business_date: date,
    reconciler: Reconciler[ResultT],
    resolve_path: SettlementPathResolver,
) -> list[ResultT]:
    """Reconcile each biller's settlement file for the requested business date."""
    return [
        reconciler.run(biller_code, business_date, str(resolve_path(biller_code, business_date)))
        for biller_code in biller_codes
    ]
