"""TopUpNet mock: mobile top-up, REST JSON, asynchronous.

POST /v1/topups answers 202 "ACCEPTED" at once; the final result ("success" or "failed") is
POSTed to the caller's callback_url later (TOPUPNET_CALLBACK_DELAY_S, default 10 s), signed
with X-Timestamp and X-Signature = HMAC-SHA256(secret, timestamp + "." + body).
In duplicate_callback mode every callback is sent twice (hard case 6).
GET /_callbacks shows callbacks not delivered yet; POST /_callbacks/send delivers them now.
"""
import json
import os
import threading
import time
import uuid
from dataclasses import dataclass
from decimal import Decimal

import httpx
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from mock_billers.common import MockState, install_common, latency_from_env
from mock_billers.signing import sign

BILLER = "TOPUPNET"


class TopUpRequest(BaseModel):
    reference: str
    msisdn: str
    amount: Decimal = Field(gt=0)
    callback_url: str


@dataclass
class PendingCallback:
    url: str
    payload: dict
    copies: int


def create_app(secret: str | None = None, callback_delay_s: float | None = None,
               client: httpx.Client | None = None) -> FastAPI:
    secret = secret or os.environ.get("TOPUPNET_CALLBACK_SECRET", "topupnet-dev-secret")
    delay = (float(os.environ.get("TOPUPNET_CALLBACK_DELAY_S", "10"))
             if callback_delay_s is None else callback_delay_s)
    app = FastAPI(title="TopUpNet mock")
    state = MockState(base_latency_ms=latency_from_env("TOPUPNET_LATENCY_MS", (0, 0)))
    app.state.mock = state
    install_common(app, state, BILLER)
    topups: dict[str, dict] = {}
    pending: list[PendingCallback] = []
    lock = threading.Lock()

    def deliver(callback: PendingCallback) -> list[int]:
        body = json.dumps(callback.payload).encode()
        statuses = []
        http = client or httpx.Client(timeout=10)
        for _ in range(callback.copies):
            timestamp = str(int(time.time()))
            headers = {"Content-Type": "application/json", "X-Timestamp": timestamp,
                       "X-Signature": sign(secret, timestamp, body)}
            try:
                statuses.append(http.post(callback.url, content=body, headers=headers)
                                .status_code)
            except httpx.HTTPError:
                statuses.append(0)
        return statuses

    def deliver_later(callback: PendingCallback) -> None:
        time.sleep(delay)
        with lock:
            if callback not in pending:
                return
            pending.remove(callback)
        deliver(callback)

    @app.post("/v1/topups", status_code=202)
    def topup(body: TopUpRequest):
        if body.reference in topups:
            return {"status": "ACCEPTED", "transaction_id": topups[body.reference]["id"]}
        transaction_id = "TN-" + uuid.uuid4().hex[:10].upper()
        if state.control.mode == "refuse":
            outcome = ("failed", state.control.code or "TN500", "Top-up refused by TopUpNet.")
        elif body.msisdn.endswith("999"):
            outcome = ("failed", "TN404", "This mobile number is not active.")
        else:
            outcome = ("success", None, "Top-up done.")
        topups[body.reference] = {"id": transaction_id, "status": outcome[0]}
        state.record(body.reference, body.amount,
                     "PAID" if outcome[0] == "success" else "REFUSED")
        payload = {"transaction_id": transaction_id, "reference": body.reference,
                   "status": outcome[0], "error_code": outcome[1], "message": outcome[2]}
        copies = 2 if state.control.mode == "duplicate_callback" else 1
        callback = PendingCallback(body.callback_url, payload, copies)
        with lock:
            pending.append(callback)
        if delay >= 0:
            threading.Thread(target=deliver_later, args=(callback,), daemon=True).start()
        return {"status": "ACCEPTED", "transaction_id": transaction_id}

    @app.get("/v1/topups/{reference}")
    def topup_status(reference: str):
        known = topups.get(reference)
        if not known:
            return JSONResponse({"reference": reference, "status": "NOT_FOUND"}, 404)
        return {"reference": reference, "transaction_id": known["id"],
                "status": known["status"].upper()}

    @app.get("/v1/msisdn/{msisdn}")
    def check_number(msisdn: str):
        return {"msisdn": msisdn, "active": not msisdn.endswith("999"), "operator": "DemoNet"}

    @app.get("/_callbacks")
    def pending_callbacks() -> list[dict]:
        with lock:
            return [{"url": c.url, "payload": c.payload, "copies": c.copies} for c in pending]

    @app.post("/_callbacks/send")
    def send_now() -> dict:
        with lock:
            due, pending[:] = list(pending), []
        return {"delivered": [deliver(c) for c in due]}

    return app


app = create_app()
