# Changelog

Todos los cambios relevantes de este paquete se documentan en este archivo.
El formato sigue [Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y el proyecto usa [Versionado Semántico](https://semver.org/lang/es/).

## [Sin publicar]

### Agregado

- Operaciones gratuitas (`items[].taxCode` 11 a 16, 21 y 31 a 37, solo facturas y sus notas) y `detraction` en facturas; `totals.free`, `totals.freeIgv` y `detraction` en la respuesta.
- `retentions.cancel_void` y `perceptions.cancel_void`, también en `AsyncTikkedo`: cancelan una reversión que aún no se envió a SUNAT. `VOID_ALREADY_SENT` y `NO_PENDING_VOID` llegan como `ConflictError`.
- Descuento por línea (`items[].discount`), descuento sobre toda la venta (`discount`) y recargo al consumo (`consumptionCharge`), en monto o en porcentaje; `totals.discount` y `totals.charge` en la respuesta.
- `reference.lines` en las notas de crédito: toma las líneas, descuentos y recargo de un comprobante emitido con Tikkedo. Con él, `items` no se envía.
- `items` (líneas numeradas) en `documents.retrieve` (tipo `DocumentDetail`).
- `simulate` al emitir y `simulation` en la respuesta (solo sandbox). Con una llave `tk_live_`, `SIMULATION_NOT_ALLOWED` llega como `ValidationError`.
- `documentType` y `establishmentCode` en las series.
- Tipos `Adjustment`, `DocumentDetail`, `DocumentLine`, `ReferenceLineParams` y `Simulation`. `items` pasa a ser opcional en `DocumentCreateParams`.
- Comprobantes de retención (`retentions`) y de percepción (`perceptions`), también en `AsyncTikkedo`: `create`, `retrieve`, `list`, `list_auto_paging`, `void` (reversión), `xml`, `cdr` y `pdf` (A4 o ticket), con sus tipos.
- Valores `retention` y `perception` en `data.kind` de los webhooks.
- Consultas (`lookups`, también en `AsyncTikkedo`): `ruc`, `exchange_rate`, `ubigeos` y `ubigeo`, con los tipos `RucInfo`, `ExchangeRate`, `Ubigeo` y `UbigeoList`. `RUC_NOT_FOUND`, `EXCHANGE_RATE_NOT_FOUND` y `UBIGEO_NOT_FOUND` llegan como `NotFoundError` y `LOOKUP_UNAVAILABLE` como `APIError` (se reintenta).
- `email` (opcional) en `CustomerParams`: cuando SUNAT acepta el comprobante, Tikkedo le envía al cliente el PDF y el XML firmado.

## [0.1.0] - 2026-11-27

### Agregado

- Clientes `Tikkedo` (síncrono) y `AsyncTikkedo` (asyncio) sobre `httpx`.
- Comprobantes: `documents.create`, `retrieve`, `list`, `list_auto_paging`, `void`, `xml`, `cdr` y `pdf`.
- Guías de remisión: `despatches.create`, `retrieve`, `list`, `list_auto_paging`, `xml`, `cdr` y `pdf`.
- Series: `series.list` y `series.set_last_number`.
- Webhook endpoints: `webhook_endpoints.create`, `list` y `delete`.
- Estado público: `status.summary`.
- `Idempotency-Key` automática (UUID4) en `create`, reutilizada en todos los reintentos de la misma llamada.
- Reintentos con espera exponencial y *jitter* ante errores de red, `429` (respeta `Retry-After`) y `5xx`.
- Jerarquía de excepciones con `status`, `code`, `message`, `details` y `request_id`.
- `webhooks.construct_event` para verificar la firma `X-Tikkedo-Signature` (HMAC-SHA256, tolerancia de 300 s).
- Tipos `TypedDict` para solicitudes y respuestas, y marcador `py.typed`.
