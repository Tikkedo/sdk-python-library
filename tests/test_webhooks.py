import hashlib
import hmac
import json
import time

import pytest

from tikkedo import SignatureVerificationError, webhooks

SECRET = "whsec_test_secret"
PAYLOAD = json.dumps(
    {"id": "evt_1", "type": "document.accepted", "created": "2026-11-26T15:00:00Z", "data": {}}
).encode()


def sign(payload: bytes, timestamp: int, secret: str = SECRET) -> str:
    mac = hmac.new(secret.encode(), f"{timestamp}.".encode() + payload, hashlib.sha256)
    return f"t={timestamp},v1={mac.hexdigest()}"


def test_known_vector() -> None:
    # Vector fijo, calculado aparte con:
    #   printf '1795662016.{}' | openssl dgst -sha256 -hmac whsec_test_secret
    header = "t=1795662016,v1=613b6d07eb0044bd79aca428f5f91202846d7c87c71c1d529f2186770e44fcd5"
    assert webhooks.construct_event(b"{}", header, SECRET, tolerance=10**10) == {}  # type: ignore[comparison-overlap]
    with pytest.raises(SignatureVerificationError):
        webhooks.construct_event(b"{ }", header, SECRET, tolerance=10**10)


def test_valid_signature_returns_event() -> None:
    event = webhooks.construct_event(PAYLOAD, sign(PAYLOAD, int(time.time())), SECRET)
    assert event["id"] == "evt_1"


def test_accepts_str_payload_and_spaces_in_header() -> None:
    now = int(time.time())
    header = sign(PAYLOAD, now).replace(",", " , ")
    assert webhooks.construct_event(PAYLOAD.decode(), header, SECRET)["type"] == "document.accepted"


@pytest.mark.parametrize(
    "header",
    [
        None,
        "",
        "v1=abc",
        "t=abc,v1=abc",
        "t=-5,v1=abc",
        "t=1795662016",
        "garbage",
    ],
)
def test_malformed_header(header: str) -> None:
    with pytest.raises(SignatureVerificationError):
        webhooks.construct_event(PAYLOAD, header, SECRET)


def test_tampered_body() -> None:
    header = sign(PAYLOAD, int(time.time()))
    with pytest.raises(SignatureVerificationError):
        webhooks.construct_event(PAYLOAD + b" ", header, SECRET)


def test_wrong_secret() -> None:
    header = sign(PAYLOAD, int(time.time()), secret="whsec_other")
    with pytest.raises(SignatureVerificationError):
        webhooks.construct_event(PAYLOAD, header, SECRET)


def test_old_and_future_timestamps_are_rejected() -> None:
    now = int(time.time())
    for ts in (now - 301, now + 301):
        with pytest.raises(SignatureVerificationError):
            webhooks.construct_event(PAYLOAD, sign(PAYLOAD, ts), SECRET)
    assert webhooks.construct_event(PAYLOAD, sign(PAYLOAD, now - 299), SECRET)["id"] == "evt_1"


def test_custom_tolerance() -> None:
    old = int(time.time()) - 1000
    assert webhooks.construct_event(PAYLOAD, sign(PAYLOAD, old), SECRET, tolerance=2000)
    with pytest.raises(SignatureVerificationError):
        webhooks.construct_event(PAYLOAD, sign(PAYLOAD, old), SECRET)


def test_non_ascii_signature_does_not_crash() -> None:
    header = f"t={int(time.time())},v1=ñandú"
    with pytest.raises(SignatureVerificationError):
        webhooks.construct_event(PAYLOAD, header, SECRET)
