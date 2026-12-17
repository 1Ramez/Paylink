"""Presentation layer of payment_processing (FastAPI routers)."""
from paylink.modules.payment_processing.routes.payments import router as payments_router

routers = [payments_router]
