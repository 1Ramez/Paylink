"""Presentation layer of biller_integration (FastAPI routers)."""
from paylink.modules.biller_integration.routes.callbacks import router as callbacks_router
from paylink.modules.biller_integration.routes.inquiry import router as inquiry_router

routers = [inquiry_router, callbacks_router]
