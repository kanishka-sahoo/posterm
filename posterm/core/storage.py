"""Workspace discovery/initialization and YAML persistence."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from posterm.core.models import KV, Auth, Body, Collection, Folder, Request
from posterm.core.variables import merge_variables

GLOBAL_WORKSPACE = Path.home() / ".config" / "posterm"


def discover_workspace(cli_dir: Path | None = None, cwd: Path | None = None) -> Path:
    """--dir flag, else ./.posterm if present, else the global workspace."""
    if cli_dir is not None:
        return cli_dir
    cwd = cwd or Path.cwd()
    local = cwd / ".posterm"
    if local.is_dir():
        return local
    return GLOBAL_WORKSPACE


def init_workspace(workspace: Path) -> None:
    (workspace / "collections").mkdir(parents=True, exist_ok=True)
    env_file = workspace / "environments.yaml"
    if not env_file.exists():
        env_file.write_text("# environment-name: {variable: value}\n")
    secrets = workspace / "secrets.yaml"
    if not secrets.exists():
        secrets.write_text("# environment-name: {variable: secret-value}\n")
        _ensure_gitignored(workspace, secrets)


def _ensure_gitignored(workspace: Path, secrets: Path) -> None:
    root = workspace.parent
    if not (root / ".git").exists():
        return
    gitignore = root / ".gitignore"
    rel = secrets.relative_to(root).as_posix()
    content = gitignore.read_text() if gitignore.exists() else ""
    if rel not in content.splitlines():
        prefix = "\n" if content and not content.endswith("\n") else ""
        with gitignore.open("a") as f:
            f.write(f"{prefix}{rel}\n")


@dataclass
class LoadError:
    path: Path
    message: str


def load_collections(workspace: Path) -> tuple[list[Collection], list[LoadError]]:
    collections: list[Collection] = []
    errors: list[LoadError] = []
    for path in sorted((workspace / "collections").glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text()) or {}
            collections.append(_parse_collection(data, path))
        except yaml.YAMLError as exc:
            mark = getattr(exc, "problem_mark", None)
            line = f" line {mark.line + 1}" if mark else ""
            problem = getattr(exc, "problem", None) or str(exc)
            errors.append(LoadError(path, f"{path.name}{line}: {problem}"))
        except Exception as exc:  # noqa: BLE001 — one bad file must not kill the app
            errors.append(LoadError(path, f"{path.name}: {exc}"))
    return collections, errors


def save_collection(collection: Collection, workspace: Path) -> Path:
    path = collection.path or _new_collection_path(workspace, collection.name)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(_dump_collection(collection), sort_keys=False))
    collection.path = path
    return path


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "collection"


def _new_collection_path(workspace: Path, name: str) -> Path:
    """First non-existing <slug>.yaml, <slug>-2.yaml, ... under collections/."""
    slug = _slug(name)
    directory = workspace / "collections"
    path = directory / f"{slug}.yaml"
    counter = 2
    while path.exists():
        path = directory / f"{slug}-{counter}.yaml"
        counter += 1
    return path


def _kv_list(data) -> list[KV]:
    if not data:
        return []
    return [KV(key=str(k), value=str(v)) for k, v in data.items()]


def _kv_dump(rows: list[KV]) -> dict[str, str]:
    return {r.key: r.value for r in rows if r.enabled and r.key}


def _parse_auth(data) -> Auth | None:
    if not data:
        return None
    return Auth(
        type=str(data.get("type", "none")),
        token=str(data.get("token", "")),
        username=str(data.get("username", "")),
        password=str(data.get("password", "")),
        key_name=str(data.get("key_name", "")),
        key_value=str(data.get("key_value", "")),
        placement=str(data.get("placement", "header")),
    )


def _dump_auth(auth: Auth | None) -> dict | None:
    if auth is None:
        return None
    out: dict = {"type": auth.type}
    for name in ("token", "username", "password", "key_name", "key_value"):
        if getattr(auth, name):
            out[name] = getattr(auth, name)
    if auth.placement != "header":
        out["placement"] = auth.placement
    return out


def _parse_body(data) -> Body:
    if not data:
        return Body()
    return Body(
        type=str(data.get("type", "none")),
        content=str(data.get("content", "")),
        content_type=str(data.get("content_type", "")),
        form=_kv_list(data.get("form")),
    )


def _dump_body(body: Body) -> dict | None:
    if body.type == "none":
        return None
    out: dict = {"type": body.type}
    if body.content:
        out["content"] = body.content
    if body.content_type:
        out["content_type"] = body.content_type
    if body.form:
        out["form"] = _kv_dump(body.form)
    return out


def _parse_request(data) -> Request:
    return Request(
        name=str(data.get("name", "")),
        method=str(data.get("method", "GET")).upper(),
        url=str(data.get("url", "")),
        params=_kv_list(data.get("params")),
        headers=_kv_list(data.get("headers")),
        body=_parse_body(data.get("body")),
        auth=_parse_auth(data.get("auth")),
        timeout=data.get("timeout"),
        verify_tls=bool(data.get("verify_tls", True)),
    )


def _dump_request(request: Request) -> dict:
    out: dict = {"name": request.name, "method": request.method, "url": request.url}
    if request.params:
        out["params"] = _kv_dump(request.params)
    if request.headers:
        out["headers"] = _kv_dump(request.headers)
    if (body := _dump_body(request.body)) is not None:
        out["body"] = body
    if (auth := _dump_auth(request.auth)) is not None:
        out["auth"] = auth
    if request.timeout is not None:
        out["timeout"] = request.timeout
    if not request.verify_tls:
        out["verify_tls"] = False
    return out


def _parse_items(data) -> list[Folder | Request]:
    items: list[Folder | Request] = []
    for entry in data or []:
        if "folder" in entry:
            items.append(
                Folder(name=str(entry["folder"]), items=_parse_items(entry.get("requests")))
            )
        else:
            items.append(_parse_request(entry))
    return items


def _dump_items(items: list[Folder | Request]) -> list[dict]:
    out: list[dict] = []
    for item in items:
        if isinstance(item, Folder):
            out.append({"folder": item.name, "requests": _dump_items(item.items)})
        else:
            out.append(_dump_request(item))
    return out


def _parse_collection(data, path: Path) -> Collection:
    return Collection(
        name=str(data.get("name", path.stem)),
        auth=_parse_auth(data.get("auth")),
        headers=_kv_list(data.get("headers")),
        items=_parse_items(data.get("requests")),
        path=path,
    )


def _dump_collection(collection: Collection) -> dict:
    out: dict = {"name": collection.name}
    if (auth := _dump_auth(collection.auth)) is not None:
        out["auth"] = auth
    if collection.headers:
        out["headers"] = _kv_dump(collection.headers)
    out["requests"] = _dump_items(collection.items)
    return out


def _read_yaml_mapping(path: Path) -> dict:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text())
    return data if isinstance(data, dict) else {}


def load_environments(workspace: Path) -> dict[str, dict[str, str]]:
    envs = _read_yaml_mapping(workspace / "environments.yaml")
    secrets = _read_yaml_mapping(workspace / "secrets.yaml")
    names = list(envs) + [n for n in secrets if n not in envs]
    return {
        str(name): merge_variables(envs.get(name) or {}, secrets.get(name) or {}) for name in names
    }
