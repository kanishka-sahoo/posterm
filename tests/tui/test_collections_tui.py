from textual.widgets import Input

from posterm.core.models import Collection, Request
from posterm.core.storage import load_collections, save_collection
from posterm.tui.app import PostermApp
from posterm.tui.widgets.collection_tree import CollectionTree


async def test_selecting_request_loads_editor(workspace):
    coll = Collection(
        name="my-api", items=[Request(name="List", method="GET", url="https://a/users")]
    )
    save_collection(coll, workspace)
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        tree = app.query_one(CollectionTree)
        tree.focus()
        await pilot.press("down", "down", "enter")  # root -> collection -> request
        await pilot.pause()
        assert app.query_one("#url", Input).value == "https://a/users"
        assert app._source is not None
        assert app._source[0].name == "my-api"


async def test_load_error_shown_in_tree(workspace):
    (workspace / "collections" / "bad.yaml").write_text("name: [unclosed\n")
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)):
        tree = app.query_one(CollectionTree)
        labels = [str(node.label) for node in tree.root.children]
        assert any("bad.yaml" in label for label in labels)


async def test_save_new_request_creates_collection(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/ping"
        await pilot.press("ctrl+s")
        await pilot.pause()
        await pilot.press("enter")  # ChoiceScreen: only option is "(new collection)"
        await pilot.pause()
        await pilot.press(*"smoke")
        await pilot.press("enter")  # collection name
        await pilot.pause()
        await pilot.press(*"ping")
        await pilot.press("enter")  # request name
        await app.workers.wait_for_complete()
        await pilot.pause()
        collections, errors = load_collections(workspace)
        assert errors == []
        [coll] = collections
        assert coll.name == "smoke"
        assert coll.items[0].name == "ping"
        assert coll.items[0].url == "https://api.test/ping"


async def test_error_leaf_survives_save(workspace):
    (workspace / "collections" / "bad.yaml").write_text("name: [unclosed\n")
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/ping"
        await pilot.press("ctrl+s")
        await pilot.pause()
        await pilot.press("enter")  # ChoiceScreen: only option is "(new collection)"
        await pilot.pause()
        await pilot.press(*"smoke")
        await pilot.press("enter")  # collection name
        await pilot.pause()
        await pilot.press(*"ping")
        await pilot.press("enter")  # request name
        await app.workers.wait_for_complete()
        await pilot.pause()
        tree = app.query_one(CollectionTree)
        labels = [str(node.label) for node in tree.root.children]
        assert any("bad.yaml" in label for label in labels)


async def test_cancelled_save_leaves_no_ghost_collection(workspace):
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        app.query_one("#url", Input).value = "https://api.test/ping"
        await pilot.press("ctrl+s")
        await pilot.pause()
        await pilot.press("enter")  # ChoiceScreen: only option is "(new collection)"
        await pilot.pause()
        await pilot.press(*"smoke")
        await pilot.press("enter")  # collection name
        await pilot.pause()
        await pilot.press("escape")  # cancel the "Request name:" prompt
        await app.workers.wait_for_complete()
        await pilot.pause()
        assert app.collections == []
        assert list((workspace / "collections").glob("*.yaml")) == []


async def test_save_existing_request_updates_in_place(workspace):
    coll = Collection(name="api", items=[Request(name="ping", method="GET", url="https://old")])
    save_collection(coll, workspace)
    app = PostermApp(workspace=workspace)
    async with app.run_test(size=(120, 40)) as pilot:
        tree = app.query_one(CollectionTree)
        tree.focus()
        await pilot.press("down", "down", "enter")
        await pilot.pause()
        app.query_one("#url", Input).value = "https://new"
        await pilot.press("ctrl+s")
        await app.workers.wait_for_complete()
        await pilot.pause()
        collections, _ = load_collections(workspace)
        assert collections[0].items[0].url == "https://new"
        assert collections[0].items[0].name == "ping"  # name preserved
