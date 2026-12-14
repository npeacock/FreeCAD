# SPDX-License-Identifier: LGPL-2.1-or-later
"""Preference packs and addon defaults: apply the preference pack,
switch to the alternative navigation mapping, merge the ribbon
layout, apply the PieMenu/SearchBar presets, and revert each of
them to the user's own previous values.

Split out of ModernDisplayCmd.py in R-18 (file splits, sliced as
touched).  ModernDisplayCmd re-exports every name defined here, so
existing ModernDisplayCmd.<name> paths keep resolving to the same
objects; new code may import this module directly.  Shim direction
is Cmd -> Packs only: this module must never import
ModernDisplayCmd.

This module is deliberately GUI-optional: it works from FreeCADCmd as well
as the GUI.  The one runtime-only setting (selection style) is applied only
when FreeCADGui is importable; everything else is plain user parameters.

The pack itself lives in ModernDisplay/ModernDisplay.cfg (same directory as
this file's parent package layout: <addon>/ModernDisplay/ModernDisplay.cfg).
Applying it parses that .cfg and merges it under "User parameter:BaseApp",
the same merge PreferencePack::applyConfigChanges() performs in C++ — there
is no Python binding for PreferencePackManager, so the .cfg is the single
source of truth and this parser is the apply path.

Before changing anything, apply_pack() records the previous value (or
absence) of every parameter it touches, plus the selection style, in
<ModernDisplay-pack-backup.json> under the user app-data dir.  Revert reads
that file back, so revert restores the user's own pre-pack values — not
just stock defaults.  If no backup file exists, revert falls back to
removing the pack's parameters, which restores FreeCAD's code defaults
(fresh-profile behaviour, measured 2026-11-29: every pack parameter is
absent in a fresh user.cfg).
"""

import datetime
import json
import os
import shutil
import sys
import xml.etree.ElementTree as ET

import FreeCAD as App

PACK_NAME = "ModernDisplay"

# Selection styles, Gui::SelectionSingleton::SelectionStyle.
NORMAL_SELECTION = 0
GREEDY_SELECTION = 1

# Parameters the pack sets, as (group under BaseApp/Preferences, name, type).
# "type" is the .cfg element name.  Used by the revert fallback (removal
# restores the code default for each of these).
PACK_PARAMS = [
    ("DockWindows", "ActivateOverlay", "FCBool"),
    ("MainWindow", "OverlayActiveStyleSheet", "FCText"),
    ("MainWindow", "QtStyle", "FCText"),
    ("MainWindow", "StyleSheet", "FCText"),
    ("MainWindow", "Theme", "FCText"),
    ("NaviCube", "Color", "FCUInt"),
    ("Themes", "ThemeAccentColor1", "FCUInt"),
    ("Themes", "ThemeAccentColor2", "FCUInt"),
    ("Themes", "ThemeAccentColor3", "FCUInt"),
    ("TreeView", "FontSize", "FCInt"),
    ("TreeView", "ItemBackgroundPadding", "FCInt"),
    ("TreeView", "TreeActiveColor", "FCUInt"),
    ("TreeView", "TreeEditColor", "FCUInt"),
    # A5a selection contract: the tree's checkbox-selection mode is OFF
    # by default — a second, parallel selection affordance a Modern user
    # would not expect.  Stock default is also False; the pack pins it
    # explicitly so the contract is written down, not assumed.
    ("TreeView", "CheckBoxesSelection", "FCBool"),
    ("View", "NavigationStyle", "FCText"),
    ("View", "OrbitStyle", "FCInt"),
    ("View", "RotationMode", "FCInt"),
    ("View", "ZoomAtCursor", "FCBool"),
    ("View", "ZoomStep", "FCFloat"),
    ("View", "EnableLongPressClarifySelection", "FCBool"),
    ("View", "LongPressTimeout", "FCFloat"),
    ("View", "ShowNaviCube", "FCBool"),
    ("View", "ShowRotationCenter", "FCBool"),
    ("View", "Gradient", "FCBool"),
    ("View", "RadialGradient", "FCBool"),
    ("View", "Simple", "FCBool"),
    ("View", "UseBackgroundColorMid", "FCBool"),
    ("View", "AnnotationTextColor", "FCUInt"),
    ("View", "AxisLetterColor", "FCUInt"),
    ("View", "BackgroundColor", "FCUInt"),
    ("View", "BoundingBoxColor", "FCUInt"),
    ("View", "CbLabelColor", "FCUInt"),
    ("View", "ConstrainedDimColor", "FCUInt"),
    ("View", "ConstrainedIcoColor", "FCUInt"),
    ("View", "ConstructionColor", "FCUInt"),
    ("View", "CreateLineColor", "FCUInt"),
    ("View", "CursorCrosshairColor", "FCUInt"),
    ("View", "CursorTextColor", "FCUInt"),
    ("View", "DeactivatedConstrDimColor", "FCUInt"),
    ("View", "DefaultShapeColor", "FCUInt"),
    ("View", "EditedEdgeColor", "FCUInt"),
    ("View", "EditedVertexColor", "FCUInt"),
    ("View", "ExprBasedConstrDimColor", "FCUInt"),
    ("View", "ExternalColor", "FCUInt"),
    ("View", "FullyConstrainedColor", "FCUInt"),
    ("View", "FullyConstraintConstructionElementColor", "FCUInt"),
    ("View", "FullyConstraintConstructionPointColor", "FCUInt"),
    ("View", "FullyConstraintElementColor", "FCUInt"),
    ("View", "FullyConstraintInternalAlignmentColor", "FCUInt"),
    ("View", "HighlightColor", "FCUInt"),
    ("View", "InternalAlignedGeoColor", "FCUInt"),
    ("View", "InvalidSketchColor", "FCUInt"),
    ("View", "NonDrivingConstrDimColor", "FCUInt"),
    ("View", "SelectionColor", "FCUInt"),
    ("View", "SketchEdgeColor", "FCUInt"),
    ("View", "SketchVertexColor", "FCUInt"),
]

# Alternative navigation mapping (Agent Workbench reference, plan §3(d) Q2):
# middle-mouse pan, Shift+middle orbit, wheel zoom — which is exactly the
# in-tree RevitNavigationStyle (verified in src/Gui/Navigation/
# RevitNavigationStyle.cpp: PANNING = middle mouse, DRAGGING/orbit =
# Shift+middle, ZOOMING = scroll wheel).  Zoom-to-cursor + drag-at-cursor
# rotation complete the mapping.  Full type name required here too
# (Base::Type::fromName exact lookup — short name silently keeps CAD).
ALTERNATIVE_NAV = {
    "NavigationStyle": "Gui::RevitNavigationStyle",
    "ZoomAtCursor": True,
    "RotationMode": 1,
}


def _addon_dir():
    """Directory containing this file (the workbench root)."""
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except NameError:
        pass
    for entry in sys.path:
        candidate = os.path.join(entry, "ModernDisplayCmd.py")
        if os.path.isfile(candidate):
            return entry
    return os.path.join(App.getUserAppDataDir(), "Mod", PACK_NAME)


def pack_cfg_path():
    return os.path.join(_addon_dir(), PACK_NAME, PACK_NAME + ".cfg")


def _backup_path():
    return os.path.join(App.getUserAppDataDir(), PACK_NAME + "-pack-backup.json")


def _group(path):
    return App.ParamGet("User parameter:BaseApp/Preferences/" + path)


# --- parameter read/write helpers (typed by .cfg element name) -------------

def _get(group, name, ptype):
    if ptype == "FCText":
        return group.GetString(name, "")
    if ptype == "FCBool":
        return bool(group.GetBool(name, False))
    if ptype == "FCInt":
        return group.GetInt(name, 0)
    if ptype == "FCUInt":
        return group.GetUnsigned(name, 0)
    if ptype == "FCFloat":
        return group.GetFloat(name, 0.0)
    raise ValueError("unknown parameter type %r" % ptype)


def _set(group, name, ptype, value):
    if ptype == "FCText":
        group.SetString(name, str(value))
    elif ptype == "FCBool":
        group.SetBool(name, bool(value))
    elif ptype == "FCInt":
        group.SetInt(name, int(value))
    elif ptype == "FCUInt":
        group.SetUnsigned(name, int(value))
    elif ptype == "FCFloat":
        group.SetFloat(name, float(value))
    else:
        raise ValueError("unknown parameter type %r" % ptype)


def _remove(group, name, ptype):
    """Remove a parameter so the code default applies again.  Falls back to
    nothing (leaves the value) if the binding lacks the remover — the
    caller reports that."""
    remover = {
        "FCText": "RemString",
        "FCBool": "RemBool",
        "FCInt": "RemInt",
        "FCUInt": "RemUnsigned",
        "FCFloat": "RemFloat",
    }[ptype]
    getattr(group, remover)(name)


def _has(group, name):
    """True if the parameter is present (set), False if only a default."""
    try:
        names = set()
        for listing in (group.GetStrings(), group.GetBools(), group.GetInts(),
                        group.GetUnsigneds(), group.GetFloats()):
            for item in listing:
                # listings are (name, value) pairs
                names.add(item[0] if isinstance(item, (list, tuple)) else item)
        return name in names
    except Exception:
        return True  # unknown: treat as present, removal is harmless


def _selection_style():
    """Read the selection style — NOT POSSIBLE from Python in 1.1.4: the
    binding exposes only setSelectionStyle (Selection.cpp:2383), no
    getter.  Returns None to mean 'unreadable', never a style value.
    The setter path is verified instead (see _set_selection_style)."""
    return None


def _set_selection_style(style):
    try:
        import FreeCADGui as Gui
        Gui.Selection.setSelectionStyle(style)
        return True
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: could not set selection style (%s)\n" % exc
        )
        return False


def _parse_cfg(path):
    """Yield (group path under BaseApp/Preferences, name, type, value)."""
    tree = ET.parse(path)
    root = tree.getroot()

    def walk(group_elem, path_parts):
        for child in group_elem:
            if child.tag == "FCParamGroup":
                yield from walk(child, path_parts + [child.get("Name")])
            elif child.tag.startswith("FC"):
                # NOTE: FCText stores its value as element TEXT
                # (<FCText Name="...">value</FCText>); the other types use
                # a Value="..." attribute.
                raw = child.text if child.tag == "FCText" else child.get("Value")
                yield ("/".join(path_parts), child.get("Name"),
                       child.tag, raw)

    # .cfg layout: FCParameters > FCParamGroup Root > BaseApp > Preferences > ...
    root_group = root.find("./FCParamGroup[@Name='Root']")
    base = root_group.find("./FCParamGroup[@Name='BaseApp']")
    prefs = base.find("./FCParamGroup[@Name='Preferences']")
    yield from walk(prefs, [])


def _coerce(ptype, raw):
    if ptype == "FCText":
        return (raw or "").strip()
    if ptype == "FCBool":
        return raw == "1"
    if ptype in ("FCInt", "FCUInt"):
        return int(raw)
    if ptype == "FCFloat":
        return float(raw)
    raise ValueError("unknown parameter type %r" % ptype)


# --- Ribbon layout (piece (a)) ------------------------------------------------
# Modern-style task panels for FreeCAD-Ribbon, shipped as DATA only:
# Resources/RibbonStructure-Modern.json.  No Ribbon code is vendored or copied
# (Ribbon is GPL-3.0; copying it would GPL-3.0 this workbench too) and Ribbon
# stays an optional dependency (package.xml).  The layout is a MERGE file,
# not a full RibbonStructure.json: apply_ribbon_layout() merges only its
# sections (ignoredToolbars, newPanels, workbenches panel entries) into the
# live RibbonStructure.json, backing that file up first.  The user's other
# ribbon settings are preserved.
#
# What the layout can and cannot do (verified against Ribbon v1.11.20,
# FCBinding.createModernMenu / buildPanels / CreatePanel):
# - CAN: task-grouped panels (newPanels, names ending _newPanel) on a
#   workbench's tab, with cross-workbench commands (Ribbon activates the
#   owning workbench when building the button), large/small sizes and a
#   display title from workbenches[WB][toolbars][panel].
# - CANNOT: task TABS.  Ribbon builds exactly one tab per installed
#   workbench (tab title = workbench MenuText); a workbenches key that is
#   not a real workbench class gets no tab.  So the Modern grouping is at
#   PANEL level on the existing tabs (Part Design = Solid, Sketcher =
#   Sketch, Surface = Surface, Part = primitives/booleans).  True task tabs
#   need Ribbon upstream support or task workbenches (a piece-(c) decision).
# - The ribbon reads RibbonStructure.json once, when the ribbon widget is
#   constructed — so a file-only change used to need a restart.  A0a
#   removes that: the apply/revert now also rebuild the live ribbon
#   in-session (_rebuild_live_ribbon: reset isWbLoaded, hide the classic
#   toolbars, buildPanels for the current tab).  A live session also
#   PERSISTS its in-memory structure on every workbench switch
#   (FCBinding.buildPanels writes it back), which would silently discard
#   a file-only change — so apply/revert also merge the same change into
#   the live ribbon widget's in-memory structure when one exists
#   (best-effort; a restart still applies the visible change as a
#   fallback if the live rebuild fails).

RIBBON_LAYOUT_NAME = "RibbonStructure-Modern.json"
RIBBON_DATA_DIRNAME = "RibbonUI_Data"
RIBBON_STRUCTURE_NAME = "RibbonStructure.json"


def ribbon_layout_path():
    return os.path.join(_addon_dir(), "Resources", RIBBON_LAYOUT_NAME)


def _ribbon_data_dir():
    return os.path.join(App.getUserAppDataDir(), RIBBON_DATA_DIRNAME)


def _ribbon_structure_path():
    return os.path.join(_ribbon_data_dir(), RIBBON_STRUCTURE_NAME)


def _ribbon_addon_dir():
    """FreeCAD-Ribbon install dir (user Mod dir, where the Addon Manager
    puts it), or None."""
    candidate = os.path.join(
        App.getUserAppDataDir(), "Mod", "FreeCAD-Ribbon"
    )
    if os.path.isdir(candidate):
        return candidate
    return None


def ribbon_available():
    """(found, detail): True if Ribbon is installed and/or has a live
    structure file; False with a human-readable reason otherwise."""
    live = _ribbon_structure_path()
    if os.path.isfile(live):
        return True, "live structure found: %s" % live
    addon = _ribbon_addon_dir()
    if addon is not None:
        return True, (
            "Ribbon addon found at %s (no live structure yet; one will "
            "be seeded from Ribbon's own default on apply)" % addon
        )
    return False, (
        "FreeCAD-Ribbon is not installed (no Mod/FreeCAD-Ribbon folder "
        "and no RibbonUI_Data/RibbonStructure.json). Install it from "
        "the Addon Manager, restart FreeCAD once so Ribbon creates its "
        "structure file, then run this command again."
    )


def _load_live_structure():
    """Load the live RibbonStructure.json, seeding it from Ribbon's own
    shipped default (CreateStructure.txt) if Ribbon is installed but has
    never run.  Returns the parsed dict."""
    live = _ribbon_structure_path()
    if os.path.isfile(live):
        with open(live) as f:
            return json.load(f)
    addon = _ribbon_addon_dir()
    if addon is None:
        raise RuntimeError(ribbon_available()[1])
    seed = os.path.join(addon, "CreateStructure.txt")
    if not os.path.isfile(seed):
        raise RuntimeError(
            "FreeCAD-Ribbon is installed but neither a live "
            "RibbonStructure.json nor Ribbon's shipped default "
            "(CreateStructure.txt) could be found; start FreeCAD with "
            "Ribbon once, then run this command again."
        )
    data_dir = _ribbon_data_dir()
    if not os.path.isdir(data_dir):
        os.makedirs(data_dir)
    with open(seed) as f:
        return json.load(f)


def _merge_layout(live, layout):
    """Merge the Modern layout sections into a Ribbon structure dict
    (the live file's contents, or the live ribbon widget's in-memory
    dict).  Additive only: other workbenches, quick access, dropdowns
    and the user's own panels are preserved.  Returns
    (panels, commands, ignored_added)."""
    ignored = list(live.get("ignoredToolbars", []))
    added_ignored = 0
    for name in layout.get("ignoredToolbars", []):
        if name not in ignored:
            ignored.append(name)
            added_ignored += 1
    live["ignoredToolbars"] = ignored

    new_panels = live.get("newPanels", {})
    for wb, panels in layout.get("newPanels", {}).items():
        target = new_panels.setdefault(wb, {})
        for panel, commands in panels.items():
            target[panel] = commands
    ordered = {}
    for wb in sorted(new_panels, key=lambda k: (k == "Global", k)):
        ordered[wb] = new_panels[wb]
    live["newPanels"] = ordered

    workbenches = live.setdefault("workbenches", {})
    panels_total = 0
    commands_total = 0
    for wb, spec in layout.get("workbenches", {}).items():
        wb_entry = workbenches.setdefault(wb, {})
        toolbars = wb_entry.setdefault("toolbars", {})
        for panel, panel_spec in spec.get("toolbars", {}).items():
            toolbars[panel] = panel_spec
            panels_total += 1
            commands_total += len(panel_spec.get("order", []))
    return panels_total, commands_total, added_ignored


def _unmerge_layout(live, layout):
    """Remove the Modern layout sections from a Ribbon structure dict
    (the inverse of _merge_layout; used to sync a revert into the live
    ribbon widget).  Other entries are left untouched."""
    for name in layout.get("ignoredToolbars", []):
        if name in live.get("ignoredToolbars", []):
            live["ignoredToolbars"].remove(name)
    for wb, panels in layout.get("newPanels", {}).items():
        for panel in panels:
            if wb in live.get("newPanels", {}):
                live["newPanels"][wb].pop(panel, None)
    for wb, spec in layout.get("workbenches", {}).items():
        for panel in spec.get("toolbars", {}):
            toolbars = live.get("workbenches", {}).get(wb, {}).get("toolbars", {})
            toolbars.pop(panel, None)


def _live_ribbon():
    """The live ribbon widget (FCBinding.ModernMenu), or None if Ribbon
    is not loaded in this session."""
    try:
        import FreeCADGui as Gui
        import FCBinding

        mw = Gui.getMainWindow()
        if mw is None:
            return None
        menus = mw.findChildren(FCBinding.ModernMenu)
        return menus[0] if menus else None
    except Exception:
        return None


def _rebuild_live_ribbon():
    """A0a — force the live ribbon to rebuild from the merged structure,
    in-session, no restart.  Ribbon only rebuilds a tab's panels when
    the tab is first built (``buildPanels`` early-returns while
    ``isWbLoaded[tab]`` is True), and ``hideClassicToolbars`` is what
    actually hides the ignored stock toolbars — both normally run only
    on workbench activation.  So: mark every already-built tab
    not-loaded (each rebuilds lazily on its next activation, from the
    merged structure), REMOVE the current tab's stale panels first
    (``buildPanels`` only ADDS panels — it never removes them, so
    without this the pre-apply stock panels would stay visible next to
    the new Modern panels, and a revert would leave the Modern panels
    behind), hide the classic toolbars, and rebuild the current tab.
    Returns True if a live ribbon was rebuilt."""
    ribbon = _live_ribbon()
    if ribbon is None:
        return False
    try:
        loaded = getattr(ribbon, "isWbLoaded", None)
        if isinstance(loaded, dict):
            for tab in list(loaded):
                loaded[tab] = False
        _remove_stale_ribbon_panels(ribbon)
        ribbon.hideClassicToolbars()
        ribbon.buildPanels()
        try:
            import FreeCADGui as Gui

            Gui.updateGui()
        except Exception:
            pass
        return True
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: could not rebuild the live ribbon (%s); "
            "restart FreeCAD to see the new panels.\n" % exc
        )
        return False


def _remove_stale_ribbon_panels(ribbon):
    """Remove the current tab's panels that the merged structure no
    longer wants: stock panels whose toolbar is now in
    ``ignoredToolbars`` (apply), and ``_newPanel`` panels that are no
    longer in the structure's ``newPanels`` for this workbench (revert).
    Uses Ribbon's own removal (``currentCategory().removePanel`` +
    ``deleteLater``); Ribbon built-ins (Structure, Views, the global
    Tools panel) are never in either set, so they are left alone.
    Best-effort: a failure here only leaves stale panels visible until
    the next restart."""
    try:
        from PySide import QtWidgets

        category = ribbon.currentCategory()
        if category is None:
            return
        structure = getattr(ribbon, "ribbonStructure", {}) or {}
        ignored = set(
            name.lower()
            for name in structure.get("ignoredToolbars", [])
        )
        try:
            bar = ribbon.tabBar()
            workbench_name = bar.tabData(bar.currentIndex())
        except Exception:
            workbench_name = None
        new_panels = structure.get("newPanels", {}) or {}
        wanted_new = set(new_panels.get(workbench_name, {}))
        wanted_new |= set(new_panels.get("Global", {}))
        removed = []
        for objname, panel in list(category.panels().items()):
            if objname.lower() in ignored or (
                objname.endswith("_newPanel")
                and objname not in wanted_new
            ):
                try:
                    category.removePanel(objname)
                    panel.deleteLater()
                    removed.append(objname)
                except Exception:
                    continue
        if removed:
            # Let the deferred deletes land before buildPanels runs:
            # it skips any toolbar already in panels().
            try:
                QtWidgets.QApplication.processEvents()
            except Exception:
                pass
            App.Console.PrintMessage(
                "ModernDisplay: removed %d stale ribbon panel(s) from "
                "the live tab: %s.\n" % (len(removed), removed)
            )
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: could not remove stale ribbon panels "
            "(%s); they will clear on restart.\n" % exc
        )


def _sync_live_ribbon(layout, revert=False):
    """Best-effort sync of the live ribbon widget's in-memory structure
    after an apply (merge the layout in) or a revert (merge it out).
    Returns True if a live ribbon was synced.  A failure is non-fatal:
    the file change still stands and a restart applies it."""
    ribbon = _live_ribbon()
    if ribbon is None:
        return False
    try:
        if revert:
            _unmerge_layout(ribbon.ribbonStructure, layout)
        else:
            _merge_layout(ribbon.ribbonStructure, layout)
        return True
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: could not sync the live ribbon structure "
            "(%s); restart FreeCAD before switching workbenches.\n" % exc
        )
        return False


def apply_ribbon_layout():
    """Merge the Modern layout into the live RibbonStructure.json.

    Backs the live file up first (timestamped, Ribbon's own Backups
    convention).  Returns a summary dict.  A0a: the live ribbon is
    rebuilt in-session by the apply, so the new panels appear and the
    ignored stock toolbars hide WITHOUT a restart.
    """
    layout_file = ribbon_layout_path()
    if not os.path.isfile(layout_file):
        raise RuntimeError(
            "Modern ribbon layout not found: %s" % layout_file
        )
    with open(layout_file) as f:
        layout = json.load(f)

    live = _load_live_structure()
    live_path = _ribbon_structure_path()

    # 1. Back up the previous live file (if one exists) before touching it.
    backup_path = None
    if os.path.isfile(live_path):
        backup_dir = os.path.join(_ribbon_data_dir(), "Backups")
        if not os.path.isdir(backup_dir):
            os.makedirs(backup_dir)
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = os.path.join(
            backup_dir,
            "RibbonStructure_%s_before-ModernDisplay.json" % stamp,
        )
        # Two applies in the same second must not overwrite each other.
        # "_2" (not "-2") so name order still matches creation order.
        suffix = 2
        while os.path.exists(backup_path):
            backup_path = os.path.join(
                backup_dir,
                "RibbonStructure_%s_before-ModernDisplay_%d.json"
                % (stamp, suffix),
            )
            suffix += 1
        shutil.copy(live_path, backup_path)

    # 2. Merge the layout into the file dict (additive; the user's other
    # ribbon settings are preserved).
    panels_total, commands_total, added_ignored = _merge_layout(live, layout)

    # 3. Write back (indent=4 is Ribbon's own convention).
    data_dir = _ribbon_data_dir()
    if not os.path.isdir(data_dir):
        os.makedirs(data_dir)
    with open(live_path, "w") as f:
        json.dump(live, f, indent=4)

    # 4. Sync the live ribbon widget's in-memory structure too, so a
    # workbench switch in this session (which persists that structure)
    # cannot discard the change.
    _sync_live_ribbon(layout)

    # 5. A0a: rebuild the live ribbon NOW, in-session — the panels
    # appear and the ignored stock toolbars hide without a restart.
    rebuilt = _rebuild_live_ribbon()

    App.Console.PrintMessage(
        "ModernDisplay: applied Modern ribbon layout (%d panels, %d "
        "commands on Part Design / Sketcher / Part / Surface tabs; %d "
        "standard toolbars hidden). Previous structure backed up to %s. "
        "%s\n"
        % (panels_total, commands_total, added_ignored, backup_path,
           "Live ribbon rebuilt — no restart needed."
           if rebuilt else
           "No live ribbon in this session — restart FreeCAD for the "
           "new panels to appear.")
    )
    return {
        "panels": panels_total,
        "commands": commands_total,
        "ignored_added": added_ignored,
        "backup": backup_path,
        "live": live_path,
        "restart_required": False,
        "live_rebuilt": rebuilt,
    }


def revert_ribbon_layout():
    """Restore the most recent pre-ModernDisplay RibbonStructure backup.
    Returns the backup path restored.  A0a: the live ribbon is rebuilt
    in-session too, so the previous panels return without a restart."""
    backup_dir = os.path.join(_ribbon_data_dir(), "Backups")
    candidates = []
    if os.path.isdir(backup_dir):
        for name in os.listdir(backup_dir):
            # Matches both "..._before-ModernDisplay.json" and the
            # same-second "..._before-ModernDisplay_2.json" form.
            if (
                name.startswith("RibbonStructure_")
                and "_before-ModernDisplay" in name
                and name.endswith(".json")
            ):
                candidates.append(os.path.join(backup_dir, name))
    if not candidates:
        raise RuntimeError(
            "No ModernDisplay ribbon backup found in %s; nothing to "
            "revert (the layout may never have been applied)." % backup_dir
        )
    # Newest by modification time (name order is not reliable when two
    # applies land in the same second).
    candidates.sort(key=lambda p: os.path.getmtime(p))
    backup_path = candidates[-1]
    shutil.copy(backup_path, _ribbon_structure_path())
    # Consume the backup so a second revert steps one apply further back
    # instead of restoring the same file again.  The file is kept (with a
    # .restored suffix, so it is no longer a revert candidate) for
    # forensics, not deleted.
    try:
        os.rename(backup_path, backup_path + ".restored")
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: could not retire used ribbon backup %s (%s)\n"
            % (backup_path, exc)
        )
    # Sync the live ribbon widget too, so a workbench switch in this
    # session cannot write the un-reverted panels back to disk.
    try:
        with open(ribbon_layout_path()) as f:
            _sync_live_ribbon(json.load(f), revert=True)
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: could not sync the live ribbon structure "
            "after revert (%s); restart FreeCAD before switching "
            "workbenches.\n" % exc
        )
    # A0a: rebuild the live ribbon now, so the revert is visible
    # without a restart.
    _rebuild_live_ribbon()
    App.Console.PrintMessage(
        "ModernDisplay: ribbon structure restored from %s (live "
        "ribbon rebuilt — no restart needed).\n" % backup_path
    )
    return backup_path


# --- public actions ---------------------------------------------------------

def apply_pack():
    """Apply the ModernDisplay preference pack (explicit action only).

    Records pre-pack values first, merges the .cfg parameters, then sets
    the runtime selection style to Greedy (drag-select touches count).
    Returns the number of parameters written.
    """
    cfg = pack_cfg_path()
    if not os.path.isfile(cfg):
        raise IOError("ModernDisplay pack not found: %s" % cfg)

    entries = list(_parse_cfg(cfg))

    # 1. Back up current values (or absence) for everything we will touch.
    backup = {"params": {}, "selection_style": _selection_style()}
    for group_path, name, ptype, _raw in entries:
        group = _group(group_path)
        key = group_path + "/" + name
        if _has(group, name):
            backup["params"][key] = {
                "group": group_path, "name": name, "type": ptype,
                "value": _get(group, name, ptype),
            }
        else:
            backup["params"][key] = {
                "group": group_path, "name": name, "type": ptype,
                "absent": True,
            }
    with open(_backup_path(), "w") as f:
        json.dump(backup, f, indent=1, sort_keys=True)

    # 2. Merge the pack.
    for group_path, name, ptype, raw in entries:
        _set(_group(group_path), name, ptype, _coerce(ptype, raw))

    # 3. Selection style is runtime-only, not a parameter.
    _set_selection_style(GREEDY_SELECTION)

    App.Console.PrintMessage(
        "ModernDisplay: applied preference pack '%s' (%d parameters, "
        "navigation Blender, theme FreeCAD Dark, overlay on). "
        "Previous values saved to %s; run Revert to original defaults "
        "to undo.\n" % (PACK_NAME, len(entries), _backup_path())
    )
    return len(entries)


def apply_alternative_nav():
    """Switch navigation to the alternative mapping (Q2): Revit style =
    middle-mouse pan, Shift+middle orbit, wheel zoom, zoom at cursor,
    drag-at-cursor rotation.  Theme/colours are untouched."""
    view = _group("View")
    view.SetString("NavigationStyle", ALTERNATIVE_NAV["NavigationStyle"])
    view.SetBool("ZoomAtCursor", ALTERNATIVE_NAV["ZoomAtCursor"])
    view.SetInt("RotationMode", ALTERNATIVE_NAV["RotationMode"])
    App.Console.PrintMessage(
        "ModernDisplay: alternative navigation applied "
        "(RevitNavigationStyle: middle-mouse pan, Shift+middle orbit, "
        "wheel zoom, zoom at cursor, drag-at-cursor rotation).\n"
    )


def revert_to_stock():
    """Undo apply_pack(): restore the backed-up pre-pack values, or, if no
    backup exists, remove the pack's parameters so FreeCAD's code defaults
    apply again.  Also restores Normal selection.  Returns True on success.
    """
    backup = None
    if os.path.isfile(_backup_path()):
        with open(_backup_path()) as f:
            backup = json.load(f)

    restored = 0
    if backup is not None:
        for key in sorted(backup.get("params", {})):
            entry = backup["params"][key]
            group = _group(entry["group"])
            if entry.get("absent"):
                try:
                    _remove(group, entry["name"], entry["type"])
                except Exception as exc:
                    App.Console.PrintWarning(
                        "ModernDisplay: could not remove %s (%s)\n"
                        % (key, exc)
                    )
                    continue
            else:
                _set(group, entry["name"], entry["type"], entry["value"])
            restored += 1
        old_style = backup.get("selection_style")
        if old_style is not None:
            _set_selection_style(old_style)
        else:
            # Prior style is unreadable from Python (setter-only API);
            # stock default is NormalSelection.
            _set_selection_style(NORMAL_SELECTION)
    else:
        for group_path, name, ptype in PACK_PARAMS:
            try:
                _remove(_group(group_path), name, ptype)
                restored += 1
            except Exception as exc:
                App.Console.PrintWarning(
                    "ModernDisplay: could not remove %s/%s (%s)\n"
                    % (group_path, name, exc)
                )
        _set_selection_style(NORMAL_SELECTION)

    App.Console.PrintMessage(
        "ModernDisplay: reverted %d parameters to %s.\n"
        % (restored, "pre-pack values" if backup is not None else "original defaults")
    )
    return True


def read_back():
    """Current values of every pack parameter + selection style, for checks."""
    out = {}
    for group_path, name, ptype in PACK_PARAMS:
        group = _group(group_path)
        out[group_path + "/" + name] = (
            _get(group, name, ptype) if _has(group, name) else "<ABSENT>"
        )
    out["SelectionStyle"] = (
        "unreadable: no Python getter in 1.1.4 (setter-only API; "
        "see _selection_style)"
    )
    return out


# --- Piece (c): PieMenu presets + SearchBar defaults -----------------------
# Presets/defaults ship as DATA (Resources/PieMenu-Modern.json,
# Resources/SearchBar-Modern.json).  Nothing is copied from PieMenu or
# SearchBar: the apply functions only write the addons' own public
# parameters — the same keys their own code writes (PieMenu's
# setDefaultPie(): ToolList '.,.'-joined, Radius/Button/Shape/TriggerMode/
# HoverDelay/EnableShorcut/DisplayPreselect/ShortcutLabelSize, IndexList,
# CurrentPie, GlobalShortcutKey; SearchBar's Parameters_SearchBar and
# MouseBar.py: the Mod/SearchBar bools and the Preferences/Shortcut
# 'SearchBar' hotkey).  Depending on both addons is fine; copying their
# code is not (SearchBar's license is still conflicted: LICENSE file
# LGPL-2.1 vs package.xml CCOv1; PieMenu's LICENSE text is confirmed at
# License/lgpl-2.1.txt, LGPL-2.1).

PIEMENU_PRESET_NAME = "PieMenu-Modern.json"
SEARCHBAR_DEFAULTS_NAME = "SearchBar-Modern.json"
PIEMENU_BACKUP_NAME = "ModernDisplay-piemenu-backup.json"
SEARCHBAR_BACKUP_NAME = "ModernDisplay-searchbar-backup.json"


# --- PieMenu presets ---------------------------------------------------------

def piemenu_preset_path():
    return os.path.join(_addon_dir(), "Resources", PIEMENU_PRESET_NAME)


def _piemenu_addon_dir():
    candidate = os.path.join(
        App.getUserAppDataDir(), "Mod", "PieMenu"
    )
    return candidate if os.path.isdir(candidate) else None


def piemenu_available():
    if _piemenu_addon_dir() is not None:
        return True, "PieMenu addon found"
    return False, (
        "PieMenu is not installed (no Mod/PieMenu folder). Install it "
        "from the Addon Manager (Grubuntu fork), restart FreeCAD once, "
        "then run this command again."
    )


def _piemenu_backup_path():
    return os.path.join(
        App.getUserAppDataDir(), PIEMENU_BACKUP_NAME
    )


def _param_has(group, name):
    """True if a string/int/bool/float parameter is present (set)."""
    try:
        for listing in (group.GetStrings(), group.GetBools(),
                        group.GetInts(), group.GetUnsigneds(),
                        group.GetFloats()):
            for item in listing:
                if (item[0] if isinstance(item, (list, tuple)) else item) == name:
                    return True
        return False
    except Exception:
        return False


def apply_piemenu_presets():
    """Write the Modern PieMenu preset (Resources/PieMenu-Modern.json)
    into PieMenu's own parameters.  Existing user menus are untouched;
    a 'Modern' menu is added at the next free index (or its ToolList
    updated if one already exists).  CurrentPie is set to 'Modern' so
    TAB opens it; the other main keys are set only when absent, so a
    user's own PieMenu setup is not overwritten.  Previous values are
    backed up to <user app data>/ModernDisplay-piemenu-backup.json.
    Returns a summary dict.  NOTE: PieMenu registers its per-menu
    commands (Gui.addCommand 'PieMenu_<name>') when its workbench
    starts, so the new menu appears after a FreeCAD restart."""
    preset_file = piemenu_preset_path()
    if not os.path.isfile(preset_file):
        raise RuntimeError("PieMenu preset not found: %s" % preset_file)
    found, detail = piemenu_available()
    if not found:
        raise RuntimeError(detail)
    with open(preset_file) as f:
        preset = json.load(f)

    main = App.ParamGet("User parameter:BaseApp/PieMenu")
    index = App.ParamGet("User parameter:BaseApp/PieMenu/Index")

    # Previous values (for revert).
    backup = {"main": {}, "main_types": {}, "menus": {}}
    raw_list = index.GetString("IndexList", "")
    index_list = (
        list(map(int, raw_list.split(".,."))) if raw_list else []
    )
    backup["index_list"] = raw_list
    for key, value in preset.get("main", {}).items():
        backup["main_types"][key] = type(value).__name__
        if _param_has(main, key):
            getter = {
                str: main.GetString, bool: main.GetBool,
                int: main.GetInt, float: main.GetFloat,
            }[type(value)]
            backup["main"][key] = getter(key)
        else:
            backup["main"][key] = None  # absent

    applied = []
    for menu in preset.get("menus", []):
        name = menu["name"]
        existing = None
        for i in index_list:
            if index.GetString(str(i), "") == name:
                existing = i
                break
        if existing is None:
            new_index = (max(index_list) + 1) if index_list else 0
            group = index.GetGroup(str(new_index))
            backup["menus"][name] = {
                "index": new_index, "existed": False,
                "tool_list": None,
            }
            index_list.append(new_index)
        else:
            new_index = existing
            group = index.GetGroup(str(new_index))
            backup["menus"][name] = {
                "index": new_index, "existed": True,
                "tool_list": group.GetString("ToolList", ""),
            }
        index.SetString(str(new_index), name)
        group.SetString("ToolList", ".,.".join(menu["tools"]))
        group.SetInt("Radius", int(menu.get("radius", 80)))
        group.SetInt("Button", int(menu.get("button", 32)))
        group.SetString("Shape", menu.get("shape", "Pie"))
        group.SetString("TriggerMode", menu.get("triggerMode", "Press"))
        group.SetInt("HoverDelay", int(menu.get("hoverDelay", 100)))
        group.SetBool(
            "EnableShorcut", bool(menu.get("enableShortcut", False))
        )
        group.SetBool(
            "DisplayPreselect", bool(menu.get("displayPreselect", False))
        )
        group.SetInt(
            "ShortcutLabelSize", int(menu.get("shortcutLabelSize", 8))
        )
        applied.append((name, new_index, len(menu["tools"])))

    index.SetString("IndexList", ".,.".join(str(i) for i in index_list))

    # CurrentPie always points at Modern (the point of the preset);
    # the other main keys only when the user has not set them.
    main.SetString("CurrentPie", "Modern")
    for key, value in preset.get("main", {}).items():
        if key == "CurrentPie":
            continue
        if backup["main"].get(key) is None:
            setter = {
                str: main.SetString, bool: main.SetBool,
                int: main.SetInt, float: main.SetFloat,
            }[type(value)]
            setter(key, value)

    with open(_piemenu_backup_path(), "w") as f:
        json.dump(backup, f, indent=1, sort_keys=True)
    App.saveParameter()
    App.Console.PrintMessage(
        "ModernDisplay: applied PieMenu preset (%d menu(s): %s). "
        "Previous values saved to %s. RESTART FreeCAD for the new "
        "menu command to register; then TAB opens the Modern menu.\n"
        % (
            len(applied),
            ", ".join("%s (%d tools)" % (n, c) for n, _i, c in applied),
            _piemenu_backup_path(),
        )
    )
    return {
        "menus": applied,
        "backup": _piemenu_backup_path(),
        "restart_required": True,
    }


def revert_piemenu_presets():
    """Undo apply_piemenu_presets(): restore the backed-up IndexList /
    CurrentPie / ToolLists; remove a Modern menu this piece added."""
    if not os.path.isfile(_piemenu_backup_path()):
        raise RuntimeError(
            "No PieMenu preset backup found at %s; nothing to revert."
            % _piemenu_backup_path()
        )
    with open(_piemenu_backup_path()) as f:
        backup = json.load(f)
    main = App.ParamGet("User parameter:BaseApp/PieMenu")
    index = App.ParamGet("User parameter:BaseApp/PieMenu/Index")
    for name, entry in backup.get("menus", {}).items():
        i = entry["index"]
        if entry.get("existed"):
            group = index.GetGroup(str(i))
            group.SetString("ToolList", entry.get("tool_list") or "")
            index.SetString(str(i), name)
        else:
            try:
                index.RemGroup(str(i))
            except Exception:
                pass
            try:
                index.RemString(str(i))
            except Exception:
                pass
    index.SetString("IndexList", backup.get("index_list") or "")
    for key, value in backup.get("main", {}).items():
        if value is None:
            remover = {
                "str": main.RemString, "bool": main.RemBool,
                "int": main.RemInt, "float": main.RemFloat,
            }[backup.get("main_types", {}).get(key, "str")]
            try:
                remover(key)
            except Exception:
                pass
        else:
            setter = {
                str: main.SetString, bool: main.SetBool,
                int: main.SetInt, float: main.SetFloat,
            }[type(value)]
            setter(key, value)
    App.saveParameter()
    App.Console.PrintMessage(
        "ModernDisplay: PieMenu preset reverted (restored pre-preset "
        "IndexList / CurrentPie / ToolLists).\n"
    )
    return True


# --- SearchBar defaults ------------------------------------------------------

def searchbar_defaults_path():
    return os.path.join(_addon_dir(), "Resources", SEARCHBAR_DEFAULTS_NAME)


def _searchbar_addon_dir():
    candidate = os.path.join(
        App.getUserAppDataDir(), "Mod", "SearchBar"
    )
    return candidate if os.path.isdir(candidate) else None


def searchbar_available():
    if _searchbar_addon_dir() is not None:
        return True, "SearchBar addon found"
    return False, (
        "SearchBar is not installed (no Mod/SearchBar folder). "
        "Install it from the Addon Manager, restart FreeCAD once, "
        "then run this command again."
    )


def _searchbar_backup_path():
    return os.path.join(
        App.getUserAppDataDir(), SEARCHBAR_BACKUP_NAME
    )


# --- A2.2: automate the SearchBar workaround --------------------------------
# SearchBar 1.8.3 has an upstream fresh-profile bug: the first search on
# a profile with no cache comes back empty — its toolbar scan crashes on
# workbenches that have never been activated.  The documented workaround
# (activate all 20 workbenches once) is what SearchBar's OWN
# RefreshTools.refreshToolbars(doLoadAllWorkbenches=True) does
# (loadAllWorkbenches + writeCacheTools).  This piece calls that function
# — depending on SearchBar, not copying it — on the first SearchBar use
# in this layer's flow, which is applying the SearchBar defaults (that
# is what binds the S hotkey; S does nothing before the apply).  The
# cache file is the signal: if it already exists, there is nothing to
# warm.  Deliberately NOT warmed on plain workbench activation: that
# would silently activate every workbench (including BIM, whose welcome
# dialog would pop uninvited on a real profile) just for loading the
# workbench.  Warming belongs to the explicit SearchBar setup action.

def searchbar_cache_path():
    """SearchBar's own cache file (RefreshTools.cachePath)."""
    return os.path.join(App.getUserAppDataDir(), "Cache_SearchBarMod")


def searchbar_cache_exists():
    return os.path.isfile(searchbar_cache_path())


def warm_searchbar_cache(force=False):
    """Activate all workbenches once via SearchBar's own
    RefreshTools.refreshToolbars(True), so the first S search finds
    commands on a fresh profile.  Returns a summary dict.  GUI only:
    RefreshTools shows a progress dialog and activates workbenches.
    Raises RuntimeError when SearchBar is absent."""
    import time

    found, detail = searchbar_available()
    if not found:
        raise RuntimeError(detail)
    if not force and searchbar_cache_exists():
        return {"warmed": False, "reason": "cache already exists"}
    try:
        import FreeCADGui as Gui
    except Exception:
        return {"warmed": False,
                "reason": "no GUI in this session"}
    addon_dir = _searchbar_addon_dir()
    if addon_dir not in sys.path:
        sys.path.insert(0, addon_dir)
    # Providers live in SearchBar's BuiltInSearchResults, imported
    # lazily by GetItemGroups.getItemGroups() on the first search-box
    # focus.  A warm that only calls refreshToolbars() would gather
    # ZERO providers and write an empty cache ("[]", 2 bytes — seen
    # live 2026-12-02).  Import it first (depend, don't copy) so the
    # four providers (refreshTools, document, toolbar, param) are
    # registered before the gather runs.
    import BuiltInSearchResults  # noqa: F401  (registers providers)
    import SearchResults

    provider_count = len(SearchResults.resultProvidersCached)
    if provider_count == 0:
        raise RuntimeError(
            "SearchBar result providers are empty even after "
            "importing BuiltInSearchResults; refusing to write an "
            "empty cache"
        )
    import RefreshTools

    started = time.perf_counter()
    count = len(Gui.listWorkbenches())
    RefreshTools.refreshToolbars(True)
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    warmed = searchbar_cache_exists()
    App.Console.PrintMessage(
        "ModernDisplay: SearchBar cache warmed (%d workbenches "
        "activated, %d providers, %.0f ms; cache %s).\n"
        % (count, provider_count, elapsed_ms,
           "written" if warmed else "NOT written — check the log")
    )
    return {"warmed": warmed, "workbenches": count,
            "providers": provider_count, "ms": elapsed_ms}


def apply_searchbar_defaults():
    """Write the Modern SearchBar defaults
    (Resources/SearchBar-Modern.json) into SearchBar's own parameters.
    Previous values (or absence) are backed up to <user app data>/
    ModernDisplay-searchbar-backup.json.  Takes effect on the next
    SearchBar popup / toolbar build; no restart needed for the
    parameters themselves (the SearchBar command is registered when
    SearchBar's workbench starts).  Returns the number of parameters
    written."""
    defaults_file = searchbar_defaults_path()
    if not os.path.isfile(defaults_file):
        raise RuntimeError(
            "SearchBar defaults not found: %s" % defaults_file
        )
    found, detail = searchbar_available()
    if not found:
        raise RuntimeError(detail)
    with open(defaults_file) as f:
        defaults = json.load(f)

    params = App.ParamGet("User parameter:BaseApp/Preferences/Mod/SearchBar")
    shortcuts = App.ParamGet("User parameter:BaseApp/Preferences/Shortcut")
    backup = {"params": {}, "shortcut": None}
    count = 0
    for key, value in defaults.get("params", {}).items():
        if _param_has(params, key):
            backup["params"][key] = params.GetBool(key)
        else:
            backup["params"][key] = None
        params.SetBool(key, bool(value))
        count += 1
    if _param_has(shortcuts, "SearchBar"):
        backup["shortcut"] = shortcuts.GetString("SearchBar")
    else:
        backup["shortcut"] = None
    shortcuts.SetString("SearchBar", defaults.get("shortcut", "S"))
    count += 1
    with open(_searchbar_backup_path(), "w") as f:
        json.dump(backup, f, indent=1, sort_keys=True)
    App.saveParameter()
    App.Console.PrintMessage(
        "ModernDisplay: applied SearchBar defaults (%d parameters, "
        "hotkey '%s'). Previous values saved to %s.\n"
        % (count, defaults.get("shortcut", "S"), _searchbar_backup_path())
    )
    # A2.2: this apply IS the first SearchBar use (it binds S), so warm
    # the cache now — the first S search then works on a fresh profile.
    # GUI only; headless applies skip the warm and log it.
    try:
        import FreeCADGui  # noqa: F401  (presence check only)

        warm_searchbar_cache()
    except ImportError:
        App.Console.PrintMessage(
            "ModernDisplay: SearchBar cache not warmed (no GUI in "
            "this session); the first GUI search warms it via the "
            "menu command.\n"
        )
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: SearchBar cache warm failed (%s); the "
            "first S search may come back empty until the workbenches "
            "have been activated once.\n" % exc
        )
    return count


def revert_searchbar_defaults():
    """Undo apply_searchbar_defaults(): restore the backed-up values
    (absent parameters are removed again)."""
    if not os.path.isfile(_searchbar_backup_path()):
        raise RuntimeError(
            "No SearchBar defaults backup found at %s; nothing to "
            "revert." % _searchbar_backup_path()
        )
    with open(_searchbar_backup_path()) as f:
        backup = json.load(f)
    params = App.ParamGet("User parameter:BaseApp/Preferences/Mod/SearchBar")
    shortcuts = App.ParamGet("User parameter:BaseApp/Preferences/Shortcut")
    for key, value in backup.get("params", {}).items():
        if value is None:
            try:
                params.RemBool(key)
            except Exception:
                pass
        else:
            params.SetBool(key, bool(value))
    if backup.get("shortcut") is None:
        try:
            shortcuts.RemString("SearchBar")
        except Exception:
            pass
    else:
        shortcuts.SetString("SearchBar", backup["shortcut"])
    App.saveParameter()
    App.Console.PrintMessage(
        "ModernDisplay: SearchBar defaults reverted.\n"
    )
    return True
