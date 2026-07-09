"""Sidebar tree of collections, folders, and requests."""

from __future__ import annotations

from textual.widgets import Tree

from posterm.core.models import Collection, Folder, Request
from posterm.core.storage import LoadError


class CollectionTree(Tree):
    def __init__(self) -> None:
        super().__init__("Collections", id="collection-tree")
        self.show_root = False

    def load(self, collections: list[Collection], errors: list[LoadError]) -> None:
        self.clear()
        for coll in collections:
            node = self.root.add(coll.name, data=coll, expand=True)
            self._add_items(node, coll.items)
        for error in errors:
            self.root.add_leaf(f"⚠ {error.message}")
        self.root.expand()

    def _add_items(self, node, items: list[Folder | Request]) -> None:
        for item in items:
            if isinstance(item, Folder):
                child = node.add(item.name, data=item, expand=True)
                self._add_items(child, item.items)
            else:
                node.add_leaf(f"{item.method} {item.name}", data=item)
