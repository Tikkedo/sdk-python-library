import uuid
from typing import (
    TYPE_CHECKING,
    AsyncIterator,
    Dict,
    Iterator,
    List,
    Optional,
    Sequence,
    Union,
    cast,
)
from urllib.parse import quote

from .types import (
    AgentDocumentStatus,
    Despatch,
    DespatchCreateParams,
    DespatchList,
    DespatchStatus,
    Document,
    DocumentCreateParams,
    DocumentDetail,
    DocumentList,
    DocumentStatus,
    ExchangeRate,
    PdfFormat,
    Perception,
    PerceptionCreateParams,
    PerceptionList,
    Retention,
    RetentionCreateParams,
    RetentionList,
    RucInfo,
    Series,
    SeriesList,
    StatusSummary,
    Ubigeo,
    UbigeoList,
    WebhookEndpointList,
    WebhookEndpointWithSecret,
)

if TYPE_CHECKING:
    from ._client import AsyncTikkedo, Tikkedo

TypeFilter = Union[str, Sequence[str], None]


def _id(value: str) -> str:
    # Un id vacío convertiría GET /v1/documents/{id} en el listado; se rechaza antes de enviar.
    if not isinstance(value, str) or not value.strip():
        raise ValueError("El id no puede estar vacío.")
    return quote(value, safe="")


def _create_headers(idempotency_key: Optional[str], respond_async: bool) -> Dict[str, str]:
    # La llave se genera una vez por llamada y se reutiliza en todos los reintentos.
    headers = {"Idempotency-Key": idempotency_key or str(uuid.uuid4())}
    if respond_async:
        headers["Prefer"] = "respond-async"
    return headers


def _join(value: TypeFilter) -> Optional[str]:
    if value is None or isinstance(value, str):
        return value
    return ",".join(value)


def _list_params(
    limit: Optional[int],
    starting_after: Optional[str],
    status: Optional[str],
    type_key: Optional[str],
    type_value: TypeFilter,
    number: Optional[str],
    issuer_ruc: Optional[str],
    issue_date_from: Optional[str],
    issue_date_to: Optional[str],
) -> Dict[str, Union[str, int, None]]:
    return {
        "limit": limit,
        "startingAfter": starting_after,
        "status": status,
        # None en los recursos de un solo tipo: la API rechaza el filtro (422).
        **({type_key: _join(type_value)} if type_key else {}),
        "number": number,
        "issuerRuc": issuer_ruc,
        "issueDateFrom": issue_date_from,
        "issueDateTo": issue_date_to,
    }


# --- Síncronos ---------------------------------------------------------------


class _Resource:
    def __init__(self, client: "Tikkedo") -> None:
        self._client = client


class Documents(_Resource):
    """Facturas (01), boletas (03), notas de crédito (07) y notas de débito (08)."""

    def create(
        self,
        params: DocumentCreateParams,
        *,
        idempotency_key: Optional[str] = None,
        respond_async: bool = False,
    ) -> Document:
        """Emite un comprobante. Sin ``idempotency_key`` se genera un UUID4 para esta llamada."""
        response = self._client._request(
            "POST",
            "/v1/documents",
            body=params,
            headers=_create_headers(idempotency_key, respond_async),
        )
        return cast(Document, response.json())

    def retrieve(self, document_id: str) -> DocumentDetail:
        response = self._client._request("GET", f"/v1/documents/{_id(document_id)}")
        return cast(DocumentDetail, response.json())

    def list(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[DocumentStatus] = None,
        document_type: TypeFilter = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> DocumentList:
        params = _list_params(
            limit, starting_after, status, "documentType", document_type,
            number, issuer_ruc, issue_date_from, issue_date_to,
        )  # fmt: skip
        response = self._client._request("GET", "/v1/documents", params=params)
        return cast(DocumentList, response.json())

    def list_auto_paging(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[DocumentStatus] = None,
        document_type: TypeFilter = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> Iterator[Document]:
        """Recorre todas las páginas siguiendo ``nextCursor``."""
        cursor = starting_after
        while True:
            page = self.list(
                limit=limit, starting_after=cursor, status=status, document_type=document_type,
                number=number, issuer_ruc=issuer_ruc, issue_date_from=issue_date_from,
                issue_date_to=issue_date_to,
            )  # fmt: skip
            yield from page["data"]
            if not page["hasMore"] or not page["nextCursor"]:
                return
            cursor = page["nextCursor"]

    def void(self, document_id: str, *, reason: str) -> Document:
        """Pide la baja del comprobante ante SUNAT (202, ``void.status`` = ``requested``)."""
        response = self._client._request(
            "POST",
            f"/v1/documents/{_id(document_id)}/void",
            body={"reason": reason},
            idempotent=False,
        )
        return cast(Document, response.json())

    def xml(self, document_id: str) -> bytes:
        """XML firmado, byte por byte (no se decodifica para no alterar la firma)."""
        return self._client._request("GET", f"/v1/documents/{_id(document_id)}/xml").content

    def cdr(self, document_id: str) -> bytes:
        """CDR de SUNAT en ZIP."""
        return self._client._request("GET", f"/v1/documents/{_id(document_id)}/cdr").content

    def pdf(self, document_id: str, *, format: PdfFormat = "a4") -> bytes:
        response = self._client._request(
            "GET", f"/v1/documents/{_id(document_id)}/pdf", params={"format": format}
        )
        return response.content


class Despatches(_Resource):
    """Guías de remisión remitente (09) y transportista (31)."""

    def create(
        self,
        params: DespatchCreateParams,
        *,
        idempotency_key: Optional[str] = None,
        respond_async: bool = False,
    ) -> Despatch:
        response = self._client._request(
            "POST",
            "/v1/despatches",
            body=params,
            headers=_create_headers(idempotency_key, respond_async),
        )
        return cast(Despatch, response.json())

    def retrieve(self, despatch_id: str) -> Despatch:
        response = self._client._request("GET", f"/v1/despatches/{_id(despatch_id)}")
        return cast(Despatch, response.json())

    def list(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[DespatchStatus] = None,
        despatch_type: TypeFilter = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> DespatchList:
        params = _list_params(
            limit, starting_after, status, "despatchType", despatch_type,
            number, issuer_ruc, issue_date_from, issue_date_to,
        )  # fmt: skip
        response = self._client._request("GET", "/v1/despatches", params=params)
        return cast(DespatchList, response.json())

    def list_auto_paging(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[DespatchStatus] = None,
        despatch_type: TypeFilter = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> Iterator[Despatch]:
        cursor = starting_after
        while True:
            page = self.list(
                limit=limit, starting_after=cursor, status=status, despatch_type=despatch_type,
                number=number, issuer_ruc=issuer_ruc, issue_date_from=issue_date_from,
                issue_date_to=issue_date_to,
            )  # fmt: skip
            yield from page["data"]
            if not page["hasMore"] or not page["nextCursor"]:
                return
            cursor = page["nextCursor"]

    def xml(self, despatch_id: str) -> bytes:
        return self._client._request("GET", f"/v1/despatches/{_id(despatch_id)}/xml").content

    def cdr(self, despatch_id: str) -> bytes:
        """Solo en producción; en sandbox responde 404 NOT_AVAILABLE."""
        return self._client._request("GET", f"/v1/despatches/{_id(despatch_id)}/cdr").content

    def pdf(self, despatch_id: str) -> bytes:
        """Solo en formato A4."""
        return self._client._request("GET", f"/v1/despatches/{_id(despatch_id)}/pdf").content


class Retentions(_Resource):
    """Comprobantes de retención (20). Los montos los calcula la API."""

    def create(
        self,
        params: RetentionCreateParams,
        *,
        idempotency_key: Optional[str] = None,
        respond_async: bool = False,
    ) -> Retention:
        """Emite un comprobante. Sin ``idempotency_key`` se genera un UUID4 para esta llamada."""
        response = self._client._request(
            "POST",
            "/v1/retentions",
            body=params,
            headers=_create_headers(idempotency_key, respond_async),
        )
        return cast(Retention, response.json())

    def retrieve(self, retention_id: str) -> Retention:
        response = self._client._request("GET", f"/v1/retentions/{_id(retention_id)}")
        return cast(Retention, response.json())

    def list(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[AgentDocumentStatus] = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> RetentionList:
        params = _list_params(
            limit, starting_after, status, None, None,
            number, issuer_ruc, issue_date_from, issue_date_to,
        )  # fmt: skip
        response = self._client._request("GET", "/v1/retentions", params=params)
        return cast(RetentionList, response.json())

    def list_auto_paging(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[AgentDocumentStatus] = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> Iterator[Retention]:
        """Recorre todas las páginas siguiendo ``nextCursor``."""
        cursor = starting_after
        while True:
            page = self.list(
                limit=limit, starting_after=cursor, status=status, number=number,
                issuer_ruc=issuer_ruc, issue_date_from=issue_date_from,
                issue_date_to=issue_date_to,
            )  # fmt: skip
            yield from page["data"]
            if not page["hasMore"] or not page["nextCursor"]:
                return
            cursor = page["nextCursor"]

    def void(self, retention_id: str, *, reason: str) -> Retention:
        """Pide la reversión ante SUNAT (202, ``void.status`` = ``requested``)."""
        response = self._client._request(
            "POST",
            f"/v1/retentions/{_id(retention_id)}/void",
            body={"reason": reason},
            idempotent=False,
        )
        return cast(Retention, response.json())

    def cancel_void(self, retention_id: str) -> Retention:
        """Cancela una reversión que aún no se envió a SUNAT (``void.status`` = ``requested``).

        ``ConflictError``: ``VOID_ALREADY_SENT`` si ya se envió; si no hay, ``NO_PENDING_VOID``.
        """
        response = self._client._request(
            "POST",
            f"/v1/retentions/{_id(retention_id)}/void/cancel",
            idempotent=False,
        )
        return cast(Retention, response.json())

    def xml(self, retention_id: str) -> bytes:
        """XML firmado, byte por byte (no se decodifica para no alterar la firma)."""
        return self._client._request("GET", f"/v1/retentions/{_id(retention_id)}/xml").content

    def cdr(self, retention_id: str) -> bytes:
        """CDR de SUNAT en ZIP."""
        return self._client._request("GET", f"/v1/retentions/{_id(retention_id)}/cdr").content

    def pdf(self, retention_id: str, *, format: Optional[PdfFormat] = None) -> bytes:
        """Sin ``format``, el formato por defecto de la marca del RUC emisor."""
        response = self._client._request(
            "GET", f"/v1/retentions/{_id(retention_id)}/pdf", params={"format": format}
        )
        return response.content


class Perceptions(_Resource):
    """Comprobantes de percepción (40). Los montos los calcula la API."""

    def create(
        self,
        params: PerceptionCreateParams,
        *,
        idempotency_key: Optional[str] = None,
        respond_async: bool = False,
    ) -> Perception:
        """Emite un comprobante. Sin ``idempotency_key`` se genera un UUID4 para esta llamada."""
        response = self._client._request(
            "POST",
            "/v1/perceptions",
            body=params,
            headers=_create_headers(idempotency_key, respond_async),
        )
        return cast(Perception, response.json())

    def retrieve(self, perception_id: str) -> Perception:
        response = self._client._request("GET", f"/v1/perceptions/{_id(perception_id)}")
        return cast(Perception, response.json())

    def list(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[AgentDocumentStatus] = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> PerceptionList:
        params = _list_params(
            limit, starting_after, status, None, None,
            number, issuer_ruc, issue_date_from, issue_date_to,
        )  # fmt: skip
        response = self._client._request("GET", "/v1/perceptions", params=params)
        return cast(PerceptionList, response.json())

    def list_auto_paging(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[AgentDocumentStatus] = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> Iterator[Perception]:
        """Recorre todas las páginas siguiendo ``nextCursor``."""
        cursor = starting_after
        while True:
            page = self.list(
                limit=limit, starting_after=cursor, status=status, number=number,
                issuer_ruc=issuer_ruc, issue_date_from=issue_date_from,
                issue_date_to=issue_date_to,
            )  # fmt: skip
            yield from page["data"]
            if not page["hasMore"] or not page["nextCursor"]:
                return
            cursor = page["nextCursor"]

    def void(self, perception_id: str, *, reason: str) -> Perception:
        """Pide la reversión ante SUNAT (202, ``void.status`` = ``requested``)."""
        response = self._client._request(
            "POST",
            f"/v1/perceptions/{_id(perception_id)}/void",
            body={"reason": reason},
            idempotent=False,
        )
        return cast(Perception, response.json())

    def cancel_void(self, perception_id: str) -> Perception:
        """Cancela una reversión que aún no se envió a SUNAT (``void.status`` = ``requested``).

        ``ConflictError``: ``VOID_ALREADY_SENT`` si ya se envió; si no hay, ``NO_PENDING_VOID``.
        """
        response = self._client._request(
            "POST",
            f"/v1/perceptions/{_id(perception_id)}/void/cancel",
            idempotent=False,
        )
        return cast(Perception, response.json())

    def xml(self, perception_id: str) -> bytes:
        """XML firmado, byte por byte (no se decodifica para no alterar la firma)."""
        return self._client._request("GET", f"/v1/perceptions/{_id(perception_id)}/xml").content

    def cdr(self, perception_id: str) -> bytes:
        """CDR de SUNAT en ZIP."""
        return self._client._request("GET", f"/v1/perceptions/{_id(perception_id)}/cdr").content

    def pdf(self, perception_id: str, *, format: Optional[PdfFormat] = None) -> bytes:
        """Sin ``format``, el formato por defecto de la marca del RUC emisor."""
        response = self._client._request(
            "GET", f"/v1/perceptions/{_id(perception_id)}/pdf", params={"format": format}
        )
        return response.content


class SeriesResource(_Resource):
    def list(self, *, issuer_ruc: str) -> SeriesList:
        response = self._client._request("GET", "/v1/series", params={"issuerRuc": issuer_ruc})
        return cast(SeriesList, response.json())

    def set_last_number(self, *, issuer_ruc: str, series: str, last_number: int) -> Series:
        """Fija el último número ya emitido en otro sistema. Solo sube el contador."""
        body = {"issuerRuc": issuer_ruc, "series": series, "lastNumber": last_number}
        response = self._client._request("POST", "/v1/series", body=body)
        return cast(Series, response.json())


class WebhookEndpoints(_Resource):
    def create(self, *, url: str, events: Optional[List[str]] = None) -> WebhookEndpointWithSecret:
        """Registra un endpoint. El ``secret`` solo viene en esta respuesta: guárdalo."""
        body: Dict[str, object] = {"url": url}
        if events is not None:
            body["events"] = events
        response = self._client._request(
            "POST", "/v1/webhook-endpoints", body=body, idempotent=False
        )
        return cast(WebhookEndpointWithSecret, response.json())

    def list(self) -> WebhookEndpointList:
        response = self._client._request("GET", "/v1/webhook-endpoints")
        return cast(WebhookEndpointList, response.json())

    def delete(self, endpoint_id: str) -> None:
        """Desactiva el endpoint (no se puede reactivar)."""
        self._client._request("DELETE", f"/v1/webhook-endpoints/{_id(endpoint_id)}")


class Status(_Resource):
    def summary(self) -> StatusSummary:
        response = self._client._request("GET", "/status/v1/summary")
        return cast(StatusSummary, response.json())


def _ubigeo_params(q: str, limit: Optional[int]) -> Dict[str, Union[str, int, None]]:
    return {"q": q, "limit": limit}


class Lookups(_Resource):
    """Padrón RUC, tipo de cambio y ubigeos.

    Son de solo lectura: se reintentan (también ``ruc``, que es un POST).

    Errores: ``NotFoundError`` con ``code`` ``RUC_NOT_FOUND``, ``EXCHANGE_RATE_NOT_FOUND`` o
    ``UBIGEO_NOT_FOUND``; ``APIError`` con ``LOOKUP_UNAVAILABLE`` si el servicio no respondió.
    """

    def ruc(self, ruc: str) -> RucInfo:
        response = self._client._request("POST", "/v1/lookups/ruc", body={"ruc": ruc})
        return cast(RucInfo, response.json())

    def exchange_rate(self, *, date: Optional[str] = None) -> ExchangeRate:
        """Sin ``date``, el de hoy en Lima; sin publicación ese día, el último publicado."""
        params = {"date": date} if date else None
        response = self._client._request("GET", "/v1/exchange-rate", params=params)
        return cast(ExchangeRate, response.json())

    def ubigeos(self, *, q: str, limit: Optional[int] = None) -> UbigeoList:
        params = _ubigeo_params(q, limit)
        response = self._client._request("GET", "/v1/lookups/ubigeos", params=params)
        return cast(UbigeoList, response.json())

    def ubigeo(self, code: str) -> Ubigeo:
        response = self._client._request("GET", f"/v1/lookups/ubigeos/{_id(code)}")
        return cast(Ubigeo, response.json())


# --- Asíncronos (misma interfaz) ---------------------------------------------


class _AsyncResource:
    def __init__(self, client: "AsyncTikkedo") -> None:
        self._client = client


class AsyncDocuments(_AsyncResource):
    async def create(
        self,
        params: DocumentCreateParams,
        *,
        idempotency_key: Optional[str] = None,
        respond_async: bool = False,
    ) -> Document:
        response = await self._client._request(
            "POST",
            "/v1/documents",
            body=params,
            headers=_create_headers(idempotency_key, respond_async),
        )
        return cast(Document, response.json())

    async def retrieve(self, document_id: str) -> DocumentDetail:
        response = await self._client._request("GET", f"/v1/documents/{_id(document_id)}")
        return cast(DocumentDetail, response.json())

    async def list(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[DocumentStatus] = None,
        document_type: TypeFilter = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> DocumentList:
        params = _list_params(
            limit, starting_after, status, "documentType", document_type,
            number, issuer_ruc, issue_date_from, issue_date_to,
        )  # fmt: skip
        response = await self._client._request("GET", "/v1/documents", params=params)
        return cast(DocumentList, response.json())

    async def list_auto_paging(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[DocumentStatus] = None,
        document_type: TypeFilter = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> AsyncIterator[Document]:
        cursor = starting_after
        while True:
            page = await self.list(
                limit=limit, starting_after=cursor, status=status, document_type=document_type,
                number=number, issuer_ruc=issuer_ruc, issue_date_from=issue_date_from,
                issue_date_to=issue_date_to,
            )  # fmt: skip
            for item in page["data"]:
                yield item
            if not page["hasMore"] or not page["nextCursor"]:
                return
            cursor = page["nextCursor"]

    async def void(self, document_id: str, *, reason: str) -> Document:
        response = await self._client._request(
            "POST",
            f"/v1/documents/{_id(document_id)}/void",
            body={"reason": reason},
            idempotent=False,
        )
        return cast(Document, response.json())

    async def xml(self, document_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/documents/{_id(document_id)}/xml")
        return response.content

    async def cdr(self, document_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/documents/{_id(document_id)}/cdr")
        return response.content

    async def pdf(self, document_id: str, *, format: PdfFormat = "a4") -> bytes:
        response = await self._client._request(
            "GET", f"/v1/documents/{_id(document_id)}/pdf", params={"format": format}
        )
        return response.content


class AsyncDespatches(_AsyncResource):
    async def create(
        self,
        params: DespatchCreateParams,
        *,
        idempotency_key: Optional[str] = None,
        respond_async: bool = False,
    ) -> Despatch:
        response = await self._client._request(
            "POST",
            "/v1/despatches",
            body=params,
            headers=_create_headers(idempotency_key, respond_async),
        )
        return cast(Despatch, response.json())

    async def retrieve(self, despatch_id: str) -> Despatch:
        response = await self._client._request("GET", f"/v1/despatches/{_id(despatch_id)}")
        return cast(Despatch, response.json())

    async def list(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[DespatchStatus] = None,
        despatch_type: TypeFilter = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> DespatchList:
        params = _list_params(
            limit, starting_after, status, "despatchType", despatch_type,
            number, issuer_ruc, issue_date_from, issue_date_to,
        )  # fmt: skip
        response = await self._client._request("GET", "/v1/despatches", params=params)
        return cast(DespatchList, response.json())

    async def list_auto_paging(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[DespatchStatus] = None,
        despatch_type: TypeFilter = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> AsyncIterator[Despatch]:
        cursor = starting_after
        while True:
            page = await self.list(
                limit=limit, starting_after=cursor, status=status, despatch_type=despatch_type,
                number=number, issuer_ruc=issuer_ruc, issue_date_from=issue_date_from,
                issue_date_to=issue_date_to,
            )  # fmt: skip
            for item in page["data"]:
                yield item
            if not page["hasMore"] or not page["nextCursor"]:
                return
            cursor = page["nextCursor"]

    async def xml(self, despatch_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/despatches/{_id(despatch_id)}/xml")
        return response.content

    async def cdr(self, despatch_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/despatches/{_id(despatch_id)}/cdr")
        return response.content

    async def pdf(self, despatch_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/despatches/{_id(despatch_id)}/pdf")
        return response.content


class AsyncRetentions(_AsyncResource):
    async def create(
        self,
        params: RetentionCreateParams,
        *,
        idempotency_key: Optional[str] = None,
        respond_async: bool = False,
    ) -> Retention:
        response = await self._client._request(
            "POST",
            "/v1/retentions",
            body=params,
            headers=_create_headers(idempotency_key, respond_async),
        )
        return cast(Retention, response.json())

    async def retrieve(self, retention_id: str) -> Retention:
        response = await self._client._request("GET", f"/v1/retentions/{_id(retention_id)}")
        return cast(Retention, response.json())

    async def list(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[AgentDocumentStatus] = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> RetentionList:
        params = _list_params(
            limit, starting_after, status, None, None,
            number, issuer_ruc, issue_date_from, issue_date_to,
        )  # fmt: skip
        response = await self._client._request("GET", "/v1/retentions", params=params)
        return cast(RetentionList, response.json())

    async def list_auto_paging(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[AgentDocumentStatus] = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> AsyncIterator[Retention]:
        cursor = starting_after
        while True:
            page = await self.list(
                limit=limit, starting_after=cursor, status=status, number=number,
                issuer_ruc=issuer_ruc, issue_date_from=issue_date_from,
                issue_date_to=issue_date_to,
            )  # fmt: skip
            for item in page["data"]:
                yield item
            if not page["hasMore"] or not page["nextCursor"]:
                return
            cursor = page["nextCursor"]

    async def void(self, retention_id: str, *, reason: str) -> Retention:
        response = await self._client._request(
            "POST",
            f"/v1/retentions/{_id(retention_id)}/void",
            body={"reason": reason},
            idempotent=False,
        )
        return cast(Retention, response.json())

    async def cancel_void(self, retention_id: str) -> Retention:
        response = await self._client._request(
            "POST",
            f"/v1/retentions/{_id(retention_id)}/void/cancel",
            idempotent=False,
        )
        return cast(Retention, response.json())

    async def xml(self, retention_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/retentions/{_id(retention_id)}/xml")
        return response.content

    async def cdr(self, retention_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/retentions/{_id(retention_id)}/cdr")
        return response.content

    async def pdf(self, retention_id: str, *, format: Optional[PdfFormat] = None) -> bytes:
        response = await self._client._request(
            "GET", f"/v1/retentions/{_id(retention_id)}/pdf", params={"format": format}
        )
        return response.content


class AsyncPerceptions(_AsyncResource):
    async def create(
        self,
        params: PerceptionCreateParams,
        *,
        idempotency_key: Optional[str] = None,
        respond_async: bool = False,
    ) -> Perception:
        response = await self._client._request(
            "POST",
            "/v1/perceptions",
            body=params,
            headers=_create_headers(idempotency_key, respond_async),
        )
        return cast(Perception, response.json())

    async def retrieve(self, perception_id: str) -> Perception:
        response = await self._client._request("GET", f"/v1/perceptions/{_id(perception_id)}")
        return cast(Perception, response.json())

    async def list(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[AgentDocumentStatus] = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> PerceptionList:
        params = _list_params(
            limit, starting_after, status, None, None,
            number, issuer_ruc, issue_date_from, issue_date_to,
        )  # fmt: skip
        response = await self._client._request("GET", "/v1/perceptions", params=params)
        return cast(PerceptionList, response.json())

    async def list_auto_paging(
        self,
        *,
        limit: Optional[int] = None,
        starting_after: Optional[str] = None,
        status: Optional[AgentDocumentStatus] = None,
        number: Optional[str] = None,
        issuer_ruc: Optional[str] = None,
        issue_date_from: Optional[str] = None,
        issue_date_to: Optional[str] = None,
    ) -> AsyncIterator[Perception]:
        cursor = starting_after
        while True:
            page = await self.list(
                limit=limit, starting_after=cursor, status=status, number=number,
                issuer_ruc=issuer_ruc, issue_date_from=issue_date_from,
                issue_date_to=issue_date_to,
            )  # fmt: skip
            for item in page["data"]:
                yield item
            if not page["hasMore"] or not page["nextCursor"]:
                return
            cursor = page["nextCursor"]

    async def void(self, perception_id: str, *, reason: str) -> Perception:
        response = await self._client._request(
            "POST",
            f"/v1/perceptions/{_id(perception_id)}/void",
            body={"reason": reason},
            idempotent=False,
        )
        return cast(Perception, response.json())

    async def cancel_void(self, perception_id: str) -> Perception:
        response = await self._client._request(
            "POST",
            f"/v1/perceptions/{_id(perception_id)}/void/cancel",
            idempotent=False,
        )
        return cast(Perception, response.json())

    async def xml(self, perception_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/perceptions/{_id(perception_id)}/xml")
        return response.content

    async def cdr(self, perception_id: str) -> bytes:
        response = await self._client._request("GET", f"/v1/perceptions/{_id(perception_id)}/cdr")
        return response.content

    async def pdf(self, perception_id: str, *, format: Optional[PdfFormat] = None) -> bytes:
        response = await self._client._request(
            "GET", f"/v1/perceptions/{_id(perception_id)}/pdf", params={"format": format}
        )
        return response.content


class AsyncSeriesResource(_AsyncResource):
    async def list(self, *, issuer_ruc: str) -> SeriesList:
        response = await self._client._request(
            "GET", "/v1/series", params={"issuerRuc": issuer_ruc}
        )
        return cast(SeriesList, response.json())

    async def set_last_number(self, *, issuer_ruc: str, series: str, last_number: int) -> Series:
        body = {"issuerRuc": issuer_ruc, "series": series, "lastNumber": last_number}
        response = await self._client._request("POST", "/v1/series", body=body)
        return cast(Series, response.json())


class AsyncWebhookEndpoints(_AsyncResource):
    async def create(
        self, *, url: str, events: Optional[List[str]] = None
    ) -> WebhookEndpointWithSecret:
        body: Dict[str, object] = {"url": url}
        if events is not None:
            body["events"] = events
        response = await self._client._request(
            "POST", "/v1/webhook-endpoints", body=body, idempotent=False
        )
        return cast(WebhookEndpointWithSecret, response.json())

    async def list(self) -> WebhookEndpointList:
        response = await self._client._request("GET", "/v1/webhook-endpoints")
        return cast(WebhookEndpointList, response.json())

    async def delete(self, endpoint_id: str) -> None:
        await self._client._request("DELETE", f"/v1/webhook-endpoints/{_id(endpoint_id)}")


class AsyncStatus(_AsyncResource):
    async def summary(self) -> StatusSummary:
        response = await self._client._request("GET", "/status/v1/summary")
        return cast(StatusSummary, response.json())


class AsyncLookups(_AsyncResource):
    """Versión asíncrona de :class:`Lookups`."""

    async def ruc(self, ruc: str) -> RucInfo:
        response = await self._client._request("POST", "/v1/lookups/ruc", body={"ruc": ruc})
        return cast(RucInfo, response.json())

    async def exchange_rate(self, *, date: Optional[str] = None) -> ExchangeRate:
        params = {"date": date} if date else None
        response = await self._client._request("GET", "/v1/exchange-rate", params=params)
        return cast(ExchangeRate, response.json())

    async def ubigeos(self, *, q: str, limit: Optional[int] = None) -> UbigeoList:
        params = _ubigeo_params(q, limit)
        response = await self._client._request("GET", "/v1/lookups/ubigeos", params=params)
        return cast(UbigeoList, response.json())

    async def ubigeo(self, code: str) -> Ubigeo:
        response = await self._client._request("GET", f"/v1/lookups/ubigeos/{_id(code)}")
        return cast(Ubigeo, response.json())
