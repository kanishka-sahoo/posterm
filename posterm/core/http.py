"""Turn a Request (+ collection inheritance + variables) into wire-ready form and send it."""

from __future__ import annotations

import base64
import time
from dataclasses import dataclass, field
from urllib.parse import urlencode

import httpx

from posterm.core.models import Auth, Collection, Request
from posterm.core.variables import resolve

DEFAULT_TIMEOUT = 30.0


class RequestError(Exception):
    """A request failed before producing an HTTP response (DNS, refused, timeout, TLS...)."""


@dataclass
class PreparedRequest:
    method: str
    url: str
    headers: list[tuple[str, str]] = field(default_factory=list)
    params: list[tuple[str, str]] = field(default_factory=list)
    body: bytes | None = None
    timeout: float = DEFAULT_TIMEOUT
    verify_tls: bool = True


@dataclass
class ResponseData:
    status: int
    reason: str
    headers: list[tuple[str, str]]
    body: bytes
    elapsed_ms: float
    size: int


def compile_auth(auth: Auth | None) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Reduce an auth config to (extra_headers, extra_params)."""
    if auth is None or auth.type == "none":
        return [], []
    if auth.type == "bearer":
        return [("Authorization", f"Bearer {auth.token}")], []
    if auth.type == "basic":
        creds = base64.b64encode(f"{auth.username}:{auth.password}".encode()).decode()
        return [("Authorization", f"Basic {creds}")], []
    if auth.type == "apikey":
        pair = (auth.key_name, auth.key_value)
        return ([pair], []) if auth.placement == "header" else ([], [pair])
    raise ValueError(f"unknown auth type: {auth.type}")


def prepare(
    request: Request, collection: Collection | None, variables: dict[str, str]
) -> PreparedRequest:
    def r(text: str) -> str:
        return resolve(text, variables)

    coll_kvs = collection.headers if collection else []
    coll_headers = [(r(kv.key), r(kv.value)) for kv in coll_kvs if kv.enabled and kv.key]
    req_headers = [(r(kv.key), r(kv.value)) for kv in request.headers if kv.enabled and kv.key]
    overridden = {k.lower() for k, _ in req_headers}
    headers = [(k, v) for k, v in coll_headers if k.lower() not in overridden]
    headers += req_headers
    params = [(r(kv.key), r(kv.value)) for kv in request.params if kv.enabled and kv.key]

    auth = request.auth if request.auth is not None else (collection.auth if collection else None)
    if auth is not None and auth.type != "none":
        auth = Auth(
            type=auth.type,
            token=r(auth.token),
            username=r(auth.username),
            password=r(auth.password),
            key_name=r(auth.key_name),
            key_value=r(auth.key_value),
            placement=auth.placement,
        )
    auth_headers, auth_params = compile_auth(auth)
    headers += auth_headers
    params += auth_params

    body_bytes: bytes | None = None
    content_type: str | None = None
    body = request.body
    if body.type == "json":
        body_bytes = r(body.content).encode()
        content_type = "application/json"
    elif body.type == "raw":
        body_bytes = r(body.content).encode()
        content_type = r(body.content_type) or None
    elif body.type == "form":
        pairs = [(r(kv.key), r(kv.value)) for kv in body.form if kv.enabled and kv.key]
        body_bytes = urlencode(pairs).encode()
        content_type = "application/x-www-form-urlencoded"
    if content_type and not any(k.lower() == "content-type" for k, _ in headers):
        headers.append(("Content-Type", content_type))

    return PreparedRequest(
        method=request.method.upper(),
        url=r(request.url),
        headers=headers,
        params=params,
        body=body_bytes,
        timeout=request.timeout if request.timeout is not None else DEFAULT_TIMEOUT,
        verify_tls=request.verify_tls,
    )


def full_url(prepared: PreparedRequest) -> str:
    if not prepared.params:
        return prepared.url
    sep = "&" if "?" in prepared.url else "?"
    return f"{prepared.url}{sep}{urlencode(prepared.params)}"


async def send(
    prepared: PreparedRequest, transport: httpx.AsyncBaseTransport | None = None
) -> ResponseData:
    try:
        async with httpx.AsyncClient(
            transport=transport,
            verify=prepared.verify_tls,
            timeout=prepared.timeout,
            follow_redirects=True,
        ) as client:
            start = time.perf_counter()
            response = await client.request(
                prepared.method,
                prepared.url,
                params=prepared.params or None,
                headers=prepared.headers,
                content=prepared.body,
            )
            body = await response.aread()
            elapsed_ms = (time.perf_counter() - start) * 1000
    except httpx.HTTPError as exc:
        raise RequestError(f"{type(exc).__name__}: {exc}") from exc
    return ResponseData(
        status=response.status_code,
        reason=response.reason_phrase,
        headers=list(response.headers.items()),
        body=body,
        elapsed_ms=elapsed_ms,
        size=len(body),
    )
