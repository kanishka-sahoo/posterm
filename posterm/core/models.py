"""Plain dataclass models shared by storage, http, and the TUI."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class KV:
    """One key-value row (header, query param, or form field)."""

    key: str = ""
    value: str = ""
    enabled: bool = True


@dataclass
class Auth:
    type: str = "none"  # none | bearer | basic | apikey
    token: str = ""
    username: str = ""
    password: str = ""
    key_name: str = ""
    key_value: str = ""
    placement: str = "header"  # header | query (apikey only)


@dataclass
class Body:
    type: str = "none"  # none | json | raw | form
    content: str = ""
    content_type: str = ""  # raw only
    form: list[KV] = field(default_factory=list)


@dataclass
class Request:
    name: str = ""
    method: str = "GET"
    url: str = ""
    params: list[KV] = field(default_factory=list)
    headers: list[KV] = field(default_factory=list)
    body: Body = field(default_factory=Body)
    auth: Auth | None = None  # None = inherit the collection's auth
    timeout: float | None = None
    verify_tls: bool = True


@dataclass
class Folder:
    name: str
    items: list[Folder | Request] = field(default_factory=list)


@dataclass
class Collection:
    name: str
    auth: Auth | None = None
    headers: list[KV] = field(default_factory=list)
    items: list[Folder | Request] = field(default_factory=list)
    path: Path | None = None  # file this collection was loaded from
