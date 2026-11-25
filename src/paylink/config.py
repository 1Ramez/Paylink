"""Application settings read from environment variables (no secrets in code)."""
import os

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql://paylink:paylink@localhost:5432/paylink"
)