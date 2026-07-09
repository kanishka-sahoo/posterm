from posterm.core.storage import load_environments


def test_load_environments_merges_secrets(workspace):
    (workspace / "environments.yaml").write_text(
        "dev:\n  base_url: https://dev.api\n  token: plain\nprod:\n  base_url: https://api\n"
    )
    (workspace / "secrets.yaml").write_text("dev:\n  token: sekrit\n")
    envs = load_environments(workspace)
    assert envs["dev"] == {"base_url": "https://dev.api", "token": "sekrit"}
    assert envs["prod"] == {"base_url": "https://api"}


def test_environment_only_in_secrets_is_included(workspace):
    (workspace / "secrets.yaml").write_text("local:\n  token: t\n")
    envs = load_environments(workspace)
    assert envs["local"] == {"token": "t"}


def test_fresh_workspace_has_no_environments(workspace):
    assert load_environments(workspace) == {}


def test_missing_files_yield_empty(tmp_path):
    assert load_environments(tmp_path) == {}


def test_values_coerced_to_str(workspace):
    (workspace / "environments.yaml").write_text("dev:\n  port: 8080\n")
    assert load_environments(workspace)["dev"] == {"port": "8080"}
