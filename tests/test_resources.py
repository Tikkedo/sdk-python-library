import uuid
from typing import Any, Callable, Dict

import httpx
import pytest

import tikkedo
from tikkedo.types import DocumentCreateParams

from .conftest import KEY, Recorder, doc, json_response

ClientFactory = Callable[..., tikkedo.Tikkedo]

FACTURA: DocumentCreateParams = {
    "documentType": "01",
    "series": "F001",
    "customer": {
        "documentType": "6",
        "documentNumber": "20123456789",
        "name": "Comercial Andina SAC",
    },
    "items": [{"description": "Servicio", "quantity": 1, "unitPrice": 118.0, "taxCode": "10"}],
}


def test_create_document_sends_body_auth_and_generated_idempotency_key(
    make_client: ClientFactory,
) -> None:
    rec = Recorder(json_response(201, doc()))
    result = make_client(rec).documents.create(FACTURA)

    req = rec.requests[0]
    assert result["id"] == "d1"
    assert req.method == "POST"
    assert str(req.url) == "https://api.test/v1/documents"
    assert req.headers["authorization"] == f"Bearer {KEY}"
    assert req.headers["content-type"] == "application/json"
    assert req.headers["user-agent"].startswith("tikkedo-python/")
    assert uuid.UUID(req.headers["idempotency-key"]).version == 4
    assert "prefer" not in req.headers
    assert rec.body() == FACTURA


def test_create_document_with_customer_email(make_client: ClientFactory) -> None:
    rec = Recorder(json_response(201, doc()))
    factura: DocumentCreateParams = {
        **FACTURA,
        "customer": {**FACTURA["customer"], "email": "compras@andina.pe"},
    }
    make_client(rec).documents.create(factura)
    assert rec.body()["customer"]["email"] == "compras@andina.pe"


def test_create_document_with_discounts_charge_and_simulate(make_client: ClientFactory) -> None:
    rec = Recorder(json_response(201, {**doc(), "simulation": "observed"}))
    factura: DocumentCreateParams = {
        **FACTURA,
        "items": [
            {"description": "Menú", "quantity": 3, "unitPrice": 118, "discount": {"percent": 10}}
        ],
        "discount": {"amount": "20.00"},
        "consumptionCharge": {"percent": 10},
        "simulate": "observed",
    }
    result = make_client(rec).documents.create(factura)
    assert rec.body() == factura
    assert result["simulation"] == "observed"


def test_credit_note_takes_the_lines_of_the_document(make_client: ClientFactory) -> None:
    line = {"line": 1, "description": "Menú", "quantity": "3", "discount": "30.00"}
    rec = Recorder(json_response(200, {**doc(), "items": [line]}), json_response(201, doc()))
    client = make_client(rec)
    detail = client.documents.retrieve("d1")
    note: DocumentCreateParams = {
        "documentType": "07",
        "series": "FC01",
        "customer": FACTURA["customer"],
        "reasonCode": "07",
        "reference": {
            "documentType": "01",
            "number": "F001-1",
            "lines": [{"line": detail["items"][0]["line"], "quantity": 1}],
        },
    }
    client.documents.create(note)
    assert rec.body() == note
    note["reference"]["lines"] = "all"
    client.documents.create(note)
    assert rec.body()["reference"]["lines"] == "all"


def test_create_document_custom_key_and_respond_async(make_client: ClientFactory) -> None:
    rec = Recorder(json_response(202, doc(status="pending")))
    result = make_client(rec).documents.create(
        FACTURA, idempotency_key="pedido-1042", respond_async=True
    )
    assert result["status"] == "pending"
    assert rec.requests[0].headers["idempotency-key"] == "pedido-1042"
    assert rec.requests[0].headers["prefer"] == "respond-async"


def test_each_create_call_gets_a_new_key(make_client: ClientFactory) -> None:
    rec = Recorder(json_response(201, doc()))
    client = make_client(rec)
    client.documents.create(FACTURA)
    client.documents.create(FACTURA)
    keys = {r.headers["idempotency-key"] for r in rec.requests}
    assert len(keys) == 2


def test_retrieve_document_quotes_id(make_client: ClientFactory) -> None:
    rec = Recorder(json_response(200, doc()))
    make_client(rec).documents.retrieve("a/b")
    assert rec.requests[0].url.raw_path == b"/v1/documents/a%2Fb"


def test_empty_id_is_rejected_without_request(make_client: ClientFactory) -> None:
    rec = Recorder(json_response(200, doc()))
    with pytest.raises(ValueError):
        make_client(rec).documents.retrieve(" ")
    assert rec.requests == []


def test_list_documents_maps_filters(make_client: ClientFactory) -> None:
    page = {"object": "list", "data": [doc()], "hasMore": False, "nextCursor": None}
    rec = Recorder(json_response(200, page))
    result = make_client(rec).documents.list(
        limit=50,
        status="accepted",
        document_type=["07", "08"],
        number="F001-1",
        issuer_ruc="20000000001",
        issue_date_from="2026-11-01",
        issue_date_to="2026-11-30",
    )
    assert result["data"][0]["id"] == "d1"
    assert dict(rec.requests[0].url.params) == {
        "limit": "50",
        "status": "accepted",
        "documentType": "07,08",
        "number": "F001-1",
        "issuerRuc": "20000000001",
        "issueDateFrom": "2026-11-01",
        "issueDateTo": "2026-11-30",
    }


def test_void_document(make_client: ClientFactory) -> None:
    rec = Recorder(json_response(202, doc()))
    make_client(rec).documents.void("d1", reason="Error en el RUC del cliente")
    assert rec.requests[0].method == "POST"
    assert rec.requests[0].url.path == "/v1/documents/d1/void"
    assert rec.body() == {"reason": "Error en el RUC del cliente"}


@pytest.mark.parametrize("kind", ["xml", "cdr"])
def test_document_files_return_raw_bytes(make_client: ClientFactory, kind: str) -> None:
    raw = b"<?xml version='1.0' encoding='ISO-8859-1'?><a>\xf1</a>"
    rec = Recorder(httpx.Response(200, content=raw))
    result = getattr(make_client(rec).documents, kind)("d1")
    assert result == raw
    assert rec.requests[0].url.path == f"/v1/documents/d1/{kind}"


def test_document_pdf_format(make_client: ClientFactory) -> None:
    rec = Recorder(httpx.Response(200, content=b"%PDF"))
    client = make_client(rec)
    assert client.documents.pdf("d1") == b"%PDF"
    assert client.documents.pdf("d1", format="ticket") == b"%PDF"
    assert [r.url.params["format"] for r in rec.requests] == ["a4", "ticket"]


def test_despatches(make_client: ClientFactory) -> None:
    despatch = {"id": "g1", "object": "despatch", "status": "validated"}
    page = {"object": "list", "data": [despatch], "hasMore": False, "nextCursor": None}
    rec = Recorder(
        json_response(201, despatch),
        json_response(200, despatch),
        json_response(200, page),
        httpx.Response(200, content=b"<xml/>"),
        httpx.Response(200, content=b"PK"),
        httpx.Response(200, content=b"%PDF"),
    )
    client = make_client(rec)
    body = {
        "despatchType": "09",
        "series": "T001",
        "recipient": {"documentType": "6", "documentNumber": "20123456789", "name": "X SAC"},
        "transfer": {
            "reasonCode": "01",
            "mode": "01",
            "startDate": "2026-11-28",
            "grossWeight": 120.5,
            "origin": {"ubigeo": "150101", "address": "Av. Argentina 1450"},
            "destination": {"ubigeo": "040101", "address": "Calle Mercaderes 210"},
        },
        "carrier": {"ruc": "20456789012", "name": "Transportes del Sur SAC"},
        "items": [{"description": "Caja", "quantity": 6, "unitCode": "BX"}],
    }
    assert client.despatches.create(body, idempotency_key="guia-1")["id"] == "g1"  # type: ignore[arg-type]
    assert client.despatches.retrieve("g1")["status"] == "validated"
    assert client.despatches.list(despatch_type="09")["data"][0]["id"] == "g1"
    assert client.despatches.xml("g1") == b"<xml/>"
    assert client.despatches.cdr("g1") == b"PK"
    assert client.despatches.pdf("g1") == b"%PDF"

    reqs = rec.requests
    assert reqs[0].headers["idempotency-key"] == "guia-1"
    assert [(r.method, r.url.path) for r in reqs] == [
        ("POST", "/v1/despatches"),
        ("GET", "/v1/despatches/g1"),
        ("GET", "/v1/despatches"),
        ("GET", "/v1/despatches/g1/xml"),
        ("GET", "/v1/despatches/g1/cdr"),
        ("GET", "/v1/despatches/g1/pdf"),
    ]
    assert reqs[2].url.params["despatchType"] == "09"


def test_series(make_client: ClientFactory) -> None:
    rec = Recorder(
        json_response(200, {"data": [{"series": "F001", "lastNumber": 128}]}),
        json_response(200, {"series": "F001", "lastNumber": 4520}),
    )
    client = make_client(rec)
    assert client.series.list(issuer_ruc="20000000001")["data"][0]["lastNumber"] == 128
    result = client.series.set_last_number(
        issuer_ruc="20000000001", series="F001", last_number=4520
    )
    assert result["lastNumber"] == 4520
    assert rec.requests[0].url.params["issuerRuc"] == "20000000001"
    assert rec.body() == {"issuerRuc": "20000000001", "series": "F001", "lastNumber": 4520}


def test_webhook_endpoints(make_client: ClientFactory) -> None:
    endpoint = {"id": "w1", "url": "https://x.pe/h", "events": ["document.*"], "enabled": True}
    rec = Recorder(
        json_response(201, {**endpoint, "secret": "whsec_x"}),
        json_response(201, {**endpoint, "secret": "whsec_y"}),
        json_response(200, {"data": [endpoint]}),
        httpx.Response(204),
    )
    client = make_client(rec)
    assert client.webhook_endpoints.create(url="https://x.pe/h")["secret"] == "whsec_x"
    client.webhook_endpoints.create(url="https://x.pe/h", events=["sunat.*"])
    assert client.webhook_endpoints.list()["data"][0]["id"] == "w1"
    client.webhook_endpoints.delete("w1")

    assert rec.body(0) == {"url": "https://x.pe/h"}
    assert rec.body(1) == {"url": "https://x.pe/h", "events": ["sunat.*"]}
    assert (rec.requests[3].method, rec.requests[3].url.path) == (
        "DELETE",
        "/v1/webhook-endpoints/w1",
    )


def test_status_summary(make_client: ClientFactory) -> None:
    summary: Dict[str, Any] = {"services": [], "lastCheckAt": None, "incidents": []}
    rec = Recorder(json_response(200, summary))
    assert make_client(rec).status.summary() == summary
    assert rec.requests[0].url.path == "/status/v1/summary"
