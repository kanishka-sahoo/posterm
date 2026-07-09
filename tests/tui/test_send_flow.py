import httpx
from textual.widgets import Input, Select, TextArea

from posterm.tui.app import PostermApp


def json_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True}, headers={"X-Extra": "y"})

    return httpx.MockTransport(handler)


def error_transport():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    return httpx.MockTransport(handler)


async def _send(app, pilot):
    await pilot.press("ctrl+r")
    await app.workers.wait_for_complete()
    await pilot.pause()


async def test_send_renders_pretty_response(workspace):
    app = PostermApp(workspace=workspace, transport=json_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/things"
        await _send(app, pilot)
        body_text = app.query_one("#response-body", TextArea).text
        assert '"ok": true' in body_text  # pretty-printed (indented) JSON
        status = str(app.query_one("#response-status").render())
        assert "200" in status
        headers_tab = str(app.query_one("#response-headers").render())
        assert "x-extra" in headers_tab.lower()


async def test_transport_error_shows_error_panel(workspace):
    app = PostermApp(workspace=workspace, transport=error_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/x"
        await _send(app, pilot)
        assert "ConnectError" in app.query_one("#response-body", TextArea).text


async def test_unresolved_variable_shows_error(workspace):
    app = PostermApp(workspace=workspace, transport=json_transport())
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "{{base}}/x"
        await _send(app, pilot)
        assert "{{base}}" in app.query_one("#response-body", TextArea).text


async def test_invalid_json_body_prompts_confirm(workspace):
    sent = []

    def handler(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200)

    app = PostermApp(workspace=workspace, transport=httpx.MockTransport(handler))
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/x"
        app.query_one("#body-type", Select).value = "json"
        await pilot.pause()
        app.query_one("#body-text", TextArea).load_text("{not json")
        await pilot.press("ctrl+r")
        await pilot.pause()
        from posterm.tui.screens import ConfirmScreen

        assert isinstance(app.screen, ConfirmScreen)
        await pilot.press("escape")  # decline -> nothing sent
        await app.workers.wait_for_complete()
        assert sent == []
