# Mock biller contracts (M3)

Three small FastAPI servers stand in for the billers of brief section 2.4. One image
(`mock_billers/Dockerfile`), three containers, each on port 9000 inside the network.

| Biller | App | Protocol |
|--------|-----|----------|
| ElectroCo | `mock_billers.electroco:app` | REST JSON, fast. v1 and v2 side by side |
| AquaCo | `mock_billers.aquaco:app` | SOAP-style XML on `POST /soap`, 2 to 4 s (`AQUACO_LATENCY_MS`) |
| TopUpNet | `mock_billers.topupnet:app` | REST JSON, `202 ACCEPTED`, signed callback later |

Demo data: meter `12345678` owes 350.00, AquaCo account `AQ123456` owes 120.50, any account
ending in `0000` has no bill, a mobile number ending in `999` is inactive.

## Shared by every mock

- `POST /_control {"mode": ..., "delay_ms": 0, "code": null, "list_refused_in_settlement": false}`
  - `normal`
  - `slow`: every call waits `delay_ms` (12000 for hard case 2)
  - `refuse`: every payment is refused with `code` (AquaCo default 40, hard case 3)
  - `duplicate_callback`: TopUpNet sends each callback twice (hard case 6)
  - `down`: every call answers 503 and nothing is processed
- `GET /_control`: current mode. `GET /health`.
- `GET /_settlements/{date}`: CSV `payment_reference,amount,paid_at` of the payments paid that
  day (refused ones too when `list_refused_in_settlement`, for hard case 7).
- `POST /_settlements/{date}/publish`: writes `$SETTLEMENTS_DIR/<BILLER>_<date>.csv`, the path
  Reconciliation (M4) reads.

## ElectroCo

v1: `POST /api/v1/bills/inquiry {meter_number}` -> `{amount_due: "350.00", customer_name, period}`
or 404 `{error_code, message}`. `POST /api/v1/payments {reference, meter_number, amount}` ->
`{status: PAID, transaction_id}` or 422 `{status: REJECTED, error_code, message}`.
`GET /api/v1/payments/{reference}` -> `{status: PAID | REJECTED | NOT_FOUND}`.

v2 (change request): `POST /api/v2/bill-inquiries {meterNo}` -> `{dueAmountPiasters: 35000}`;
`POST /api/v2/payments {paymentRef, meterNo, amountPiasters}` -> `{result: SUCCESS | FAILURE,
txnId, errorCode, errorText}`; `GET /api/v2/payments/{paymentRef}` -> `{result: SUCCESS |
FAILURE | UNKNOWN_REF}`. Every v2 request carries `X-Timestamp` and
`X-Signature = hex HMAC-SHA256(ELECTROCO_V2_SECRET, timestamp + "." + body)`; else 401.

## AquaCo

`<Envelope><Body><Operation>...</Operation></Body></Envelope>`. Operations `GetBill(AccountNo)`,
`PayBill(AccountNo, PaymentRef, Amount)`, `GetPaymentStatus(PaymentRef)`. Answers carry
`ResultCode` and `ResultMessage`: 0 OK, 10 account not found, 31 amount exceeds bill,
40 account suspended, 99 system error. `GetPaymentStatus` -> `Status` PAID, FAILED or UNKNOWN_REF.

## TopUpNet

`POST /v1/topups {reference, msisdn, amount, callback_url}` -> 202 `{status: ACCEPTED,
transaction_id}`. After `TOPUPNET_CALLBACK_DELAY_S` (default 10) it POSTs to `callback_url`
`{transaction_id, reference, status: success | failed, error_code, message}` with `X-Timestamp`
and `X-Signature` (HMAC-SHA256 with `TOPUPNET_CALLBACK_SECRET`). `GET /v1/topups/{reference}`
-> `{status: SUCCESS | FAILED}` or 404. `GET /_callbacks` lists undelivered callbacks,
`POST /_callbacks/send` delivers them now.
