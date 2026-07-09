"""Status line, tabbed body/headers view, and in-body search for responses."""

from __future__ import annotations

import json

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Input, Static, TabbedContent, TabPane, TextArea
from textual.widgets.text_area import Selection

from posterm.core.http import ResponseData


class ResponseViewer(Vertical):
    raw_body: bytes = b""

    def compose(self) -> ComposeResult:
        yield Static("", id="response-status")
        yield Input(placeholder="find in response…", id="response-search", classes="hidden")
        with TabbedContent(id="response-tabs"):
            with TabPane("Body", id="tab-resp-body"):
                yield TextArea(id="response-body", read_only=True)
            with TabPane("Headers", id="tab-resp-headers"):
                yield Static("", id="response-headers")

    def show_sending(self) -> None:
        self.query_one("#response-status", Static).update("sending…")

    def show_response(self, data: ResponseData) -> None:
        self.raw_body = data.body
        self._search_offset = 0
        text = data.body.decode("utf-8", "replace")
        content_type = next((v for k, v in data.headers if k.lower() == "content-type"), "")
        language = None
        if "json" in content_type:
            language = "json"
            try:
                text = json.dumps(json.loads(text), indent=2)
            except ValueError:
                pass
        body = self.query_one("#response-body", TextArea)
        body.load_text(text)
        body.language = language
        self.query_one("#response-status", Static).update(
            f"{data.status} {data.reason}  ·  {data.elapsed_ms:.0f} ms  ·  {data.size} B"
        )
        self.query_one("#response-headers", Static).update(
            "\n".join(f"{k}: {v}" for k, v in data.headers)
        )

    def show_error(self, message: str) -> None:
        self.raw_body = b""
        self._search_offset = 0
        self.query_one("#response-status", Static).update("request failed")
        body = self.query_one("#response-body", TextArea)
        body.language = None
        body.load_text(message)

    _search_offset: int = 0

    def find_next(self, needle: str) -> bool:
        body = self.query_one("#response-body", TextArea)
        text = body.text
        index = text.find(needle, self._search_offset)
        if index == -1 and self._search_offset:
            index = text.find(needle)  # wrap around
        if index == -1 or not needle:
            return False
        self._search_offset = index + len(needle)
        row = text.count("\n", 0, index)
        col = index - (text.rfind("\n", 0, index) + 1)
        body.selection = Selection((row, col), (row, col + len(needle)))
        body.scroll_cursor_visible()
        return True

    def reveal_search(self) -> None:
        search = self.query_one("#response-search", Input)
        search.remove_class("hidden")
        search.focus()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id != "response-search":
            return
        if not self.find_next(event.value):
            self.app.notify("not found", severity="warning")
        event.input.focus()
