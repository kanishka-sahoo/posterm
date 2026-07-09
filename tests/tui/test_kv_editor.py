from textual.app import App
from textual.widgets import Input, Static

from posterm.core.models import KV
from posterm.tui.app import PostermApp
from posterm.tui.widgets.kv_editor import KVEditor, KVRow


class KVHarness(App):
    def compose(self):
        yield KVEditor()


async def test_app_boots(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)):
        assert app.query_one("#topbar", Static)


async def test_kv_editor_starts_with_one_empty_row():
    app = KVHarness()
    async with app.run_test():
        editor = app.query_one(KVEditor)
        assert len(list(editor.query(KVRow))) == 1
        assert editor.rows() == []


async def test_kv_editor_auto_adds_trailing_row():
    app = KVHarness()
    async with app.run_test() as pilot:
        editor = app.query_one(KVEditor)
        editor.query(Input).first().value = "Accept"
        await pilot.pause()
        assert len(list(editor.query(KVRow))) == 2
        assert editor.rows() == [KV(key="Accept", value="", enabled=True)]


async def test_kv_editor_load_rows():
    app = KVHarness()
    async with app.run_test() as pilot:
        editor = app.query_one(KVEditor)
        await editor.load([KV("A", "1"), KV("B", "2", enabled=False)])
        await pilot.pause()
        assert len(list(editor.query(KVRow))) == 3  # 2 loaded + trailing empty
        assert editor.rows() == [KV("A", "1"), KV("B", "2", enabled=False)]
