"""The posterm Textual application."""

from __future__ import annotations

from pathlib import Path

import httpx
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Static

from posterm.core.history import HistoryStore
from posterm.core.models import Collection, Request
from posterm.tui.widgets.request_editor import RequestEditor


class PostermApp(App):
    TITLE = "posterm"

    CSS = """
    #topbar { height: 1; background: $panel; color: $text; padding: 0 1; }
    #sidebar { width: 34; border-right: solid $panel; }
    #main { width: 1fr; }
    RequestEditor { height: 50%; border-bottom: solid $panel; }
    ResponseViewer { height: 1fr; }
    CollectionTree { height: 60%; }
    HistoryPanel { height: 1fr; }
    KVRow { height: 3; }
    KVRow Checkbox { width: 6; }
    KVRow .kv-key { width: 30%; }
    KVRow .kv-value { width: 1fr; }
    .hidden { display: none; }
    #request-line { height: 3; }
    #method { width: 14; }
    #url { width: 1fr; }
    #response-status { height: 1; padding: 0 1; }
    ModalScreen { align: center middle; }
    .modal-box { width: 60; height: auto; max-height: 20; border: round $primary;
                 padding: 1 2; background: $surface; }
    .modal-buttons { height: 3; align-horizontal: right; }
    """

    BINDINGS = [Binding("ctrl+q", "quit", "Quit")]

    def __init__(
        self,
        workspace: Path,
        history: HistoryStore | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__()
        self.workspace = workspace
        self._history = history
        self._transport = transport
        self.collections: list[Collection] = []
        self.environments: dict[str, dict[str, str]] = {}
        self.current_env: str | None = None
        self._source: tuple[Collection, Request] | None = None

    def compose(self) -> ComposeResult:
        yield Static("posterm — env: (none)", id="topbar")
        with Horizontal(id="main-row"):
            with Vertical(id="sidebar"):
                yield Static("collections", id="sidebar-placeholder")
            with Vertical(id="main"):
                yield RequestEditor()
                yield Static("response", id="response-placeholder")
        yield Footer()
