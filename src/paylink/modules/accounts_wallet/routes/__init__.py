"""Presentation layer of accounts_wallet (FastAPI routers)."""
from paylink.modules.accounts_wallet.routes.accounts import admin_router, router

routers = [router, admin_router]
