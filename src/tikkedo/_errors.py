from typing import Any, Dict, List, Optional, Type

import httpx

__all__ = [
    "TikkedoError",
    "APIError",
    "ValidationError",
    "AuthenticationError",
    "PermissionDeniedError",
    "NotFoundError",
    "ConflictError",
    "RateLimitError",
    "APIConnectionError",
    "SignatureVerificationError",
]


class TikkedoError(Exception):
    """Error base del SDK. Todas las excepciones del paquete heredan de esta."""

    def __init__(
        self,
        message: str,
        *,
        status: Optional[int] = None,
        code: Optional[str] = None,
        details: Optional[List[Dict[str, Any]]] = None,
        request_id: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code
        self.details: List[Dict[str, Any]] = details or []
        self.request_id = request_id

    def __str__(self) -> str:
        prefix = " ".join(str(p) for p in (self.status, self.code) if p is not None)
        return f"[{prefix}] {self.message}" if prefix else self.message


class APIError(TikkedoError):
    """La API respondió con un estado 4xx o 5xx."""


class ValidationError(APIError):
    """400 o 422: el cuerpo o los parámetros no cumplen el contrato."""


class AuthenticationError(APIError):
    """401: falta la llave de API o no es válida."""


class PermissionDeniedError(APIError):
    """403: por ejemplo, PRODUCTION_NOT_ENABLED."""


class NotFoundError(APIError):
    """404: NOT_FOUND, NOT_AVAILABLE, RUC_NOT_FOUND, EXCHANGE_RATE_NOT_FOUND o UBIGEO_NOT_FOUND."""


class ConflictError(APIError):
    """409: IDEMPOTENCY_KEY_REUSED, NUMBER_IN_USE, VOID_IN_PROGRESS, etc."""


class RateLimitError(APIError):
    """429: se superó el límite de peticiones por minuto."""

    def __init__(self, message: str, *, retry_after: Optional[float] = None, **kwargs: Any) -> None:
        super().__init__(message, **kwargs)
        self.retry_after = retry_after


class APIConnectionError(TikkedoError):
    """No hubo respuesta HTTP: error de red, DNS o timeout."""


class SignatureVerificationError(TikkedoError):
    """La firma de un webhook no es válida o está fuera de la tolerancia."""


_STATUS_ERRORS: Dict[int, Type[APIError]] = {
    400: ValidationError,
    401: AuthenticationError,
    403: PermissionDeniedError,
    404: NotFoundError,
    409: ConflictError,
    422: ValidationError,
}


def parse_retry_after(response: httpx.Response) -> Optional[float]:
    value = response.headers.get("retry-after")
    try:
        return max(float(value), 0.0) if value is not None else None
    except ValueError:
        # shortcut: no se interpreta Retry-After como fecha HTTP; la API envía segundos.
        return None


def error_from_response(response: httpx.Response) -> APIError:
    try:
        body = response.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        body = {}
    message = body.get("message") or response.reason_phrase or "Error de la API"
    kwargs: Dict[str, Any] = {
        "status": response.status_code,
        "code": body.get("error"),
        "details": body.get("details") if isinstance(body.get("details"), list) else None,
        "request_id": response.headers.get("x-request-id"),
    }
    if response.status_code == 429:
        return RateLimitError(str(message), retry_after=parse_retry_after(response), **kwargs)
    cls = _STATUS_ERRORS.get(response.status_code, APIError)
    return cls(str(message), **kwargs)
