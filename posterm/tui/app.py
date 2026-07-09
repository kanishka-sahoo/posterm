"""The posterm Textual application."""

from __future__ import annotations

import json as _json
from pathlib import Path

import httpx
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Static

from posterm.core.history import HistoryStore
from posterm.core.http import PreparedRequest, RequestError, prepare, send
from posterm.core.models import Collection, Request
from posterm.core.variables import UnresolvedVariableError
from posterm.tui.screens import ConfirmScreen
from posterm.tui.widgets.request_editor import RequestEditor
from posterm.tui.widgets.response_viewer import ResponseViewer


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

    BINDINGS = [
        Binding("ctrl+r", "send", "Send"),
        Binding("escape", "cancel_send", "Cancel", show=False),
        Binding("ctrl+q", "quit", "Quit"),
    ]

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
        self._last_prepared: PreparedRequest | None = None

    def compose(self) -> ComposeResult:
        yield Static("posterm — env: (none)", id="topbar")
        with Horizontal(id="main-row"):
            with Vertical(id="sidebar"):
                yield Static("collections", id="sidebar-placeholder")
            with Vertical(id="main"):
                yield RequestEditor()
                yield ResponseViewer()
        yield Footer()

    def _variables(self) -> dict[str, str]:
        if self.current_env is None:
            return {}
        return self.environments.get(self.current_env, {})

    def action_send(self) -> None:
        self._send_flow()

    def action_cancel_send(self) -> None:
        self.workers.cancel_group(self, "send")

    @work(exclusive=True, group="send")
    async def _send_flow(self) -> None:
        editor = self.query_one(RequestEditor)
        viewer = self.query_one(ResponseViewer)
        request = editor.get_request()
        if request.body.type == "json" and request.body.content.strip():
            try:
                _json.loads(request.body.content)
            except ValueError:
                ok = await self.push_screen_wait(
                    ConfirmScreen("Body is not valid JSON. Send anyway?")
                )
                if not ok:
                    return
        collection = self._source[0] if self._source else None
        try:
            prepared = prepare(request, collection, self._variables())
        except UnresolvedVariableError as exc:
            viewer.show_error(str(exc))
            return
        self._last_prepared = prepared
        viewer.show_sending()
        try:
            data = await send(prepared, transport=self._transport)
        except RequestError as exc:
            viewer.show_error(str(exc))
            return
        viewer.show_response(data)
