"""Console entry point: workspace discovery, history store, app launch."""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

from posterm import __version__
from posterm.core.history import HistoryStore
from posterm.core.storage import discover_workspace, init_workspace


def main() -> None:
    parser = argparse.ArgumentParser(prog="posterm", description="A terminal-based API client")
    parser.add_argument("--dir", type=Path, default=None, help="workspace directory")
    parser.add_argument("--version", action="version", version=f"posterm {__version__}")
    args = parser.parse_args()

    workspace = discover_workspace(cli_dir=args.dir)
    init_workspace(workspace)
    try:
        history: HistoryStore | None = HistoryStore()
    except (sqlite3.Error, OSError):
        history = None  # the app degrades gracefully without history

    from posterm.tui.app import PostermApp  # deferred: keeps --help/--version fast

    PostermApp(workspace=workspace, history=history).run()


if __name__ == "__main__":
    main()
