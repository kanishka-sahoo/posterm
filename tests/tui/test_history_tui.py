import httpx
from textual.widgets import Input

from posterm.core.history import HistoryStore
from posterm.tui.app import PostermApp
from posterm.tui.widgets.history_panel import HistoryItem, HistoryPanel


def json_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    return httpx.MockTransport(handler)


async def test_send_records_history_and_panel_updates(workspace, tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    app = PostermApp(workspace=workspace, history=store, transport=json_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/things"
        await pilot.press("ctrl+r")
        await app.workers.wait_for_complete()
        await pilot.pause()
        items = list(app.query(HistoryItem))
        assert len(items) == 1
        assert items[0].entry.url == "https://api.test/things"
        assert items[0].entry.status == 200
        [stored] = store.list(str(workspace))
        assert stored.method == "GET"


async def test_restore_from_history(workspace, tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    app = PostermApp(workspace=workspace, history=store, transport=json_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/original"
        await pilot.press("ctrl+r")
        await app.workers.wait_for_complete()
        await pilot.pause()
        app.query_one("#url", Input).value = "https://api.test/changed"
        panel = app.query_one(HistoryPanel)
        panel.focus()
        await pilot.press("enter")
        await pilot.pause()
        assert app.query_one("#url", Input).value == "https://api.test/original"
        assert app._source is None


async def test_no_history_store_still_sends(workspace):
    app = PostermApp(workspace=workspace, history=None, transport=json_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/x"
        await pilot.press("ctrl+r")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert len(list(app.query(HistoryItem))) == 0
