# ModernDisplay — Modern-style display layer (pieces (d), (a), (c), (b) + UI/UX tranche A)

A Python workbench + preference pack. **Gui-layer only.** It changes what
you see and how the mouse behaves — navigation, selection, theme, overlay
panels. It does not change modelling, the kernel, or any App code.
Workbench version 0.4.0 (2026-12-02): the v0.3.0 layer plus the UI/UX
tranche-A Python pieces — in-session ribbon apply (A0a), persisted-toggle
repair (A0b), status-bar selection info (A1), stock-independent command
palette on Ctrl+K (A2.1), automated SearchBar cache warming (A2.2),
selection-behaviour contract (A5a), and the task strip (A4).

## Settings, keys, and first run (R-13)

- **One Settings home:** the **Settings** button at the right end of
  the strip's tool row (also **Modern Display → Modern Display
  settings**) holds every Modern Display switch, grouped: automatic
  behaviour (drag-face editing, delete protection, double-click edit,
  selection switching, the selection readout), keys (S quick bar and
  D confirm check are separate switches), tools, assembly, and the
  first-run welcome. Turning a switch off restores the earlier
  behaviour exactly.
- **Keys:** **S** opens a quick bar of your tools at the cursor;
  **D** while a panel is open or a sketch is in edit raises the
  ✓ confirm check at the cursor (click ✓ to confirm);
  **Ctrl+K** opens the command palette (type to search every tool;
  before you type it shows your S-key starter tools). The full key
  map is in **Modern Display → Key map and setup summary**, also
  one click from Settings.
- **First run:** a one-time welcome banner in the strip teaches
  S / D / Ctrl+K and where Settings lives. Dismiss it with **Got
  it** and it never shows again; the **First-run welcome** switch
  in Settings turns it off before it ever appears.
- **Assumption log (R-14):** choices a guided panel makes for you
  — the automatic operation (Join / Cut / New Body), tangent-chain
  expansion, a whole-sketch profile, a linked-sketch offer, symmetric
  pattern copies — are listed in the panel's **Assumptions** section
  in plain words, each with **Undo** (revert that choice only) and
  **No+** (revert it and do not do it again in this panel; the
  suppression lifts when the panel closes, and **Allow again**
  lifts it sooner). The **Assumption log in guided panels** switch
  in Settings (automatic behaviour group, on by default) turns the
  log off: the same choices are then made silently, exactly as
  before. The sketch assumption log is separate and unchanged.
- **Transaction safety (R-15):** a macro replay is atomic — every
  action runs in one transaction, the Body Tip is set explicitly
  after each solid feature (patterns included), a failure rolls the
  whole replay back so a retry cannot collide with half-applied
  names, and one Undo removes a successful replay. Form actions
  (create, subdivide, push/pull) are likewise one undo step each,
  with a failed action leaving nothing behind. Return watchers,
  sketch sessions, the timeline poll and the delete guard all key
  on the live document, so closing a document and opening another
  under the same name never retargets them. Bug fixes, no switch:
  the old behaviour was the defect.
- **One parameter engine (R-16):** sketch dimensions, feature
  panel fields and assembly drive/limit fields all bind through
  the same engine, so `=width * 2`, unit refusals, rename
  rewriting and delete-while-referenced mean the same thing on
  every surface. A refused edit restores the old value or
  binding (and says so if it cannot); an object that was already
  invalid does not block an unrelated parameter edit; a
  stock-created parameters object works under its own name.
  Panel settings that cannot be restored are named in the panel
  status instead of silently replaced. Pure internal
  unification plus those refusal fixes, no switch.
- **Seam tidy (R-17):** a guided edit that falls back to the
  standard dialog now records why (not guidable, panel failed,
  already open, or an error with its detail) and a broken seam
  warns in plain words instead of looking like "not guidable";
  ordinary fallbacks stay out of the report view. A Shell
  per-face thickness table that lists a face twice, points at
  a different feature, or sits on more than one solid refuses
  in plain words (Settings: **Shell thickness table check**,
  on by default; off restores the earlier handling). Ctrl+K
  has exactly one handler, the native palette command, so the
  first press after a workbench switch opens it; the menu
  **Command palette** keeps its starter rows and switch-aware
  search. Both palettes close before running the chosen tool.

## What it is / is not

- **Is:** pieces (d), (a), (c) and (b) of the Modern display layer plan —
  Modern-like navigation/selection defaults as a preference pack (d), a
  Modern-style ribbon layout as data for FreeCAD-Ribbon (a), and
  contextual tools (c): PieMenu presets + SearchBar defaults as data,
  plus selection-driven ribbon switching — and the timeline strip (b):
  a bottom dock over the active Body's feature list, drag-to-move the
  Tip, suppress / set-tip / edit per row. Timeline scrubbing is done.
- **Is not:** a fork, a modelling feature, a new navigation style in C++,
  or a substitute for the core parity gaps (push-pull, CAM, TechDraw).

## Contextual tools — piece (c)

- **PieMenu preset:** Modern Display → **Apply PieMenu Modern presets**
  writes one menu, "Modern", into PieMenu's own settings (sketch, pad,
  pocket, fillet, chamfer, hole, extrude, move, search — 9 commands,
  all verified against FreeCAD 1.1.4) and makes TAB open it. Needs
  PieMenu (Grubuntu fork) installed. **Restart FreeCAD afterwards** —
  PieMenu registers its per-menu commands when it starts, so the new
  menu appears only after a restart. Your existing PieMenu menus are
  untouched. Revert: **Revert PieMenu Modern presets**. If PieMenu is
  absent the command reports that instead of crashing.
- **SearchBar defaults:** Modern Display → **Apply SearchBar Modern
  defaults** writes SearchBar's own settings (MouseBar popup on,
  toolbar box on, all three result filters on, hotkey **S**). Needs
  SearchBar installed. Press **S** anywhere to pop the search bar at
  the cursor; type "fillet" and the Fillet command appears. (Fillet
  has no stock shortcut in FreeCAD 1.1.4, so none is shown next to
  it.) Revert: **Revert SearchBar Modern defaults**.
  - **First-use caveat (SearchBar 1.8.3, verified 2026-11-29) — now
    automated (A2.2):** on a fresh profile with no SearchBar cache yet,
    the first search used to come back empty — SearchBar's own toolbar
    scan crashes on workbenches that have never been activated.
    Applying the SearchBar defaults now warms the cache first (it calls
    SearchBar's own cache build, which activates every workbench once),
    so the first **S** search works. The same warm is available any time
    from **Warm SearchBar cache (activate all workbenches once)**.
    No SearchBar code is copied; the warm depends on it.
- **Selection-driven switching:** the ribbon tab follows the current
  selection — select a sketch and the Sketcher tab appears; select a
  solid and the Part Design tab appears — without you switching
  workbenches. It is ON by default once the Modern Display workbench
  has been activated, and toggled in **Settings** (the one home
  for every switch). Selecting nothing never
  switches the tab back.
  - **Persisted-toggle repair (A0b):** an old profile could hold a
    stale `SelectionSwitching=False` (left by an earlier session) that
    silently turned the switch off. On activation the workbench now
    checks whether you ever explicitly set the toggle: if not, it
    defaults ON (repairing a stale OFF) and says so in the report view.
    Toggling it off in Settings marks the choice explicit, so OFF
    then sticks.
- **Status-bar selection info (A1):** the status bar's right-hand label
  now always answers "what do I have selected" — a single object shows
  its name ("Body"), faces/edges/vertices show count + type ("2 faces
  selected"), several objects show "N objects selected", and clearing
  the selection clears the label. Trade-off, stated plainly: that label
  is also where QuickMeasure prints measurements, and the selection
  readout (250 ms debounce) is the last writer — on a measurable
  selection it replaces the QuickMeasure result there. The Measure task
  panel still gives measurements.
- **Command palette (A2.1) — stock-independent:** **Ctrl+K** opens the
  native command palette from any workbench (R-17: the single
  Ctrl+K handler); the menu **Command palette** opens the
  ModernDisplay palette with starter rows. Type a
  few letters, Enter runs the top result. It searches the live command
  registry — no SearchBar, Ribbon, or PieMenu needed — and shows each
  command's shortcut next to it. Hotkey chosen from the live shortcut
  table: Ctrl+K collides with nothing in stock; `S` is Sketcher's
  symmetric constraint, so the palette does not use it. Most modelling
  commands have no stock shortcut (Pad and Fillet included), so the
  palette prints "no shortcut" for those rather than inventing one.
- **Task strip (A4) — task strip, not true tabs:** a thin strip at the
  top of the window with **Sketch / Solid / Part / Surface** buttons.
  Each button activates the owning workbench (the same mechanism the
  selection-driven switch uses), so the ribbon tab follows. It does
  NOT change the ribbon's tab bar, does not fork Ribbon, and does not
  fake a workbench — the dock title says so. Clicking the already-active
  task does nothing (no redundant activation); the checked button
  tracks the active workbench, so a selection-driven switch updates
  the strip too. Switch cost is timed and logged per click.
- **Known limit — task tabs do not exist:** Ribbon v1.11.20 builds
  exactly one tab per installed workbench, so there are no literal
  "Solid" / "Sketch" task tabs — the Modern grouping is at **panel**
  level on the existing tabs, and selection-driven switching moves
  between those tabs by activating the owning workbench (the only tab
  API Ribbon has). That is the shipped behaviour, decided in piece
  (c); it is not faked as task tabs. A "Solid" workbench that is not
  a real workbench would get no tab at all.

## Selection-behaviour contract (A5a)

The pack states, in writing, how selection behaves under this layer —
so a Modern user is never surprised by a second, parallel affordance:

- **Greedy selection is the default** (click adds to the selection
  instead of replacing it; set at runtime by the pack apply, since
  1.1.4 exposes no selection-style parameter).
- **Clarify on long-press is on** (long-press over overlapping geometry
  offers a pick list; `EnableLongPressClarifySelection` in the pack).
- **The tree's checkbox-selection mode is OFF** (`CheckBoxesSelection`
  pinned `False` by the pack). It is a second, parallel way to select
  in the tree that a Modern user would not expect; stock default is
  also off, and the pack pins it so the contract holds on any profile.

## Timeline strip — piece (b)

Switch to the **Modern Display** workbench and the strip appears as a
**Modern Timeline** dock at the bottom of the window (it is re-created
by the workbench on every launch — a runtime-added dock is not restored
by Qt after a restart, so there is nothing to "restore"). It lists the
active Body's solid features in order, with a ● TIP marker, ⊘ suppressed
marker and ⚠ error marker per row.

- **Click a row** to select that feature. **Double-click a row** (or
  **Set Tip**) to move the Tip there. **Drag the slider** and release to
  scrub the Tip to the feature under it — the viewport then shows that
  feature's shape (the body's shape is exactly the Tip feature's shape).
  **Suppress / Unsuppress** toggles the feature; downstream features
  recompute on the pre-feature shape. **Edit** opens the feature.
  Right-click a row for the same three actions as a menu.
- **Honest limit — display-level rollback only.** Moving the Tip back
  does NOT save recompute work: the features after the Tip still execute
  when touched (measured: Tip-at-Pad 1.102 s vs full-Tip 1.112 s). A
  Tip-aware recompute / Freeze strategy is a separate item, not this strip.
- **Honest limit — no suppress on patterned originals.** Suppress is
  DISABLED (greyed out, with the reason in the tooltip) on any feature
  that is the original of a pattern / mirror / multi-transform: the core
  silently ignores suppressing those (the pattern keeps all its copies
  and the Body does not change), so the strip refuses instead of
  pretending it worked. Suppress works on plain features and on the Tip
  feature itself, with clean undo/redo.
- **Placement:** bottom strip (Modern), with the Model panel left alone
  by default. **Toggle Model panel (ComboView)** in the same menu hides
  or shows the Model panel (hiding it persists across restarts); the
  strip does not need it hidden. Show/hide the strip itself from
  **Show timeline strip** / **Hide timeline strip**.
- The strip needs no addons at all (no Ribbon / PieMenu / SearchBar);
  it works on stock toolbars.

The layout lives in `Resources/RibbonStructure-Modern.json` (13 task panels,
112 commands, all verified against FreeCAD 1.1.4). It is **data only** —
no Ribbon code is copied or vendored (Ribbon is GPL-3.0; copying it would
GPL-3.0 this workbench too). Applying it merges those panels into
FreeCAD-Ribbon's own `RibbonStructure.json` and hides the stock toolbars
they replace; your other ribbon settings are preserved, and the previous
file is backed up to `RibbonUI_Data/Backups/` first.

- **First run:** install FreeCAD-Ribbon (Addon Manager), restart FreeCAD
  once so Ribbon creates its structure and command cache — Ribbon asks
  "The first time, a data file must be generated! … Do you want to
  proceed?" on that first run; answer **Yes** (it takes a while; it loads
  every workbench once, and the BIM workbench may show its own welcome
  dialog). Then switch to the **Modern Display** workbench → **Apply
  Modern Ribbon Layout**. **A0a — no restart needed any more:** the apply
  rebuilds the running ribbon in-session, so the new panels appear and
  the stock toolbars hide immediately. The apply also syncs the running
  ribbon's in-memory layout, so switching workbenches afterwards cannot
  discard the change. The new panels appear on the Part Design, Sketcher, Part and
  Surface ribbon tabs.
- **If Ribbon is absent:** the workbench still loads and works on stock
  toolbars (piece (d) is unaffected); **Apply Modern Ribbon Layout**
  reports that Ribbon is missing instead of crashing, and tells you how to
  install it.
- **Known limit — tabs, not just panels:** Ribbon v1.11.20 builds exactly
  one tab per installed workbench, so the Modern grouping is at **panel**
  level on the existing tabs (Part Design = Solid, Sketcher = Sketch,
  Surface = Surface, Part = primitives/booleans). There are no literal
  "Solid" / "Sketch" tabs — that needs Ribbon upstream support or task
  workbenches, a decision for piece (c). Tab switching that follows the
  selection (plan D3) is piece (c) too; these tabs are static.
- **Sheet Metal:** no SheetMetal workbench ships in stock 1.1.4, so there
  is no tab to panel; a `SheetMetalWorkbench` entry can be added to the
  layout later without touching the rest.
- **One icon pinned in the layout data:** Ribbon v1.11.20 silently drops
  a panel button when it cannot find an icon for the command
  (`ReturnCommandIcon` returns `None`, the placement loop dereferences
  `None.pixmap`, the loop's `except` swallows it). `PartDesign_CompDatums`
  ("Create Datum") is the only command in the layout with both an empty
  pixmap in `getInfo()` and an empty action list, so its entry in
  `RibbonStructure-Modern.json` pins `"icon": "PartDesign_DatumPlane"`.
  Without that key the Datum panel renders 4 of its 5 buttons. The other
  19 empty-pixmap commands are dropdown groups whose child actions supply
  an icon, so they render as-is.
- **Manual alternative:** the same panels can be imported through
  Ribbon's own Design dialog (Ribbon menu → Design → Initial Setup →
  "Import custom panels", pick
  `Resources/RibbonStructure-Modern.json`, Apply) — the menu command
  does the equivalent merge plus the stock-toolbar hiding and backup.
- **Revert:** Modern Display → **Revert Modern Ribbon Layout** (restores
  the backed-up structure), live, no restart.

## Install

Copy this folder to your FreeCAD user Mod directory, e.g.

- Linux: `~/.local/share/FreeCAD/v1-1/Mod/ModernDisplay/`
- Windows: `%APPDATA%\FreeCAD\v1-1\Mod\ModernDisplay\`

then restart FreeCAD. The workbench appears in the workbench selector as
**Modern Display**. (Addon Manager install comes later; there is no
repository for it yet.)

**Loading the workbench changes nothing except installing the two
observers and creating the two docks.** The selection-driven switching
observer, the status-bar selection readout (A1), the timeline strip and
the task strip are installed/created on activation; nothing is applied
on load or on first run. Apply the pack only from the explicit menu
command below.

## Use

Switch to the **Modern Display** workbench, then use its menu:

| Command | What it does |
| --- | --- |
| **Apply Modern Display preferences** | Applies the pack: Blender navigation (middle-drag orbit, Shift+middle pan, wheel zoom), drag-at-cursor rotation, zoom at cursor, long-press clarify selection, Greedy selection (drag-select counts anything touched), FreeCAD Dark theme, overlay panels on. Your previous values are backed up first. |
| **Switch to alternative navigation (middle-mouse pan)** | The Q2 alternative for play-testing: Revit style — middle-mouse pan, Shift+middle orbit, wheel zoom, zoom at cursor. Theme and colours untouched. One click; switch back by re-running Apply. |
| **Apply Modern Ribbon Layout** | Merges the Modern-style ribbon layout into FreeCAD-Ribbon: task panels (Create / Modify / Sketch / Datum on the Part Design tab, Draw / Constraints / Edit / B-Spline on Sketcher, Primitives / Create / Modify / Boolean on Part, Surface on Surface) built from the existing toolbar commands, and the stock toolbars they replace are hidden. Needs FreeCAD-Ribbon installed. **Applies live — no restart needed** (A0a). Your previous ribbon layout is backed up first (see Revert below). |
| **Revert Modern Ribbon Layout** | Undoes the layout above: restores the ribbon structure saved before it was applied. Live, no restart. |
| **Apply PieMenu Modern presets** | Writes the Modern PieMenu preset ("Modern" menu: sketch, pad, pocket, fillet, chamfer, hole, extrude, move, search) into PieMenu's own settings; TAB then opens it. Needs PieMenu installed; **restart FreeCAD afterwards** for the menu to register. Previous PieMenu settings are backed up first. |
| **Revert PieMenu Modern presets** | Undoes the preset above: restores the PieMenu settings saved before it was applied. |
| **Apply SearchBar Modern defaults** | Writes the Modern SearchBar defaults (MouseBar popup on, toolbar box on, all result filters on, hotkey S) into SearchBar's own settings. Needs SearchBar installed. Also warms the SearchBar cache (A2.2), so the first S search works on a fresh profile. |
| **Revert SearchBar Modern defaults** | Undoes the defaults above: restores the SearchBar settings saved before they were applied. |
| **Warm SearchBar cache (activate all workbenches once)** | (A2.2) Activates every workbench once via SearchBar's own cache build, so the first S search finds commands on a fresh profile. Also runs automatically when the SearchBar defaults are applied. |
| **Command palette** | (A2.1) Opens the stock-independent command palette with starter rows: type to search the live command registry, Enter runs the top result. Ctrl+K opens the native palette. No SearchBar needed. |
| **Modern Display settings** | Opens Settings, the one home for every switch (including selection-driven ribbon switching). |
| **Key map and setup summary** | What S, D and Ctrl+K do, and what turning on Modern Display set up. |
| **Selection-driven ribbon switching** (in Settings) | Toggles whether the ribbon tab follows the current selection (sketch → Sketcher tab, solid → Part Design tab). ON by default once this workbench has been activated. A stale OFF in a reused profile is repaired to ON on activation unless you explicitly set it (A0b). |
| **Show task strip** | (A4) (Re-)creates and shows the task strip dock at the top: Sketch / Solid / Part / Surface buttons that activate the owning workbench. Task strip, not true tabs. The strip is also created automatically when the workbench is activated. |
| **Hide task strip** | Hides the task strip dock (re-created on next activation or via Show). |
| **Show timeline strip** | (Re-)creates and shows the Modern Timeline dock at the bottom. The strip is also created automatically when the workbench is activated. |
| **Hide timeline strip** | Hides the timeline dock (re-created on next activation or via Show). |
| **Toggle Model panel (ComboView, currently shown/hidden)** | Hides or shows the Model (ComboView) panel. Hiding persists across restarts; the strip ships at the bottom with the Model panel left alone by default. |
| **Revert to stock defaults** | Undoes the pack: restores the values saved when the pack was applied (or FreeCAD stock defaults if no backup exists) and Normal selection. |

The pack is also declared in `package.xml`, so FreeCAD's own
preference-pack UI (Preferences → General) can discover it — the manager
scans each addon's `package.xml` for `preferencepack` entries and expects
the pack directory `<addon>/ModernDisplay/ModernDisplay.cfg`, which is
exactly this layout (verified against
`PreferencePackManager::TryFindPreferencePacksInPackage`; the listing
itself was not click-tested in the GUI). The menu command above is the
primary apply path: it also sets the runtime selection style, which the
pack UI cannot.

## Revert (the obvious way back)

- **Menu:** Modern Display → Revert to stock defaults.
- **Macro:** run `RevertToStockDefaults.FCMacro` (in this folder) from
  FreeCAD's Macro menu or the Python console
  (`import ModernDisplayCmd; ModernDisplayCmd.revert_to_stock()`).
- **Manual:** delete the parameters the pack set, or restore
  `user.cfg` from the backup FreeCAD makes when a pack is applied via
  the preference-pack UI (`SavedPreferencePacks/user.cfg.backup`).
- The backup of your pre-pack values lives at
  `<user app data>/ModernDisplay-pack-backup.json` and is what the
  revert command reads.

## Optional dependencies (graceful fallback)

FreeCAD-Ribbon, PieMenu and SearchBar are declared as **optional**
dependencies in `package.xml`. This piece works fully without any of
them (stock toolbars); piece (a) uses Ribbon when present, piece (c)
uses PieMenu and SearchBar when present (presets/defaults degrade to a
"missing" report, selection switching still follows stock workbenches).
Nothing is vendored; nothing is hard-depended on. No code is copied
from SearchBar (its LICENSE file says LGPL-2.1 while package.xml says
CCOv1 — depending is fine, copying is not until that is resolved) or
from PieMenu (its LICENSE text at `License/lgpl-2.1.txt` is confirmed
LGPL-2.1); the presets/defaults only write the addons' own parameters.

## Layout

- `package.xml` — Addon Manager metadata (workbench + preference pack).
- `InitGui.py` — workbench registration + menu commands, observer
  install, old palette-hotkey retirement, and dock creation on activation.
- `ModernDisplayPacks.py` — the apply / alternative-nav / revert logic,
  plus the ribbon-layout apply / revert and the PieMenu-preset and
  SearchBar-defaults apply / revert (split out of `ModernDisplayCmd.py`
  in R-18; Cmd re-exports every name, so old paths still work).
- `ModernDisplayDeleteGuard.py` — the delete guard (post-delete
  repair dialog + observer) and the Settings toggle accessors,
  plus the three small helpers both clusters share (split out of
  `ModernDisplayCmd.py` in R-18 slice 2; Cmd re-exports every
  name and delegates the rebound guard state live, so old paths
  still work).
- `ModernDisplaySelection.py` — the selection-driven workbench
  switching observer, the selection-switching / Instant3D /
  status-readout toggle accessors, the drag-manager install, the
  command label/icon helpers, and the status-bar selection
  readout (split out of `ModernDisplayCmd.py` in R-18 slice 3;
  Cmd re-exports every name and delegates the rebound observer
  state live, so old paths still work).
- `ModernDisplayCommands.py` — the nineteen Gui command
  classes plus `_show_dialog` (split out of
  `ModernDisplayCmd.py` in R-18 slice 43; Cmd re-exports
  every name, so the registry / InitGui paths still work;
  piece (b) delegates to `ModernDisplayTimeline.py`).
- `ModernDisplayCmd.py` — the R-18 re-export shims for the
  four split-out clusters (Packs, DeleteGuard, Selection,
  Commands) plus the live rebound-state delegation.
- `ModernDisplayRollback.py` — the headless rollback-scrub
  leaf (imports FreeCAD (App) and the Events leaf only):
  `scrub_rollback_or_warn` (fail-closed scrub of the
  rollback set before any delete, via the events service)
  and `_warn_dangerous_swallow`, split out of
  `ModernDisplayPanelBase.py` / `ModernDisplayGuided.py`
  in R-18 slice 44; PanelBase and GuidedCore delegate to
  it, so panel, assembly, core and removed-volume scrubs
  all run the one implementation.
- `ModernDisplayGuidedCore.py` — the headless F12 loft/sweep,
  F8 extent and F7 parameter-binding helpers, the Piece 2
  revolve core (axis / tool shape / operation), the sketch
  helpers (discovery / closure / open-gap records,
  construction fix, origin-plane / planar-face picks),
  the document/Body helpers, the close-gaps helper
  (slice 29; GuidedCore imports Sketcher directly,
  guarded, since Sketcher is App-level) and the guided
  Pocket core helpers (slice 30: interval / tool shape /
  removed volume, the two-lengths refusal,
  `create_guided_pocket`) and the guided pattern / mirror
  core helpers (slice 31: delta-volume checks,
  `create_guided_linear_pattern` /
  `create_guided_polar_pattern` / `create_guided_mirror`)
  and the guided offset-plane helpers (slice 32:
  `MM_PER_IN`, `offset_plane_offset_mm` /
  `offset_plane_face_reason` /
  `create_guided_offset_plane`) and the guided split
  cluster (slice 33: `SPLIT_PROFILE_MARGIN`,
  `split_tool_reason` / `split_tool_plane` /
  `split_preview_volumes` / `create_split_profile` /
  `create_guided_split` and helpers) and the hole
  thread table (slice 34: `_HOLE_THREAD_TABLE` /
  `_HOLE_THREAD_CLASS_G` /
  `hole_thread_cut_diameter`) and the guided Hole
  core helpers (slice 35: `hole_points` /
  `hole_tool_shape` / `hole_centre_volumes` /
  `hole_removed_volume` / `create_guided_hole` and
  helpers) and the hole presets + multi-thickness
  visibility pair (slice 36: `hole_presets_load` /
  `hole_presets_save_all` / `hole_preset_get` /
  `hole_presets_shown` / `multi_thickness_shown`
  and helpers) and the profile / tool core helpers
  (slice 37: `create_guided_pad` / `pad_volume` /
  `face_normal` / `sketch_regions` / `region_edges` /
  `create_shape_binder` / `tool_shape` /
  `detect_operation` / `detect_operation_faces`) and
  the Loft / Sweep core helpers (slice 38:
  `loft_profile_reason` / `loft_delta_volume` /
  `create_guided_loft` / `sweep_profile_reason` /
  `sweep_path_reason` /
  `sweep_spine_meets_profile_reason` /
  `sweep_delta_volume` / `create_guided_sweep`) and
  the Fillet / Chamfer / Shell tangent-chain and
  closed-loop helpers (slice 39: `_unit` /
  `_edge_tangent_at` / `_is_subtractive_feature` /
  `closed_loop_distinct` / `closed_loop_coincides` /
  `tangent_chain_edges` / `_face_normal_at` /
  `tangent_chain_faces`) and the Fillet /
  Chamfer / Shell face / base helpers and
  create functions (slice 40:
  `enclosed_hollow_volume` /
  `full_round_for_face` / `face_edges` /
  `fillet_edge_to_base` /
  `fillet_face_to_base` /
  `chamfer_edge_to_base` /
  `chamfer_face_to_base` /
  `shell_face_to_base` /
  `create_guided_fillet` /
  `create_guided_chamfer` /
  `create_guided_shell`) and the edit-snapshot
  helpers-first subset plus the midplane pair
  (slice 42: `feature_midplane` /
  `write_side_type` / `_binder_profile_parts` /
  `_profile_link_parts` /
  `stored_profile_link_broken` /
  `sketch_consumers` / `flow_return_target` /
  `_link_pair` / `_whole_sketch_link` /
  `_split_body_tool` / `_friendly_type_name` and
  helpers; the edit-snapshot remainder stays in
  Guided) and the removed-volume trio plus warn /
  scrub pair names (slice 44: `fillet_removed_volume`
  / `chamfer_removed_volume` / `shell_removed_volume`
  / `_warn_dangerous_swallow` /
  `_scrub_rollback_or_warn`; the warn helper and scrub
  implementation live in `ModernDisplayRollback.py`),
  plus the `profile_faces` /
  `tool_interval` / `tool_shape_from_faces` /
  `_base_shape` / `_detect_from_tool` helpers both sides
  call (split out of `ModernDisplayGuided.py` in R-18
  slices 4-5, 26, 27, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 42 and 44; Guided re-exports every name, so
  old paths still work).
- `ModernDisplaySketchCore.py` — the headless S6 spline core
  (fit-point / control-point curve builders, natural tangents,
  tangent-handle points, add/rebuild builders), the HX-1
  sketch-contrast cluster (canvas backgrounds, contrast maths,
  session edit-colour override/restore, per-sketch visibility
  contrast ensure), the core status / plane-pick /
  grid+snap cluster (status readout, origin-plane and
  planar-face picks, canvas plane hit-test, snap params,
  session defaults apply/restore; `plane_entries` joined
  in slice 28, resolving origin planes / planar faces
  through SketchCore's deliberate GuidedCore import), the S2
  dimension parse/spec cluster (typed-value parsing,
  display formatting, dimension specs, measured values,
  constraint-for-spec) and the S2/S9 dimension
  apply/edit/driving engine (apply/edit, index helpers,
  solver state, over-constrain check, driving/driven
  toggle), the S10 modify cluster (Trim / Extend /
  Break, plus the closest-point helper it shares with
  the snap code), the S11 offset / fillet /
  chamfer cluster (chain walk, offset, corner tools)
  the S12 mirror / patterns / move / scale / copy
  cluster (mirror + symmetric constraints, rectangular
  and circular patterns, move, copy, scale), the S7
  constraint engine (catalogue, pick validation,
  constraint building + apply with rollback, phase
  prompts, nearest picks; the S14b palette icon helpers
  stay in Sketch, they read the Gui global) and the S8
  snap / inference engine (candidates, ranking,
  create-point, target/hint text, inference apply, plus
  its origin snap tolerance and nearest-point /
  line-intersection / constraint-signature helpers; the
  S8b assumption log moved in slice 23), the S5
  ellipse / slot / polygon / text create cluster
  (headless builders + live-box value helpers), the
  S3 live-box values cluster (3-point / centre
  rectangle and Midpoint Line helpers), the
  constraint grey-out cluster, the tangent-arc
  helpers, the S3 create cluster, the S4
  circles/arcs cluster, the S4 live-box values
  cluster, the S8b assumption-log cluster, the
  parameters / drag cluster, the SK-H1
  sketch-health cleanup cluster, the plane-entries
  helper and the S14 visibility helpers-first subset
  (slice 41; slice_active / set_slice stay in Sketch,
  the layer move's guarded inner SketcherGui import
  moved verbatim); split out of
  `ModernDisplaySketch.py` in R-18
  slices 6-25, 28 and 41;
  Sketch re-exports every name, so old paths still
  work).
- `ModernDisplayTimeline.py` — the timeline strip (piece (b)): feature
  list / Tip scrub / suppress-guard logic + the bottom dock widget.
  The logic functions (`body_features`, `set_tip`, `toggle_suppress`,
  `suppress_blocked_reason`, …) are Gui-free and unit-checked from
  FreeCADCmd; only the widget/dock part needs the GUI.
- `ModernDisplayPalette.py` — the command palette (A2.1): live-registry
  search (`search_commands`, `format_row`) + the palette dialog.
  No SearchBar code is imported or copied.
- `ModernDisplayTaskStrip.py` — the task strip (A4): task buttons that
  activate the owning workbench, switch-cost timing, and the top dock.
- `Resources/PieMenu-Modern.json` — the Modern PieMenu preset (piece (c),
  data only).
- `Resources/SearchBar-Modern.json` — the Modern SearchBar defaults
  (piece (c), data only).
- `ModernDisplay/ModernDisplay.cfg` — the preference pack itself.
- `Resources/RibbonStructure-Modern.json` — the Modern ribbon layout
  (piece (a): task panels as data for FreeCAD-Ribbon).
- `RevertToStockDefaults.FCMacro` — standalone revert macro.
- `Resources/ModernDisplay.svg` — workbench icon.
- `LICENSE` — LGPL-2.1-or-later (matches FreeCAD).

## Open questions for play-testing (not decided here)

1. **Navigation preset (plan Q2):** Blender (shipped default) vs the
   Revit alternative (middle-mouse pan)? Try both; the switch is one
   click either way.
2. **Zoom direction:** the pack does not touch `InvertZoom` — wheel
   direction semantics were not verified. If scrolling feels backwards,
   say so; it is one parameter.
3. **Greedy vs Normal selection:** the pack sets Greedy (drag-select
   counts anything touched, Modern-like). If box-select feels wrong,
   that is the parameter to revisit.
4. **Overlay on or off by default (plan Q3)?** The pack turns overlay
   on. Panels can overlap oddly until overlay is toggled once
   (OpenTheme #181 gotcha) — report it if you see it.
