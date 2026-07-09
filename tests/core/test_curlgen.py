from posterm.core.curlgen import to_curl
from posterm.core.http import PreparedRequest


def test_to_curl_full_request():
    prepared = PreparedRequest(
        method="POST",
        url="https://api.test/users",
        params=[("page", "1")],
        headers=[("Content-Type", "application/json")],
        body=b'{"a": 1}',
    )
    cmd = to_curl(prepared)
    assert cmd.startswith("curl -X POST ")
    assert "'https://api.test/users?page=1'" in cmd
    assert "-H 'Content-Type: application/json'" in cmd
    assert "--data-raw '{\"a\": 1}'" in cmd


def test_to_curl_minimal_get():
    assert to_curl(PreparedRequest(method="GET", url="https://x")) == "curl -X GET https://x"


def test_to_curl_insecure_flag():
    prepared = PreparedRequest(method="GET", url="https://x", verify_tls=False)
    assert to_curl(prepared).endswith(" -k")
