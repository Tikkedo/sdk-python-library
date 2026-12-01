"""Tipos de la API de Tikkedo v1.

Las respuestas son diccionarios simples con las mismas llaves (camelCase) que devuelve la API.
Los TypedDict solo sirven para el autocompletado y el chequeo estático; no validan nada en runtime.
"""

from typing import List, Literal, Optional, TypedDict, Union

# Monto: número o texto sin signo (hasta 12 enteros y 10 decimales).
Amount = Union[int, float, str]

DocumentType = Literal["01", "03", "07", "08"]
DespatchType = Literal["09", "31"]
IdentityDocumentType = Literal["0", "1", "4", "6", "7"]
Currency = Literal["PEN", "USD", "EUR"]
Environment = Literal["sandbox", "production"]
PdfFormat = Literal["a4", "ticket"]

DocumentStatus = Literal[
    "pending",
    "accepted",
    "accepted_with_observations",
    "rejected",
    "invalid",
    "credentials_error",
    "sunat_error",
    "needs_review",
    "awaiting_summary",
    "voided",
]

DespatchStatus = Literal[
    "pending",
    "validated",
    "awaiting_ticket",
    "accepted",
    "accepted_with_observations",
    "rejected",
    "invalid",
    "credentials_error",
    "sunat_error",
    "needs_review",
]

# Retenciones y percepciones.
AgentDocumentStatus = Literal[
    "pending",
    "accepted",
    "accepted_with_observations",
    "rejected",
    "invalid",
    "credentials_error",
    "sunat_error",
    "needs_review",
    "voided",
]


Simulation = Literal["rejected", "outage", "observed"]


# --- Solicitud: comprobantes -------------------------------------------------


class _CustomerParamsBase(TypedDict):
    documentType: IdentityDocumentType
    documentNumber: str
    name: str


class CustomerParams(_CustomerParamsBase, total=False):
    address: str
    # Correo del cliente: cuando SUNAT acepta el comprobante, Tikkedo le envía el PDF y el XML.
    email: str


# Catálogo 07. Desde "11", operaciones gratuitas: el precio es referencial y no suma al total.
TaxCode = Literal[
    "10",
    "20",
    "30",
    "11",
    "12",
    "13",
    "14",
    "15",
    "16",
    "21",
    "31",
    "32",
    "33",
    "34",
    "35",
    "36",
    "37",
]


class Adjustment(TypedDict, total=False):
    """Descuento o recargo: ``amount`` o ``percent``, uno de los dos."""

    amount: Amount
    percent: Amount


class _DocumentItemParamsBase(TypedDict):
    description: str
    quantity: Amount


class DocumentItemParams(_DocumentItemParamsBase, total=False):
    unitPrice: Amount
    unitValue: Amount
    taxCode: TaxCode
    unitCode: str
    # Descuento de toda la línea. El monto va con IGV con unitPrice y sin IGV con unitValue.
    discount: Adjustment


class InstallmentParams(TypedDict):
    amount: Amount
    dueDate: str


class _PaymentParamsBase(TypedDict):
    type: Literal["cash", "credit"]


class PaymentParams(_PaymentParamsBase, total=False):
    installments: List[InstallmentParams]


class ReferenceLineParams(TypedDict):
    line: int
    quantity: Amount


class _ReferenceParamsBase(TypedDict):
    documentType: Literal["01", "03"]
    number: str


class ReferenceParams(_ReferenceParamsBase, total=False):
    issueDate: str
    # Solo notas de crédito: toma las líneas, descuentos y recargo del comprobante, en vez de items.
    lines: Union[Literal["all"], List[ReferenceLineParams]]


class _DetractionParamsBase(TypedDict):
    code: str
    percent: Amount


class DetractionParams(_DetractionParamsBase, total=False):
    amountPen: Amount
    # Solo si la factura no es en soles.
    exchangeRate: Amount
    rounding: Literal["cents", "integer"]
    bankAccount: str
    paymentMeansCode: str


class _DocumentCreateParamsBase(TypedDict):
    documentType: DocumentType
    series: str
    customer: CustomerParams


class DocumentCreateParams(_DocumentCreateParamsBase, total=False):
    # Obligatorio, salvo en la nota de crédito con reference.lines.
    items: List[DocumentItemParams]
    # Descuento sobre toda la venta, después de los de línea.
    discount: Adjustment
    # Recargo al consumo de restaurantes y hoteles; no lleva IGV.
    consumptionCharge: Adjustment
    # Solo facturas: operación sujeta a detracción (SPOT).
    detraction: DetractionParams
    # Solo sandbox: simula la respuesta de SUNAT.
    simulate: Simulation
    issuerRuc: str
    issueDate: str
    currency: Currency
    payment: PaymentParams
    igvRegime: Literal["general"]
    reference: ReferenceParams
    reasonCode: str


# --- Respuesta: comprobantes -------------------------------------------------


class Issuer(TypedDict):
    ruc: str


class Party(TypedDict):
    documentNumber: str
    name: str


class Totals(TypedDict):
    taxed: float
    exonerated: float
    unaffected: float
    igv: float
    discount: float
    charge: float
    # Referenciales, de las operaciones gratuitas: no suman al total.
    free: float
    freeIgv: float
    total: float


class Detraction(TypedDict):
    code: str
    percent: float
    amountPen: float
    bankAccount: str
    paymentMeansCode: str


class Igv(TypedDict):
    regime: Literal["general", "restaurants_hotels"]
    rate: str


class RuleFinding(TypedDict, total=False):
    severity: Literal["ERROR", "OBSERVATION"]
    code: str
    message: str
    detail: str


class DocumentSunat(TypedDict):
    endpoint: Literal["beta", "production"]
    code: Optional[str]
    message: Optional[str]
    ruleFindings: List[RuleFinding]
    validationErrors: List[str]


class Links(TypedDict):
    xml: str
    cdr: str
    pdf: str


class DocumentVoid(TypedDict):
    status: Literal["requested", "sent", "accepted", "rejected"]
    reason: str
    requestedBy: str
    requestedAt: str
    sunatMessage: Optional[str]


class Document(TypedDict):
    id: str
    object: Literal["document"]
    documentType: DocumentType
    number: str
    status: DocumentStatus
    environment: Environment
    simulation: Optional[Simulation]
    issuer: Issuer
    issueDate: str
    currency: Currency
    customer: Party
    igv: Igv
    totals: Totals
    amountInWords: str
    detraction: Optional[Detraction]
    sunat: DocumentSunat
    hash: Optional[str]
    links: Links
    void: Optional[DocumentVoid]
    createdAt: str
    updatedAt: str


class DocumentLine(TypedDict):
    line: int
    description: str
    quantity: str
    unitCode: str
    unitValue: str
    taxCode: TaxCode
    discount: Optional[str]


class DocumentDetail(Document):
    """Comprobante con sus líneas: solo lo devuelve ``documents.retrieve``."""

    items: List[DocumentLine]


class DocumentList(TypedDict):
    object: Literal["list"]
    data: List[Document]
    hasMore: bool
    nextCursor: Optional[str]


# --- Guías de remisión -------------------------------------------------------


class DespatchPartyParams(TypedDict):
    documentType: IdentityDocumentType
    documentNumber: str
    name: str


class _DespatchAddressBase(TypedDict):
    ubigeo: str
    address: str


class DespatchAddress(_DespatchAddressBase, total=False):
    establishmentCode: str


class _RelatedDocumentParamsBase(TypedDict):
    documentType: str
    number: str


class RelatedDocumentParams(_RelatedDocumentParamsBase, total=False):
    issuerRuc: str


class _TransferParamsBase(TypedDict):
    startDate: str
    grossWeight: Amount
    origin: DespatchAddress


class TransferParams(_TransferParamsBase, total=False):
    reasonCode: str
    reasonDescription: str
    mode: Literal["01", "02"]
    weightUnit: Literal["KGM", "TNE"]
    packages: int
    destination: DespatchAddress


class _CarrierParamsBase(TypedDict):
    ruc: str
    name: str


class CarrierParams(_CarrierParamsBase, total=False):
    mtcRegistration: str


class VehicleParams(TypedDict):
    plate: str


class DriverParams(TypedDict):
    documentType: Literal["1", "4", "7"]
    documentNumber: str
    firstName: str
    lastName: str
    license: str


class _DespatchItemParamsBase(TypedDict):
    description: str
    quantity: Amount


class DespatchItemParams(_DespatchItemParamsBase, total=False):
    unitCode: str
    code: str


class _DespatchCreateParamsBase(TypedDict):
    despatchType: DespatchType
    series: str
    recipient: DespatchPartyParams
    transfer: TransferParams
    items: List[DespatchItemParams]


class DespatchCreateParams(_DespatchCreateParamsBase, total=False):
    issuerRuc: str
    issueDate: str
    note: str
    shipper: DespatchPartyParams
    relatedDocuments: List[RelatedDocumentParams]
    carrier: CarrierParams
    vehicles: List[VehicleParams]
    drivers: List[DriverParams]


class DespatchTransfer(TypedDict, total=False):
    reasonCode: Optional[str]
    mode: Optional[str]
    startDate: str
    origin: DespatchAddress
    destination: DespatchAddress
    grossWeight: float
    weightUnit: Literal["KGM", "TNE"]


class DespatchSunat(TypedDict):
    code: Optional[str]
    message: Optional[str]
    ticket: Optional[str]
    validationErrors: List[str]
    ruleFindings: List[RuleFinding]


class Despatch(TypedDict):
    id: str
    object: Literal["despatch"]
    despatchType: DespatchType
    number: str
    status: DespatchStatus
    environment: Environment
    issuer: Issuer
    issueDate: str
    recipient: Party
    transfer: DespatchTransfer
    sunat: DespatchSunat
    hash: Optional[str]
    links: Links
    createdAt: str
    updatedAt: str


class DespatchList(TypedDict):
    object: Literal["list"]
    data: List[Despatch]
    hasMore: bool
    nextCursor: Optional[str]


# --- Retenciones y percepciones -----------------------------------------------


class _SupplierParamsBase(TypedDict):
    documentType: Literal["6"]
    documentNumber: str
    name: str


class SupplierParams(_SupplierParamsBase, total=False):
    address: str


class _PerceptionCustomerParamsBase(TypedDict):
    documentType: IdentityDocumentType
    documentNumber: str
    name: str


class PerceptionCustomerParams(_PerceptionCustomerParamsBase, total=False):
    address: str


class _AgentPaymentParamsBase(TypedDict):
    amount: Amount
    date: str


class AgentPaymentParams(_AgentPaymentParamsBase, total=False):
    number: int


class AgentExchangeRateParams(TypedDict):
    rate: Amount
    date: str


class AgentPayment(TypedDict):
    number: int
    amount: float
    date: str


class AgentExchangeRate(TypedDict):
    # Texto decimal, para no perder dígitos.
    rate: str
    date: str


class AgentParty(TypedDict):
    documentType: IdentityDocumentType
    documentNumber: str
    name: str


class _RetentionItemParamsBase(TypedDict):
    documentType: Literal["01", "07", "08"]
    number: str
    issueDate: str
    total: Amount


class RetentionItemParams(_RetentionItemParamsBase, total=False):
    currency: Currency
    # Obligatorio, salvo en la nota de crédito (07), que va sin pago.
    payment: AgentPaymentParams
    # Obligatorio si la moneda no es PEN.
    exchangeRate: AgentExchangeRateParams


class _RetentionCreateParamsBase(TypedDict):
    series: str
    supplier: SupplierParams
    items: List[RetentionItemParams]


class RetentionCreateParams(_RetentionCreateParamsBase, total=False):
    issuerRuc: str
    issueDate: str
    regime: Literal["01"]
    note: str


class RetentionItem(TypedDict):
    documentType: Literal["01", "07", "08"]
    number: str
    issueDate: str
    total: float
    currency: Currency
    payment: Optional[AgentPayment]
    exchangeRate: Optional[AgentExchangeRate]
    retained: Optional[float]
    paid: Optional[float]


class RetentionRegime(TypedDict):
    code: Literal["01"]
    rate: Literal["3.00"]


class RetentionTotals(TypedDict):
    retained: float
    paid: float


class Retention(TypedDict):
    id: str
    object: Literal["retention"]
    documentType: Literal["20"]
    number: str
    status: AgentDocumentStatus
    environment: Environment
    issuer: Issuer
    issueDate: str
    currency: Literal["PEN"]
    supplier: AgentParty
    regime: RetentionRegime
    totals: RetentionTotals
    items: List[RetentionItem]
    note: Optional[str]
    sunat: DocumentSunat
    hash: Optional[str]
    void: Optional[DocumentVoid]
    links: Links
    createdAt: str
    updatedAt: str


class RetentionList(TypedDict):
    object: Literal["list"]
    data: List[Retention]
    hasMore: bool
    nextCursor: Optional[str]


class _PerceptionItemParamsBase(TypedDict):
    documentType: Literal["01", "03", "07", "08"]
    number: str
    issueDate: str
    total: Amount


class PerceptionItemParams(_PerceptionItemParamsBase, total=False):
    currency: Currency
    # Obligatorio, salvo en la nota de crédito (07), que va sin cobro.
    payment: AgentPaymentParams
    # Obligatorio si la moneda no es PEN.
    exchangeRate: AgentExchangeRateParams


class _PerceptionCreateParamsBase(TypedDict):
    series: str
    customer: PerceptionCustomerParams
    items: List[PerceptionItemParams]


class PerceptionCreateParams(_PerceptionCreateParamsBase, total=False):
    issuerRuc: str
    issueDate: str
    regime: Literal["01", "02", "03"]
    note: str


class PerceptionItem(TypedDict):
    documentType: Literal["01", "03", "07", "08"]
    number: str
    issueDate: str
    total: float
    currency: Currency
    payment: Optional[AgentPayment]
    exchangeRate: Optional[AgentExchangeRate]
    perceived: Optional[float]
    collected: Optional[float]


class PerceptionRegime(TypedDict):
    code: Literal["01", "02", "03"]
    rate: Literal["2.00", "1.00", "0.50"]


class PerceptionTotals(TypedDict):
    perceived: float
    collected: float


class Perception(TypedDict):
    id: str
    object: Literal["perception"]
    documentType: Literal["40"]
    number: str
    status: AgentDocumentStatus
    environment: Environment
    issuer: Issuer
    issueDate: str
    currency: Literal["PEN"]
    customer: AgentParty
    regime: PerceptionRegime
    totals: PerceptionTotals
    items: List[PerceptionItem]
    note: Optional[str]
    sunat: DocumentSunat
    hash: Optional[str]
    void: Optional[DocumentVoid]
    links: Links
    createdAt: str
    updatedAt: str


class PerceptionList(TypedDict):
    object: Literal["list"]
    data: List[Perception]
    hasMore: bool
    nextCursor: Optional[str]


# --- Series ------------------------------------------------------------------


class _SeriesBase(TypedDict):
    series: str
    lastNumber: int


class Series(_SeriesBase, total=False):
    # Solo en el listado.
    documentType: Optional[str]
    establishmentCode: Optional[str]


class SeriesList(TypedDict):
    data: List[Series]


# --- Webhook endpoints -------------------------------------------------------


class WebhookEndpoint(TypedDict):
    id: str
    url: str
    events: List[str]
    enabled: bool
    createdAt: str


class WebhookEndpointWithSecret(WebhookEndpoint):
    secret: str


class WebhookEndpointList(TypedDict):
    data: List[WebhookEndpoint]


# --- Eventos de webhook ------------------------------------------------------

DocumentEventType = Literal[
    "document.accepted",
    "document.observed",
    "document.rejected",
    "document.invalid",
    "document.credentials_error",
    "document.sunat_error",
    "document.needs_review",
    "document.voided",
    "document.void_rejected",
]
SunatEventType = Literal["sunat.degraded", "sunat.recovered"]
StatusService = Literal["sunat-bill", "sunat-consult", "sunat-beta", "tikkedo-api"]
IncidentKind = Literal["down", "slow"]


class EventSunat(TypedDict):
    code: Optional[str]
    message: Optional[str]


class DocumentEventData(TypedDict):
    documentId: str
    ruc: str
    kind: Literal["sale-document", "note", "despatch", "retention", "perception"]
    number: str
    status: str
    sunat: EventSunat
    hash: Optional[str]


class DocumentEvent(TypedDict):
    id: str
    type: DocumentEventType
    created: str
    environment: Environment
    data: DocumentEventData


class SunatEventData(TypedDict):
    service: StatusService
    serviceName: str
    kind: IncidentKind
    startedAt: str
    resolvedAt: Optional[str]


class SunatEvent(TypedDict):
    id: str
    type: SunatEventType
    created: str
    environment: Environment
    data: SunatEventData


WebhookEvent = Union[DocumentEvent, SunatEvent]


# --- Estado ------------------------------------------------------------------


class StatusDay(TypedDict):
    date: str
    total: int
    failed: int


class StatusServiceSummary(TypedDict):
    id: StatusService
    name: str
    state: Literal["ok", "slow", "down", "unknown"]
    uptime90d: Optional[float]
    p95Ms24h: Optional[float]
    lastCheckAt: Optional[str]
    days: List[StatusDay]


class StatusIncident(TypedDict):
    serviceName: str
    kind: IncidentKind
    startedAt: str
    resolvedAt: Optional[str]


class StatusSummary(TypedDict):
    services: List[StatusServiceSummary]
    lastCheckAt: Optional[str]
    incidents: List[StatusIncident]


# --- Consultas ---------------------------------------------------------------


class RucInfo(TypedDict):
    """Padrón RUC de SUNAT. ``None`` en lo que el padrón no tiene (común en personas naturales)."""

    object: Literal["ruc"]
    ruc: str
    name: str
    taxpayerStatus: Optional[str]
    domicileCondition: Optional[str]
    address: Optional[str]
    ubigeo: Optional[str]
    district: Optional[str]
    province: Optional[str]
    department: Optional[str]
    padronDate: Optional[str]


class ExchangeRate(TypedDict):
    """Tipo de cambio del dólar. ``buy`` y ``sell``: texto decimal con 3 decimales (``"3.470"``)."""

    object: Literal["exchange_rate"]
    date: str
    buy: str
    sell: str
    currency: Literal["USD"]
    publishedDate: str
    source: Literal["sunat", "bcrp-sbs"]


class Ubigeo(TypedDict):
    code: str
    department: str
    province: str
    district: str


class UbigeoList(TypedDict):
    object: Literal["list"]
    data: List[Ubigeo]
