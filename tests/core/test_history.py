from posterm.core.history import BODY_CAP, HistoryEntry, HistoryStore


def _entry(workspace="/w", url="https://u", response_body=b"{}"):
    return HistoryEntry(
        workspace=workspace,
        method="GET",
        url=url,
        request_headers=[("A", "1")],
        request_body="req-body",
        status=200,
        response_headers=[("B", "2")],
        response_body=response_body,
        elapsed_ms=1.5,
        size=len(response_body),
    )


def test_add_and_list_filters_by_workspace(tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    entry_id = store.add(_entry(workspace="/a", url="https://one"))
    store.add(_entry(workspace="/b", url="https://two"))
    entries = store.list("/a")
    assert [e.url for e in entries] == ["https://one"]
    assert entries[0].id == entry_id
    assert entries[0].timestamp  # auto-filled ISO timestamp
    store.close()


def test_round_trip_preserves_fields(tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    store.add(_entry())
    [got] = store.list("/w")
    assert got.request_headers == [("A", "1")]
    assert got.response_headers == [("B", "2")]
    assert got.request_body == "req-body"
    assert got.response_body == b"{}"
    assert got.status == 200
    assert got.elapsed_ms == 1.5
    assert got.truncated is False
    store.close()


def test_list_newest_first_and_limit(tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    for i in range(5):
        store.add(_entry(url=f"https://u/{i}"))
    entries = store.list("/w", limit=3)
    assert [e.url for e in entries] == ["https://u/4", "https://u/3", "https://u/2"]
    store.close()


def test_body_capped_and_flagged(tmp_path):
    store = HistoryStore(tmp_path / "h.db")
    store.add(_entry(response_body=b"x" * (BODY_CAP + 5)))
    [got] = store.list("/w")
    assert len(got.response_body) == BODY_CAP
    assert got.truncated is True
    store.close()


def test_creates_parent_dirs(tmp_path):
    store = HistoryStore(tmp_path / "deep" / "nested" / "h.db")
    store.add(_entry())
    assert len(store.list("/w")) == 1
    store.close()
