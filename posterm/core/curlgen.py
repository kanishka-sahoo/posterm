"""Render a PreparedRequest as a shell-safe curl command."""

from __future__ import annotations

import shlex

from posterm.core.http import PreparedRequest, full_url


def to_curl(prepared: PreparedRequest) -> str:
    parts = ["curl", "-X", prepared.method, shlex.quote(full_url(prepared))]
    for key, value in prepared.headers:
        parts += ["-H", shlex.quote(f"{key}: {value}")]
    if prepared.body:
        parts += ["--data-raw", shlex.quote(prepared.body.decode("utf-8", "replace"))]
    if not prepared.verify_tls:
        parts.append("-k")
    return " ".join(parts)
