from textual.widgets import Input, Select, TextArea

from posterm.core.models import KV, Auth, Body, Request
from posterm.tui.app import PostermApp
from posterm.tui.widgets.request_editor import RequestEditor


async def test_editor_defaults(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)):
        editor = app.query_one(RequestEditor)
        request = editor.get_request()
        assert request.method == "GET"
        assert request.url == ""
        assert request.body.type == "none"
        assert request.auth is None  # "inherit"


async def test_editor_round_trip(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        editor = app.query_one(RequestEditor)
        original = Request(
            method="POST",
            url="https://api.test/users",
            params=[KV("page", "1")],
            headers=[KV("X-A", "b")],
            body=Body(type="json", content='{"a": 1}'),
            auth=Auth(type="bearer", token="tok"),
            timeout=5.0,
            verify_tls=False,
        )
        await editor.load_request(original)
        await pilot.pause()
        got = editor.get_request()
        assert got.method == "POST"
        assert got.url == original.url
        assert got.params == original.params
        assert got.headers == original.headers
        assert got.body.type == "json"
        assert got.body.content == '{"a": 1}'
        assert got.auth == original.auth
        assert got.timeout == 5.0
        assert got.verify_tls is False


async def test_body_type_select_toggles_visibility(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        assert app.query_one("#body-text", TextArea).has_class("hidden")
        app.query_one("#body-type", Select).value = "json"
        await pilot.pause()
        assert not app.query_one("#body-text", TextArea).has_class("hidden")
        app.query_one("#body-type", Select).value = "form"
        await pilot.pause()
        assert app.query_one("#body-text", TextArea).has_class("hidden")
        assert not app.query_one("#form-editor").has_class("hidden")


async def test_auth_type_select_toggles_fields(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        assert app.query_one("#auth-token", Input).has_class("hidden")
        app.query_one("#auth-type", Select).value = "bearer"
        await pilot.pause()
        assert not app.query_one("#auth-token", Input).has_class("hidden")
        assert app.query_one("#auth-username", Input).has_class("hidden")
