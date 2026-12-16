"""Application settings read from environment variables (no secrets in code)."""
import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://paylink:paylink@localhost:5432/paylink"
)
EVENT_BUS = os.environ.get("EVENT_BUS", "inprocess").strip().lower()
BROKER_URL = os.environ.get("BROKER_URL", "amqp://guest:guest@localhost:5672/%2F")