"""Verificación de webhooks de Tikkedo (cabecera ``X-Tikkedo-Signature``).

Implementa https://docs.tikkedo.com/webhooks/verificar-firma/:
``v1 = HMAC-SHA256(secreto, "<t>.<cuerpo crudo>")`` en hexadecimal, con tolerancia de 300 s.
"""

import hashlib
import hmac
import json
import time
from typing import Dict, Optional, Union, cast

from ._errors import SignatureVerificationError
from .types import WebhookEvent

__all__ = ["construct_event", "SIGNATURE_HEADER", "DEFAULT_TOLERANCE"]

SIGNATURE_HEADER = "X-Tikkedo-Signature"
DEFAULT_TOLERANCE = 300


def construct_event(
    payload: Union[bytes, str],
    sig_header: Optional[str],
    secret: str,
    tolerance: int = DEFAULT_TOLERANCE,
) -> WebhookEvent:
    """Verifica la firma y devuelve el evento ya parseado.

    ``payload`` debe ser el cuerpo crudo de la petición, tal como llegó (no el JSON re-serializado).
    Lanza ``SignatureVerificationError`` si la cabecera falta, está mal formada, la firma no
    coincide o ``t`` está a más de ``tolerance`` segundos de la hora actual.
    """
    raw = payload.encode("utf-8") if isinstance(payload, str) else payload
    parts: Dict[str, str] = {}
    for part in (sig_header or "").split(","):
        if "=" in part:
            key, value = part.split("=", 1)
            parts[key.strip()] = value.strip()

    timestamp = parts.get("t", "")
    signature = parts.get("v1", "")
    if not (timestamp.isascii() and timestamp.isdigit()) or not signature:
        raise SignatureVerificationError("Cabecera de firma ausente o mal formada.")
    if abs(int(time.time()) - int(timestamp)) > tolerance:
        raise SignatureVerificationError("La firma está fuera de la tolerancia de tiempo.")

    expected = hmac.new(secret.encode("utf-8"), timestamp.encode() + b"." + raw, hashlib.sha256)
    # Se comparan bytes: compare_digest con str falla si el valor recibido no es ASCII.
    if not hmac.compare_digest(expected.hexdigest().encode(), signature.encode("utf-8")):
        raise SignatureVerificationError("La firma no coincide.")

    return cast(WebhookEvent, json.loads(raw))
