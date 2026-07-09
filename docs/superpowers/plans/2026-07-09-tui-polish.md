# posterm TUI Polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix three usability gaps in the posterm TUI per `docs/superpowers/specs/2026-07-09-tui-polish-design.md`: frame the sidebar sections with titled borders, add row-to-row keyboard navigation in the key-value editors, and add a ctrl+b resize mode for panel sizes.

**Architecture:** All changes live in `posterm/tui/` — `posterm/core/` is untouched. The resize mode is a transparent `ModalScreen` whose bindings capture arrow keys with zero conflicts; sizes are applied by mutating widget `styles` and live only for the session.

**Tech Stack:** Python 3.11+, Textual 8.x (`run_test`/pilot for TUI tests), pytest + pytest-asyncio (asyncio_mode=auto — async tests need no decorator), uv, ruff.

## Global Constraints

- No new dependencies. No changes under `posterm/core/`.
- No test may touch the real network or the real home directory (use the `workspace` fixture from `tests/conftest.py` and `tmp_path`).
- TDD every task: write the failing test, **run it and see it fail**, implement, see it pass, commit. Never skip the failing run.
- Before every commit run: `uv run ruff format . && uv run ruff check .` (fix findings).
- The full suite (`uv run pytest`) must pass at every commit — these tasks touch widgets covered by existing tests.
- Commit messages end with: `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`

## Verified platform facts (do not re-litigate)

- Textual decodes terminal alt+arrow sequences as Escape + plain arrow: **alt bindings must not be used.**
- `ctrl+b` is unbound in Input, TextArea, and the app; plain/shift arrows inside a `ModalScreen`'s BINDINGS capture cleanly.
- `events.MouseScrollDown(widget=..., x=..., y=..., delta_x=..., delta_y=..., button=..., shift=..., meta=..., ctrl=...)` posted to a `VerticalScroll` scrolls it (verified on Textual 8.2.8).
- `text-wrap: nowrap` and `text-overflow: ellipsis` are valid Textual CSS.
- `widget.border_title` is settable in `__init__`.

## File Structure

```
posterm/tui/app.py                      # CSS additions, resize bindings/actions, topbar suffix
posterm/tui/screens.py                  # + ResizeScreen
posterm/tui/widgets/collection_tree.py  # border title, empty-state placeholder
posterm/tui/widgets/history_panel.py    # border title
posterm/tui/widgets/kv_editor.py        # row-to-row arrow navigation
tests/tui/test_sidebar.py               # new: framing + placeholder + ellipsis
tests/tui/test_kv_editor.py             # extended: navigation + wheel regression
tests/tui/test_resize.py                # new: resize mode
README.md                               # key table row, mouse note
```

---

### Task 1: Sidebar framing

**Files:**
- Modify: `posterm/tui/app.py` (CSS block only)
- Modify: `posterm/tui/widgets/collection_tree.py`
- Modify: `posterm/tui/widgets/history_panel.py`
- Test: `tests/tui/test_sidebar.py` (new)

**Interfaces:**
- Consumes: `PostermApp(workspace=...)`, the `workspace` pytest fixture, `HistoryStore`/`HistoryEntry` from `posterm.core.history`, `save_collection` from `posterm.core.storage`.
- Produces: `CollectionTree.load()` adds a data-less placeholder leaf `no collections yet — ctrl+s saves a request` when there are no collections and no load errors. Both sidebar widgets have `border_title` set. No API changes.

- [ ] **Step 1: Write the failing test** — create `tests/tui/test_sidebar.py`:

```python
from textual.widgets import Label

from posterm.core.history import HistoryEntry, HistoryStore
from posterm.core.models import Collection, Request
from posterm.core.storage import save_collection
from posterm.tui.app import PostermApp
from posterm.tui.widgets.collection_tree import CollectionTree
from posterm.tui.widgets.history_panel import HistoryItem, HistoryPanel


def _entry(workspace: str) -> HistoryEntry:
    return HistoryEntry(
        workspace=workspace,
        method="GET",
        url="https://api.example.com/" + "very-long-segment/" * 5,
        request_headers=[],
        request_body="",
        status=200,
        response_headers=[],
        response_body=b"{}",
        elapsed_ms=1.0,
        size=2,
    )


async def test_sidebar_sections_are_framed_with_titles(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)):
        tree = app.query_one(CollectionTree)
        history = app.query_one(HistoryPanel)
        assert tree.border_title == "Collections"
        assert history.border_title == "History"
        assert tree.styles.border_top[0] == "round"
        assert history.styles.border_top[0] == "round"


async def test_empty_collections_show_placeholder(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)):
        tree = app.query_one(CollectionTree)
        [leaf] = tree.root.children
        assert "no collections yet" in str(leaf.label)
        assert leaf.data is None


async def test_placeholder_absent_when_collection_exists(workspace):
    save_collection(Collection(name="api", items=[Request(name="r", url="https://x")]), workspace)
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)):
        tree = app.query_one(CollectionTree)
        labels = [str(node.label) for node in tree.root.children]
        assert labels == ["api"]


async def test_placeholder_absent_when_load_error_exists(workspace):
    (workspace / "collections" / "bad.yaml").write_text("name: [unclosed\n")
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)):
        tree = app.query_one(CollectionTree)
        labels = [str(node.label) for node in tree.root.children]
        assert len(labels) == 1
        assert "bad.yaml" in labels[0]


async def test_history_labels_truncate_with_ellipsis(workspace, tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    store.add(_entry(str(workspace)))
    app = PostermApp(workspace=workspace, history=store)
    async with app.run_test(size=(120, 40)):
        label = app.query(HistoryItem).first().query_one(Label)
        assert str(label.styles.text_overflow) == "ellipsis"
        assert str(label.styles.text_wrap) == "nowrap"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/tui/test_sidebar.py -v`
Expected: 5 failures — `border_title` is empty/None, placeholder leaf missing, styles not set.

- [ ] **Step 3: Set the border titles and placeholder**

In `posterm/tui/widgets/collection_tree.py`, replace `__init__` and `load` with:

```python
    def __init__(self) -> None:
        super().__init__("Collections", id="collection-tree")
        self.show_root = False
        self.border_title = "Collections"

    def load(self, collections: list[Collection], errors: list[LoadError]) -> None:
        self.clear()
        for coll in collections:
            node = self.root.add(coll.name, data=coll, expand=True)
            self._add_items(node, coll.items)
        for error in errors:
            self.root.add_leaf(f"⚠ {error.message}")
        if not collections and not errors:
            self.root.add_leaf("no collections yet — ctrl+s saves a request")
        self.root.expand()
```

(The placeholder leaf carries no `data`; `on_tree_node_selected` in app.py already ignores nodes whose data is not a `Request`.)

In `posterm/tui/widgets/history_panel.py`, add an `__init__` to `HistoryPanel`:

```python
class HistoryPanel(ListView):
    def __init__(self) -> None:
        super().__init__()
        self.border_title = "History"
```

- [ ] **Step 4: Add the CSS**

In `posterm/tui/app.py`, inside the `CSS` string, replace these two lines:

```
    CollectionTree { height: 60%; }
    HistoryPanel { height: 1fr; }
```

with:

```
    CollectionTree { height: 60%; border: round $panel; }
    HistoryPanel { height: 1fr; border: round $panel; }
    HistoryItem Label { width: 1fr; text-wrap: nowrap; text-overflow: ellipsis; }
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/tui/test_sidebar.py -v`
Expected: 5 passed

Run: `uv run pytest`
Expected: entire suite passes (collection/history TUI tests use `any(...)` matching and survive the placeholder).

- [ ] **Step 6: Lint and commit**

```bash
uv run ruff format . && uv run ruff check .
git add posterm/tui tests/tui/test_sidebar.py
git commit -m "feat: titled sidebar sections with empty-state and ellipsis

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 2: KV row navigation + wheel regression test

**Files:**
- Modify: `posterm/tui/widgets/kv_editor.py`
- Test: `tests/tui/test_kv_editor.py` (extend)

**Interfaces:**
- Consumes: nothing new.
- Produces: `KVRow.focus_targets() -> list[Checkbox | Input]` (checkbox, key input, value input — in that order); `KVEditor.on_key` moves focus with up/down. Task 3 does not depend on this task.

- [ ] **Step 1: Write the failing tests** — in `tests/tui/test_kv_editor.py`:

Replace the imports at the top of the file with:

```python
from textual import events
from textual.app import App
from textual.widgets import Input, Static

from posterm.core.models import KV
from posterm.tui.app import PostermApp
from posterm.tui.widgets.kv_editor import KVEditor, KVRow
```

Replace the `KVHarness` class with (adds the row-height CSS the real app provides, so overflow/scroll behavior is realistic):

```python
class KVHarness(App):
    CSS = "KVRow { height: 3; }"

    def compose(self):
        yield KVEditor()
```

Append these tests:

```python
async def test_down_and_up_move_focus_between_rows():
    app = KVHarness()
    async with app.run_test() as pilot:
        editor = app.query_one(KVEditor)
        await editor.load([KV("A", "1"), KV("B", "2"), KV("C", "3")])
        await pilot.pause()
        rows = list(editor.query(KVRow))
        rows[0].query_one(".kv-key", Input).focus()
        await pilot.pause()
        await pilot.press("down")
        assert app.focused is rows[1].query_one(".kv-key", Input)
        await pilot.press("down")
        assert app.focused is rows[2].query_one(".kv-key", Input)
        await pilot.press("up")
        assert app.focused is rows[1].query_one(".kv-key", Input)


async def test_row_navigation_keeps_column():
    app = KVHarness()
    async with app.run_test() as pilot:
        editor = app.query_one(KVEditor)
        await editor.load([KV("A", "1"), KV("B", "2")])
        await pilot.pause()
        rows = list(editor.query(KVRow))
        rows[0].query_one(".kv-value", Input).focus()
        await pilot.pause()
        await pilot.press("down")
        assert app.focused is rows[1].query_one(".kv-value", Input)


async def test_row_navigation_stops_at_edges():
    app = KVHarness()
    async with app.run_test() as pilot:
        editor = app.query_one(KVEditor)
        await editor.load([KV("A", "1")])
        await pilot.pause()
        rows = list(editor.query(KVRow))  # 1 loaded + trailing empty
        first = rows[0].query_one(".kv-key", Input)
        first.focus()
        await pilot.pause()
        await pilot.press("up")
        assert app.focused is first
        last = rows[-1].query_one(".kv-key", Input)
        last.focus()
        await pilot.pause()
        await pilot.press("down")
        assert app.focused is last


async def test_row_navigation_scrolls_focused_row_into_view():
    app = KVHarness()
    async with app.run_test(size=(80, 12)) as pilot:
        editor = app.query_one(KVEditor)
        await editor.load([KV(f"K{i}", str(i)) for i in range(20)])
        await pilot.pause()
        rows = list(editor.query(KVRow))
        rows[0].query_one(".kv-key", Input).focus()
        await pilot.pause()
        for _ in range(8):
            await pilot.press("down")
        await pilot.pause()
        assert editor.scroll_offset.y > 0


async def test_mouse_wheel_scrolls_kv_editor():
    app = KVHarness()
    async with app.run_test(size=(80, 12)) as pilot:
        editor = app.query_one(KVEditor)
        await editor.load([KV(f"K{i}", str(i)) for i in range(20)])
        await pilot.pause()
        editor.post_message(
            events.MouseScrollDown(
                widget=editor,
                x=1,
                y=1,
                delta_x=0,
                delta_y=1,
                button=0,
                shift=False,
                meta=False,
                ctrl=False,
            )
        )
        await pilot.pause()
        assert editor.scroll_offset.y > 0
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `uv run pytest tests/tui/test_kv_editor.py -v`
Expected: the four navigation tests FAIL (focus does not move — up/down currently scroll the viewport instead). `test_mouse_wheel_scrolls_kv_editor` PASSES already (it is the regression guard for wheel routing). The four pre-existing tests still pass.

- [ ] **Step 3: Implement row navigation** — in `posterm/tui/widgets/kv_editor.py`:

Add to the imports:

```python
from textual import events
```

Add this method to `KVRow`:

```python
    def focus_targets(self) -> list[Checkbox | Input]:
        return [
            self.query_one(Checkbox),
            self.query_one(".kv-key", Input),
            self.query_one(".kv-value", Input),
        ]
```

Add this method to `KVEditor`:

```python
    def on_key(self, event: events.Key) -> None:
        """up/down move focus row-to-row (same column) instead of scrolling."""
        if event.key not in ("up", "down"):
            return
        row = self.app.focused
        while row is not None and not isinstance(row, KVRow):
            row = row.parent
        if row is None:
            return
        event.stop()
        event.prevent_default()
        rows = list(self.query(KVRow))
        target_index = rows.index(row) + (-1 if event.key == "up" else 1)
        if not 0 <= target_index < len(rows):
            return
        column = row.focus_targets().index(self.app.focused)
        rows[target_index].focus_targets()[column].focus()
```

(`event.stop()` + `event.prevent_default()` keep the container's own up/down scroll bindings from also firing; focusing auto-scrolls the target row into view. pageup/pagedown are untouched and still scroll the viewport.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/tui/test_kv_editor.py -v`
Expected: 9 passed

Run: `uv run pytest`
Expected: entire suite passes.

- [ ] **Step 5: Lint and commit**

```bash
uv run ruff format . && uv run ruff check .
git add posterm/tui/widgets/kv_editor.py tests/tui/test_kv_editor.py
git commit -m "feat: arrow-key row navigation in key-value editors

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

### Task 3: ctrl+b resize mode

**Files:**
- Modify: `posterm/tui/app.py`
- Modify: `posterm/tui/screens.py`
- Modify: `README.md`
- Test: `tests/tui/test_resize.py` (new)

**Interfaces:**
- Consumes: existing `PostermApp` layout ids (`#sidebar`, `#topbar`), `RequestEditor`, `CollectionTree`.
- Produces: `ResizeScreen(ModalScreen[None])` in `posterm.tui.screens`; `PostermApp.adjust_panel(target: str, delta: int) -> None` where `target` is `"sidebar"` (cols, clamp 20–60), `"editor"` (percent, clamp 20–80), or `"collections"` (percent, clamp 20–80); app binding `ctrl+b` → `action_resize_mode`.

- [ ] **Step 1: Write the failing test** — create `tests/tui/test_resize.py`:

```python
from textual.widgets import Static

from posterm.tui.app import PostermApp
from posterm.tui.screens import ResizeScreen
from posterm.tui.widgets.collection_tree import CollectionTree
from posterm.tui.widgets.request_editor import RequestEditor


async def test_ctrl_b_toggles_resize_mode_and_topbar(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("ctrl+b")
        assert isinstance(app.screen, ResizeScreen)
        assert "RESIZE" in str(app.query_one("#topbar", Static).render())
        await pilot.press("escape")
        await pilot.pause()
        assert not isinstance(app.screen, ResizeScreen)
        assert "RESIZE" not in str(app.query_one("#topbar", Static).render())


async def test_ctrl_b_also_exits_resize_mode(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("ctrl+b", "ctrl+b")
        await pilot.pause()
        assert not isinstance(app.screen, ResizeScreen)


async def test_left_right_resize_sidebar(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        sidebar = app.query_one("#sidebar")
        assert sidebar.region.width == 34
        await pilot.press("ctrl+b", "right", "right")
        await pilot.pause()
        assert sidebar.region.width == 38
        await pilot.press("left")
        await pilot.pause()
        assert sidebar.region.width == 36


async def test_sidebar_width_clamped(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        sidebar = app.query_one("#sidebar")
        await pilot.press("ctrl+b", *(["left"] * 10))
        await pilot.pause()
        assert sidebar.region.width == 20
        await pilot.press(*(["right"] * 25))
        await pilot.pause()
        assert sidebar.region.width == 60


async def test_up_down_resize_editor_split(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        editor = app.query_one(RequestEditor)
        await pilot.press("ctrl+b", "down")
        await pilot.pause()
        assert str(editor.styles.height) == "55%"
        await pilot.press("up", "up")
        await pilot.pause()
        assert str(editor.styles.height) == "45%"


async def test_shift_arrows_resize_collections_split(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        tree = app.query_one(CollectionTree)
        await pilot.press("ctrl+b", "shift+down")
        await pilot.pause()
        assert str(tree.styles.height) == "65%"
        await pilot.press("shift+up", "shift+up")
        await pilot.pause()
        assert str(tree.styles.height) == "55%"


async def test_resize_mode_captures_arrows_from_focused_widgets(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        tree = app.query_one(CollectionTree)
        tree.focus()
        before = tree.cursor_line
        await pilot.press("ctrl+b", "down", "escape")
        await pilot.pause()
        assert tree.cursor_line == before  # the tree cursor did not move
        assert str(app.query_one(RequestEditor).styles.height) == "55%"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/tui/test_resize.py -v`
Expected: FAIL at import — `ImportError: cannot import name 'ResizeScreen'`.

- [ ] **Step 3: Add `ResizeScreen`** — append to `posterm/tui/screens.py`:

```python
class ResizeScreen(ModalScreen[None]):
    """Transparent overlay whose bindings capture arrows to resize the panels."""

    BINDINGS = [
        Binding("left", "resize('sidebar', -2)", "sidebar narrower", show=False),
        Binding("right", "resize('sidebar', 2)", "sidebar wider", show=False),
        Binding("up", "resize('editor', -5)", "editor shorter", show=False),
        Binding("down", "resize('editor', 5)", "editor taller", show=False),
        Binding("shift+up", "resize('collections', -5)", "collections shorter", show=False),
        Binding("shift+down", "resize('collections', 5)", "collections taller", show=False),
        Binding("escape", "done", "Done", show=False),
        Binding("ctrl+b", "done", "Done", show=False),
    ]

    def compose(self) -> ComposeResult:
        yield from ()  # no content: the layout stays visible beneath

    def action_resize(self, target: str, delta: int) -> None:
        self.app.adjust_panel(target, delta)

    def action_done(self) -> None:
        self.dismiss(None)
```

(`self.app.adjust_panel` is defined in Step 4; screens.py stays free of a PostermApp import to avoid a cycle — the attribute is resolved at runtime. Add `# type: ignore[attr-defined]` only if ruff/pyright complains.)

- [ ] **Step 4: Wire the app** — in `posterm/tui/app.py`:

Change the screens import to include the new screen:

```python
from posterm.tui.screens import ChoiceScreen, ConfirmScreen, ResizeScreen, TextPromptScreen
```

Add to the `CSS` string (anywhere at top level of the block):

```
    ResizeScreen { background: $background 0%; }
```

Add to `BINDINGS`:

```python
        Binding("ctrl+b", "resize_mode", "Resize"),
```

Add to `__init__` (after `self._load_errors = []`):

```python
        self._panel_sizes = {"sidebar": 34, "editor": 50, "collections": 60}
        self._resizing = False
```

Replace `_update_topbar` with:

```python
    def _update_topbar(self) -> None:
        env = self.current_env or "(none)"
        suffix = " — RESIZE: ←→ sidebar · ↑↓ editor · shift+↑↓ collections · esc done"
        self.query_one("#topbar", Static).update(
            f"posterm — env: {env}{suffix if self._resizing else ''}"
        )
```

Add these methods (near `action_switch_env` is a natural spot):

```python
    _PANEL_LIMITS = {"sidebar": (20, 60), "editor": (20, 80), "collections": (20, 80)}

    def adjust_panel(self, target: str, delta: int) -> None:
        lo, hi = self._PANEL_LIMITS[target]
        value = max(lo, min(hi, self._panel_sizes[target] + delta))
        self._panel_sizes[target] = value
        if target == "sidebar":
            self.query_one("#sidebar").styles.width = value
        elif target == "editor":
            self.query_one(RequestEditor).styles.height = f"{value}%"
        else:
            self.query_one(CollectionTree).styles.height = f"{value}%"

    def action_resize_mode(self) -> None:
        self._resizing = True
        self._update_topbar()

        def _done(_: None) -> None:
            self._resizing = False
            self._update_topbar()

        self.push_screen(ResizeScreen(), _done)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `uv run pytest tests/tui/test_resize.py -v`
Expected: 7 passed

Run: `uv run pytest`
Expected: entire suite passes.

- [ ] **Step 6: Update the README**

In `README.md`, add this row to the Keys table (before the `ctrl+q` row):

```markdown
| ctrl+b | Resize panels (then arrows; shift+↑/↓ for the sidebar split; esc when done) |
```

And add this line directly under the Keys table:

```markdown
Mouse-wheel scrolling requires terminal mouse support (in tmux: `set -g mouse on`).
```

- [ ] **Step 7: Lint and commit**

```bash
uv run ruff format . && uv run ruff check .
git add posterm/tui tests/tui/test_resize.py README.md
git commit -m "feat: ctrl+b resize mode for sidebar, editor, and collections panels

Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>"
```

---

## Spec Coverage Map

| Spec requirement | Task |
| --- | --- |
| Titled borders on Collections/History | 1 |
| Empty-collections placeholder | 1 |
| History ellipsis truncation | 1 |
| up/down row-to-row navigation, no wrap, follows focus | 2 |
| pageup/pagedown viewport scroll retained | 2 (untouched; existing behavior) |
| Mouse-wheel regression test | 2 |
| ctrl+b modal resize mode, topbar suffix | 3 |
| Sidebar 20–60 step 2; editor & collections 20–80% step 5 | 3 |
| README: ctrl+b key row + mouse-support note | 3 |
| Session-only sizes, no persistence | 3 (app attributes only) |
| No core/ changes | all |
