# posterm v1 — Design

Date: 2026-07-08
Status: Approved

## Product summary

posterm is a full-screen terminal API client built with Python and Textual. It
provides the Postman core loop: build a request (method, URL, query params,
headers, body, auth), send it, inspect the response, organize requests into
collections, and review history. It installs via `pipx install posterm` or
`uv tool install posterm` and runs as `posterm`.

## Scope

### In v1

- All HTTP verbs (GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS; arbitrary
  methods accepted).
- Headers and query params edited as key-value tables (per-row enable/disable).
- Body types: JSON (syntax highlighting, format-on-demand, validation warning
  before send, auto `Content-Type: application/json`), raw text with
  user-set Content-Type, and form URL-encoded key-value pairs.
- Collections with nested folders; collection-level default auth and headers
  that requests inherit and can override.
- Environments (e.g. dev/staging/prod) with `{{variable}}` substitution in
  URL, query params, headers, and body.
- Auth helpers per request or collection: Bearer token, Basic, API key (in a
  header or query param). Helpers compile to headers/params at send time.
- Request/response history with restore-to-editor and re-run.
- Response viewer: pretty-printed highlighted body, headers tab,
  status/elapsed/size line, save body to file, incremental find-in-response,
  copy request as curl to clipboard.

### Deferred (not v1)

- Postman collection import/export.
- Pre-request scripts and test assertions.
- Multipart/form-data and file uploads.
- jq-style response filtering.
- OAuth2 flows.
- `$EDITOR` integration — all editing is in-TUI (explicit product decision).
- A non-interactive scripting CLI (the core/TUI split keeps this possible
  later without rework).

## Architecture

Two layers with a strict boundary:

```
posterm/
  core/            # no Textual imports; unit-testable pure logic
    models.py      # Request, Collection, Folder, Environment, HistoryEntry
    http.py        # send() via httpx; captures status/headers/body/elapsed/size
    storage.py     # YAML load/save, workspace discovery
    history.py     # SQLite history store
    variables.py   # {{var}} and ${ENV_VAR} resolution
    curlgen.py     # request -> curl command string
  tui/             # presentation only
    app.py         # Textual App, keybindings, command palette
    screens/
    widgets/       # CollectionTree, KeyValueTable, BodyEditor,
                   # ResponseViewer, HistoryPanel, EnvironmentSwitcher
  __main__.py      # entry point, --dir flag
```

- Models are plain dataclasses; core functions take and return them.
- The TUI never touches YAML/SQLite/httpx directly — it calls core.
- Requests are sent from a Textual worker so the UI never blocks; in-flight
  requests are cancellable.

## Data and storage

### Workspace discovery

Resolution order:

1. `--dir <path>` flag.
2. `./.posterm/` in the current directory, if present.
3. Global fallback: `~/.config/posterm/` (created on first run).

### Collections

One YAML file per collection in `<workspace>/collections/`. Hand-editable and
git-friendly. Shape:

```yaml
# collections/my-api.yaml
name: my-api
auth: {type: bearer, token: "{{token}}"}   # optional, inherited by requests
headers: {Accept: application/json}         # optional, inherited
requests:
  - name: List users
    method: GET
    url: "{{base_url}}/users"
    params: {page: "1"}
  - folder: Users
    requests:
      - name: Create user
        method: POST
        url: "{{base_url}}/users"
        headers: {Content-Type: application/json}
        body:
          type: json
          content: |
            {"name": "kanishka"}
```

### Environments and secrets

- `<workspace>/environments.yaml` (committed): named environments mapping
  variable -> value. Values may reference shell env vars as `${VAR_NAME}`.
- `<workspace>/secrets.yaml` (gitignored; posterm appends it to `.gitignore`
  when creating it): per-environment overrides for any variable.
- Resolution order for `{{var}}`: secrets.yaml value → environments.yaml
  value (with `${ENV_VAR}` expanded from the shell environment) → error.
- Sending with an unresolved `{{var}}` is blocked with a clear message naming
  the variable.

### History

- Global SQLite DB at `~/.local/share/posterm/history.db` (XDG data dir).
- Each entry: timestamp, workspace path, resolved request (method, URL,
  headers, body), response status, response headers, response body (capped at
  1 MB — larger bodies truncated and flagged), elapsed ms, size.
- The TUI shows history for the current workspace only.
- Entries can be restored into the request editor and re-run.

## HTTP behavior

- Engine: httpx.
- Defaults: 30 s timeout (overridable per request), follow redirects, TLS
  verification on (per-request off switch), no automatic retries.
- Auth helpers reduce to headers/params before send; there is no separate
  auth wire logic.

## Error handling

- Network failures (DNS, connection refused, timeout, TLS errors) render as a
  structured error panel in the response area — never a crash, never a blank
  pane.
- Malformed workspace YAML reports filename and line number and leaves the
  app usable (the broken collection is shown as load-failed, not fatal).
- Invalid JSON in a JSON-mode body prompts confirm-before-send.
- History DB errors degrade gracefully: the history pane shows the error;
  sending requests keeps working.

## Testing

- Core: pytest unit tests, no real network — httpx `MockTransport` for
  http.py; tmp dirs for storage/history. Coverage targets: variable
  resolution (including secrets/env-var precedence and unresolved-var
  blocking), YAML round-tripping, auth compilation, curl generation, history
  CRUD and body capping, workspace discovery order.
- TUI: Textual `Pilot` smoke tests for the main flows — edit → send →
  response rendered; save request to collection; switch environment; restore
  from history.
- Development follows TDD (superpowers workflow).

## Tooling

- Python 3.11+.
- `uv` for project/dependency management; `pyproject.toml` with a `posterm`
  console script.
- Dependencies kept minimal: textual, httpx, pyyaml.
- ruff (lint + format), pytest.

## Decision log

| Decision | Choice |
|---|---|
| Interaction model | Full-screen TUI (CLI possible later via core split) |
| Language/framework | Python + Textual |
| v1 extras | Environments/variables, auth helpers |
| Collection storage | YAML, one file per collection |
| Workspace location | Project-local `.posterm/` with global fallback |
| History storage | Global SQLite, workspace-tagged |
| Body types | JSON, raw text, form URL-encoded (multipart deferred) |
| Response UX | Save to file, find-in-response, copy-as-curl (jq deferred) |
| Secrets | `${ENV_VAR}` refs + gitignored secrets.yaml overrides |
| Editing | In-TUI only (no $EDITOR escape hatch) |
| Architecture | Layered core + TUI |
