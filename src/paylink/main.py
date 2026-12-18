"""FastAPI entry point. Each module plugs its routers in through register_routers()."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from paylink.shared.errors import install_error_handlers

OPENAPI_TAGS = [
    {"name": "system", "description": "Health and technical endpoints."},
    {"name": "accounts", "description": "Customer and agent accounts."},
    {"name": "wallet", "description": "Wallet balance, history and top-ups."},
    {"name": "fees", "description": "Fee quotes and fee rules."},
    {"name": "admin", "description": "Administration (role ADMIN)."},
    {"name": "support", "description": "Customer support (role SUPPORT)."},
    {"name": "billers", "description": "Biller and service catalog, bill inquiry."},
    {"name": "payments", "description": "Bill payments."},
    {"name": "callbacks", "description": "Asynchronous callbacks from billers."},
    {"name": "notifications", "description": "Customer notifications."},
    {"name": "reconciliation", "description": "Settlement files and reconciliation reports."},
]


def register_routers(app: FastAPI) -> None:
    """Add every module's routers. Each module exposes a list `routers` from its routes/ package
    (routes/ is the presentation layer; it cannot be called api/ because api.py, the module's
    public interface, already uses that name):

        from paylink.modules.accounts_wallet.routes import routers as accounts_wallet
    from paylink.modules.biller_catalog.routes import routers as biller_catalog
    from paylink.modules.fees_commissions.routes import routers as fees_commissions
    from paylink.modules.biller_integration.routes import routers as biller_integration
        for router in accounts_wallet:
            app.include_router(router)

    Keep one block per module so members do not edit the same lines.
    """
    from paylink.modules.accounts_wallet.routes import routers as accounts_wallet
    from paylink.modules.biller_catalog.routes import routers as biller_catalog
    from paylink.modules.biller_integration.routes import routers as biller_integration
    from paylink.modules.fees_commissions.routes import routers as fees_commissions
    from paylink.modules.notifications.routes import routers as notifications
    from paylink.modules.payment_processing.routes import routers as payment_processing
    from paylink.modules.reconciliation.routes import routers as reconciliation

    for router in accounts_wallet:
        app.include_router(router)
    for router in fees_commissions:
        app.include_router(router)
    for router in biller_catalog:
        app.include_router(router)
    for router in biller_integration:
        app.include_router(router)
    for router in payment_processing:
        app.include_router(router)
    for router in notifications:
        app.include_router(router)
    for router in reconciliation:
        app.include_router(router)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Wire the in-process event listeners when EVENT_BUS=inprocess (broker mode uses workers)."""
    from paylink.inprocess_wiring import start_inprocess_listeners

    stop = start_inprocess_listeners()
    try:
        yield
    finally:
        if stop is not None:
            stop()


def create_app() -> FastAPI:
    application = FastAPI(title="PayLink", version="0.2.0", openapi_tags=OPENAPI_TAGS,
                          lifespan=lifespan)
    install_error_handlers(application)

    @application.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        """Liveness check used by Docker, CI and the deployment health check."""
        return {"status": "ok"}

    register_routers(application)
    return application


app = create_app()
