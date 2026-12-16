"""What every mock biller shares: failure injection (POST /_control) and the record of paid
payments that becomes the daily settlement file (CSV payment_reference,amount,paid_at)."""
import asyncio
import csv
import io
import os
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field

Mode = Literal["normal", "slow", "refuse", "duplicate_callback", "down"]


class ControlBody(BaseModel):
    """normal; slow (delay_ms on every call); refuse (every payment refused with `code`);
    duplicate_callback (TopUpNet sends each callback twice); down (every call answers 503,
    nothing is processed)."""

    mode: Mode = "normal"
    delay_ms: int = Field(default=0, ge=0, le=60_000)
    code: str | None = Field(default=None, max_length=20)
    list_refused_in_settlement: bool = False


@dataclass
class Settled:
    reference: str
    amount: Decimal
    paid_at: datetime
    status: Literal["PAID", "REFUSED"]


@dataclass
class MockState:
    control: ControlBody = field(default_factory=ControlBody)
    payments: dict[str, Settled] = field(default_factory=dict)
    base_latency_ms: tuple[int, int] = (0, 0)

    def record(self, reference: str, amount: Decimal, status: Literal["PAID", "REFUSED"]) -> None:
        self.payments.setdefault(reference, Settled(reference, amount, datetime.now(UTC), status))

    def settlement_csv(self, day: date) -> str:
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(["payment_reference", "amount", "paid_at"])
        for p in sorted(self.payments.values(), key=lambda p: p.paid_at):
            listed = p.status == "PAID" or self.control.list_refused_in_settlement
            if p.paid_at.date() == day and listed:
                writer.writerow([p.reference, f"{p.amount:.2f}", p.paid_at.isoformat()])
        return out.getvalue()


def latency_from_env(name: str, default: tuple[int, int]) -> tuple[int, int]:
    """e.g. AQUACO_LATENCY_MS=2000-4000 (set 0 in tests)."""
    raw = os.environ.get(name)
    if not raw:
        return default
    low, _, high = raw.partition("-")
    return int(low), int(high or low)


def install_common(app: FastAPI, state: MockState, biller_code: str) -> None:
    """Add /_control, /_settlements and the down/slow behaviour to a mock app."""
    router = APIRouter(tags=["mock control"])

    @router.post("/_control")
    def set_control(body: ControlBody) -> ControlBody:
        state.control = body
        return body

    @router.get("/_control")
    def get_control() -> ControlBody:
        return state.control

    @router.get("/_settlements/{day}", response_class=PlainTextResponse)
    def settlement(day: date) -> str:
        return state.settlement_csv(day)

    @router.post("/_settlements/{day}/publish")
    def publish(day: date) -> dict[str, str]:
        """Write <SETTLEMENTS_DIR>/<BILLER>_<day>.csv, the path Reconciliation (M4) reads."""
        directory = Path(os.environ.get("SETTLEMENTS_DIR", "settlements"))
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{biller_code}_{day.isoformat()}.csv"
        path.write_text(state.settlement_csv(day), encoding="utf-8")
        return {"file_path": str(path)}

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "biller": biller_code, "mode": state.control.mode}

    app.include_router(router)

    @app.middleware("http")
    async def failure_injection(request: Request, call_next) -> Response:
        if request.url.path.startswith("/_") or request.url.path == "/health":
            return await call_next(request)
        if state.control.mode == "down":
            return JSONResponse({"error": "service unavailable"}, status_code=503)
        delay = state.control.delay_ms if state.control.mode == "slow" else 0
        low, high = state.base_latency_ms
        if high:
            import random

            delay += random.randint(low, high)
        if delay:
            await asyncio.sleep(delay / 1000)
        return await call_next(request)


def demo_amount(account: str) -> Decimal | None:
    """Deterministic bills so the demo and the tests know what to expect.

    12345678 owes 350.00 (the brief's example); a number ending in 0000 has no bill.
    """
    if account.endswith("0000"):
        return None
    if account in ("12345678", "AQ123456"):
        return Decimal("350.00") if account == "12345678" else Decimal("120.50")
    digits = "".join(ch for ch in account if ch.isdigit()) or "0"
    return Decimal(50 + int(digits[-3:]) % 450) + Decimal("0.75")
