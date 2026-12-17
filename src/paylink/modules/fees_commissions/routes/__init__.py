"""Presentation layer of fees_commissions (FastAPI routers)."""
from paylink.modules.fees_commissions.routes.admin import router as admin_router

routers = [admin_router]
