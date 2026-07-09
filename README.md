# posterm

A terminal-based API client — the Postman core loop in your terminal.

## Install

    uv tool install posterm    # or: pipx install posterm

## Run

    posterm                    # uses ./.posterm if present, else ~/.config/posterm
    posterm --dir path/to/ws   # explicit workspace

## Keys

| Key | Action |
| --- | --- |
| ctrl+r | Send request |
| ctrl+s | Save request to a collection |
| ctrl+e | Switch environment |
| ctrl+u | Copy request as curl |
| ctrl+o | Save response body to file |
| ctrl+f | Find in response |
| escape | Cancel in-flight request |
| ctrl+q | Quit |

## Workspace layout

    .posterm/
      collections/*.yaml   # one YAML file per collection (commit these)
      environments.yaml    # {{variable}} values per environment (commit this)
      secrets.yaml         # per-env overrides (auto-gitignored — do not commit)

Environment values may reference shell env vars as `${VAR_NAME}`.
History lives in `~/.local/share/posterm/history.db`, tagged per workspace.
