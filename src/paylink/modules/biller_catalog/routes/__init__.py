"""Presentation layer of biller_catalog (FastAPI routers)."""
from paylink.modules.biller_catalog.routes.admin import router as admin_router
from paylink.modules.biller_catalog.routes.billers import router

routers = [router, admin_router]
