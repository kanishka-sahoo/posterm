"""Editable key-value rows used for headers, query params, and form bodies."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, VerticalScroll
from textual.css.query import NoMatches
from textual.widgets import Checkbox, Input

from posterm.core.models import KV


class KVRow(Horizontal):
    def __init__(self, kv: KV) -> None:
        super().__init__()
        self._initial = kv

    def compose(self) -> ComposeResult:
        yield Checkbox(value=self._initial.enabled)
        yield Input(value=self._initial.key, placeholder="key", classes="kv-key")
        yield Input(value=self._initial.value, placeholder="value", classes="kv-value")

    @property
    def kv(self) -> KV:
        return KV(
            key=self.query_one(".kv-key", Input).value,
            value=self.query_one(".kv-value", Input).value,
            enabled=self.query_one(Checkbox).value,
        )


class KVEditor(VerticalScroll):
    """Always keeps one trailing empty row; rows() drops rows without a key."""

    def compose(self) -> ComposeResult:
        yield KVRow(KV())

    async def load(self, rows: list[KV]) -> None:
        await self.remove_children()
        for kv in [*rows, KV()]:
            await self.mount(KVRow(kv))

    def rows(self) -> list[KV]:
        return [row.kv for row in self.query(KVRow) if row.kv.key]

    def on_input_changed(self, event: Input.Changed) -> None:
        try:
            all_rows = list(self.query(KVRow))
            if all_rows and (all_rows[-1].kv.key or all_rows[-1].kv.value):
                self.mount(KVRow(KV()))
        except NoMatches:
            pass  # a row is mid-mount/unmount; the next change re-checks
