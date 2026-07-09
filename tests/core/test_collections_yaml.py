import yaml

from posterm.core.models import KV, Auth, Body, Collection, Folder, Request
from posterm.core.storage import load_collections, save_collection


def make_collection() -> Collection:
    return Collection(
        name="my-api",
        auth=Auth(type="bearer", token="{{token}}"),
        headers=[KV("Accept", "application/json")],
        items=[
            Request(
                name="List users",
                method="GET",
                url="{{base_url}}/users",
                params=[KV("page", "1")],
            ),
            Folder(
                name="Users",
                items=[
                    Request(
                        name="Create user",
                        method="POST",
                        url="{{base_url}}/users",
                        headers=[KV("Content-Type", "application/json")],
                        body=Body(type="json", content='{"name": "kanishka"}'),
                    )
                ],
            ),
        ],
    )


def test_collection_round_trip(workspace):
    save_collection(make_collection(), workspace)
    loaded, errors = load_collections(workspace)
    assert errors == []
    [got] = loaded
    assert got.name == "my-api"
    assert got.auth == Auth(type="bearer", token="{{token}}")
    assert got.headers == [KV("Accept", "application/json")]
    assert got.items[0] == make_collection().items[0]
    folder = got.items[1]
    assert isinstance(folder, Folder)
    assert folder.name == "Users"
    assert folder.items[0].body == Body(type="json", content='{"name": "kanishka"}')
    assert got.path == workspace / "collections" / "my-api.yaml"


def test_save_sets_and_reuses_path(workspace):
    coll = Collection(name="My API!!")
    path = save_collection(coll, workspace)
    assert path.name == "my-api.yaml"
    assert coll.path == path
    save_collection(coll, workspace)  # second save reuses the same file
    assert len(list((workspace / "collections").glob("*.yaml"))) == 1


def test_slug_collision_gets_distinct_files(workspace):
    save_collection(Collection(name="My API"), workspace)
    save_collection(Collection(name="my api"), workspace)
    files = sorted(p.name for p in (workspace / "collections").glob("*.yaml"))
    assert len(files) == 2
    loaded, errors = load_collections(workspace)
    assert errors == []
    assert sorted(c.name for c in loaded) == ["My API", "my api"]


def test_saved_yaml_uses_spec_shape(workspace):
    save_collection(make_collection(), workspace)
    data = yaml.safe_load((workspace / "collections" / "my-api.yaml").read_text())
    assert data["requests"][0]["params"] == {"page": "1"}
    assert data["requests"][1]["folder"] == "Users"
    assert data["requests"][1]["requests"][0]["method"] == "POST"


def test_disabled_rows_dropped_on_save(workspace):
    coll = Collection(
        name="c",
        items=[Request(name="r", url="u", headers=[KV("A", "1"), KV("B", "2", enabled=False)])],
    )
    save_collection(coll, workspace)
    loaded, _ = load_collections(workspace)
    assert loaded[0].items[0].headers == [KV("A", "1")]


def test_malformed_yaml_reported_not_fatal(workspace):
    coll_dir = workspace / "collections"
    (coll_dir / "bad.yaml").write_text("name: [unclosed\n")
    (coll_dir / "good.yaml").write_text("name: good\nrequests: []\n")
    collections, errors = load_collections(workspace)
    assert [c.name for c in collections] == ["good"]
    assert len(errors) == 1
    assert "bad.yaml" in errors[0].message
    assert "line" in errors[0].message
