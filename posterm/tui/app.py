"""The posterm Textual application."""

from __future__ import annotations

import json as _json
import sqlite3
from pathlib import Path

import httpx
from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, ListView, Static, Tree

from posterm.core.curlgen import to_curl
from posterm.core.history import HistoryEntry, HistoryStore
from posterm.core.http import PreparedRequest, RequestError, full_url, prepare, send
from posterm.core.models import KV, Body, Collection, Folder, Request
from posterm.core.storage import LoadError, load_collections, load_environments, save_collection
from posterm.core.variables import UnresolvedVariableError
from posterm.tui.screens import ChoiceScreen, ConfirmScreen, TextPromptScreen
from posterm.tui.widgets.collection_tree import CollectionTree
from posterm.tui.widgets.history_panel import HistoryPanel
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
        Binding("ctrl+s", "save_request", "Save"),
        Binding("ctrl+e", "switch_env", "Env"),
        Binding("ctrl+u", "copy_curl", "Copy curl"),
        Binding("ctrl+o", "save_body", "Save body"),
        Binding("ctrl+f", "find", "Find"),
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
        self._load_errors: list[LoadError] = []

    def compose(self) -> ComposeResult:
        yield Static("posterm — env: (none)", id="topbar")
        with Horizontal(id="main-row"):
            with Vertical(id="sidebar"):
                yield CollectionTree()
                yield HistoryPanel()
            with Vertical(id="main"):
                yield RequestEditor()
                yield ResponseViewer()
        yield Footer()

    async def on_mount(self) -> None:
        collections, errors = load_collections(self.workspace)
        self.collections = collections
        self._load_errors = errors
        self.environments = load_environments(self.workspace)
        self.query_one(CollectionTree).load(collections, errors)
        if self._history is not None:
            try:
                entries = self._history.list(str(self.workspace))
            except sqlite3.Error as exc:
                self.notify(f"history unavailable: {exc}", severity="warning")
            else:
                await self.query_one(HistoryPanel).load(entries)

    async def on_tree_node_selected(self, event: Tree.NodeSelected) -> None:
        if not isinstance(event.node.data, Request):
            return
        node = event.node
        while node is not None and not isinstance(node.data, Collection):
            node = node.parent
        if node is None:
            return
        self._source = (node.data, event.node.data)
        await self.query_one(RequestEditor).load_request(event.node.data)

    def action_save_request(self) -> None:
        self._save_request_flow()

    @work(group="save")
    async def _save_request_flow(self) -> None:
        request = self.query_one(RequestEditor).get_request()
        if self._source is not None:
            collection, old = self._source
            request.name = old.name
            _replace_item(collection.items, old, request)
            save_collection(collection, self.workspace)
            self._source = (collection, request)
        else:
            choices = [c.name for c in self.collections] + ["(new collection)"]
            choice = await self.push_screen_wait(ChoiceScreen("Save to collection:", choices))
            if choice is None:
                return
            new_name: str | None = None
            if choice == "(new collection)":
                new_name = await self.push_screen_wait(TextPromptScreen("New collection name:"))
                if not new_name:
                    return
            request_name = await self.push_screen_wait(TextPromptScreen("Request name:"))
            if not request_name:
                return
            if new_name is not None:
                collection = Collection(name=new_name)
                self.collections.append(collection)
            else:
                collection = next(c for c in self.collections if c.name == choice)
            request.name = request_name
            collection.items.append(request)
            save_collection(collection, self.workspace)
            self._source = (collection, request)
        self.query_one(CollectionTree).load(self.collections, self._load_errors)
        self.notify("Saved")

    def _variables(self) -> dict[str, str]:
        if self.current_env is None:
            return {}
        return self.environments.get(self.current_env, {})

    def _update_topbar(self) -> None:
        env = self.current_env or "(none)"
        self.query_one("#topbar", Static).update(f"posterm — env: {env}")

    def action_switch_env(self) -> None:
        self._switch_env_flow()

    @work(group="env")
    async def _switch_env_flow(self) -> None:
        if not self.environments:
            self.notify("No environments defined in environments.yaml", severity="warning")
            return
        choices = list(self.environments) + ["(none)"]
        choice = await self.push_screen_wait(ChoiceScreen("Switch environment:", choices))
        if choice is None:
            return
        self.current_env = None if choice == "(none)" else choice
        self._update_topbar()

    def action_copy_curl(self) -> None:
        request = self.query_one(RequestEditor).get_request()
        collection = self._source[0] if self._source else None
        try:
            prepared = prepare(request, collection, self._variables())
        except UnresolvedVariableError as exc:
            self.notify(str(exc), severity="error")
            return
        self.copy_to_clipboard(to_curl(prepared))
        self.notify("curl command copied")

    def action_save_body(self) -> None:
        self._save_body_flow()

    @work(group="save-body")
    async def _save_body_flow(self) -> None:
        viewer = self.query_one(ResponseViewer)
        if not viewer.raw_body:
            self.notify("no response body to save", severity="warning")
            return
        path_str = await self.push_screen_wait(
            TextPromptScreen("Save response body to:", placeholder="/path/to/file")
        )
        if not path_str:
            return
        try:
            Path(path_str).expanduser().write_bytes(viewer.raw_body)
        except OSError as exc:
            self.notify(f"save failed: {exc}", severity="error")
            return
        self.notify(f"saved to {path_str}")

    def action_find(self) -> None:
        self.query_one(ResponseViewer).reveal_search()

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
        self._record_history(prepared, data)

    def _record_history(self, prepared: PreparedRequest, data) -> None:
        if self._history is None:
            return
        entry = HistoryEntry(
            workspace=str(self.workspace),
            method=prepared.method,
            url=full_url(prepared),
            request_headers=prepared.headers,
            request_body=(prepared.body or b"").decode("utf-8", "replace"),
            status=data.status,
            response_headers=data.headers,
            response_body=data.body,
            elapsed_ms=data.elapsed_ms,
            size=data.size,
        )
        try:
            self._history.add(entry)
            [latest] = self._history.list(str(self.workspace), limit=1)
        except sqlite3.Error as exc:
            self.notify(f"history unavailable: {exc}", severity="warning")
            return
        self.query_one(HistoryPanel).prepend(latest)

    async def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        if not hasattr(item, "entry"):
            return
        entry = item.entry
        body = Body(type="raw", content=entry.request_body) if entry.request_body else Body()
        request = Request(
            method=entry.method,
            url=entry.url,
            headers=[KV(k, v) for k, v in entry.request_headers],
            body=body,
        )
        self._source = None
        await self.query_one(RequestEditor).load_request(request)


def _replace_item(items: list, old: Request, new: Request) -> bool:
    for i, item in enumerate(items):
        if item is old:
            items[i] = new
            return True
        if isinstance(item, Folder) and _replace_item(item.items, old, new):
            return True
    return False
