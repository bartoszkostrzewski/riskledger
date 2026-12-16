"""Klient HTTP TSA: typy treści, ponowienia przy przeciążeniu i błędy (httpx.MockTransport, bez sieci)."""
import httpx
import pytest

from app.audit.tsa_client import RESPONSE_TYPE, TsaClient, TsaUnavailable


def client(*responses) -> tuple[TsaClient, list[httpx.Request]]:
    seen: list[httpx.Request] = []
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
    return TsaClient("https://tsa.test/tsr", transport=httpx.MockTransport(handler), sleep=lambda _s: None), seen


def reply(status=200, content=b"DER", content_type=RESPONSE_TYPE):
    return httpx.Response(status, content=content, headers={"Content-Type": content_type})


def test_posts_der_query_and_returns_reply():
    tsa, seen = client(reply())
    assert tsa.timestamp(b"zapytanie") == b"DER"
    assert seen[0].method == "POST" and seen[0].content == b"zapytanie"
    assert seen[0].headers["content-type"] == "application/timestamp-query"


def test_retries_overload_and_network_errors():
    tsa, seen = client(reply(503), httpx.ConnectError("x"), reply())
    assert tsa.timestamp(b"q") == b"DER" and len(seen) == 3


@pytest.mark.parametrize(("responses", "fragment"), [
    ([reply(503)] * 3, "503"),
    ([httpx.ConnectError("x")] * 3, "brak połączenia"),
    ([reply(400)], "odrzucił"),
    ([reply(content_type="text/html")], "text/html"),
])
def test_failures(responses, fragment):
    tsa, _ = client(*responses)
    with pytest.raises(TsaUnavailable, match=fragment):
        tsa.timestamp(b"q")
