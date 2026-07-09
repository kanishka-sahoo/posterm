from posterm.core.storage import GLOBAL_WORKSPACE, discover_workspace, init_workspace


def test_discover_prefers_cli_dir(tmp_path):
    assert discover_workspace(cli_dir=tmp_path / "w", cwd=tmp_path) == tmp_path / "w"


def test_discover_uses_local_posterm_dir(tmp_path):
    local = tmp_path / ".posterm"
    local.mkdir()
    assert discover_workspace(cwd=tmp_path) == local


def test_discover_falls_back_to_global(tmp_path):
    assert discover_workspace(cwd=tmp_path) == GLOBAL_WORKSPACE


def test_init_workspace_creates_layout(tmp_path):
    ws = tmp_path / ".posterm"
    init_workspace(ws)
    assert (ws / "collections").is_dir()
    assert (ws / "environments.yaml").exists()
    assert (ws / "secrets.yaml").exists()


def test_init_workspace_gitignores_secrets_in_git_repo(tmp_path):
    (tmp_path / ".git").mkdir()
    init_workspace(tmp_path / ".posterm")
    assert ".posterm/secrets.yaml" in (tmp_path / ".gitignore").read_text().splitlines()


def test_init_workspace_no_gitignore_outside_git_repo(tmp_path):
    init_workspace(tmp_path / ".posterm")
    assert not (tmp_path / ".gitignore").exists()


def test_init_workspace_gitignore_without_trailing_newline(tmp_path):
    (tmp_path / ".git").mkdir()
    (tmp_path / ".gitignore").write_text("node_modules\n*.log")
    init_workspace(tmp_path / ".posterm")
    lines = (tmp_path / ".gitignore").read_text().splitlines()
    assert lines == ["node_modules", "*.log", ".posterm/secrets.yaml"]


def test_init_workspace_idempotent(tmp_path):
    (tmp_path / ".git").mkdir()
    init_workspace(tmp_path / ".posterm")
    (tmp_path / ".posterm" / "environments.yaml").write_text("dev: {}\n")
    init_workspace(tmp_path / ".posterm")
    assert (tmp_path / ".posterm" / "environments.yaml").read_text() == "dev: {}\n"
    lines = (tmp_path / ".gitignore").read_text().splitlines()
    assert lines.count(".posterm/secrets.yaml") == 1
