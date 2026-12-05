# FusionDisplay — Fusion-style display layer (pieces (d), (a), (c), (b) + UI/UX tranche A)

A Python workbench + preference pack. **Gui-layer only.** It changes what
you see and how the mouse behaves — navigation, selection, theme, overlay
panels. It does not change modelling, the kernel, or any App code.
Workbench version 0.4.0 (2026-12-02): the v0.3.0 layer plus the UI/UX
tranche-A Python pieces — in-session ribbon apply (A0a), persisted-toggle
repair (A0b), status-bar selection info (A1), stock-independent command
palette on Ctrl+K (A2.1), automated SearchBar cache warming (A2.2),
selection-behaviour contract (A5a), and the task strip (A4).

## What it is / is not

- **Is:** pieces (d), (a), (c) and (b) of the Fusion display layer plan —
  Fusion-like navigation/selection defaults as a preference pack (d), a
  Fusion-style ribbon layout as data for FreeCAD-Ribbon (a), and
  contextual tools (c): PieMenu presets + SearchBar defaults as data,
  plus selection-driven ribbon switching — and the timeline strip (b):
  a bottom dock over the active Body's feature list, drag-to-move the
  Tip, suppress / set-tip / edit per row. Timeline scrubbing is done.
- **Is not:** a fork, a modelling feature, a new navigation style in C++,
  or a substitute for the core parity gaps (push-pull, CAM, TechDraw).

## Contextual tools — piece (c)

- **PieMenu preset:** Fusion Display → **Apply PieMenu Fusion presets**
  writes one menu, "Fusion", into PieMenu's own settings (sketch, pad,
  pocket, fillet, chamfer, hole, extrude, move, search — 9 commands,
  all verified against FreeCAD 1.1.4) and makes TAB open it. Needs
  PieMenu (Grubuntu fork) installed. **Restart FreeCAD afterwards** —
  PieMenu registers its per-menu commands when it starts, so the new
  menu appears only after a restart. Your existing PieMenu menus are
  untouched. Revert: **Revert PieMenu Fusion presets**. If PieMenu is
  absent the command reports that instead of crashing.
- **SearchBar defaults:** Fusion Display → **Apply SearchBar Fusion
  defaults** writes SearchBar's own settings (MouseBar popup on,
  toolbar box on, all three result filters on, hotkey **S**). Needs
  SearchBar installed. Press **S** anywhere to pop the search bar at
  the cursor; type "fillet" and the Fillet command appears. (Fillet
  has no stock shortcut in FreeCAD 1.1.4, so none is shown next to
  it.) Revert: **Revert SearchBar Fusion defaults**.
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
  workbenches. It is ON by default once the Fusion Display workbench
  has been activated, and toggled from **Selection-driven ribbon
  switching (ON/OFF)** in the same menu. Selecting nothing never
  switches the tab back.
  - **Persisted-toggle repair (A0b):** an old profile could hold a
    stale `SelectionSwitching=False` (left by an earlier session) that
    silently turned the switch off. On activation the workbench now
    checks whether you ever explicitly set the toggle: if not, it
    defaults ON (repairing a stale OFF) and says so in the report view.
    Toggling it off from the menu marks the choice explicit, so OFF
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
  FusionDisplay palette (menu: **Command palette (Ctrl+K)**). Type a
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
  "Solid" / "Sketch" task tabs — the Fusion grouping is at **panel**
  level on the existing tabs, and selection-driven switching moves
  between those tabs by activating the owning workbench (the only tab
  API Ribbon has). That is the shipped behaviour, decided in piece
  (c); it is not faked as task tabs. A "Solid" workbench that is not
  a real workbench would get no tab at all.

## Selection-behaviour contract (A5a)

The pack states, in writing, how selection behaves under this layer —
so a Fusion user is never surprised by a second, parallel affordance:

- **Greedy selection is the default** (click adds to the selection
  instead of replacing it; set at runtime by the pack apply, since
  1.1.4 exposes no selection-style parameter).
- **Clarify on long-press is on** (long-press over overlapping geometry
  offers a pick list; `EnableLongPressClarifySelection` in the pack).
- **The tree's checkbox-selection mode is OFF** (`CheckBoxesSelection`
  pinned `False` by the pack). It is a second, parallel way to select
  in the tree that a Fusion user would not expect; stock default is
  also off, and the pack pins it so the contract holds on any profile.

## Timeline strip — piece (b)

Switch to the **Fusion Display** workbench and the strip appears as a
**Fusion Timeline** dock at the bottom of the window (it is re-created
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
- **Placement:** bottom strip (Fusion), with the Model panel left alone
  by default. **Toggle Model panel (ComboView)** in the same menu hides
  or shows the Model panel (hiding it persists across restarts); the
  strip does not need it hidden. Show/hide the strip itself from
  **Show timeline strip** / **Hide timeline strip**.
- The strip needs no addons at all (no Ribbon / PieMenu / SearchBar);
  it works on stock toolbars.

The layout lives in `Resources/RibbonStructure-Fusion.json` (13 task panels,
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
  dialog). Then switch to the **Fusion Display** workbench → **Apply
  Fusion Ribbon Layout**. **A0a — no restart needed any more:** the apply
  rebuilds the running ribbon in-session, so the new panels appear and
  the stock toolbars hide immediately. The apply also syncs the running
  ribbon's in-memory layout, so switching workbenches afterwards cannot
  discard the change. The new panels appear on the Part Design, Sketcher, Part and
  Surface ribbon tabs.
- **If Ribbon is absent:** the workbench still loads and works on stock
  toolbars (piece (d) is unaffected); **Apply Fusion Ribbon Layout**
  reports that Ribbon is missing instead of crashing, and tells you how to
  install it.
- **Known limit — tabs, not just panels:** Ribbon v1.11.20 builds exactly
  one tab per installed workbench, so the Fusion grouping is at **panel**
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
  `RibbonStructure-Fusion.json` pins `"icon": "PartDesign_DatumPlane"`.
  Without that key the Datum panel renders 4 of its 5 buttons. The other
  19 empty-pixmap commands are dropdown groups whose child actions supply
  an icon, so they render as-is.
- **Manual alternative:** the same panels can be imported through
  Ribbon's own Design dialog (Ribbon menu → Design → Initial Setup →
  "Import custom panels", pick
  `Resources/RibbonStructure-Fusion.json`, Apply) — the menu command
  does the equivalent merge plus the stock-toolbar hiding and backup.
- **Revert:** Fusion Display → **Revert Fusion Ribbon Layout** (restores
  the backed-up structure), live, no restart.

## Install

Copy this folder to your FreeCAD user Mod directory, e.g.

- Linux: `~/.local/share/FreeCAD/v1-1/Mod/FusionDisplay/`
- Windows: `%APPDATA%\FreeCAD\v1-1\Mod\FusionDisplay\`

then restart FreeCAD. The workbench appears in the workbench selector as
**Fusion Display**. (Addon Manager install comes later; there is no
repository for it yet.)

**Loading the workbench changes nothing except installing the two
observers and creating the two docks.** The selection-driven switching
observer, the status-bar selection readout (A1), the timeline strip and
the task strip are installed/created on activation; nothing is applied
on load or on first run. Apply the pack only from the explicit menu
command below.

## Use

Switch to the **Fusion Display** workbench, then use its menu:

| Command | What it does |
| --- | --- |
| **Apply Fusion Display preferences** | Applies the pack: Blender navigation (middle-drag orbit, Shift+middle pan, wheel zoom), drag-at-cursor rotation, zoom at cursor, long-press clarify selection, Greedy selection (drag-select counts anything touched), FreeCAD Dark theme, overlay panels on. Your previous values are backed up first. |
| **Switch to alternative navigation (middle-mouse pan)** | The Q2 alternative for play-testing: Revit style — middle-mouse pan, Shift+middle orbit, wheel zoom, zoom at cursor. Theme and colours untouched. One click; switch back by re-running Apply. |
| **Apply Fusion Ribbon Layout** | Merges the Fusion-style ribbon layout into FreeCAD-Ribbon: task panels (Create / Modify / Sketch / Datum on the Part Design tab, Draw / Constraints / Edit / B-Spline on Sketcher, Primitives / Create / Modify / Boolean on Part, Surface on Surface) built from the existing toolbar commands, and the stock toolbars they replace are hidden. Needs FreeCAD-Ribbon installed. **Applies live — no restart needed** (A0a). Your previous ribbon layout is backed up first (see Revert below). |
| **Revert Fusion Ribbon Layout** | Undoes the layout above: restores the ribbon structure saved before it was applied. Live, no restart. |
| **Apply PieMenu Fusion presets** | Writes the Fusion PieMenu preset ("Fusion" menu: sketch, pad, pocket, fillet, chamfer, hole, extrude, move, search) into PieMenu's own settings; TAB then opens it. Needs PieMenu installed; **restart FreeCAD afterwards** for the menu to register. Previous PieMenu settings are backed up first. |
| **Revert PieMenu Fusion presets** | Undoes the preset above: restores the PieMenu settings saved before it was applied. |
| **Apply SearchBar Fusion defaults** | Writes the Fusion SearchBar defaults (MouseBar popup on, toolbar box on, all result filters on, hotkey S) into SearchBar's own settings. Needs SearchBar installed. Also warms the SearchBar cache (A2.2), so the first S search works on a fresh profile. |
| **Revert SearchBar Fusion defaults** | Undoes the defaults above: restores the SearchBar settings saved before they were applied. |
| **Warm SearchBar cache (activate all workbenches once)** | (A2.2) Activates every workbench once via SearchBar's own cache build, so the first S search finds commands on a fresh profile. Also runs automatically when the SearchBar defaults are applied. |
| **Command palette (Ctrl+K)** | (A2.1) Opens the stock-independent command palette: type to search the live command registry, Enter runs the top result. No SearchBar needed. |
| **Selection-driven ribbon switching (ON/OFF)** | Toggles whether the ribbon tab follows the current selection (sketch → Sketcher tab, solid → Part Design tab). ON by default once this workbench has been activated. A stale OFF in a reused profile is repaired to ON on activation unless you explicitly set it (A0b). |
| **Show task strip** | (A4) (Re-)creates and shows the task strip dock at the top: Sketch / Solid / Part / Surface buttons that activate the owning workbench. Task strip, not true tabs. The strip is also created automatically when the workbench is activated. |
| **Hide task strip** | Hides the task strip dock (re-created on next activation or via Show). |
| **Show timeline strip** | (Re-)creates and shows the Fusion Timeline dock at the bottom. The strip is also created automatically when the workbench is activated. |
| **Hide timeline strip** | Hides the timeline dock (re-created on next activation or via Show). |
| **Toggle Model panel (ComboView, currently shown/hidden)** | Hides or shows the Model (ComboView) panel. Hiding persists across restarts; the strip ships at the bottom with the Model panel left alone by default. |
| **Revert to stock defaults** | Undoes the pack: restores the values saved when the pack was applied (or FreeCAD stock defaults if no backup exists) and Normal selection. |

The pack is also declared in `package.xml`, so FreeCAD's own
preference-pack UI (Preferences → General) can discover it — the manager
scans each addon's `package.xml` for `preferencepack` entries and expects
the pack directory `<addon>/FusionDisplay/FusionDisplay.cfg`, which is
exactly this layout (verified against
`PreferencePackManager::TryFindPreferencePacksInPackage`; the listing
itself was not click-tested in the GUI). The menu command above is the
primary apply path: it also sets the runtime selection style, which the
pack UI cannot.

## Revert (the obvious way back)

- **Menu:** Fusion Display → Revert to stock defaults.
- **Macro:** run `RevertToStockDefaults.FCMacro` (in this folder) from
  FreeCAD's Macro menu or the Python console
  (`import FusionDisplayCmd; FusionDisplayCmd.revert_to_stock()`).
- **Manual:** delete the parameters the pack set, or restore
  `user.cfg` from the backup FreeCAD makes when a pack is applied via
  the preference-pack UI (`SavedPreferencePacks/user.cfg.backup`).
- The backup of your pre-pack values lives at
  `<user app data>/FusionDisplay-pack-backup.json` and is what the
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
  install, palette hotkey, and dock creation on activation.
- `FusionDisplayCmd.py` — the apply / alternative-nav / revert logic, plus
  the ribbon-layout apply / revert, the PieMenu-preset and
  SearchBar-defaults apply / revert, the selection-driven switching
  observer, and the timeline-strip command classes (piece (b) delegates
  to `FusionDisplayTimeline.py`).
- `FusionDisplayTimeline.py` — the timeline strip (piece (b)): feature
  list / Tip scrub / suppress-guard logic + the bottom dock widget.
  The logic functions (`body_features`, `set_tip`, `toggle_suppress`,
  `suppress_blocked_reason`, …) are Gui-free and unit-checked from
  FreeCADCmd; only the widget/dock part needs the GUI.
- `FusionDisplayPalette.py` — the command palette (A2.1): live-registry
  search (`search_commands`, `format_row`) + the palette dialog.
  No SearchBar code is imported or copied.
- `FusionDisplayTaskStrip.py` — the task strip (A4): task buttons that
  activate the owning workbench, switch-cost timing, and the top dock.
- `Resources/PieMenu-Fusion.json` — the Fusion PieMenu preset (piece (c),
  data only).
- `Resources/SearchBar-Fusion.json` — the Fusion SearchBar defaults
  (piece (c), data only).
- `FusionDisplay/FusionDisplay.cfg` — the preference pack itself.
- `Resources/RibbonStructure-Fusion.json` — the Fusion ribbon layout
  (piece (a): task panels as data for FreeCAD-Ribbon).
- `RevertToStockDefaults.FCMacro` — standalone revert macro.
- `Resources/FusionDisplay.svg` — workbench icon.
- `LICENSE` — LGPL-2.1-or-later (matches FreeCAD).

## Open questions for play-testing (not decided here)

1. **Navigation preset (plan Q2):** Blender (shipped default) vs the
   Revit alternative (middle-mouse pan)? Try both; the switch is one
   click either way.
2. **Zoom direction:** the pack does not touch `InvertZoom` — wheel
   direction semantics were not verified. If scrolling feels backwards,
   say so; it is one parameter.
3. **Greedy vs Normal selection:** the pack sets Greedy (drag-select
   counts anything touched, Fusion-like). If box-select feels wrong,
   that is the parameter to revisit.
4. **Overlay on or off by default (plan Q3)?** The pack turns overlay
   on. Panels can overlap oddly until overlay is toggled once
   (OpenTheme #181 gotcha) — report it if you see it.
