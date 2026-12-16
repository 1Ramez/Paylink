"""Minimal local mock-biller health server and empty daily settlement writer."""
import csv
import json
import os
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

SETTLEMENT_HEADER = ("payment_reference", "amount", "paid_at")


def write_daily_settlement(
    biller_code: str, settlements_dir: Path, business_date: date
) -> Path:
    settlements_dir.mkdir(parents=True, exist_ok=True)
    settlement_path = settlements_dir / f"{biller_code}_{business_date.isoformat()}.csv"
    try:
        with settlement_path.open("x", encoding="utf-8", newline="") as settlement_file:
            csv.writer(settlement_file, lineterminator="\n").writerow(SETTLEMENT_HEADER)
    except FileExistsError:
        pass
    return settlement_path


class HealthHandler(BaseHTTPRequestHandler):
    biller_code = ""

    def do_GET(self) -> None:
        if self.path != "/health":
            self.send_error(404)
            return

        body = json.dumps({"status": "ok", "biller_code": self.biller_code}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    biller_code = os.environ["BILLER_CODE"]
    port = int(os.environ["PORT"])
    settlements_dir = Path(os.environ["SETTLEMENTS_DIR"])
    business_date = datetime.now(timezone.utc).date()
    write_daily_settlement(biller_code, settlements_dir, business_date)

    handler = type(
        f"{biller_code.title()}HealthHandler",
        (HealthHandler,),
        {"biller_code": biller_code},
    )
    server = ThreadingHTTPServer(("0.0.0.0", port), handler)
    try:
        server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
