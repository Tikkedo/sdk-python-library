from typing import Callable, List

import httpx
import pytest

import tikkedo

from .conftest import Recorder, doc, json_response
from .test_resources import FACTURA

ClientFactory = Callable[..., tikkedo.Tikkedo]
ERROR_500 = json_response(500, {"error": "INTERNAL_ERROR", "message": "Error interno"})


def test_create_retries_with_same_key_and_same_bytes(
    make_client: ClientFactory, sleeps: List[float]
) -> None:
    rec = Recorder(httpx.ReadTimeout("timeout"), ERROR_500, json_response(201, doc()))
    assert make_client(rec).documents.create(FACTURA)["id"] == "d1"
    assert len(rec.requests) == 3
    assert len({r.headers["idempotency-key"] for r in rec.requests}) == 1
    assert len({r.content for r in rec.requests}) == 1
    assert len(sleeps) == 2


def test_retry_after_header_is_honored(make_client: ClientFactory, sleeps: List[float]) -> None:
    limited = json_response(429, {"error": "RATE_LIMITED", "message": "x"}, {"Retry-After": "7"})
    rec = Recorder(limited, json_response(200, doc()))
    make_client(rec).documents.retrieve("d1")
    assert sleeps == [7.0]


def test_backoff_grows_with_jitter(make_client: ClientFactory, sleeps: List[float]) -> None:
    rec = Recorder(ERROR_500, ERROR_500, ERROR_500, json_response(200, doc()))
    make_client(rec, max_retries=3).documents.retrieve("d1")
    assert len(sleeps) == 3
    for attempt, delay in enumerate(sleeps):
        base = 0.5 * 2**attempt
        assert base * 0.5 <= delay <= base


def test_gives_up_after_max_retries(make_client: ClientFactory, sleeps: List[float]) -> None:
    rec = Recorder(ERROR_500)
    with pytest.raises(tikkedo.APIError) as info:
        make_client(rec).documents.retrieve("d1")
    assert info.value.status == 500
    assert len(rec.requests) == 3  # 1 + max_retries (2)


def test_rate_limit_error_after_retries(make_client: ClientFactory) -> None:
    rec = Recorder(
        json_response(429, {"error": "RATE_LIMITED", "message": "x"}, {"Retry-After": "3"})
    )
    with pytest.raises(tikkedo.RateLimitError) as info:
        make_client(rec, max_retries=0).documents.retrieve("d1")
    assert info.value.retry_after == 3.0
    assert len(rec.requests) == 1


def test_no_retry_on_4xx(make_client: ClientFactory, sleeps: List[float]) -> None:
    rec = Recorder(json_response(422, {"error": "VALIDATION_ERROR", "message": "x"}))
    with pytest.raises(tikkedo.ValidationError):
        make_client(rec).documents.create(FACTURA)
    assert len(rec.requests) == 1
    assert sleeps == []


def test_connection_error_after_retries(make_client: ClientFactory) -> None:
    rec = Recorder(httpx.ConnectError("down"))
    with pytest.raises(tikkedo.APIConnectionError) as info:
        make_client(rec).status.summary()
    assert info.value.status is None
    assert len(rec.requests) == 3


def test_non_idempotent_post_is_not_retried_after_sending(make_client: ClientFactory) -> None:
    # Crear un webhook endpoint dos veces lo duplicaría: no se reintenta un 500 ni un timeout.
    rec = Recorder(ERROR_500)
    with pytest.raises(tikkedo.APIError):
        make_client(rec).webhook_endpoints.create(url="https://x.pe/h")
    assert len(rec.requests) == 1

    rec = Recorder(httpx.ReadTimeout("timeout"))
    with pytest.raises(tikkedo.APIConnectionError):
        make_client(rec).documents.void("d1", reason="Error en el RUC")
    assert len(rec.requests) == 1


def test_non_idempotent_post_retries_when_never_sent(make_client: ClientFactory) -> None:
    endpoint = {"id": "w1", "url": "https://x.pe/h", "events": [], "enabled": True, "secret": "s"}
    rec = Recorder(httpx.ConnectError("refused"), json_response(201, endpoint))
    assert make_client(rec).webhook_endpoints.create(url="https://x.pe/h")["id"] == "w1"
    assert len(rec.requests) == 2


def test_async_create_retries_with_same_key(
    make_async_client: Callable[..., tikkedo.AsyncTikkedo], sleeps: List[float]
) -> None:
    import asyncio

    rec = Recorder(ERROR_500, json_response(201, doc()))
    asyncio.run(make_async_client(rec).documents.create(FACTURA))
    assert len({r.headers["idempotency-key"] for r in rec.requests}) == 1
    assert len(rec.requests) == 2
    assert len(sleeps) == 1
