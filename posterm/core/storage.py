"""Workspace discovery/initialization and YAML persistence."""

from __future__ import annotations

from pathlib import Path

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
