# Tikkedo para Python

SDK oficial de Python para la [API de Tikkedo](https://docs.tikkedo.com): facturación electrónica SUNAT en Perú. Permite emitir facturas, boletas, notas de crédito y débito, guías de remisión y comprobantes de retención y de percepción, consultar su estado, descargar el XML, el CDR y el PDF, y verificar los webhooks.

- Python 3.9 o superior.
- Única dependencia: [`httpx`](https://www.python-httpx.org/).
- Cliente síncrono y asíncrono, con tipos (`py.typed`).

Documentación completa de la API: https://docs.tikkedo.com

## Instalación

Este paquete **todavía no está publicado en PyPI**: si aparece ahí uno con este nombre antes de que esta nota desaparezca, no es nuestro. Mientras tanto, instálalo desde GitHub:

```bash
pip install "tikkedo @ git+https://github.com/Tikkedo/sdk-python-library"
```

## Inicio rápido

```python
import os

import tikkedo

client = tikkedo.Tikkedo(api_key=os.environ["TIKKEDO_API_KEY"])

factura = client.documents.create(
    {
        "documentType": "01",
        "series": "F001",
        "currency": "PEN",
        "customer": {
            "documentType": "6",
            "documentNumber": "20123456789",
            "name": "Comercial Andina SAC",
        },
        "items": [
            {
                "description": "Servicio de soporte",
                "quantity": 1,
                "unitPrice": 118.00,
                "taxCode": "10",
            },
        ],
    },
    idempotency_key="pedido-1042",
)

print(factura["number"], factura["status"])  # F001-129 accepted
```

Si no se indica `api_key`, el cliente la lee de la variable de entorno `TIKKEDO_API_KEY`.

Las respuestas son diccionarios con los mismos campos (en *camelCase*) que documenta la API. Los tipos `TypedDict` del módulo `tikkedo.types` permiten el autocompletado y el chequeo con mypy o Pyright.

### Configuración

```python
client = tikkedo.Tikkedo(
    api_key="tk_test_...",
    base_url="https://api.tikkedo.com",  # valor por defecto
    timeout=60.0,  # segundos
    max_retries=2,  # reintentos ante fallas temporales
)
```

`POST /v1/documents` espera unos segundos la respuesta de SUNAT dentro de la misma solicitud. Por eso el tiempo de espera por defecto es de 60 segundos; se recomienda no bajarlo de 30. También es posible pasar un `httpx.Client` propio con `http_client=` (por ejemplo, para configurar un proxy).

El cliente puede usarse como gestor de contexto para cerrar las conexiones al terminar:

```python
with tikkedo.Tikkedo() as client:
    ...
```

## Sandbox y producción

El ambiente lo define la llave:

| Llave | Ambiente | SUNAT |
|---|---|---|
| `tk_test_…` | Sandbox | Ambiente beta de SUNAT |
| `tk_live_…` | Producción | Producción |

Durante el acceso anticipado, emitir con una llave `tk_live_` responde `403 PRODUCTION_NOT_ENABLED` (`tikkedo.PermissionDeniedError`). El contrato es el mismo en ambos ambientes. Ver [Sandbox](https://docs.tikkedo.com/sandbox/).

## Comprobantes

### Boleta

```python
boleta = client.documents.create(
    {
        "documentType": "03",
        "series": "B001",
        "customer": {
            "documentType": "1",
            "documentNumber": "12345678",
            "name": "Juan Pérez Quispe",
        },
        "items": [
            {"description": "Menú ejecutivo", "quantity": 2, "unitPrice": 18.75, "taxCode": "10"},
            {"description": "Libro", "quantity": 1, "unitPrice": 45, "taxCode": "20"},
        ],
    },
    idempotency_key="ticket-889",
)
# Las boletas quedan en "awaiting_summary" hasta el resumen diario.
```

### Descuentos y recargo al consumo

```python
factura = client.documents.create(
    {
        "documentType": "01",
        "series": "F001",
        "customer": {
            "documentType": "6",
            "documentNumber": "20123456789",
            "name": "Comercial Andina SAC",
        },
        "items": [
            {
                "description": "Menú ejecutivo",
                "quantity": 3,
                "unitPrice": 118,
                "discount": {"percent": 10},
            },
            {"description": "Libro de recetas", "quantity": 1, "unitPrice": 50, "taxCode": "20"},
        ],
        "discount": {"percent": 5},  # toda la venta
        "consumptionCharge": {"percent": 10},  # restaurantes y hoteles
    },
    idempotency_key="pedido-1050",
)
# factura["totals"]["discount"] == 46, ["charge"] == 30.4 y ["total"] == 380.57
```

Cada ajuste lleva `amount` o `percent`. El `amount` de un descuento va con IGV si los precios son `unitPrice` y sin IGV si son `unitValue`; el recargo nunca lleva IGV. Ver [Descuentos y recargo](https://docs.tikkedo.com/emitir/descuentos-y-recargo/).

### Nota de crédito

```python
nota = client.documents.create(
    {
        "documentType": "07",
        "series": "FC01",
        "reference": {"documentType": "01", "number": "F001-128"},
        "reasonCode": "01",
        "customer": {
            "documentType": "6",
            "documentNumber": "20123456789",
            "name": "Comercial Andina SAC",
        },
        "items": [{"description": "Servicio de soporte", "quantity": 1, "unitPrice": 118.00}],
    },
    idempotency_key="anulacion-pedido-1042",
)
```

Si el comprobante se emitió con Tikkedo, `reference.lines` toma sus líneas, descuentos y recargo, en vez de `items`:

```python
detalle = client.documents.retrieve(factura["id"])  # detalle["items"][0]["line"]

client.documents.create(
    {
        "documentType": "07",
        "series": "FC01",
        # o "lines": "all"
        "reference": {
            "documentType": "01",
            "number": factura["number"],
            "lines": [{"line": 1, "quantity": 1}],
        },
        "reasonCode": "07",
        "customer": {
            "documentType": "6",
            "documentNumber": "20123456789",
            "name": "Comercial Andina SAC",
        },
    },
    idempotency_key="devolucion-pedido-1050",
)
```

### Respuesta síncrona o asíncrona

`create` devuelve el comprobante con su estado. Si SUNAT aún no respondió, el estado es `pending` (HTTP `202`) y el resultado llega por webhook o con `retrieve`. Con `respond_async=True` (cabecera `Prefer: respond-async`) la API responde apenas el comprobante queda en cola, sin esperar a SUNAT:

```python
doc = client.documents.create(params, idempotency_key="pedido-1043", respond_async=True)
doc = client.documents.retrieve(doc["id"])
```

Ver [Respuesta síncrona](https://docs.tikkedo.com/conceptos/respuesta-sincrona/).

### Consultar, anular y descargar archivos

```python
doc = client.documents.retrieve("6f0b8a52-1d3e-4c9a-b7f2-0e5d4c3b2a19")

client.documents.void(doc["id"], reason="Error en el RUC del cliente")

xml = client.documents.xml(doc["id"])  # bytes: XML firmado
cdr = client.documents.cdr(doc["id"])  # bytes: ZIP con el CDR de SUNAT
pdf = client.documents.pdf(doc["id"], format="ticket")  # bytes: "a4" (por defecto) o "ticket"

with open(f"{doc['number']}.pdf", "wb") as f:
    f.write(pdf)
```

Los archivos se devuelven como `bytes`, sin decodificar: así el XML firmado se conserva byte por byte. Si se necesita como texto, use `xml.decode("utf-8")`.

## Guías de remisión

```python
guia = client.despatches.create(
    {
        "despatchType": "09",
        "series": "T001",
        "recipient": {
            "documentType": "6",
            "documentNumber": "20123456789",
            "name": "Comercial Andina SAC",
        },
        "transfer": {
            "reasonCode": "01",
            "mode": "01",
            "startDate": "2026-11-28",
            "grossWeight": 120.5,
            "origin": {"ubigeo": "150101", "address": "Av. Argentina 1450, Lima"},
            "destination": {"ubigeo": "040101", "address": "Calle Mercaderes 210, Arequipa"},
        },
        "carrier": {"ruc": "20456789012", "name": "Transportes del Sur SAC"},
        "items": [
            {"description": "Caja de café molido 250 g x 24", "quantity": 6, "unitCode": "BX"}
        ],
    },
    idempotency_key="despacho-77",
)

client.despatches.retrieve(guia["id"])
client.despatches.pdf(guia["id"])  # solo A4
client.despatches.xml(guia["id"])
client.despatches.cdr(guia["id"])  # solo en producción
```

En sandbox las guías no se envían a SUNAT y su estado final es `validated`. Ver [Guía de remisión](https://docs.tikkedo.com/emitir/guia-de-remision/).

## Comprobantes de retención y de percepción

Los montos retenidos o percibidos no se envían: los calcula la API.

```python
retencion = client.retentions.create(
    {
        "series": "R001",
        "supplier": {
            "documentType": "6",
            "documentNumber": "20123456789",
            "name": "Comercial Andina SAC",
        },
        "items": [
            {
                "documentType": "01",
                "number": "F001-128",
                "issueDate": "2026-11-27",
                "total": "1180.00",
                "payment": {"number": 1, "amount": "1180.00", "date": "2026-11-27"},
            }
        ],
    },
    idempotency_key="pago-3310",
)
print(retencion["totals"])  # {'retained': 35.4, 'paid': 1144.6}

percepcion = client.perceptions.create(
    {
        "series": "P001",
        "customer": {"documentType": "1", "documentNumber": "45678912", "name": "Juan Pérez"},
        "items": [
            {
                "documentType": "03",
                "number": "B001-9",
                "issueDate": "2026-11-27",
                "total": "1180.00",
                "payment": {"number": 1, "amount": "1180.00", "date": "2026-11-27"},
            }
        ],
    },
    idempotency_key="cobro-8120",
)
print(percepcion["totals"])  # {'perceived': 23.6, 'collected': 1203.6}

# Reversión ante SUNAT, cuando el comprobante está aceptado.
client.retentions.void(retencion["id"], reason="Error en el proveedor")
# Mientras no se envíe a SUNAT (void.status "requested"), se puede cancelar.
client.retentions.cancel_void(retencion["id"])
```

Tienen los mismos métodos que `documents`. Ver [Comprobante de retención](https://docs.tikkedo.com/emitir/comprobante-de-retencion/) y [Comprobante de percepción](https://docs.tikkedo.com/emitir/comprobante-de-percepcion/).

## Paginación

`list` devuelve una página (`data`, `hasMore`, `nextCursor`). `list_auto_paging` recorre todas las páginas:

```python
page = client.documents.list(limit=50, status="accepted", document_type=["07", "08"])

for doc in client.documents.list_auto_paging(
    issue_date_from="2026-11-01", issue_date_to="2026-11-30"
):
    print(doc["number"], doc["totals"]["total"])
```

Filtros disponibles: `limit`, `starting_after`, `status`, `document_type` (o `despatch_type` en guías; retenciones y percepciones no lo tienen), `number`, `issuer_ruc`, `issue_date_from` e `issue_date_to`.

## Series, webhook endpoints y estado

```python
client.series.list(issuer_ruc="20000000001")
client.series.set_last_number(issuer_ruc="20000000001", series="F001", last_number=4520)

endpoint = client.webhook_endpoints.create(
    url="https://mi-sistema.com/webhooks/tikkedo", events=["document.*"]
)
secret = endpoint["secret"]  # solo se devuelve aquí: guárdelo
client.webhook_endpoints.list()
client.webhook_endpoints.delete(endpoint["id"])

client.status.summary()  # estado público de SUNAT y de la API
```

## Consultas: RUC, tipo de cambio y ubigeos

Datos públicos, con llave `tk_test_` o `tk_live_`. Son de solo lectura y el cliente los reintenta.

```python
ruc = client.lookups.ruc("20100047218")
print(ruc["name"])  # BANCO DE CREDITO DEL PERU

tc = client.lookups.exchange_rate(date="2026-11-27")  # sin date: hoy en Lima
print(tc["buy"], tc["sell"])  # texto con 3 decimales: 3.470 3.484

distritos = client.lookups.ubigeos(q="lince", limit=5)["data"]
lince = client.lookups.ubigeo("150116")
```

Si no existe, `NotFoundError` con `code` `RUC_NOT_FOUND`, `EXCHANGE_RATE_NOT_FOUND` o `UBIGEO_NOT_FOUND`. Si el servicio de consultas no responde, `APIError` con `code` `LOOKUP_UNAVAILABLE`: reintente en unos segundos.

## Idempotencia

Cada llamada a `create` de `documents`, `despatches`, `retentions` y `perceptions` envía la cabecera `Idempotency-Key`. Si no se indica `idempotency_key`, el SDK genera un UUID4 para esa llamada y lo reutiliza en todos sus reintentos automáticos, junto con el mismo cuerpo serializado. Así, un reintento por un corte de red no duplica el comprobante.

Ese UUID solo protege los reintentos de **una misma llamada**. Si su sistema puede repetir la operación (por ejemplo, tras reiniciarse), indique una llave que identifique la venta, como el id del pedido:

```python
client.documents.create(params, idempotency_key=f"pedido-{pedido.id}")
```

La misma llave con un cuerpo distinto responde `409 IDEMPOTENCY_KEY_REUSED` (`tikkedo.ConflictError`). Ver [Idempotencia](https://docs.tikkedo.com/conceptos/idempotencia/).

## Reintentos

El cliente reintenta automáticamente hasta `max_retries` veces (2 por defecto), con espera exponencial y *jitter*:

- errores de red y timeouts;
- `429 RATE_LIMITED`, respetando la cabecera `Retry-After`;
- `500`, `502`, `503` y `504`.

Las operaciones que no son idempotentes (`void` de `documents`, `retentions` y `perceptions`, y `webhook_endpoints.create`) solo se reintentan ante un `429` o si la conexión no llegó a establecerse. Los demás `4xx` no se reintentan. Use `max_retries=0` para desactivar los reintentos.

## Errores

Todas las excepciones heredan de `tikkedo.TikkedoError` y exponen `status`, `code`, `message`, `details` y `request_id`.

| Excepción | Cuándo |
|---|---|
| `ValidationError` | `400` y `422` (`VALIDATION_ERROR`, `INVALID_JSON`, `ISSUER_REQUIRED`, `VOID_DEADLINE_PASSED`, …) |
| `AuthenticationError` | `401 UNAUTHORIZED` |
| `PermissionDeniedError` | `403 PRODUCTION_NOT_ENABLED` |
| `NotFoundError` | `404 NOT_FOUND` o `NOT_AVAILABLE` |
| `ConflictError` | `409` (`IDEMPOTENCY_KEY_REUSED`, `NUMBER_IN_USE`, `VOID_IN_PROGRESS`, …) |
| `RateLimitError` | `429 RATE_LIMITED`; incluye `retry_after` en segundos |
| `APIError` | Base de todos los errores HTTP; también otros estados (`413`, `415`, `5xx`) |
| `APIConnectionError` | Sin respuesta HTTP: red, DNS o timeout |
| `SignatureVerificationError` | Firma de webhook inválida |

```python
try:
    client.documents.create(params, idempotency_key="pedido-1042")
except tikkedo.ValidationError as e:
    for detail in e.details:
        print(detail["field"], detail["message"])
except tikkedo.ConflictError as e:
    if e.code == "NUMBER_IN_USE":
        ...
except tikkedo.APIError as e:
    print(e.status, e.code, e.message)
```

Use `code` en su lógica: `message` es un texto para personas y puede cambiar. Que SUNAT rechace un comprobante no es una excepción: la respuesta trae `status: "rejected"` y el código de SUNAT en `sunat.code`. Ver [Errores](https://docs.tikkedo.com/referencia/errores/).

## Webhooks

`tikkedo.webhooks.construct_event` verifica la cabecera `X-Tikkedo-Signature` (HMAC-SHA256 con tolerancia de 300 segundos) y devuelve el evento. Necesita el cuerpo **crudo** de la petición, tal como llegó: si se parsea y se vuelve a serializar, la firma deja de coincidir.

### Flask

```python
import os

from flask import Flask, request

import tikkedo

app = Flask(__name__)


@app.post("/webhooks/tikkedo")
def tikkedo_webhook():
    try:
        event = tikkedo.webhooks.construct_event(
            request.get_data(),
            request.headers.get("X-Tikkedo-Signature"),
            os.environ["TIKKEDO_WEBHOOK_SECRET"],
        )
    except tikkedo.SignatureVerificationError:
        return "firma inválida", 400
    # Descarte duplicados por event["id"] y procese el evento fuera de la petición.
    return "", 200
```

### FastAPI

```python
import os

from fastapi import FastAPI, Header, HTTPException, Request

import tikkedo

app = FastAPI()


@app.post("/webhooks/tikkedo")
async def tikkedo_webhook(request: Request, x_tikkedo_signature: str = Header(None)):
    raw = await request.body()
    try:
        event = tikkedo.webhooks.construct_event(
            raw, x_tikkedo_signature, os.environ["TIKKEDO_WEBHOOK_SECRET"]
        )
    except tikkedo.SignatureVerificationError:
        raise HTTPException(status_code=400, detail="firma inválida")
    # Descarte duplicados por event["id"] y procese el evento fuera de la petición.
    return {"ok": True}
```

La entrega es "al menos una vez": un mismo evento puede llegar más de una vez. Responda `2xx` en menos de 10 segundos. Ver [Verificar la firma](https://docs.tikkedo.com/webhooks/verificar-firma/).

## Uso asíncrono

`AsyncTikkedo` tiene la misma interfaz, con `await`:

```python
import asyncio

import tikkedo


async def main() -> None:
    async with tikkedo.AsyncTikkedo() as client:
        doc = await client.documents.retrieve("6f0b8a52-1d3e-4c9a-b7f2-0e5d4c3b2a19")
        async for item in client.documents.list_auto_paging(status="pending"):
            print(item["number"])


asyncio.run(main())
```

## Desarrollo

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt -e .
pytest && ruff check . && ruff format --check . && mypy
```

## Licencia

[MIT](LICENSE)
