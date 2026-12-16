"""Presentation layer of biller_catalog (FastAPI routers)."""
from paylink.modules.biller_catalog.routers.billers import admin_router, router

routers = [router, admin_router]
