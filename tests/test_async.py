import asyncio
from typing import Any, Callable, Coroutine

import httpx
import pytest

import tikkedo

from .conftest import Recorder, doc, json_response
from .test_resources import FACTURA

AsyncFactory = Callable[..., tikkedo.AsyncTikkedo]


def run(coro: Coroutine[Any, Any, Any]) -> Any:
    return asyncio.run(coro)


def test_async_documents(make_async_client: AsyncFactory) -> None:
    page = {"object": "list", "data": [doc()], "hasMore": False, "nextCursor": None}
    rec = Recorder(
        json_response(202, doc(status="pending")),
        json_response(200, doc()),
        json_response(200, page),
        json_response(202, doc()),
        httpx.Response(200, content=b"<xml/>"),
        httpx.Response(200, content=b"PK"),
        httpx.Response(200, content=b"%PDF"),
    )

    async def scenario() -> None:
        async with make_async_client(rec) as client:
            created = await client.documents.create(FACTURA, respond_async=True)
            assert created["status"] == "pending"
            assert (await client.documents.retrieve("d1"))["id"] == "d1"
            assert len((await client.documents.list(document_type="01"))["data"]) == 1
            await client.documents.void("d1", reason="Error en el RUC")
            assert await client.documents.xml("d1") == b"<xml/>"
            assert await client.documents.cdr("d1") == b"PK"
            assert await client.documents.pdf("d1", format="ticket") == b"%PDF"

    run(scenario())
    assert rec.requests[0].headers["prefer"] == "respond-async"
    assert [r.url.path for r in rec.requests] == [
        "/v1/documents",
        "/v1/documents/d1",
        "/v1/documents",
        "/v1/documents/d1/void",
        "/v1/documents/d1/xml",
        "/v1/documents/d1/cdr",
        "/v1/documents/d1/pdf",
    ]


def test_async_other_resources(make_async_client: AsyncFactory) -> None:
    despatch = {"id": "g1", "object": "despatch"}
    endpoint = {"id": "w1", "url": "https://x.pe/h", "events": [], "enabled": True}
    rec = Recorder(
        json_response(201, despatch),
        json_response(200, despatch),
        json_response(200, {"object": "list", "data": [], "hasMore": False, "nextCursor": None}),
        httpx.Response(200, content=b"x"),
        httpx.Response(200, content=b"c"),
        httpx.Response(200, content=b"p"),
        json_response(200, {"data": []}),
        json_response(200, {"series": "F001", "lastNumber": 1}),
        json_response(201, {**endpoint, "secret": "whsec_1"}),
        json_response(200, {"data": [endpoint]}),
        httpx.Response(204),
        json_response(200, {"services": [], "lastCheckAt": None, "incidents": []}),
    )

    async def scenario() -> None:
        client = make_async_client(rec)
        await client.despatches.create({"despatchType": "31"}, idempotency_key="g")  # type: ignore[typeddict-item]
        await client.despatches.retrieve("g1")
        await client.despatches.list()
        assert await client.despatches.xml("g1") == b"x"
        assert await client.despatches.cdr("g1") == b"c"
        assert await client.despatches.pdf("g1") == b"p"
        await client.series.list(issuer_ruc="20000000001")
        await client.series.set_last_number(issuer_ruc="20000000001", series="F001", last_number=1)
        assert (await client.webhook_endpoints.create(url="https://x.pe/h"))["secret"] == "whsec_1"
        await client.webhook_endpoints.list()
        await client.webhook_endpoints.delete("w1")
        await client.status.summary()
        await client.close()

    run(scenario())
    assert len(rec.requests) == 12
    assert rec.requests[10].method == "DELETE"


def test_async_error_mapping(make_async_client: AsyncFactory) -> None:
    rec = Recorder(json_response(404, {"error": "NOT_AVAILABLE", "message": "no"}))
    with pytest.raises(tikkedo.NotFoundError):
        run(make_async_client(rec).documents.xml("d1"))
