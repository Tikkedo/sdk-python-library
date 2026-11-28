import asyncio
from typing import Any, Callable, Dict

import pytest

import tikkedo

from .conftest import Recorder, json_response

ClientFactory = Callable[..., tikkedo.Tikkedo]

BCP: Dict[str, Any] = {
    "object": "ruc",
    "ruc": "20100047218",
    "name": "BANCO DE CREDITO DEL PERU",
    "taxpayerStatus": "ACTIVO",
    "domicileCondition": "HABIDO",
    "address": None,
    "ubigeo": "150114",
    "district": "LA MOLINA",
    "province": "LIMA",
    "department": "LIMA",
    "padronDate": "2026-11-26",
}
LINCE = {"code": "150116", "department": "LIMA", "province": "LIMA", "district": "LINCE"}
RATE = {"object": "exchange_rate", "buy": "3.470", "sell": "3.484", "publishedDate": "2026-11-21"}


def test_ruc_posts_body(make_client: ClientFactory) -> None:
    rec = Recorder(json_response(200, BCP))
    assert make_client(rec).lookups.ruc("20100047218")["name"] == "BANCO DE CREDITO DEL PERU"
    assert rec.requests[0].method == "POST"
    assert str(rec.requests[0].url) == "https://api.test/v1/lookups/ruc"
    assert rec.body() == {"ruc": "20100047218"}


def test_exchange_rate_and_ubigeos(make_client: ClientFactory) -> None:
    rec = Recorder(
        json_response(200, RATE),
        json_response(200, RATE),
        json_response(200, {"object": "list", "data": [LINCE]}),
        json_response(200, LINCE),
    )
    client = make_client(rec)
    assert client.lookups.exchange_rate(date="2026-11-22")["sell"] == "3.484"
    client.lookups.exchange_rate()
    assert client.lookups.ubigeos(q="lince", limit=5)["data"] == [LINCE]
    assert client.lookups.ubigeo("150116")["district"] == "LINCE"
    urls = [str(r.url) for r in rec.requests]
    assert urls == [
        "https://api.test/v1/exchange-rate?date=2026-11-22",
        "https://api.test/v1/exchange-rate",
        "https://api.test/v1/lookups/ubigeos?q=lince&limit=5",
        "https://api.test/v1/lookups/ubigeos/150116",
    ]


def test_not_found_and_unavailable(make_client: ClientFactory) -> None:
    not_found = json_response(404, {"error": "RUC_NOT_FOUND", "message": "No figura"})
    with pytest.raises(tikkedo.NotFoundError) as exc:
        make_client(Recorder(not_found)).lookups.ruc("20000000001")
    assert exc.value.code == "RUC_NOT_FOUND"

    # Solo lectura: un 503 se reintenta aunque la consulta de RUC sea un POST.
    down = json_response(503, {"error": "LOOKUP_UNAVAILABLE", "message": "No respondió"})
    rec = Recorder(down, json_response(200, BCP))
    assert make_client(rec).lookups.ruc("20100047218")["ruc"] == "20100047218"
    assert len(rec.requests) == 2

    with pytest.raises(tikkedo.APIError) as exc2:
        make_client(Recorder(down), max_retries=0).lookups.exchange_rate()
    assert exc2.value.code == "LOOKUP_UNAVAILABLE"


def test_async_lookups(make_async_client: Callable[..., tikkedo.AsyncTikkedo]) -> None:
    rec = Recorder(
        json_response(200, BCP),
        json_response(200, RATE),
        json_response(200, {"object": "list", "data": [LINCE]}),
        json_response(200, LINCE),
    )

    async def go() -> None:
        client = make_async_client(rec)
        assert (await client.lookups.ruc("20100047218"))["name"] == "BANCO DE CREDITO DEL PERU"
        assert (await client.lookups.exchange_rate())["buy"] == "3.470"
        assert (await client.lookups.ubigeos(q="lince"))["data"] == [LINCE]
        assert (await client.lookups.ubigeo("150116"))["code"] == "150116"

    asyncio.run(go())
