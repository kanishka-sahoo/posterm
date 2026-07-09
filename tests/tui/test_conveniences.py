import httpx
from textual.widgets import Input, TextArea

from posterm.tui.app import PostermApp
from posterm.tui.widgets.response_viewer import ResponseViewer


def json_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True, "items": [1, 2]})

    return httpx.MockTransport(handler)


async def _send(app, pilot, url="https://api.test/things"):
    app.query_one("#url", Input).value = url
    await pilot.press("ctrl+r")
    await app.workers.wait_for_complete()
    await pilot.pause()


async def test_copy_as_curl(workspace):
    app = PostermApp(workspace=workspace, transport=json_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/things"
        await pilot.press("ctrl+u")
        await pilot.pause()
        assert app.clipboard.startswith("curl -X GET ")
        assert "https://api.test/things" in app.clipboard


async def test_copy_as_curl_unresolved_var_notifies(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "{{missing}}/x"
        await pilot.press("ctrl+u")
        await pilot.pause()
        assert app.clipboard == ""  # nothing copied, app still alive


async def test_save_body_to_file(workspace, tmp_path):
    app = PostermApp(workspace=workspace, transport=json_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        await _send(app, pilot)
        target = tmp_path / "out.json"
        await pilot.press("ctrl+o")
        await pilot.pause()
        await pilot.press(*str(target))
        await pilot.press("enter")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert target.read_bytes() == app.query_one(ResponseViewer).raw_body
        assert b'"ok"' in target.read_bytes()


async def test_find_in_response(workspace):
    app = PostermApp(workspace=workspace, transport=json_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        await _send(app, pilot)
        await pilot.press("ctrl+f")
        await pilot.pause()
        search = app.query_one("#response-search", Input)
        assert not search.has_class("hidden")
        assert search.has_focus
        await pilot.press(*"items")
        await pilot.press("enter")
        await pilot.pause()
        body = app.query_one("#response-body", TextArea)
        assert body.selected_text == "items"
