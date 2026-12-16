"""HMAC-SHA256 request signing shared by ElectroCo v2 (we sign) and TopUpNet callbacks (we
verify): hex HMAC(secret, timestamp + "." + body)."""
import hashlib
import hmac


def signature(secret: str, timestamp: str, body: bytes) -> str:
    return hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()


def is_valid(secret: str, timestamp: str, body: bytes, given: str) -> bool:
    return bool(given) and hmac.compare_digest(signature(secret, timestamp, body), given)
