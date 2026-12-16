"""Reconciliation report and run endpoints."""
import os
from datetime import date
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field

from paylink.modules.reconciliation.api import PaymentQuery
from paylink.modules.reconciliation.application.jobs import (
    SettlementPathResolver,
    run_nightly,
)
from paylink.modules.reconciliation.application.reconciler import (
    CsvSettlementReconciler,
    ReconciliationReportData,
    SettlementFileError,
    SettlementStateMismatch,
)
from paylink.modules.reconciliation.infrastructure.repository import (
    BillerNotFound,
    SqlReconciliationRepository,
)
from paylink.shared.auth import Actor, Role, require_role
from paylink.shared.db import SessionFactory, get_session_factory, unit_of_work
from paylink.shared.errors import DomainError

router = APIRouter(prefix="/reconciliation", tags=["reconciliation"])
Factory = Annotated[SessionFactory, Depends(get_session_factory)]
Staff = Annotated[Actor, Depends(require_role(Role.ADMIN, Role.SUPPORT))]
BillerCode = Annotated[str, Field(min_length=1, max_length=50, pattern=r"^[A-Za-z0-9_-]+$")]


class RunRequest(BaseModel):
    biller_code: BillerCode
    business_date: date


def get_payment_query() -> PaymentQuery:
    raise DomainError(
        "PAYMENT_QUERY_UNAVAILABLE",
        "Payment Processing has not registered its PaymentQuery implementation.",
        503,
    )


def get_settlement_path(biller_code: str, business_date: date) -> Path:
    directory = Path(os.environ.get("SETTLEMENTS_DIR", "settlements"))
    return directory / f"{biller_code}_{business_date.isoformat()}.csv"


def get_settlement_path_resolver() -> SettlementPathResolver:
    return get_settlement_path


def _file_error(error: SettlementFileError) -> DomainError:
    return DomainError("SETTLEMENT_FILE_INVALID", str(error), 422)


@router.get("/reports")
def get_reports(
    actor: Staff,
    factory: Factory,
    report_date: Annotated[date, Query(alias="date")],
    biller: Annotated[BillerCode | None, Query()] = None,
) -> list[dict]:
    with unit_of_work(factory) as session:
        return SqlReconciliationRepository(session).reports_for(report_date, biller)


@router.post("/runs")
def run_reconciliation(
    body: RunRequest,
    actor: Staff,
    factory: Factory,
    payment_query: Annotated[PaymentQuery, Depends(get_payment_query)],
    resolve_path: Annotated[SettlementPathResolver, Depends(get_settlement_path_resolver)],
) -> ReconciliationReportData:
    with unit_of_work(factory) as session:
        reconciler = CsvSettlementReconciler(
            payment_query, SqlReconciliationRepository(session)
        )
        try:
            reports = run_nightly(
                [body.biller_code],
                body.business_date,
                reconciler,
                resolve_path,
            )
        except BillerNotFound as exc:
            raise DomainError("BILLER_NOT_FOUND", "Biller code was not found.", 404) from exc
        except SettlementStateMismatch as exc:
            raise DomainError("UNSUPPORTED_PAYMENT_STATE", str(exc), 409) from exc
        except SettlementFileError as exc:
            raise _file_error(exc) from exc
        return reports[0]
