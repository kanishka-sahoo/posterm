import json

import httpx
import pytest

from posterm.core.http import PreparedRequest, RequestError, full_url, send


async def test_send_returns_response_data():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["page"] == "1"
        return httpx.Response(201, json={"id": 42}, headers={"X-Extra": "y"})

    prepared = PreparedRequest(
        method="POST", url="https://api.test/users", params=[("page", "1")], body=b"{}"
    )
    data = await send(prepared, transport=httpx.MockTransport(handler))
    assert data.status == 201
    assert data.reason == "Created"
    assert json.loads(data.body) == {"id": 42}
    assert data.size == len(data.body)
    assert data.elapsed_ms >= 0
    assert ("x-extra", "y") in [(k.lower(), v) for k, v in data.headers]


async def test_send_transmits_headers_and_body():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("Authorization")
        seen["body"] = request.content
        return httpx.Response(200)

    prepared = PreparedRequest(
        method="POST",
        url="https://api.test/",
        headers=[("Authorization", "Bearer t")],
        body=b"hello",
    )
    await send(prepared, transport=httpx.MockTransport(handler))
    assert seen == {"auth": "Bearer t", "body": b"hello"}


async def test_send_wraps_transport_errors():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom")

    prepared = PreparedRequest(method="GET", url="https://api.test/")
    with pytest.raises(RequestError) as exc:
        await send(prepared, transport=httpx.MockTransport(handler))
    assert "ConnectError" in str(exc.value)


def test_full_url_appends_params():
    prepared = PreparedRequest(method="GET", url="https://x/y?a=1", params=[("b", "2")])
    assert full_url(prepared) == "https://x/y?a=1&b=2"


def test_full_url_no_params():
    assert full_url(PreparedRequest(method="GET", url="https://x/y")) == "https://x/y"
