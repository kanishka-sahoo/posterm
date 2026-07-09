import httpx
from textual.widgets import Input, Static

from posterm.tui.app import PostermApp


async def test_switch_environment_and_send_resolves_vars(workspace):
    (workspace / "environments.yaml").write_text("dev:\n  base_url: https://dev.api.test\n")
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        return httpx.Response(200, json={})

    app = PostermApp(workspace=workspace, transport=httpx.MockTransport(handler))
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("ctrl+e")
        await pilot.pause()
        await pilot.press("enter")  # first option: "dev"
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert app.current_env == "dev"
        assert "dev" in str(app.query_one("#topbar", Static).render())
        app.query_one("#url", Input).value = "{{base_url}}/users"
        await pilot.press("ctrl+r")
        await app.workers.wait_for_complete()
        assert seen["url"] == "https://dev.api.test/users"


async def test_switch_back_to_none(workspace):
    (workspace / "environments.yaml").write_text("dev:\n  a: b\n")
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("ctrl+e")
        await pilot.pause()
        await pilot.press("enter")  # select "dev"
        await app.workers.wait_for_complete()
        await pilot.pause()
        await pilot.press("ctrl+e")
        await pilot.pause()
        await pilot.press("down", "enter")  # second option: "(none)"
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert app.current_env is None
        assert "(none)" in str(app.query_one("#topbar", Static).render())


async def test_no_environments_notifies(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        await pilot.press("ctrl+e")
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert app.current_env is None  # no crash, no modal stuck open
        assert app.screen is app.screen_stack[0]
