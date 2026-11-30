import asyncio
import json
import os
import random
import time
from types import TracebackType
from typing import Any, Awaitable, Callable, Dict, Mapping, Optional, Type, Union

import httpx

from ._errors import APIConnectionError, TikkedoError, error_from_response, parse_retry_after
from ._resources import (
    AsyncDespatches,
    AsyncDocuments,
    AsyncLookups,
    AsyncPerceptions,
    AsyncRetentions,
    AsyncSeriesResource,
    AsyncStatus,
    AsyncWebhookEndpoints,
    Despatches,
    Documents,
    Lookups,
    Perceptions,
    Retentions,
    SeriesResource,
    Status,
    WebhookEndpoints,
)
from ._version import __version__

DEFAULT_BASE_URL = "https://api.tikkedo.com"
# La API espera unos segundos a SUNAT dentro del POST: un timeout corto cortaría la respuesta.
DEFAULT_TIMEOUT = 60.0
DEFAULT_MAX_RETRIES = 2
MAX_RETRY_DELAY = 60.0

Params = Mapping[str, Union[str, int, None]]


class _BaseClient:
    """Configuración, armado de la petición y política de reintentos (común a sync y async)."""

    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        max_retries: int,
    ) -> None:
        api_key = api_key or os.environ.get("TIKKEDO_API_KEY")
        if not api_key:
            raise TikkedoError(
                "Falta la llave de API: pasa api_key o define la variable TIKKEDO_API_KEY."
            )
        self.api_key = api_key
        self.base_url = (base_url or os.environ.get("TIKKEDO_BASE_URL") or DEFAULT_BASE_URL).rstrip(
            "/"
        )
        self.max_retries = max(0, max_retries)
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Accept": "application/json",
            "User-Agent": f"tikkedo-python/{__version__}",
        }

    def __repr__(self) -> str:
        # No mostrar la llave completa.
        return f"{type(self).__name__}(base_url={self.base_url!r}, api_key={self.api_key[:8]!r}…)"

    def _prepare(
        self,
        params: Optional[Params],
        body: Optional[Any],
        headers: Optional[Dict[str, str]],
    ) -> Dict[str, Any]:
        merged = {**self._headers, **(headers or {})}
        content: Optional[bytes] = None
        if body is not None:
            # Se serializa una sola vez: los reintentos deben enviar exactamente los mismos bytes
            # (la API compara el cuerpo, en el mismo orden, para la Idempotency-Key).
            content = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            merged["Content-Type"] = "application/json"
        clean = {k: v for k, v in (params or {}).items() if v is not None}
        return {"params": clean, "content": content, "headers": merged}

    def _retry_on_error(self, exc: httpx.TransportError, attempt: int, idempotent: bool) -> bool:
        if attempt >= self.max_retries:
            return False
        # Sin idempotencia solo se reintenta si la petición no llegó a salir.
        return idempotent or isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout))

    def _retry_on_status(self, status: int, attempt: int, idempotent: bool) -> bool:
        if attempt >= self.max_retries:
            return False
        if status == 429:
            return True
        return idempotent and status in (500, 502, 503, 504)

    def _retry_delay(self, attempt: int, response: Optional[httpx.Response]) -> float:
        if response is not None:
            retry_after = parse_retry_after(response)
            if retry_after is not None:
                return min(retry_after, MAX_RETRY_DELAY)
        base: float = min(0.5 * 2**attempt, 8.0)
        return base * random.uniform(0.5, 1.0)


class Tikkedo(_BaseClient):
    """Cliente síncrono de la API de Tikkedo.

    >>> client = Tikkedo(api_key="tk_test_...")
    >>> doc = client.documents.retrieve("...")
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Union[float, httpx.Timeout] = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        super().__init__(api_key, base_url, max_retries)
        self._owns_http = http_client is None
        self._http = http_client or httpx.Client(timeout=timeout)
        self._sleep: Callable[[float], None] = time.sleep
        self.documents = Documents(self)
        self.despatches = Despatches(self)
        self.retentions = Retentions(self)
        self.perceptions = Perceptions(self)
        self.series = SeriesResource(self)
        self.webhook_endpoints = WebhookEndpoints(self)
        self.status = Status(self)
        self.lookups = Lookups(self)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Params] = None,
        body: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
        idempotent: bool = True,
    ) -> httpx.Response:
        kwargs = self._prepare(params, body, headers)
        attempt = 0
        while True:
            try:
                response = self._http.request(method, self.base_url + path, **kwargs)
            except httpx.TransportError as exc:
                if not self._retry_on_error(exc, attempt, idempotent):
                    raise APIConnectionError(f"Error de conexión con Tikkedo: {exc}") from exc
                self._sleep(self._retry_delay(attempt, None))
                attempt += 1
                continue
            if response.is_success:
                return response
            if not self._retry_on_status(response.status_code, attempt, idempotent):
                raise error_from_response(response)
            self._sleep(self._retry_delay(attempt, response))
            attempt += 1

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def __enter__(self) -> "Tikkedo":
        return self

    def __exit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        self.close()


class AsyncTikkedo(_BaseClient):
    """Cliente asíncrono (asyncio) de la API de Tikkedo. Misma interfaz con ``await``."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: Union[float, httpx.Timeout] = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        super().__init__(api_key, base_url, max_retries)
        self._owns_http = http_client is None
        self._http = http_client or httpx.AsyncClient(timeout=timeout)
        self._sleep: Callable[[float], Awaitable[None]] = asyncio.sleep
        self.documents = AsyncDocuments(self)
        self.despatches = AsyncDespatches(self)
        self.retentions = AsyncRetentions(self)
        self.perceptions = AsyncPerceptions(self)
        self.series = AsyncSeriesResource(self)
        self.webhook_endpoints = AsyncWebhookEndpoints(self)
        self.status = AsyncStatus(self)
        self.lookups = AsyncLookups(self)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Params] = None,
        body: Optional[Any] = None,
        headers: Optional[Dict[str, str]] = None,
        idempotent: bool = True,
    ) -> httpx.Response:
        kwargs = self._prepare(params, body, headers)
        attempt = 0
        while True:
            try:
                response = await self._http.request(method, self.base_url + path, **kwargs)
            except httpx.TransportError as exc:
                if not self._retry_on_error(exc, attempt, idempotent):
                    raise APIConnectionError(f"Error de conexión con Tikkedo: {exc}") from exc
                await self._sleep(self._retry_delay(attempt, None))
                attempt += 1
                continue
            if response.is_success:
                return response
            if not self._retry_on_status(response.status_code, attempt, idempotent):
                raise error_from_response(response)
            await self._sleep(self._retry_delay(attempt, response))
            attempt += 1

    async def close(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    async def __aenter__(self) -> "AsyncTikkedo":
        return self

    async def __aexit__(
        self,
        exc_type: Optional[Type[BaseException]],
        exc: Optional[BaseException],
        tb: Optional[TracebackType],
    ) -> None:
        await self.close()
