from typing import Callable, Type

import httpx
import pytest

import tikkedo

from .conftest import Recorder, json_response


@pytest.mark.parametrize(
    ("status", "code", "cls"),
    [
        (400, "INVALID_JSON", tikkedo.ValidationError),
        (401, "UNAUTHORIZED", tikkedo.AuthenticationError),
        (403, "PRODUCTION_NOT_ENABLED", tikkedo.PermissionDeniedError),
        (404, "NOT_FOUND", tikkedo.NotFoundError),
        (409, "NUMBER_IN_USE", tikkedo.ConflictError),
        (413, "PAYLOAD_TOO_LARGE", tikkedo.APIError),
        (422, "VALIDATION_ERROR", tikkedo.ValidationError),
        (503, "PDF_UNAVAILABLE", tikkedo.APIError),
    ],
)
def test_status_maps_to_exception(
    make_client: Callable[..., tikkedo.Tikkedo], status: int, code: str, cls: Type[Exception]
) -> None:
    body = {
        "error": code,
        "message": "mensaje",
        "details": [{"field": "items.0.quantity", "message": "inválido"}],
    }
    rec = Recorder(json_response(status, body, {"X-Request-Id": "req_1"}))
    with pytest.raises(cls) as info:
        make_client(rec, max_retries=0).documents.retrieve("d1")
    err = info.value
    assert isinstance(err, tikkedo.APIError)
    assert isinstance(err, tikkedo.TikkedoError)
    assert (err.status, err.code, err.message, err.request_id) == (status, code, "mensaje", "req_1")
    assert err.details == body["details"]
    assert str(err) == f"[{status} {code}] mensaje"


def test_non_json_error_body(make_client: Callable[..., tikkedo.Tikkedo]) -> None:
    rec = Recorder(httpx.Response(502, text="<html>Bad gateway</html>"))
    with pytest.raises(tikkedo.APIError) as info:
        make_client(rec, max_retries=0).documents.retrieve("d1")
    assert info.value.status == 502
    assert info.value.code is None
    assert info.value.message == "Bad Gateway"
    assert info.value.details == []


def test_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TIKKEDO_API_KEY", raising=False)
    with pytest.raises(tikkedo.TikkedoError):
        tikkedo.Tikkedo()


def test_api_key_from_env_and_repr_hides_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TIKKEDO_API_KEY", "tk_test_secret_value")
    with tikkedo.Tikkedo() as client:
        assert client.api_key == "tk_test_secret_value"
        assert client.base_url == "https://api.tikkedo.com"
        assert "secret_value" not in repr(client)
