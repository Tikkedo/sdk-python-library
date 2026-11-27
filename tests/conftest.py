import json
from typing import Any, Callable, Dict, List, Optional

import httpx
import pytest

import tikkedo

BASE = "https://api.test"
KEY = "tk_test_unit"

Handler = Callable[[httpx.Request], httpx.Response]


def doc(doc_id: str = "d1", status: str = "accepted") -> Dict[str, Any]:
    return {"id": doc_id, "object": "document", "status": status, "number": "F001-1"}


def json_response(
    status: int, body: Any, headers: Optional[Dict[str, str]] = None
) -> httpx.Response:
    return httpx.Response(status, json=body, headers=headers)


class Recorder:
    """Transporte falso: responde en orden con las respuestas dadas y guarda cada petición."""

    def __init__(self, *responses: Any) -> None:
        self.responses: List[Any] = list(responses)
        self.requests: List[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        item = self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        if isinstance(item, Exception):
            raise item
        assert isinstance(item, httpx.Response)
        # Copia nueva: una misma respuesta puede repetirse y servir a clientes sync y async.
        return httpx.Response(item.status_code, headers=item.headers, content=item.content)

    def body(self, index: int = -1) -> Any:
        return json.loads(self.requests[index].content)


@pytest.fixture
def sleeps() -> List[float]:
    return []


@pytest.fixture
def make_client(sleeps: List[float]) -> Callable[..., tikkedo.Tikkedo]:
    def factory(recorder: Recorder, **kwargs: Any) -> tikkedo.Tikkedo:
        http = httpx.Client(transport=httpx.MockTransport(recorder))
        client = tikkedo.Tikkedo(api_key=KEY, base_url=BASE, http_client=http, **kwargs)
        client._sleep = sleeps.append
        return client

    return factory


@pytest.fixture
def make_async_client(sleeps: List[float]) -> Callable[..., tikkedo.AsyncTikkedo]:
    def factory(recorder: Recorder, **kwargs: Any) -> tikkedo.AsyncTikkedo:
        http = httpx.AsyncClient(transport=httpx.MockTransport(recorder))
        client = tikkedo.AsyncTikkedo(api_key=KEY, base_url=BASE, http_client=http, **kwargs)

        async def fake_sleep(seconds: float) -> None:
            sleeps.append(seconds)

        client._sleep = fake_sleep
        return client

    return factory
