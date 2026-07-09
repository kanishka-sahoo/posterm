import base64

import pytest

from posterm.core.http import compile_auth, prepare
from posterm.core.models import KV, Auth, Body, Collection, Request
from posterm.core.variables import UnresolvedVariableError


def test_compile_none():
    assert compile_auth(None) == ([], [])
    assert compile_auth(Auth(type="none")) == ([], [])


def test_compile_bearer():
    headers, params = compile_auth(Auth(type="bearer", token="t0k"))
    assert headers == [("Authorization", "Bearer t0k")]
    assert params == []


def test_compile_basic():
    headers, _ = compile_auth(Auth(type="basic", username="u", password="p"))
    expected = base64.b64encode(b"u:p").decode()
    assert headers == [("Authorization", f"Basic {expected}")]


def test_compile_apikey_header_and_query():
    headers, params = compile_auth(Auth(type="apikey", key_name="X-Key", key_value="k"))
    assert headers == [("X-Key", "k")] and params == []
    headers, params = compile_auth(
        Auth(type="apikey", key_name="api_key", key_value="k", placement="query")
    )
    assert headers == [] and params == [("api_key", "k")]


def test_prepare_resolves_inherits_and_skips_disabled():
    coll = Collection(
        name="c",
        auth=Auth(type="bearer", token="{{token}}"),
        headers=[KV("Accept", "application/json")],
    )
    req = Request(
        method="get",
        url="{{base}}/users",
        params=[KV("page", "1")],
        headers=[KV("X-Trace", "{{trace}}"), KV("Skip", "x", enabled=False)],
    )
    prepared = prepare(req, coll, {"base": "https://api.test", "token": "t", "trace": "abc"})
    assert prepared.method == "GET"
    assert prepared.url == "https://api.test/users"
    assert ("Accept", "application/json") in prepared.headers
    assert ("X-Trace", "abc") in prepared.headers
    assert ("Authorization", "Bearer t") in prepared.headers
    assert all(k != "Skip" for k, _ in prepared.headers)
    assert prepared.params == [("page", "1")]
    assert prepared.timeout == 30.0


def test_prepare_request_headers_override_collection_headers():
    coll = Collection(
        name="c",
        headers=[KV("Accept", "application/json"), KV("X-Base", "1")],
    )
    req = Request(url="https://x", headers=[KV("accept", "text/plain")])
    prepared = prepare(req, coll, {})
    accepts = [(k, v) for k, v in prepared.headers if k.lower() == "accept"]
    assert accepts == [("accept", "text/plain")]
    assert ("X-Base", "1") in prepared.headers


def test_prepare_request_auth_overrides_collection():
    coll = Collection(name="c", auth=Auth(type="bearer", token="coll"))
    req = Request(url="https://x", auth=Auth(type="none"))
    prepared = prepare(req, coll, {})
    assert all(k != "Authorization" for k, _ in prepared.headers)


def test_prepare_json_body():
    req = Request(method="POST", url="https://x", body=Body(type="json", content='{"a": 1}'))
    prepared = prepare(req, None, {})
    assert prepared.body == b'{"a": 1}'
    assert ("Content-Type", "application/json") in prepared.headers


def test_prepare_form_body():
    req = Request(
        method="POST", url="https://x", body=Body(type="form", form=[KV("a", "1"), KV("b", "c d")])
    )
    prepared = prepare(req, None, {})
    assert prepared.body == b"a=1&b=c+d"
    assert ("Content-Type", "application/x-www-form-urlencoded") in prepared.headers


def test_prepare_raw_body_content_type():
    req = Request(
        method="POST",
        url="https://x",
        body=Body(type="raw", content="<a/>", content_type="application/xml"),
    )
    prepared = prepare(req, None, {})
    assert prepared.body == b"<a/>"
    assert ("Content-Type", "application/xml") in prepared.headers


def test_prepare_explicit_content_type_header_wins():
    req = Request(
        method="POST",
        url="https://x",
        headers=[KV("Content-Type", "application/vnd.api+json")],
        body=Body(type="json", content="{}"),
    )
    prepared = prepare(req, None, {})
    content_types = [v for k, v in prepared.headers if k.lower() == "content-type"]
    assert content_types == ["application/vnd.api+json"]


def test_prepare_unresolved_variable_propagates():
    with pytest.raises(UnresolvedVariableError):
        prepare(Request(url="{{missing}}/x"), None, {})


def test_prepare_respects_timeout_and_verify():
    req = Request(url="https://x", timeout=5.0, verify_tls=False)
    prepared = prepare(req, None, {})
    assert prepared.timeout == 5.0
    assert prepared.verify_tls is False
