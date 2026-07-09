import pytest

from posterm.core.variables import UnresolvedVariableError, merge_variables, resolve


def test_resolve_plain_text_passthrough():
    assert resolve("no vars here", {}) == "no vars here"


def test_resolve_substitutes_variables():
    variables = {"base_url": "https://api.test", "id": "42"}
    assert resolve("{{base_url}}/users/{{id}}", variables) == "https://api.test/users/42"


def test_resolve_missing_variable_raises_with_names():
    with pytest.raises(UnresolvedVariableError) as exc:
        resolve("{{a}} and {{b}} and {{b}}", {"a": "x"})
    assert exc.value.names == ["{{b}}"]
    assert "{{b}}" in str(exc.value)


def test_resolve_expands_shell_env_vars(monkeypatch):
    monkeypatch.setenv("MY_TOKEN", "sekrit")
    assert resolve("Bearer ${MY_TOKEN}", {}) == "Bearer sekrit"


def test_resolve_env_var_inside_variable_value(monkeypatch):
    monkeypatch.setenv("DEV_TOKEN", "abc")
    assert resolve("{{token}}", {"token": "${DEV_TOKEN}"}) == "abc"


def test_resolve_missing_env_var_raises(monkeypatch):
    monkeypatch.delenv("NOPE", raising=False)
    with pytest.raises(UnresolvedVariableError) as exc:
        resolve("${NOPE}", {})
    assert exc.value.names == ["${NOPE}"]


def test_merge_variables_secrets_override():
    merged = merge_variables({"token": "plain", "url": "u"}, {"token": "secret"})
    assert merged == {"token": "secret", "url": "u"}
