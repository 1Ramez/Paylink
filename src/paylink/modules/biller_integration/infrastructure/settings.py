"""Biller settings from the environment (no secrets in code; dev defaults only).

<BILLER>_URL is where each biller lives (the mock containers in compose). Adding a biller adds
its own variables here and its integration class in wiring.py (hard case 8).
"""
import os
from collections.abc import Mapping

from paylink.modules.biller_integration.application.gateway import BillerSettings


def load_settings(env: Mapping[str, str] | None = None) -> dict[str, BillerSettings]:
    env = os.environ if env is None else env
    return {
        "ELECTROCO": BillerSettings(
            "ELECTROCO", env.get("ELECTROCO_URL", "http://localhost:9001"),
            {"api_version": env.get("ELECTROCO_API_VERSION", "v1"),
             "secret": env.get("ELECTROCO_V2_SECRET", "electroco-dev-secret")},
        ),
        "AQUACO": BillerSettings("AQUACO", env.get("AQUACO_URL", "http://localhost:9002")),
        "TOPUPNET": BillerSettings(
            "TOPUPNET", env.get("TOPUPNET_URL", "http://localhost:9003"),
            {"callback_url": env.get("TOPUPNET_CALLBACK_URL",
                                     "http://localhost:8000/callbacks/topupnet"),
             "callback_secret": env.get("TOPUPNET_CALLBACK_SECRET", "topupnet-dev-secret")},
        ),
    }
