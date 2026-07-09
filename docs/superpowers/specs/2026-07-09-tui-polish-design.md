# posterm TUI polish — sidebar framing, KV navigation, panel resizing

Date: 2026-07-09
Status: Approved

## Problem

Three usability gaps reported after first real use of the v1 TUI:

1. The left sidebar has no visual structure. `CollectionTree` (empty on a fresh
   workspace) silently occupies the top 60%, and history rows render as bare
   text with no title or border — they appear to float in a void. Long history
   URLs hard-clip at the sidebar edge.
2. The key-value lists (params, headers, form fields) feel unscrollable.
   Up/down arrows scroll the viewport under a fixed focused input instead of
   moving between rows; there is no row-to-row keyboard navigation; when
   content fits, arrows appear to do nothing.
3. Panel sizes are hardcoded CSS (`#sidebar { width: 34 }`,
   `RequestEditor { height: 50% }`, `CollectionTree { height: 60% }`) with no
   way to adjust them at runtime.

## Design

### 1. Sidebar framing

- `CollectionTree` gets a border with title `Collections`; `HistoryPanel`
  gets a border with title `History` (Textual `border` + `border_title`).
- When the collections tree is empty (no collections and no load errors), it
  shows a single placeholder leaf: `no collections yet — ctrl+s saves a
  request`. The placeholder carries no data and does nothing when selected.
- History row labels truncate with an ellipsis instead of hard-clipping
  (Textual `text-overflow: ellipsis` on the history item labels).

### 2. KV list navigation and scrolling

- Within a `KVEditor`, `up`/`down` move focus to the widget in the same
  column (checkbox, key, or value) in the previous/next row. Focus movement
  auto-scrolls the list to keep the focused row visible. At the first/last
  row the key is a no-op (no wrap-around).
- The existing viewport scrolling stays: `pageup`/`pagedown` bubble from the
  focused input to the `VerticalScroll` container (already works today).
- Mouse-wheel routing is covered by a regression test that posts scroll
  events; if the wheel does nothing in a real terminal despite this, it is a
  terminal/tmux mouse-mode issue — README gets a one-line note.

### 3. Panel resizing — resize mode

Alt+arrow combos are not viable: this Textual version decodes terminal
alt+arrow sequences (`ESC [1;3X`) as Escape followed by a plain arrow, so an
`alt+left` binding never fires in a real terminal. Instead, a modal resize
mode (chosen over direct ctrl-combos):

- `ctrl+b` toggles resize mode (`ctrl+b` is unbound in Input, TextArea, and
  the app). Entering pushes a transparent `ResizeScreen(ModalScreen)` whose
  bindings capture the keys below with zero conflicts; `escape` or `ctrl+b`
  dismisses it.
- While active, the topbar shows a `— RESIZE` suffix.

| Key (in resize mode) | Action | Step | Clamp |
| --- | --- | --- | --- |
| left / right | sidebar narrower / wider | 2 cols | 20–60 cols |
| up / down | request editor shorter / taller | 5% | 20–80% |
| shift+up / shift+down | collections section shorter / taller | 5% | 20–80% |

- Sizes live as app attributes (`_sidebar_width = 34`, `_editor_pct = 50`,
  `_collections_pct = 60`, matching the CSS defaults) and are applied by
  mutating widget `styles`; the underlying screen re-lays-out live beneath
  the transparent modal. Session-only; no persistence.
- README documents `ctrl+b` in the key table.

## Non-goals

- Persisting layout sizes across launches.
- Mouse-drag divider resizing.
- Any change to core/ — this is TUI-only work.

## Testing

Textual pilot tests, TDD:

- Sidebar: borders and titles present; placeholder shown on empty workspace
  and absent once a collection exists.
- KV navigation: `down` from a key input focuses the key input of the next
  row; `up` reverses it; no wrap at the edges; focused row stays visible
  (scroll offset changes when moving below the fold).
- Wheel: posting a `MouseScrollDown` event over the KV editor changes its
  scroll offset when content overflows.
- Resizing: `ctrl+b` enters and leaves the mode (topbar suffix appears and
  disappears); each arrow binding changes the target widget's size in the
  expected direction and respects its clamp; keys are captured by the mode
  (an arrow press in resize mode does not scroll or move focus beneath it).
