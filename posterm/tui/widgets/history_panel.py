"""Sidebar list of past requests for the current workspace."""

from __future__ import annotations

from textual.widgets import Label, ListItem, ListView

from posterm.core.history import HistoryEntry


class HistoryItem(ListItem):
    def __init__(self, entry: HistoryEntry) -> None:
        time_part = entry.timestamp[11:19] if len(entry.timestamp) >= 19 else ""
        super().__init__(Label(f"{entry.status} {entry.method} {entry.url}  {time_part}"))
        self.entry = entry


class HistoryPanel(ListView):
    async def load(self, entries: list[HistoryEntry]) -> None:
        await self.clear()
        for entry in entries:
            self.append(HistoryItem(entry))
        if entries:
            self.index = 0

    def prepend(self, entry: HistoryEntry) -> None:
        # `ListView` only auto-highlights children supplied at construction time
        # (see `_on_mount`); items added later via `mount`/`append` leave `index`
        # at `None`, so `enter` on a freshly-populated panel would silently no-op.
        # Setting `index` here keeps the newest entry selectable immediately.
        self.mount(HistoryItem(entry), before=0)
        self.index = 0
