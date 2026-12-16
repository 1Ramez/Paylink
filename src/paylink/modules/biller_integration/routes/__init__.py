"""Presentation layer of biller_integration (FastAPI routers)."""
from paylink.modules.biller_integration.routes.callbacks import router as callbacks_router

routers = [callbacks_router]
