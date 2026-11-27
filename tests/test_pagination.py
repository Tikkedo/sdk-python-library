import asyncio
from typing import Callable, List

import tikkedo

from .conftest import Recorder, doc, json_response


def pages() -> Recorder:
    return Recorder(
        json_response(
            200,
            {"object": "list", "data": [doc("a"), doc("b")], "hasMore": True, "nextCursor": "b"},
        ),
        json_response(
            200, {"object": "list", "data": [doc("c")], "hasMore": False, "nextCursor": None}
        ),
    )


def test_list_auto_paging_follows_cursor(make_client: Callable[..., tikkedo.Tikkedo]) -> None:
    rec = pages()
    ids = [d["id"] for d in make_client(rec).documents.list_auto_paging(limit=2, status="accepted")]
    assert ids == ["a", "b", "c"]
    assert "startingAfter" not in rec.requests[0].url.params
    assert rec.requests[1].url.params["startingAfter"] == "b"
    assert rec.requests[1].url.params["limit"] == "2"
    assert rec.requests[1].url.params["status"] == "accepted"


def test_despatch_auto_paging(make_client: Callable[..., tikkedo.Tikkedo]) -> None:
    rec = pages()
    assert len(list(make_client(rec).despatches.list_auto_paging())) == 3
    assert len(rec.requests) == 2


def test_async_list_auto_paging(make_async_client: Callable[..., tikkedo.AsyncTikkedo]) -> None:
    async def run() -> List[str]:
        async with make_async_client(rec) as client:
            return [d["id"] async for d in client.documents.list_auto_paging(starting_after="z")]

    rec = pages()
    assert asyncio.run(run()) == ["a", "b", "c"]
    assert rec.requests[0].url.params["startingAfter"] == "z"
    assert rec.requests[1].url.params["startingAfter"] == "b"


def test_async_despatch_auto_paging(make_async_client: Callable[..., tikkedo.AsyncTikkedo]) -> None:
    async def run() -> int:
        client = make_async_client(rec)
        return len(
            [d async for d in client.despatches.list_auto_paging(despatch_type=["09", "31"])]
        )

    rec = pages()
    assert asyncio.run(run()) == 3
    assert rec.requests[0].url.params["despatchType"] == "09,31"
