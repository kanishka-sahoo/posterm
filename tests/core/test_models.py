from posterm.core.models import KV, Collection, Folder, Request


def test_request_defaults():
    req = Request()
    assert req.method == "GET"
    assert req.url == ""
    assert req.params == []
    assert req.headers == []
    assert req.body.type == "none"
    assert req.auth is None
    assert req.timeout is None
    assert req.verify_tls is True


def test_kv_defaults():
    kv = KV("Accept", "application/json")
    assert kv.enabled is True


def test_collection_defaults():
    coll = Collection(name="api")
    assert coll.items == []
    assert coll.headers == []
    assert coll.auth is None
    assert coll.path is None


def test_folder_nesting():
    folder = Folder(name="users", items=[Request(name="list")])
    coll = Collection(name="api", items=[folder])
    assert isinstance(coll.items[0], Folder)
    assert coll.items[0].items[0].name == "list"


def test_distinct_default_instances():
    a, b = Request(), Request()
    assert a.params is not b.params
    assert a.body is not b.body
