# AGENTS.md

Guía para agentes y personas que modifican este repositorio.

## Qué es

SDK oficial de Python (`tikkedo` en PyPI) para la API REST de Tikkedo v1. La fuente de verdad del contrato es la especificación OpenAPI publicada en https://docs.tikkedo.com/openapi.yaml.

## Convenciones

- Código, nombres e identificadores: inglés. Comentarios, docstrings, mensajes de error y documentación: español.
- Python 3.9+: usar `typing.List`, `Optional`, etc. (no `list[str]` ni `X | None` en anotaciones evaluadas).
- Única dependencia en runtime: `httpx`. No agregar otras.
- Las respuestas son `dict` con las llaves camelCase de la API, tipadas con `TypedDict` en `src/tikkedo/types.py`. No convertir a snake_case.
- Cada recurso existe en versión síncrona y asíncrona en `src/tikkedo/_resources.py`; todo cambio se aplica a ambas.
- Reintentos e idempotencia viven en `src/tikkedo/_client.py`. El cuerpo se serializa una sola vez y la `Idempotency-Key` se genera una vez por llamada.
- La verificación de webhooks sigue exactamente https://docs.tikkedo.com/webhooks/verificar-firma/.
- Commits: Conventional Commits.

## Estructura

```
src/tikkedo/
  __init__.py     API pública (clientes, excepciones, types, webhooks)
  _client.py      Tikkedo, AsyncTikkedo, reintentos
  _resources.py   documents, despatches, retentions, perceptions, series, webhook_endpoints, status
  _errors.py      excepciones y mapeo de respuestas HTTP
  types.py        TypedDict de solicitudes y respuestas
  webhooks.py     construct_event
tests/            pytest con httpx.MockTransport (sin red)
examples/smoke.py prueba de solo lectura contra una API real
```

## Verificación

```bash
pip install -r requirements-dev.txt -e .
pytest
ruff check . && ruff format --check .
mypy
python -m build
```

Los tests no usan red. Todo método público nuevo necesita un test en `tests/`.
