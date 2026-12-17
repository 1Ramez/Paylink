"""Presentation layer of accounts_wallet (FastAPI routers)."""
from paylink.modules.accounts_wallet.routes.accounts import admin_router, router
from paylink.modules.accounts_wallet.routes.support import support_router, verify_router
from paylink.modules.accounts_wallet.routes.wallet import router as wallet_router

routers = [router, admin_router, wallet_router, support_router, verify_router]
