"""Presentation layer of biller_integration (FastAPI routers)."""
from paylink.modules.biller_integration.routers.callbacks import router as callback_router
from paylink.modules.biller_integration.routers.inquiry import router as inquiry_router

routers = [callback_router, inquiry_router]
