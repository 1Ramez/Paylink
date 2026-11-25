"""FastAPI entry point. Module routers are registered here as they are built."""
from fastapi import FastAPI

app = FastAPI(title="PayLink", version="0.1.0")


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    """Liveness check used by Docker, CI and the deployment health check."""
    return {"status": "ok"}