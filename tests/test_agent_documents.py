import asyncio
import uuid
from typing import Any, Callable

import httpx
import pytest

import tikkedo
from tikkedo.types import PerceptionCreateParams, RetentionCreateParams

from .conftest import Recorder, json_response

RETENTION: RetentionCreateParams = {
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
}
PERCEPTION: PerceptionCreateParams = {
    "series": "P001",
    "regime": "02",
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
}
BOTH = pytest.mark.parametrize(
    "name,body", [("retentions", RETENTION), ("perceptions", PERCEPTION)]
)


def responses() -> Recorder:
    item = {"id": "r1", "status": "pending"}
    more = {"object": "list", "data": [item], "hasMore": True, "nextCursor": "r1"}
    last = {"object": "list", "data": [{"id": "r0"}], "hasMore": False, "nextCursor": None}
    return Recorder(
        json_response(500, {"error": "INTERNAL_ERROR", "message": "x"}),
        json_response(202, item),
        json_response(200, item),
        json_response(200, more),
        json_response(200, last),
        json_response(202, item),
        httpx.Response(200, content=b"<xml/>"),
        httpx.Response(200, content=b"PK"),
        httpx.Response(200, content=b"%PDF"),
        httpx.Response(200, content=b"%PDF"),
    )


def check(rec: Recorder, name: str, body: Any) -> None:
    base = f"/v1/{name}"
    assert [(r.method, r.url.path) for r in rec.requests] == [
        ("POST", base),
        ("POST", base),
        ("GET", f"{base}/r1"),
        ("GET", base),
        ("GET", base),
        ("POST", f"{base}/r1/void"),
        ("GET", f"{base}/r1/xml"),
        ("GET", f"{base}/r1/cdr"),
        ("GET", f"{base}/r1/pdf"),
        ("GET", f"{base}/r1/pdf"),
    ]
    first, retry = rec.requests[:2]
    assert uuid.UUID(first.headers["idempotency-key"]).version == 4
    assert retry.headers["idempotency-key"] == first.headers["idempotency-key"]
    assert retry.content == first.content
    assert first.headers["prefer"] == "respond-async"
    assert rec.body(0) == body
    assert dict(rec.requests[4].url.params) == {
        "status": "pending",
        "issueDateFrom": "2026-11-01",
        "startingAfter": "r1",
    }
    assert rec.body(5) == {"reason": "Error en el proveedor"}
    assert dict(rec.requests[8].url.params) == {}
    assert dict(rec.requests[9].url.params) == {"format": "ticket"}


@BOTH
def test_sync(make_client: Callable[..., tikkedo.Tikkedo], name: str, body: Any) -> None:
    rec = responses()
    resource = getattr(make_client(rec), name)
    assert resource.create(body, respond_async=True)["status"] == "pending"
    assert resource.retrieve("r1")["id"] == "r1"
    pages = resource.list_auto_paging(status="pending", issue_date_from="2026-11-01")
    assert [d["id"] for d in pages] == ["r1", "r0"]
    resource.void("r1", reason="Error en el proveedor")
    assert resource.xml("r1") == b"<xml/>"
    assert resource.cdr("r1") == b"PK"
    assert resource.pdf("r1") == b"%PDF"
    assert resource.pdf("r1", format="ticket") == b"%PDF"
    check(rec, name, body)


@BOTH
def test_async(
    make_async_client: Callable[..., tikkedo.AsyncTikkedo], name: str, body: Any
) -> None:
    rec = responses()

    async def scenario() -> None:
        async with make_async_client(rec) as client:
            resource = getattr(client, name)
            await resource.create(body, respond_async=True)
            await resource.retrieve("r1")
            pages = resource.list_auto_paging(status="pending", issue_date_from="2026-11-01")
            assert [d["id"] async for d in pages] == ["r1", "r0"]
            await resource.void("r1", reason="Error en el proveedor")
            assert await resource.xml("r1") == b"<xml/>"
            assert await resource.cdr("r1") == b"PK"
            assert await resource.pdf("r1") == b"%PDF"
            assert await resource.pdf("r1", format="ticket") == b"%PDF"

    asyncio.run(scenario())
    check(rec, name, body)


@BOTH
@pytest.mark.parametrize("sync", [True, False])
def test_list_and_custom_key(
    make_client: Callable[..., tikkedo.Tikkedo],
    make_async_client: Callable[..., tikkedo.AsyncTikkedo],
    name: str,
    body: Any,
    sync: bool,
) -> None:
    page = {"object": "list", "data": [], "hasMore": False, "nextCursor": None}
    rec = Recorder(json_response(201, {"id": "r1"}), json_response(200, page))
    if sync:
        resource = getattr(make_client(rec), name)
        resource.create(body, idempotency_key="pago-77")
        assert resource.list(number="R001-1") == page
    else:

        async def scenario() -> None:
            async with make_async_client(rec) as client:
                resource = getattr(client, name)
                await resource.create(body, idempotency_key="pago-77")
                assert await resource.list(number="R001-1") == page

        asyncio.run(scenario())
    assert rec.requests[0].headers["idempotency-key"] == "pago-77"
    assert dict(rec.requests[1].url.params) == {"number": "R001-1"}


@pytest.mark.parametrize("path", ["retentions", "perceptions"])
def test_cancel_void_sends_no_body_and_is_not_retried(
    make_client: Callable[..., tikkedo.Tikkedo], path: str
) -> None:
    rec = Recorder(json_response(200, {"id": "r1", "void": None}))
    client = make_client(rec)
    resource = client.retentions if path == "retentions" else client.perceptions
    assert resource.cancel_void("r1")["void"] is None
    assert (rec.requests[0].method, rec.requests[0].url.path) == (
        "POST",
        f"/v1/{path}/r1/void/cancel",
    )
    assert rec.requests[0].content == b""
    assert "content-type" not in rec.requests[0].headers

    down = Recorder(httpx.ReadError("corte después de enviar"))
    with pytest.raises(tikkedo.APIConnectionError):
        getattr(make_client(down), path).cancel_void("r1")
    assert len(down.requests) == 1


@pytest.mark.parametrize("code", ["VOID_ALREADY_SENT", "NO_PENDING_VOID"])
def test_cancel_void_conflicts(make_client: Callable[..., tikkedo.Tikkedo], code: str) -> None:
    rec = Recorder(json_response(409, {"error": code, "message": "x"}))
    with pytest.raises(tikkedo.ConflictError) as e:
        make_client(rec).retentions.cancel_void("r1")
    assert e.value.code == code


@pytest.mark.parametrize("path", ["retentions", "perceptions"])
def test_async_cancel_void(
    make_async_client: Callable[..., tikkedo.AsyncTikkedo], path: str
) -> None:
    rec = Recorder(json_response(200, {"id": "r1", "void": None}))

    async def run() -> Any:
        async with make_async_client(rec) as client:
            return await getattr(client, path).cancel_void("r1")

    assert asyncio.run(run())["void"] is None
    assert rec.requests[0].url.path == f"/v1/{path}/r1/void/cancel"
