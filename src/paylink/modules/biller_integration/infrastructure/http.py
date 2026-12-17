"""HTTP plumbing shared by the adapters: a client per biller and transport errors mapped to
BillerConnectionError (the request never reached the biller)."""
import httpx

from paylink.modules.biller_integration.application.gateway import (
    BillerConnectionError,
    BillerProtocolError,
)

# Longer than the 10 s business timeout: TimeoutGateway decides, this only frees the thread.
HTTP_TIMEOUT = httpx.Timeout(30.0, connect=3.0)


def make_client(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=HTTP_TIMEOUT)


def send(client: httpx.Client, method: str, url: str, **kwargs) -> httpx.Response:
    """Send; ConnectError and 503 (mock contract: nothing processed) mean not received."""
    try:
        response = client.request(method, url, **kwargs)
    except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
        raise BillerConnectionError(str(exc)) from exc
    if response.status_code == 503:
        raise BillerConnectionError("biller answered 503: request not processed")
    return response


def json_of(response: httpx.Response) -> dict:
    try:
        data = response.json()
    except ValueError as exc:
        raise BillerProtocolError(f"not JSON (HTTP {response.status_code})") from exc
    if not isinstance(data, dict):
        raise BillerProtocolError("JSON object expected")
    return data


NOT_RECEIVED_REASON = "The biller has no record of this payment. No money was taken."
