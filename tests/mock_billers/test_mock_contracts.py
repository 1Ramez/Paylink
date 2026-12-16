"""The mock billers follow their contracts and obey POST /_control (work item 11)."""
import csv
import io
import json
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from mock_billers import aquaco, electroco, topupnet
from mock_billers.signing import sign, verify

TODAY = datetime.now(UTC).date().isoformat()


@pytest.fixture
def electro():
    return TestClient(electroco.create_app(secret="s3"))


@pytest.fixture
def aqua(monkeypatch):
    monkeypatch.setenv("AQUACO_LATENCY_MS", "0")
    return TestClient(aquaco.create_app())


@pytest.fixture
def topup():
    return TestClient(topupnet.create_app(secret="t0p", callback_delay_s=-1))


def soap(client, operation: str, **values) -> dict:
    inner = "".join(f"<{k}>{v}</{k}>" for k, v in values.items())
    body = f"<Envelope><Body><{operation}>{inner}</{operation}></Body></Envelope>"
    response = client.post("/soap", content=body, headers={"Content-Type": "text/xml"})
    node = ET.fromstring(response.text).find("Body")[0]
    return {child.tag: child.text for child in node}


def test_electroco_v1_inquiry_and_payment(electro):
    bill = electro.post("/api/v1/bills/inquiry", json={"meter_number": "12345678"}).json()
    assert bill["amount_due"] == "350.00"
    paid = electro.post("/api/v1/payments",
                        json={"reference": "R1", "meter_number": "12345678", "amount": "350.00"})
    assert paid.json()["status"] == "PAID"
    again = electro.post("/api/v1/payments",
                         json={"reference": "R1", "meter_number": "12345678", "amount": "350.00"})
    assert again.json()["transaction_id"] == paid.json()["transaction_id"]
    assert electro.get("/api/v1/payments/R1").json()["status"] == "PAID"
    assert electro.get("/api/v1/payments/R9").json()["status"] == "NOT_FOUND"


def test_electroco_unknown_meter(electro):
    assert electro.post("/api/v1/bills/inquiry", json={"meter_number": "11110000"}).status_code \
        == 404


def test_electroco_v2_needs_a_valid_signature_and_uses_piasters(electro):
    body = json.dumps({"meterNo": "12345678"}).encode()
    unsigned = electro.post("/api/v2/bill-inquiries", content=body)
    assert unsigned.status_code == 401
    ts = "1700000000"
    signed = electro.post("/api/v2/bill-inquiries", content=body,
                          headers={"X-Timestamp": ts, "X-Signature": sign("s3", ts, body)})
    assert signed.json()["dueAmountPiasters"] == 35000


def test_aquaco_xml_bill_and_refusal_above_bill(aqua):
    assert soap(aqua, "GetBill", AccountNo="AQ123456")["DueAmount"] == "120.50"
    refused = soap(aqua, "PayBill", AccountNo="AQ123456", PaymentRef="A1", Amount="500.00")
    assert refused["ResultCode"] == "31"
    ok = soap(aqua, "PayBill", AccountNo="AQ123456", PaymentRef="A2", Amount="120.50")
    assert ok["ResultCode"] == "0" and ok["ReceiptNo"].startswith("AQ-")
    assert soap(aqua, "GetPaymentStatus", PaymentRef="A1")["Status"] == "FAILED"
    assert soap(aqua, "GetPaymentStatus", PaymentRef="A9")["Status"] == "UNKNOWN_REF"


def test_topupnet_accepts_then_calls_back_signed(topup):
    received = []

    class Recorder:
        def post(self, url, content, headers):
            received.append((url, content, headers))
            return type("R", (), {"status_code": 200})()

    client = TestClient(topupnet.create_app(secret="t0p", callback_delay_s=-1,
                                            client=Recorder()))
    body = {"reference": "T1", "msisdn": "01012345678", "amount": "50.00",
            "callback_url": "http://paylink/callbacks/topupnet"}
    accepted = client.post("/v1/topups", json=body)
    assert (accepted.status_code, accepted.json()["status"]) == (202, "ACCEPTED")
    assert len(client.get("/_callbacks").json()) == 1
    client.post("/_callbacks/send")
    url, content, headers = received[0]
    assert json.loads(content)["status"] == "success"
    assert verify("t0p", headers["X-Timestamp"], content, headers["X-Signature"])
    assert client.get("/v1/topups/T1").json()["status"] == "SUCCESS"


def test_topupnet_duplicate_callback_mode_sends_twice(topup):
    topup.post("/_control", json={"mode": "duplicate_callback"})
    topup.post("/v1/topups", json={"reference": "T2", "msisdn": "01012345678", "amount": "5",
                                   "callback_url": "http://x"})
    assert topup.get("/_callbacks").json()[0]["copies"] == 2


def test_control_refuse_down_and_slow(electro):
    electro.post("/_control", json={"mode": "refuse", "code": "E777"})
    refused = electro.post("/api/v1/payments",
                           json={"reference": "R2", "meter_number": "12345678", "amount": "1"})
    assert refused.json()["error_code"] == "E777"
    electro.post("/_control", json={"mode": "down"})
    assert electro.post("/api/v1/bills/inquiry", json={"meter_number": "1"}).status_code == 503
    electro.post("/_control", json={"mode": "slow", "delay_ms": 200})
    start = time.monotonic()
    electro.post("/api/v1/bills/inquiry", json={"meter_number": "12345678"})
    assert time.monotonic() - start >= 0.2
    assert electro.get("/_control").json()["mode"] == "slow"


def test_control_rejects_unknown_modes(electro):
    assert electro.post("/_control", json={"mode": "explode"}).status_code == 422


def test_settlement_file_lists_paid_payments_only_unless_asked(electro, tmp_path, monkeypatch):
    for ref in ("S1", "S2"):
        electro.post("/api/v1/payments",
                     json={"reference": ref, "meter_number": "12345678", "amount": "350.00"})
    electro.post("/_control", json={"mode": "refuse"})
    electro.post("/api/v1/payments",
                 json={"reference": "S3", "meter_number": "12345678", "amount": "10.00"})
    rows = list(csv.DictReader(io.StringIO(electro.get(f"/_settlements/{TODAY}").text)))
    assert [r["payment_reference"] for r in rows] == ["S1", "S2"]
    assert rows[0]["amount"] == "350.00" and rows[0]["paid_at"].startswith(TODAY)

    electro.post("/_control", json={"mode": "normal", "list_refused_in_settlement": True})
    monkeypatch.setenv("SETTLEMENTS_DIR", str(tmp_path))
    path = electro.post(f"/_settlements/{TODAY}/publish").json()["file_path"]
    assert path.endswith(f"ELECTROCO_{TODAY}.csv")
    assert "S3" in open(path).read()
