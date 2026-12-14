# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay command logic: the Gui command classes, selection-
driven workbench switching, the selection status readout, the
delete guard, and the Settings toggle accessors.

The preference-pack / addon-defaults cluster (pack apply/revert,
alternative navigation, ribbon layout merge, PieMenu/SearchBar
presets) was split into ModernDisplayPacks.py in R-18; every name
from that module is re-exported below, so ModernDisplayCmd.<name>
paths keep resolving to the same objects as
ModernDisplayPacks.<name>.  Shim direction is Cmd -> Packs only.
"""

import FreeCAD as App

import ModernDisplayRegistry as _Registry

# R-18 shim: re-export the preference-pack / addon-defaults cluster
# from its new home.  These are the same objects, not copies.
from ModernDisplayPacks import (  # noqa: F401
    PACK_NAME,
    NORMAL_SELECTION,
    GREEDY_SELECTION,
    PACK_PARAMS,
    ALTERNATIVE_NAV,
    RIBBON_LAYOUT_NAME,
    RIBBON_DATA_DIRNAME,
    RIBBON_STRUCTURE_NAME,
    PIEMENU_PRESET_NAME,
    SEARCHBAR_DEFAULTS_NAME,
    PIEMENU_BACKUP_NAME,
    SEARCHBAR_BACKUP_NAME,
    _addon_dir,
    pack_cfg_path,
    _backup_path,
    _group,
    _get,
    _set,
    _remove,
    _has,
    _selection_style,
    _set_selection_style,
    _parse_cfg,
    _coerce,
    ribbon_layout_path,
    _ribbon_data_dir,
    _ribbon_structure_path,
    _ribbon_addon_dir,
    ribbon_available,
    _load_live_structure,
    _merge_layout,
    _unmerge_layout,
    _live_ribbon,
    _rebuild_live_ribbon,
    _remove_stale_ribbon_panels,
    _sync_live_ribbon,
    apply_ribbon_layout,
    revert_ribbon_layout,
    apply_pack,
    apply_alternative_nav,
    revert_to_stock,
    read_back,
    piemenu_preset_path,
    _piemenu_addon_dir,
    piemenu_available,
    _piemenu_backup_path,
    _param_has,
    apply_piemenu_presets,
    revert_piemenu_presets,
    searchbar_defaults_path,
    _searchbar_addon_dir,
    searchbar_available,
    _searchbar_backup_path,
    searchbar_cache_path,
    searchbar_cache_exists,
    warm_searchbar_cache,
    apply_searchbar_defaults,
    revert_searchbar_defaults,
)

# --- Piece (c): PieMenu presets + SearchBar defaults + selection-driven
# switching ---------------------------------------------------------------
# (The preset/defaults half of piece (c) lives in
# ModernDisplayPacks.py since R-18.)
#
# TASK TABS — the piece-(a) decision, settled here.  Ribbon v1.11.20
# builds exactly ONE tab per installed workbench (FCBinding.
# createModernMenu iterates Gui.listWorkbenches(); tab title = workbench
# MenuText; tab click -> Gui.activateWorkbench(wbNameMapping[tab])).
# There is no task-tab mechanism: no API selects a tab except by
# activating its workbench (ModernMenu.updateCurrentTab() sets the tab
# from Gui.activeWorkbench()).  So true "Solid"/"Sketch" task tabs do
# NOT exist and are NOT faked here.  The shipped behaviour is:
# task PANELS on the existing workbench tabs (piece (a)) + selection-
# driven WORKBENCH activation (below), which moves the ribbon tab as a
# consequence.  The D3 measurement is therefore "the tab follows the
# selection" — the switch is triggered by a selection change, not by
# the user clicking a tab or a workbench.  That is honest: the transport
# is workbench activation because Ribbon offers no other tab API.
# A task workbench per tab (e.g. a fake "Solid" workbench) was
# considered and rejected: it would duplicate workbench registrations,
# fight Ribbon's per-workbench panel mapping, and mislead the user
# about which workbench is actually active.

# Selection -> workbench mapping.  Order matters only for documentation;
# classification is by TypeId prefix / exact type, first match wins.
# Sketch (incl. a sketch inside a Body) -> Sketcher tab; PartDesign
# Body/feature -> Part Design tab; Surface-built features -> Surface
# tab; anything else Part::* -> Part tab; Assembly::* -> Assembly
# tab while the Assembly tools toggle is on (ASM-1; off restores
# the pre-ASM-1 no-switch exactly).  Everything else (App::Part,
# datum-only picks, Draft, ...) -> None: no switch, the current
# tab stays.  Empty selection never switches either.
SURFACE_TYPEIDS = (
    "Part::GeomFillSurface",
    "Part::RuledSurface",
    "Part::BlendCurve",
)


def classify_object(obj):
    """Target workbench class name for a selected object, or None for
    'do not switch'.  Pure TypeId logic — no GUI needed, unit-testable
    from FreeCADCmd."""
    try:
        tid = obj.TypeId
    except Exception:
        return None
    if tid.startswith("Sketcher::"):
        return "SketcherWorkbench"
    if tid.startswith("PartDesign::"):
        return "PartDesignWorkbench"
    if tid in SURFACE_TYPEIDS or tid.startswith("Surface::"):
        return "SurfaceWorkbench"
    if tid.startswith("Part::"):
        return "PartWorkbench"
    if tid.startswith("Assembly::") and assembly_tools_enabled():
        return "AssemblyWorkbench"
    return None


def selection_switch_target(obj):
    """Public alias of classify_object (naming for the verify scripts)."""
    return classify_object(obj)


def _moderndisplay_param_group():
    return App.ParamGet(_Registry.PARAM_GROUP)


def selection_switching_explicit():
    """True if the user has EVER explicitly set the selection-switching
    toggle (via the menu command).  A0b: the persisted
    ``SelectionSwitching`` value alone cannot tell 'the user turned it
    off' from 'a stale False left in a reused profile' — the explicit
    marker is what distinguishes them."""
    try:
        return _param_has(
            _moderndisplay_param_group(), "SelectionSwitchingExplicit"
        )
    except Exception:
        return False


def selection_switching_enabled():
    """True unless the user explicitly toggled it off (persisted
    parameter; default True — the switching ships on, once the observer
    is installed by activating the Modern Display workbench or by the
    enable command).  A0b: when the toggle was never explicitly set, the
    answer is ON regardless of any stale stored value."""
    try:
        if not selection_switching_explicit():
            return True
        return bool(
            _moderndisplay_param_group().GetBool(
                _Registry.toggle("selection_switching")["param"], True
            )
        )
    except Exception:
        return True


def ensure_selection_switching_default():
    """A0b, run on workbench activation: if the toggle was never
    explicitly set, default it ON — repairing a stale ``False`` left in
    a reused profile (e.g. by an old verify run) instead of silently
    gating the switch off.  Logs the state visibly either way, so the
    effective state is never silent.  Returns the effective state."""
    explicit = selection_switching_explicit()
    if not explicit:
        stored = None
        try:
            stored = bool(
                _moderndisplay_param_group().GetBool(
                    _Registry.toggle("selection_switching")["param"], True
                )
            )
        except Exception:
            pass
        if stored is False:
            _moderndisplay_param_group().SetBool(
                _Registry.toggle("selection_switching")["param"], True
            )
            App.saveParameter()
            App.Console.PrintMessage(
                "ModernDisplay: selection-driven switching was OFF in "
                "this profile but was never explicitly set by the user "
                "(stale value) — defaulting ON. Toggle it off from the "
                "Modern Display menu to make OFF stick.\n"
            )
        else:
            App.Console.PrintMessage(
                "ModernDisplay: selection-driven switching ON (default; "
                "never explicitly set).\n"
            )
        return True
    state = selection_switching_enabled()
    App.Console.PrintMessage(
        "ModernDisplay: selection-driven switching %s (explicitly set "
        "by the user).\n" % ("ON" if state else "OFF")
    )
    return state


def set_selection_switching(enabled):
    _moderndisplay_param_group().SetBool(
        _Registry.toggle("selection_switching")["param"], bool(enabled)
    )
    # An explicit toggle through this function IS the user setting it.
    _moderndisplay_param_group().SetBool(
        "SelectionSwitchingExplicit", True
    )
    App.saveParameter()
    if enabled:
        install_selection_observer()
    App.Console.PrintMessage(
        "ModernDisplay: selection-driven ribbon switching %s.\n"
        % ("ON" if enabled else "OFF")
    )
    return bool(enabled)


def instant3d_enabled():
    """Instant3D drag-face editing on/off (persisted user parameter,
    default ON). The drag manager (ModernDisplayGuided) and the strip
    toggle read this; the parameter group + key are the shared
    contract with ModernDisplayGuided.drag_face_enabled."""
    try:
        return _moderndisplay_param_group().GetBool(_Registry.toggle("instant3d")["param"], True)
    except Exception:
        return True


def set_instant3d(enabled):
    """Set the Instant3D toggle and persist it. Enabling (re)installs
    the drag manager; disabling leaves it installed but inert (the
    manager checks this flag on every selection and drag)."""
    _moderndisplay_param_group().SetBool(_Registry.toggle("instant3d")["param"], bool(enabled))
    App.saveParameter()
    if enabled:
        install_drag_manager()
    App.Console.PrintMessage(
        "ModernDisplay: drag-face editing (Instant3D) %s.\n"
        % ("ON" if enabled else "OFF")
    )
    return bool(enabled)


def _active_workbench_name():
    """Class name (e.g. 'PartDesignWorkbench') of the active workbench,
    found by identity against Gui.listWorkbenches() — the workbench
    object exposes no stable 'name' attribute from Python."""
    import FreeCADGui as Gui

    active = Gui.activeWorkbench()
    for name, wb in Gui.listWorkbenches().items():
        if wb is active:
            return name
    # Fallback: the Python-visible class name is the workbench key for
    # both C++ workbenches (PartDesignWorkbench, ...) and Python ones
    # (ModernDisplayWorkbench) — verified live 2026-11-29.
    try:
        return type(active).__name__
    except Exception:
        pass
    for attr in ("name", "Name", "MenuText"):
        value = getattr(active, attr, None)
        if value:
            return value
    return None


# ---------------------------------------------------------------------------
# S14b — text + icons for Modern mode buttons (Neal, 2026-12-07)
# ---------------------------------------------------------------------------

# Fallback icon for every Modern mode command: the stock pixmap name
# the command's own GetResources Pixmap points at (every name
# verified resolving via Gui.getIcon, probes 2026-12-08).  The
# command owns its icon (GetResources "Pixmap"); this table is only
# the fallback for a button built before the command registered, so
# the strip never shows a bare label for a registered command.  The
# two MUST agree — the S14b core gate checks the table against every
# GetResources.  Split Body has no split icon in stock (it is a
# Pocket-UpToFace under the hood, but Pocket already owns that
# icon on the same strip), so it takes PartDesign_Boolean — the
# cut visual, not the implementation.
MODERN_COMMAND_ICONS = _Registry.icon_table()


def _menu_text_without_ellipsis(menu_text):
    """Menu text minus a trailing ellipsis (U+2026, or "...") — the
    ellipsis is a menu convention meaning "opens a dialog", not part
    of the command's name, and buttons do not carry it.  Pure;
    headless-testable."""
    text = (menu_text or "").strip()
    if text.endswith("…"):
        text = text[:-1].rstrip()
    elif text.endswith("..."):
        text = text[:-3].rstrip()
    return text


def modern_command_label(command):
    """Button label for ``command``: its menu name (MenuText minus
    the trailing ellipsis).  None when the command is not registered
    or there is no Gui (headless) — the caller falls back to its
    hardcoded label."""
    try:
        import FreeCADGui as Gui
    except Exception:
        return None
    try:
        cmd = Gui.Command.get(command)
        if cmd is None:
            return None
        return _menu_text_without_ellipsis(cmd.getInfo().get("menuText"))
    except Exception:
        return None


def modern_command_pixmap(command):
    """Pixmap name for ``command``: the live registry's pixmap first,
    else the fallback table.  "" when neither has one.  Headless-safe
    ("" without Gui)."""
    pixmap = ""
    try:
        import FreeCADGui as Gui

        cmd = Gui.Command.get(command)
        if cmd is not None:
            pixmap = cmd.getInfo().get("pixmap") or ""
    except Exception:
        pixmap = ""
    if not pixmap:
        pixmap = MODERN_COMMAND_ICONS.get(command, "")
    return pixmap


def modern_command_icon(command):
    """QIcon for ``command`` (registry pixmap, else the fallback
    table), or None when there is no Gui or no pixmap resolves."""
    pixmap = modern_command_pixmap(command)
    if not pixmap:
        return None
    try:
        import FreeCADGui as Gui

        icon = Gui.getIcon(pixmap)
        if icon is None or icon.isNull():
            return None
        return icon
    except Exception:
        return None


def modern_workbench_icon(workbench_name):
    """QIcon for a workbench (its Icon path), or None when there is
    no Gui, the workbench is unknown, or the icon does not resolve.
    The workbench's Icon is a string attribute, not a method
    (calling it raises "'str' object is not callable", probe
    2026-12-08)."""
    try:
        import FreeCADGui as Gui

        wb = Gui.getWorkbench(workbench_name)
        if wb is None:
            return None
        path = getattr(wb, "Icon", "") or ""
        if not path:
            return None
        icon = Gui.getIcon(path)
        if icon is None or icon.isNull():
            return None
        return icon
    except Exception:
        return None


_SELECTION_OBSERVER = None


class _SelectionSwitchObserver:
    """Gui.Selection observer: on a new selection, activate the
    workbench whose ribbon tab holds that object's tools.  Only
    addSelection switches; removeSelection/clearSelection deliberately
    do nothing (an empty selection keeps the current tab).  No
    re-entrancy: activating a workbench does not change the selection,
    so the observer cannot retrigger itself; _busy guards anyway."""

    def __init__(self):
        self._busy = False

    def addSelection(self, doc, obj, sub, pnt):
        if self._busy:
            return
        try:
            if not selection_switching_enabled():
                return
            # NOTE (2026-11-29): the SelectionObserver callback passes
            # NAMES, not objects — addSelection(docName, objName,
            # subName, point) are all strings (verified live: a test
            # observer reading obj.Name raised AttributeError, 'str'
            # object has no attribute 'Name').  Resolve the object
            # first; classify_object() takes the resolved object.
            # (PieMenu's own SelObserver does the same resolution.)
            target_obj = obj
            if isinstance(obj, str):
                try:
                    doc_obj = (
                        App.getDocument(doc)
                        if isinstance(doc, str)
                        else doc
                    )
                    target_obj = (
                        doc_obj.getObject(obj) if doc_obj is not None
                        else None
                    )
                except Exception:
                    target_obj = None
            if target_obj is None:
                return
            target = classify_object(target_obj)
            if target is None:
                return
            import FreeCADGui as Gui

            if target not in Gui.listWorkbenches():
                return
            if target == _active_workbench_name():
                return
            # Piece 7 (flow return): selecting a PartDesign object
            # while the Modern workbench is active does NOT switch
            # away — the Modern ribbon already holds those tools (the
            # guided commands + the timeline strip), and the switch
            # is the jump-back the flow removes (measured Dec 5,
            # probe2: the first canvas click on the new solid after
            # OK switched the ribbon to PartDesign). The user can
            # still leave Modern mode from the workbench menu; this
            # only stops a selection from yanking them out of it.
            # The piece-(c) D3 gate is unaffected: it never selects a
            # PartDesign object while Modern mode is active (its
            # PartDesign leg selects the Body from the Part tab).
            if (target == "PartDesignWorkbench"
                    and _active_workbench_name()
                    == "ModernDisplayWorkbench"):
                return
            self._busy = True
            try:
                Gui.activateWorkbench(target)
            finally:
                self._busy = False
            App.Console.PrintMessage(
                "ModernDisplay: selection (%s) switched ribbon to %s.\n"
                % (getattr(target_obj, "TypeId", "?"), target)
            )
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: selection switching failed (%s)\n" % exc
            )

    def removeSelection(self, doc, obj, sub):
        pass

    def clearSelection(self, doc):
        pass


def install_selection_observer():
    """Install the selection observer once per session (GUI only).
    Returns True if newly installed, False if already installed or no
    GUI is available."""
    global _SELECTION_OBSERVER
    if _SELECTION_OBSERVER is not None:
        return False
    try:
        import FreeCADGui as Gui
    except Exception:
        return False
    _SELECTION_OBSERVER = _SelectionSwitchObserver()
    Gui.Selection.addObserver(_SELECTION_OBSERVER)
    return True


def selection_observer_installed():
    return _SELECTION_OBSERVER is not None


_DRAG_MANAGER = None


def install_drag_manager():
    """Install the drag-face manager once per session (GUI only):
    the selection observer + GL event filter in ModernDisplayGuided.
    Returns True if newly installed, False if already installed or no
    GUI is available. The manager stays installed for the session; the
    persisted Mod/ModernDisplay/Instant3D parameter gates whether it
    acts (default ON)."""
    global _DRAG_MANAGER
    if _DRAG_MANAGER is not None:
        return False
    try:
        import FreeCADGui as Gui  # noqa: F401  (Gui must exist)
    except Exception:
        return False
    try:
        import ModernDisplayGuided as Guided
        _DRAG_MANAGER = Guided.get_drag_face_manager()
    except Exception:
        _DRAG_MANAGER = None
    return _DRAG_MANAGER is not None


def drag_manager_installed():
    return _DRAG_MANAGER is not None


# --- A1: status-bar selection info -----------------------------------------
# Gui-layer Python inside ModernDisplay: a SelectionObserver that writes
# the current selection into the status bar's rightSideLabel — the
# persistent label stock already owns (MainWindow::setRightSideMessage;
# QuickMeasure proves the write path by printing measurements there).
# No core change, no new widget class, no App touch.
#
# Readout contract (plan D2): a single object with no subelements shows
# its name ("Body"); subelement selections show count + type ("2 faces
# selected"); several plain objects show "N objects selected"; nothing
# selected clears the label.  The observer is global, so the readout
# survives workbench switches; it is re-installed on every workbench
# activation, so it survives a restart too.
#
# Timing vs QuickMeasure (A3 composition, 2026-12-02): QuickMeasure also
# writes rightSideLabel, on a 100 ms debounce after a selection change, and
# since A3 it prints "Volume: ..., Area: ..." for solid selections.  This
# observer refreshes on a 250 ms debounce — past QuickMeasure's — so when
# it runs, a volume readout is already in the label, and the refresh
# COMPOSES with it ("Body — Volume: ..., Area: ...") instead of replacing
# it: the label then shows both the selection info and the measurement.
# The composition keys on the label starting with "Volume:", which only
# QuickMeasure's volume branch writes; a composed label starts with the
# selection text, so a re-read never double-appends.  Other measurements
# (e.g. "Distance: ...") are still replaced by the selection readout, as
# before — one label cannot show both at once, and the selection readout
# owns it except for the volume case the A3 gate needs.

_STATUSBAR_OBSERVER = None
_STATUSBAR_TIMER = None

_SUBELEMENT_KINDS = {
    "Face": ("face", "faces"),
    "Edge": ("edge", "edges"),
    "Vertex": ("vertex", "vertices"),
}


def selection_status_text(sel_ex):
    """Readout text for a ``Gui.Selection.getSelectionEx()`` result.
    Pure over the selection objects — no GUI needed."""
    if not sel_ex:
        return ""
    total_subs = 0
    kinds = {}
    for sel in sel_ex:
        try:
            subs = sel.SubElementNames
        except Exception:
            subs = []
        for sub in subs:
            total_subs += 1
            kind = sub.rstrip("0123456789")
            kinds[kind] = kinds.get(kind, 0) + 1
    if total_subs == 0:
        if len(sel_ex) == 1:
            obj = sel_ex[0].Object
            try:
                return obj.Label or obj.Name
            except Exception:
                return getattr(obj, "Name", "")
        return "%d objects selected" % len(sel_ex)
    if len(kinds) == 1:
        kind, count = next(iter(kinds.items()))
        singular, plural = _SUBELEMENT_KINDS.get(
            kind, ("subelement", "subelements")
        )
        text = "%d %s selected" % (
            count, singular if count == 1 else plural
        )
        if kind == "Face" and count == 1:
            # P11 (recording §4 gap 8): Modern reports the live
            # selection count AND area ("1 Profile | Area: 4.00
            # in^2") — the A1 readout had the count only. A single
            # picked face appends its area; multi-face picks keep
            # the plain count (the A1 gate pins "2 faces selected",
            # and a summed area over several faces would mislead).
            try:
                for sel in sel_ex:
                    subs = sel.SubElementNames or []
                    if not subs:
                        continue
                    idx = int(subs[0][4:])
                    area = float(
                        sel.Object.Shape.Faces[idx - 1].Area)
                    text += " · Area: %.1f mm²" % area
                    break
            except Exception:
                pass
        return text
    return "%d subelements selected" % total_subs


def status_readout_enabled():
    """Status-bar selection readout on/off (R-13 D8 switch,
    persisted, default ON).  The observer and the Settings
    home read this."""
    try:
        return bool(_moderndisplay_param_group().GetBool(
            _Registry.toggle("status_readout")["param"], True))
    except Exception:
        return True


def set_status_readout(enabled):
    """Set the selection readout switch and persist it (D8).
    Off clears the readout and leaves the status bar exactly
    as it was before the readout existed; on (re)installs the
    observer and refreshes at once."""
    _moderndisplay_param_group().SetBool(
        _Registry.toggle("status_readout")["param"], bool(enabled))
    App.saveParameter()
    if enabled:
        install_statusbar_observer()
        _schedule_statusbar_refresh()
    else:
        # Clear only our own text: a measurement readout that
        # starts with "Volume:" is not ours to erase.
        try:
            import FreeCADGui as Gui
            from PySide import QtWidgets

            mw = Gui.getMainWindow()
            label = mw.statusBar().findChild(
                QtWidgets.QLabel, "rightSideLabel") \
                if mw is not None else None
            if label is not None and not label.text().startswith(
                    "Volume:"):
                mw.setRightSideMessage("")
        except Exception:
            pass
    App.Console.PrintMessage(
        "ModernDisplay: selection readout %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


class _StatusBarSelectionObserver:
    """Gui.Selection observer: on any selection change, schedule a
    (debounced) refresh of the status-bar selection readout."""

    def addSelection(self, doc, obj, sub, pnt):
        _schedule_statusbar_refresh()

    def removeSelection(self, doc, obj, sub):
        _schedule_statusbar_refresh()

    def clearSelection(self, doc):
        _schedule_statusbar_refresh()


def _schedule_statusbar_refresh():
    """Debounce the readout refresh by 250 ms (past QuickMeasure's
    100 ms debounce — see the A1 note above).  A single-shot QTimer is
    re-started on every selection event, so a burst of selections
    costs one refresh."""
    global _STATUSBAR_TIMER
    if not status_readout_enabled():
        return
    try:
        from PySide import QtCore
    except Exception:
        _refresh_statusbar_selection()
        return
    if _STATUSBAR_TIMER is None:
        _STATUSBAR_TIMER = QtCore.QTimer()
        _STATUSBAR_TIMER.setSingleShot(True)
        _STATUSBAR_TIMER.timeout.connect(_refresh_statusbar_selection)
    _STATUSBAR_TIMER.start(250)


def _refresh_statusbar_selection():
    """Read the live selection and write the readout into the status
    bar's rightSideLabel.  If QuickMeasure's A3 volume readout is already
    in the label (it fires at 100 ms, before this 250 ms refresh), compose
    with it — "Body — Volume: ..., Area: ..." — instead of replacing it,
    so a solid selection shows its name and its volume together."""
    if not status_readout_enabled():
        return
    try:
        import FreeCADGui as Gui
        from PySide import QtWidgets

        text = selection_status_text(Gui.Selection.getSelectionEx())
        mw = Gui.getMainWindow()
        if mw is None:
            return
        label = mw.statusBar().findChild(
            QtWidgets.QLabel, "rightSideLabel"
        )
        current = label.text() if label is not None else ""
        if current.startswith("Volume:") and text:
            # QuickMeasure's volume readout; compose, don't replace.
            # A composed label starts with the selection text, so a
            # later re-read never matches this prefix again.
            text = "%s — %s" % (text, current)
        try:
            # MainWindow::setRightSideMessage — the stock write path.
            mw.setRightSideMessage(text)
            return
        except Exception:
            pass
        if label is not None:
            label.setText(text)
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: status-bar selection readout failed (%s)\n"
            % exc
        )


def install_statusbar_observer():
    """Install the status-bar selection observer once per session (GUI
    only).  Returns True if newly installed, False if already installed
    or no GUI is available."""
    global _STATUSBAR_OBSERVER
    if _STATUSBAR_OBSERVER is not None:
        return False
    try:
        import FreeCADGui as Gui
    except Exception:
        return False
    _STATUSBAR_OBSERVER = _StatusBarSelectionObserver()
    Gui.Selection.addObserver(_STATUSBAR_OBSERVER)
    _schedule_statusbar_refresh()
    return True


def statusbar_observer_installed():
    return _STATUSBAR_OBSERVER is not None


# --- Gui command classes (registered by InitGui.py) ------------------------
# These live here, in a normally-imported module, because FreeCAD execs
# InitGui.py in the loader's scope: classes defined in InitGui.py are NOT
# visible from its methods.  They need no Gui import: Activated() only
# calls the plain functions above.


def _visible_refusal(message):
    """R-12: a user-invoked command failure is seen in the status
    bar, not only in the report view."""
    try:
        import ModernDisplayPanelBase as _PanelBase
        _PanelBase.visible_refusal(str(message).strip())
    except Exception:
        App.Console.PrintWarning(str(message))


class ApplyPackCommand:
    def GetResources(self):
        return {
            "MenuText": "Apply Modern Display preferences",
            "ToolTip": "Apply the ModernDisplay preference pack: Blender "
                       "navigation, FreeCAD Dark theme, overlay on. "
                       "Previous values are backed up first.",
        }

    def Activated(self):
        apply_pack()

    def IsActive(self):
        return True


class ApplyAlternativeNavCommand:
    def GetResources(self):
        return {
            "MenuText": "Switch to alternative navigation (middle-mouse pan)",
            "ToolTip": "Navigation Q2 alternative: Revit style — "
                       "middle-mouse pan, Shift+middle orbit, wheel zoom, "
                       "zoom at cursor. Theme and colours are untouched.",
        }

    def Activated(self):
        apply_alternative_nav()

    def IsActive(self):
        return True


class RevertToStockCommand:
    def GetResources(self):
        return {
            "MenuText": "Revert to original defaults",
            "ToolTip": "Undo the ModernDisplay pack: restore the values "
                       "saved when the pack was applied (or the original defaults "
                       "if no backup exists) and Normal selection.",
        }

    def Activated(self):
        revert_to_stock()

    def IsActive(self):
        return True


def _show_dialog(kind, title, text):
    """Best-effort message box; falls back to console-only when there is
    no GUI (e.g. FreeCADCmd)."""
    try:
        import FreeCADGui as Gui
        from PySide.QtWidgets import QMessageBox

        box = QMessageBox(Gui.getMainWindow())
        box.setWindowTitle(title)
        box.setText(text)
        if kind == "warn":
            box.setIcon(QMessageBox.Icon.Warning)
        else:
            box.setIcon(QMessageBox.Icon.Information)
        box.exec_()
    except Exception:
        pass


class ApplyRibbonLayoutCommand:
    def GetResources(self):
        return {
            "MenuText": "Apply Modern Ribbon Layout",
            "ToolTip": "Merge the Modern-style ribbon layout (task panels "
                       "on the Part Design, Sketcher, Part and Surface "
                       "tabs) into FreeCAD-Ribbon's structure. Requires "
                       "FreeCAD-Ribbon. Applies live — no restart needed "
                       "(A0a: the running ribbon is rebuilt on apply).",
        }

    def Activated(self):
        try:
            found, detail = ribbon_available()
            if not found:
                _visible_refusal(
                    "ModernDisplay: cannot apply ribbon layout: %s\n"
                    % detail
                )
                _show_dialog(
                    "warn", "Modern Ribbon Layout — Ribbon missing", detail
                )
                return
            summary = apply_ribbon_layout()
            _show_dialog(
                "info",
                "Modern Ribbon Layout applied",
                "Modern ribbon layout applied: %d task panels "
                "(%d commands) on the Part Design, Sketcher, Part and "
                "Surface tabs; %d standard toolbars hidden.\n\n"
                "Previous ribbon structure backed up to:\n%s\n\n"
                "Applied live — no restart needed; the panels are "
                "already on the tabs."
                % (
                    summary["panels"],
                    summary["commands"],
                    summary["ignored_added"],
                    summary["backup"],
                ),
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to apply ribbon layout (%s)\n" % exc
            )
            _show_dialog(
                "warn",
                "Modern Ribbon Layout — failed",
                "Could not apply the Modern ribbon layout:\n%s" % exc,
            )

    def IsActive(self):
        return True


class RevertRibbonLayoutCommand:
    def GetResources(self):
        return {
            "MenuText": "Revert Modern Ribbon Layout",
            "ToolTip": "Undo 'Apply Modern Ribbon Layout': restore the "
                       "ribbon structure saved before it was applied. "
                       "Applies live — no restart needed.",
        }

    def Activated(self):
        try:
            backup_path = revert_ribbon_layout()
            _show_dialog(
                "info",
                "Modern Ribbon Layout reverted",
                "Modern ribbon layout reverted.\n\nRibbon structure "
                "restored from:\n%s\n\n"
                "Applied live — no restart needed."
                % backup_path,
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to revert ribbon layout (%s)\n" % exc
            )
            _show_dialog(
                "warn",
                "Modern Ribbon Layout — revert failed",
                "Could not revert the Modern ribbon layout:\n%s" % exc,
            )

    def IsActive(self):
        return True


class ApplyPieMenuPresetsCommand:
    def GetResources(self):
        return {
            "MenuText": "Apply PieMenu Modern presets",
            "ToolTip": "Write the Modern PieMenu preset (sketch, pad, "
                       "pocket, fillet, chamfer, hole, extrude, move, "
                       "search) into PieMenu's own settings and make "
                       "TAB open it. Needs PieMenu installed; restart "
                       "FreeCAD afterwards for the new menu to register.",
        }

    def Activated(self):
        try:
            found, detail = piemenu_available()
            if not found:
                _visible_refusal(
                    "ModernDisplay: cannot apply PieMenu preset: %s\n"
                    % detail
                )
                _show_dialog(
                    "warn", "PieMenu presets — PieMenu missing", detail
                )
                return
            summary = apply_piemenu_presets()
            _show_dialog(
                "info",
                "PieMenu Modern presets applied",
                "Modern PieMenu preset applied: %s.\n\n"
                "Restart FreeCAD for the new menu command to register; "
                "then TAB opens the Modern menu."
                % (
                    ", ".join(
                        "%s (%d tools)" % (n, c)
                        for n, _i, c in summary["menus"]
                    )
                ),
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to apply PieMenu preset (%s)\n"
                % exc
            )
            _show_dialog(
                "warn",
                "PieMenu presets — failed",
                "Could not apply the PieMenu Modern preset:\n%s" % exc,
            )

    def IsActive(self):
        return True


class RevertPieMenuPresetsCommand:
    def GetResources(self):
        return {
            "MenuText": "Revert PieMenu Modern presets",
            "ToolTip": "Undo 'Apply PieMenu Modern presets': restore "
                       "the PieMenu settings saved before it was applied.",
        }

    def Activated(self):
        try:
            revert_piemenu_presets()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to revert PieMenu preset (%s)\n"
                % exc
            )
            _show_dialog(
                "warn",
                "PieMenu presets — revert failed",
                "Could not revert the PieMenu Modern preset:\n%s" % exc,
            )

    def IsActive(self):
        return True


class ApplySearchBarDefaultsCommand:
    def GetResources(self):
        return {
            "MenuText": "Apply SearchBar Modern defaults",
            "ToolTip": "Write the Modern SearchBar defaults (MouseBar "
                       "popup on, toolbar box on, all result filters on, "
                       "hotkey S) into SearchBar's own settings. Needs "
                       "SearchBar installed.",
        }

    def Activated(self):
        try:
            found, detail = searchbar_available()
            if not found:
                _visible_refusal(
                    "ModernDisplay: cannot apply SearchBar defaults: "
                    "%s\n" % detail
                )
                _show_dialog(
                    "warn",
                    "SearchBar defaults — SearchBar missing",
                    detail,
                )
                return
            apply_searchbar_defaults()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to apply SearchBar defaults "
                "(%s)\n" % exc
            )
            _show_dialog(
                "warn",
                "SearchBar defaults — failed",
                "Could not apply the SearchBar Modern defaults:\n%s"
                % exc,
            )

    def IsActive(self):
        return True


class RevertSearchBarDefaultsCommand:
    def GetResources(self):
        return {
            "MenuText": "Revert SearchBar Modern defaults",
            "ToolTip": "Undo 'Apply SearchBar Modern defaults': restore "
                       "the SearchBar settings saved before it was "
                       "applied.",
        }

    def Activated(self):
        try:
            revert_searchbar_defaults()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to revert SearchBar defaults "
                "(%s)\n" % exc
            )
            _show_dialog(
                "warn",
                "SearchBar defaults — revert failed",
                "Could not revert the SearchBar Modern defaults:\n%s"
                % exc,
            )

    def IsActive(self):
        return True


class ToggleSelectionSwitchingCommand:
    def GetResources(self):
        state = "ON" if selection_switching_enabled() else "OFF"
        return {
            "MenuText": "Selection-driven ribbon switching (%s)" % state,
            "ToolTip": "Toggle whether the ribbon tab follows the "
                       "current selection (sketch selected -> Sketcher "
                       "tab; solid selected -> Part Design tab). "
                       "Currently %s. The switch is done by activating "
                       "the owning workbench — Ribbon builds one tab "
                       "per workbench, so there is no other tab API."
                       % state,
        }

    def Activated(self):
        try:
            set_selection_switching(
                not selection_switching_enabled()
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to toggle selection switching "
                "(%s)\n" % exc
            )

    def IsActive(self):
        return True


# --- A2.1: stock-independent command palette -------------------------------
# Gui Python only (ModernDisplayPalette.py): the live command registry +
# original matching, as a workbench menu command.  R-17: it carries
# NO accelerator -- Ctrl+K belongs to the native palette command
# (Std_CommandPalette) alone; two handlers for the key swallowed
# the first press after a workbench switch.


class CommandPaletteCommand:
    def GetResources(self):
        return {
            "MenuText": "Command palette",
            "ToolTip": "Open the command palette: type a few "
                       "letters, run any command. Ctrl+K opens "
                       "the palette from anywhere.",
        }

    def Activated(self):
        try:
            import ModernDisplayPalette as Palette

            Palette.open_palette()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to open command palette (%s)\n"
                % exc
            )

    def IsActive(self):
        return True


# --- A2.2: warm the SearchBar cache on demand -------------------------------


class WarmSearchBarCacheCommand:
    def GetResources(self):
        return {
            "MenuText": "Warm SearchBar cache (activate all workbenches once)",
            "ToolTip": "Activate every workbench once so SearchBar's "
                       "first search works on a fresh profile (its "
                       "toolbar scan crashes on never-activated "
                       "workbenches). Uses SearchBar's own cache build; "
                       "also runs automatically when the SearchBar "
                       "defaults are applied.",
        }

    def Activated(self):
        try:
            summary = warm_searchbar_cache(force=True)
            _show_dialog(
                "info",
                "SearchBar cache warmed",
                "SearchBar cache %s (%d workbenches activated in "
                "%.0f ms). The first S search now finds commands."
                % (
                    "written" if summary.get("warmed") else "not written",
                    summary.get("workbenches", 0),
                    summary.get("ms", 0.0),
                ),
            )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to warm SearchBar cache (%s)\n"
                % exc
            )
            _show_dialog(
                "warn",
                "SearchBar cache — failed",
                "Could not warm the SearchBar cache:\n%s" % exc,
            )

    def IsActive(self):
        return True


# --- A4.1: task strip (show / hide) -----------------------------------------
# The strip itself lives in ModernDisplayTaskStrip.py (Gui-layer Python,
# plain-Qt top dock).  These command classes only delegate to it.


class SettingsCommand:
    """R-13: open the one Settings home (the strip Settings
    popup, every switch registry-rendered).  Menu/palette
    route to the same surface the strip button opens, so the
    switches are findable with the strip hidden."""

    def GetResources(self):
        return {
            "MenuText": "Modern Display settings",
            "ToolTip": "Open Settings: every Modern Display "
                       "switch in one place. Turning a switch "
                       "off restores the earlier behaviour.",
        }

    def Activated(self):
        try:
            import ModernDisplayTaskStrip as TaskStrip

            if TaskStrip.open_settings_home() is None:
                _visible_refusal(
                    "Settings could not be opened \u2014 the "
                    "task strip needs the FreeCAD GUI.")
        except Exception as exc:
            _visible_refusal(
                "Settings could not be opened (%s)." % exc)

    def IsActive(self):
        return True


class KeyMapCommand:
    """R-13: open the key map + setup summary (the teaching
    surface, re-openable any time)."""

    def GetResources(self):
        return {
            "MenuText": "Key map and setup summary",
            "ToolTip": "What S, D and Ctrl+K do, and what "
                       "turning on Modern Display set up.",
        }

    def Activated(self):
        try:
            import ModernDisplayFirstRun as FirstRun

            if FirstRun.open_key_map() is None:
                _visible_refusal(
                    "The key map could not be opened \u2014 "
                    "it needs the FreeCAD GUI.")
        except Exception as exc:
            _visible_refusal(
                "The key map could not be opened (%s)." % exc)

    def IsActive(self):
        return True


class ShowTaskStripCommand:
    def GetResources(self):
        return {
            "MenuText": "Show task strip",
            "ToolTip": "Show the task strip (top dock): one button per "
                       "task — Sketch, Solid, Part, Surface. Each button "
                       "activates the owning workbench, so the ribbon "
                       "tab follows. Task strip, not true tabs: it does "
                       "not change the ribbon tab bar.",
        }

    def Activated(self):
        try:
            import ModernDisplayTaskStrip as TaskStrip

            dock = TaskStrip.ensure_task_strip_dock()
            if dock is None:
                _show_dialog(
                    "warn",
                    "Task strip — no GUI",
                    "The task strip needs the FreeCAD GUI.",
                )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to show task strip (%s)\n" % exc
            )

    def IsActive(self):
        return True


class HideTaskStripCommand:
    def GetResources(self):
        return {
            "MenuText": "Hide task strip",
            "ToolTip": "Hide the task strip dock (it is re-created the "
                       "next time the Modern Display workbench is "
                       "activated or 'Show task strip' runs).",
        }

    def Activated(self):
        try:
            import ModernDisplayTaskStrip as TaskStrip

            TaskStrip.hide_task_strip_dock()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to hide task strip (%s)\n" % exc
            )

    def IsActive(self):
        return True


# --- Piece (b): timeline strip ----------------------------------------------
# The strip itself lives in ModernDisplayTimeline.py (Gui-layer Python,
# plain-Qt bottom dock).  These command classes only delegate to it, so
# the strip stays importable/testable without the command layer.


class ShowTimelineStripCommand:
    def GetResources(self):
        return {
            "MenuText": "Show timeline strip",
            "ToolTip": "Show the Modern-style timeline strip (bottom "
                       "dock): the active Body's features in order, "
                       "click to select, drag the slider to move the "
                       "Tip, Suppress / Set Tip / Edit per row. "
                       "The strip is re-created by the workbench on "
                       "every launch (a runtime dock is not restored "
                       "by Qt). Tip scrub is display-level rollback "
                       "only — it saves no recompute work.",
        }

    def Activated(self):
        try:
            import ModernDisplayTimeline as Timeline

            dock = Timeline.ensure_timeline_dock()
            if dock is None:
                _show_dialog(
                    "warn",
                    "Timeline strip — no GUI",
                    "The timeline strip needs the FreeCAD GUI.",
                )
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to show timeline strip (%s)\n"
                % exc
            )

    def IsActive(self):
        return True


class HideTimelineStripCommand:
    def GetResources(self):
        return {
            "MenuText": "Hide timeline strip",
            "ToolTip": "Hide the timeline strip dock (it is re-created "
                       "the next time the Modern Display workbench is "
                       "activated or 'Show timeline strip' runs).",
        }

    def Activated(self):
        try:
            import ModernDisplayTimeline as Timeline

            Timeline.hide_timeline_dock()
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to hide timeline strip (%s)\n"
                % exc
            )

    def IsActive(self):
        return True


class ToggleComboViewCommand:
    def GetResources(self):
        try:
            import ModernDisplayTimeline as Timeline

            visible = Timeline.comboview_visible()
        except Exception:
            visible = None
        state = "shown" if visible else "hidden"
        return {
            "MenuText": "Toggle Model panel (ComboView, currently %s)"
            % state,
            "ToolTip": "Hide or show the Model (ComboView) panel. "
                       "Hiding it is persistent across restarts; the "
                       "timeline strip ships at the bottom with the "
                       "Model panel left alone by default, so this is "
                       "opt-in.",
        }

    def Activated(self):
        try:
            import ModernDisplayTimeline as Timeline

            visible = Timeline.comboview_visible()
            if visible is None:
                _visible_refusal(
                    "ModernDisplay: Model panel not found.\n"
                )
                return
            Timeline.set_comboview_visible(not visible)
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: failed to toggle Model panel (%s)\n"
                % exc
            )

    def IsActive(self):
        return True


# --- F13: delete protection -------------------------------------------------
# Pre-delete warnings are impossible without touching a stock command
# (plan §5-option-A): the Python observer API has no before-delete veto,
# and Std_Delete is stock C++. F13 is therefore a POST-delete repair
# dialog, proven by probes on the 26.3 binary (see the F13 results doc):
#   * signalDeletedObject fires BEFORE breakDependency clears the links
#     (Document::_removeObject emits the signal, then re-routes the
#     group, then breaks the links) — so obj.InList is still readable
#     at signal time and names the direct dependents.
#   * After the delete the link reads None (rev.ReferenceAxis is None),
#     so no post-delete link walk can recover the dependent — the
#     signal-time capture is the only path.
#   * Std_Delete opens a "Delete" transaction and cascades contents
#     first (Sketch, Pad, Origin features, then the Body, via
#     ViewProviderBody::onDelete -> removeObjectsFromDocument), and
#     doc.undo() after it restores everything (Body/Sketch/Pad back,
#     Revolution valid, volume exact) — so Remove = undo.
#   * The stock "Object Dependencies" dialog never appears for a Body
#     delete: it only checks the SELECTED object's InList (empty for a
#     Body — nothing links to the Body itself) and only fires when a
#     ViewProvider's canDelete returns False (PartDesign never
#     overrides it).
# The dialog is shown with show(), never exec(): the G-DEL gate checks
# the dialog is VISIBLE 1.0 s after runCommand returns, and exec()
# would block runCommand until the dialog closed. Buttons: Remove
# (default, Enter — undoes the delete, restores the parametric
# history), Delete Anyway (keeps the deletion), Cancel (dismisses;
# the deletion stands). Dismissing via reject()/Escape therefore
# leaves the deletion in place — the gate's dlg.reject() path.
# D6: an Invalid dependent's stale solid must not stay displayed, so
# the guard hides Invalid dependents (and an Invalid Tip) the moment
# the delete lands, before the dialog shows; Remove restores the
# recorded visibility after the undo. Sketches/datums are never
# hidden (their geometry is the user's input, not a stale solid).
# Q-H5 carried default: Modern Display mode only (active workbench
# must be ModernDisplayWorkbench). While a guided panel is active the
# guard stays silent — a modal dialog offering doc.undo() during an
# open panel transaction is a corruption risk; the tree still shows
# the Invalid. D8: the Mod/ModernDisplay/DeleteGuard parameter
# (default ON) + the strip "Delete guard" toggle; off restores the
# stock silent delete exactly.
# Timeline rule (F11): every feature delete must scrub the rollback
# set — Std_Delete is not our delete, so the guard scrubs AFTER the
# fact, cache-only (identity-keyed cache + blind write, never a
# live read). R-7: the C++ scrub in Document::_removeObject makes
# the set safe on every delete path; this scrub keeps the Python
# cache coherent, and it runs UNGATED — the warning dialog may be
# gated on workbench/toggle, the safety scrub may not.

_DELETE_GUARD_OBSERVER = None
_DELETE_DIALOG = None
# R-15: pending delete records keyed by LIVE document identity
# (id(doc) -> record holding the doc wrapper), never by document
# name: a document closed and reopened under the same name is a
# different document, and a stale record must not scrub, hide, or
# offer undo in it.
_DELETE_GUARD_RECORDS = {}
_DELETE_GUARD_PENDING = False


def _doc_is_live(doc):
    """True when ``doc`` is still an open document (identity, not
    name — R-15 stale-document guard)."""
    if doc is None:
        return False
    try:
        return any(d is doc for d in App.listDocuments().values())
    except Exception:
        return False


def delete_guard_enabled():
    """Delete protection on/off (persisted user parameter, default ON).
    The guard observer and the strip toggle read this; off restores the
    stock silent delete exactly (no dialog, no hiding). The
    rollback-set safety scrub is NOT gated by this (R-7)."""
    try:
        return _moderndisplay_param_group().GetBool(_Registry.toggle("delete_guard")["param"], True)
    except Exception:
        return True


def set_delete_guard(enabled):
    """Set the Delete guard toggle and persist it. Disabling leaves the
    observer installed but inert (it checks this flag on every delete)."""
    _moderndisplay_param_group().SetBool(_Registry.toggle("delete_guard")["param"], bool(enabled))
    App.saveParameter()
    if enabled:
        install_delete_guard()
    App.Console.PrintMessage(
        "ModernDisplay: delete protection (Delete guard) %s.\n"
        % ("ON" if enabled else "OFF")
    )
    return bool(enabled)


def tree_double_click_guided_edit_enabled():
    """F14: is the tree double-click -> guided edit routing on? (D8)"""
    try:
        return _moderndisplay_param_group().GetBool(
            _Registry.toggle("tree_double_click")["param"], True
        )
    except Exception:
        return True


def set_tree_double_click_guided_edit(enabled):
    """Set the tree double-click routing toggle and persist it (D8).
    Off restores the stock tree double-click exactly (the C++ hook in
    PartDesignGui reads this parameter live on every double-click)."""
    _moderndisplay_param_group().SetBool(
        _Registry.toggle("tree_double_click")["param"], bool(enabled)
    )
    App.saveParameter()
    App.Console.PrintMessage(
        "ModernDisplay: tree double-click guided edit %s.\n"
        % ("ON" if enabled else "OFF")
    )
    return bool(enabled)


def versions_enabled():
    """F15: is the Versions panel on? (D8 off-switch, default ON)."""
    try:
        return _moderndisplay_param_group().GetBool(_Registry.toggle("versions")["param"], True)
    except Exception:
        return True


def set_versions_panel(enabled):
    """Set the Versions panel toggle and persist it (D8). Off hides
    the strip Versions button and closes the Versions dock, restoring
    the pre-F15 strip exactly."""
    _moderndisplay_param_group().SetBool(_Registry.toggle("versions")["param"], bool(enabled))
    App.saveParameter()
    if not enabled:
        try:
            import ModernDisplayVersions as Versions
            Versions.hide_versions_dock()
        except Exception:
            pass
    App.Console.PrintMessage(
        "ModernDisplay: versions panel %s.\n"
        % ("ON" if enabled else "OFF")
    )
    return bool(enabled)


def macros_enabled():
    """F16: is the Macros panel on? (D8 off-switch, default ON)."""
    try:
        return _moderndisplay_param_group().GetBool(_Registry.toggle("macros")["param"], True)
    except Exception:
        return True


def set_macros_panel(enabled):
    """Set the Macros panel toggle and persist it (D8). Off hides
    the strip Macros button and closes the Macros dock, and stops
    any active recording (discarded, not saved) — restoring the
    pre-F16 strip exactly, which is no recording at all."""
    _moderndisplay_param_group().SetBool(_Registry.toggle("macros")["param"], bool(enabled))
    App.saveParameter()
    if not enabled:
        try:
            import ModernDisplayMacros as Macros
            Macros.cancel_recording()
            Macros.hide_macros_dock()
        except Exception:
            pass
    App.Console.PrintMessage(
        "ModernDisplay: macros panel %s.\n"
        % ("ON" if enabled else "OFF")
    )
    return bool(enabled)


def quick_bar_enabled():
    """F18: is the S-key quick bar on? (D8 off-switch, default ON).
    The canonical state lives in ModernDisplayQuickBar; this is the
    strip-facing wrapper, same pattern as the toggles above."""
    try:
        import ModernDisplayQuickBar as QuickBar

        return QuickBar.quick_bar_enabled()
    except Exception:
        return True


def form_tools_enabled():
    """F19: are the Form tools on? (D8 off-switch, default ON).
    The canonical state lives in ModernDisplayForm; this is the
    strip-facing wrapper, same pattern as the toggles above."""
    try:
        import ModernDisplayForm as Form

        return Form.form_tools_enabled()
    except Exception:
        return True


def assembly_tools_enabled():
    """ASM-1: are the Assembly tools on? (D8 off-switch, default
    ON).  The canonical state lives in ModernDisplayAssembly;
    this is the strip-facing wrapper, same pattern as above."""
    try:
        import ModernDisplayAssembly as Assembly

        return Assembly.assembly_tools_enabled()
    except Exception:
        return True


def set_assembly_tools(enabled):
    """Set the Assembly tools toggle and persist it (D8).  Off
    hides the Assembly strip section and task, closes the guided
    panel, and drops the commands from the palette -- Modern
    Display mode looks exactly as before ASM-1; the stock
    Assembly workbench stays reachable from the stock menu."""
    import ModernDisplayAssembly as Assembly

    return Assembly.set_assembly_tools(enabled)


def guided_joint_panel_enabled():
    """ASM-2: is the guided joint panel on? (D8, default ON).
    Canonical state in ModernDisplayAssembly; strip wrapper."""
    try:
        import ModernDisplayAssembly as Assembly

        return Assembly.guided_joint_panel_enabled()
    except Exception:
        return True


def set_guided_joint_panel(enabled):
    """Set the guided joint panel toggle (D8).  Off hides only
    the guided Joint entry and closes its panel; the stock
    Assembly workbench joint commands are untouched."""
    import ModernDisplayAssembly as Assembly

    return Assembly.set_guided_joint_panel(enabled)


def assembly_status_banner_enabled():
    """ASM-6: is the diagnostics status banner on? (D8,
    default ON).  Canonical state in ModernDisplayAssembly;
    strip wrapper."""
    try:
        import ModernDisplayAssembly as Assembly

        return Assembly.assembly_status_banner_enabled()
    except Exception:
        return True


def set_assembly_status_banner(enabled):
    """Set the Assembly status banner toggle (D8).  Off hides
    only the banner at the top of the diagnostics panel."""
    import ModernDisplayAssembly as Assembly

    return Assembly.set_assembly_status_banner(enabled)


def assembly_interference_on_solve_enabled():
    """ASM-6: check interference on solve? (D8, the one
    default-OFF switch).  Canonical state in
    ModernDisplayAssembly; strip wrapper."""
    try:
        import ModernDisplayAssembly as Assembly

        return Assembly.assembly_interference_on_solve_enabled()
    except Exception:
        return False


def set_assembly_interference_on_solve(enabled):
    """Set the check-interference-on-solve toggle (D8,
    default OFF).  On-demand Run check works either way."""
    import ModernDisplayAssembly as Assembly

    return Assembly.set_assembly_interference_on_solve(enabled)


def set_form_tools(enabled):
    """Set the Form tools toggle and persist it (D8). Off removes
    the strip Form entry, closes the guided Form panel, and drops
    the Form commands from the palette — Modern Display mode looks
    exactly as before F19; the Forms workbench stays reachable
    from the stock workbench menu."""
    import ModernDisplayForm as Form

    return Form.set_form_tools(enabled)


def set_quick_bar(enabled):
    """Set the S-key quick bar toggle and persist it (D8). Off
    hides the bar and leaves S exactly as it was before F18;
    the D check has its own switch (R-13) and Ctrl+K is
    untouched either way."""
    import ModernDisplayQuickBar as QuickBar

    return QuickBar.set_quick_bar(enabled)


def shell_table_validation_enabled():
    """R-17: is the shell thickness table check on? (D8,
    default ON).  The check itself lives in the Thickness
    feature, which reads this parameter live on every
    recompute; off restores the earlier table handling
    exactly (duplicate rows keep the first, the table link
    is not checked, a multi-solid table fails in the offset
    code)."""
    try:
        return _moderndisplay_param_group().GetBool(
            _Registry.toggle("shell_table_validation")["param"], True)
    except Exception:
        return True


def set_shell_table_validation(enabled):
    """Set the shell thickness table check and persist it (D8)."""
    _moderndisplay_param_group().SetBool(
        _Registry.toggle("shell_table_validation")["param"],
        bool(enabled))
    App.saveParameter()
    App.Console.PrintMessage(
        "ModernDisplay: shell thickness table check %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def confirm_key_enabled():
    """R-13: is the D-key confirm check on? (D8, default ON).
    Canonical state in ModernDisplayQuickBar; strip wrapper."""
    try:
        import ModernDisplayQuickBar as QuickBar

        return QuickBar.confirm_key_enabled()
    except Exception:
        return True


def set_confirm_key(enabled):
    """Set the D-key confirm check toggle and persist it (D8).
    Off hides the check and leaves D exactly as it was before
    F18; the S quick bar has its own switch."""
    import ModernDisplayQuickBar as QuickBar

    return QuickBar.set_confirm_key(enabled)


def _body_name_of(doc, obj):
    """Name of the GeoFeatureGroup (Body/Origin) containing obj, or
    None. getParentGeoFeatureGroup is tried first; the fallback scans
    the document's groups (the object may be mid-deletion, so the
    parent link is read from the live group lists)."""
    try:
        parent = obj.getParentGeoFeatureGroup()
        if parent is not None:
            return parent.Name
    except Exception:
        pass
    try:
        for group in doc.Objects:
            try:
                members = group.Group
            except Exception:
                continue
            for member in members:
                try:
                    if member is obj or member.Name == obj.Name:
                        return group.Name
                except Exception:
                    continue
    except Exception:
        pass
    return None


def _is_external_dependent(dep_name, dep_body, via_bodies):
    """True when a dependent is EXTERNAL to the deleted objects: its
    containing Body differs from at least one deleted object's
    containing Body, and it is not itself the parent Body of a deleted
    object. Same-Body breaks are the owning Body's job (mid-chain
    re-routing) or die with the cascade; a parent Body links to its
    contents by containment, not by modelling."""
    for via_body in via_bodies:
        if dep_body != via_body and dep_name != via_body:
            return True
    return False


def _joint_like_kind(obj):
    """ASM-4: "joint" / "ground" / "rigid" for a joint-like
    object, else None (all App::FeaturePython, so discriminate
    by property presence).  Duplicated from
    ModernDisplayAssembly.joint_like_kind on purpose: the
    delete guard must classify at signal time without importing
    the assembly panels."""
    if obj is None:
        return None
    if hasattr(obj, "JointType") and hasattr(obj, "Reference1"):
        return "joint"
    if hasattr(obj, "ObjectToGround"):
        return "ground"
    if hasattr(obj, "ObjectsToRigidGroup"):
        return "rigid"
    return None


def _joint_like_targets(obj):
    """Names of the components a joint-like object references
    (read at delete-signal time, before links break)."""
    targets = []
    kind = _joint_like_kind(obj)
    try:
        if kind == "joint":
            for ref in (obj.Reference1, obj.Reference2):
                if ref and ref[0] is not None:
                    targets.append(ref[0].Name)
        elif kind == "ground":
            if obj.ObjectToGround is not None:
                targets.append(obj.ObjectToGround.Name)
        elif kind == "rigid":
            for member in obj.ObjectsToRigidGroup or []:
                if member is not None:
                    targets.append(member.Name)
    except Exception as exc:  # noqa: BLE001 - warn, keep going
        _visible_refusal(
            "ModernDisplay: delete guard could not read joint "
            "targets of %s (%s)\n"
            % (getattr(obj, "Name", obj), exc))
    return targets


def find_delete_dependents(doc, deleted_names):
    """Headless dependency finder: objects outside `deleted_names`
    whose direct OutList hits a deleted object, filtered to external
    dependents (see _is_external_dependent). Returns a list of dicts
    {name, label, type} in document order. App only — no Gui import.
    The observer path uses InList at signal time instead (same filter);
    this function is the headless-testable twin (SH-16)."""
    doomed = set(deleted_names)
    bodies = {}
    for obj in doc.Objects:
        try:
            bodies[obj.Name] = _body_name_of(doc, obj)
        except Exception:
            bodies[obj.Name] = None
    out = []
    for obj in doc.Objects:
        if obj.Name in doomed:
            continue
        try:
            outs = [o for o in obj.OutList if o is not None]
        except Exception:
            outs = []
        via = [o for o in outs if o.Name in doomed]
        if not via:
            continue
        via_bodies = [bodies.get(o.Name) for o in via]
        kind = _joint_like_kind(obj)
        if kind is not None or _is_external_dependent(
                obj.Name, bodies.get(obj.Name), via_bodies):
            out.append({"name": obj.Name, "label": obj.Label,
                        "type": obj.TypeId, "kind": kind})
    return out


def delete_guard_should_show(dependents, mode_on, guard_on,
                              panel_active, dialog_open):
    """Pure decision: should the warning dialog appear? Returns
    (show, reason). The reasons are logged, never shown raw."""
    if not guard_on:
        return (False, "guard off")
    if not mode_on:
        return (False, "standard mode")
    if panel_active:
        return (False, "guided panel active")
    if dialog_open:
        return (False, "dialog already open")
    if not dependents:
        return (False, "no external dependents")
    return (True, "show")


def _delete_guard_panel_active():
    """True while a guided panel is open (the guard stays silent then
    — a modal dialog offering doc.undo() during an open panel
    transaction is a corruption risk)."""
    try:
        import ModernDisplayGuided as Guided

        # R-6 ground truth: the raw global can name a stale,
        # already-closed panel; guided_panel_open() also
        # requires a task dialog actually showing.
        return bool(Guided.guided_panel_open())
    except Exception:
        return False


def _delete_guard_dialog_open():
    try:
        return _DELETE_DIALOG is not None and _DELETE_DIALOG.isVisible()
    except Exception:
        return False


def _scrub_deleted_from_rollback(doc, deleted_names):
    """Remove deleted objects from the timeline rollback set, cache
    only (F11 rule, applied to a delete we did not perform; R-7:
    runs ungated from workbench/toggle). The live property is never
    read here — the identity-keyed cache is the source, and the
    write is blind. When the cache does not know this live document
    the scrub is skipped: the C++ scrub already removed the deleted
    objects from the live set, and the poll's reconcile re-derives
    membership on its next tick. Returns True when it wrote."""
    try:
        import ModernDisplayTimeline as Timeline
    except Exception:
        return False
    try:
        known = Timeline._rollback_cache_names(doc)
    except Exception:
        known = None
    if known is None:
        return False
    doomed = set(deleted_names)
    kept = [n for n in known if n not in doomed]
    if kept == known:
        return False
    try:
        kept_objs = [doc.getObject(n) for n in kept]
        kept_objs = [o for o in kept_objs if o is not None]
        return Timeline._write_rollback_excluded(doc, kept_objs)
    except Exception:
        return False


def _hide_stale_shapes(doc, dependents):
    """Hide the stale solid of every Invalid dependent (and the Tip of
    every affected Body, when the Tip itself is Invalid — a Tip built
    on a broken chain is Invalid too, and the Body's displayed solid
    is the Tip's stale shape). Sketches/datums are never hidden (no
    solids in their Shape). Returns [(name, prior_visibility)] for
    the Remove path to restore. ViewObject.Visibility is Gui-side and
    NOT a transaction participant, so undo does not restore it — the
    Remove slot restores it explicitly."""
    hidden = []

    def _has_solids(obj):
        try:
            return len(obj.Shape.Solids) > 0
        except Exception:
            return False

    def _is_invalid(obj):
        try:
            return "Invalid" in list(obj.State)
        except Exception:
            return False

    def _hide(obj):
        try:
            view = obj.ViewObject
        except Exception:
            return
        if view is None:
            return
        try:
            prior = bool(view.Visibility)
        except Exception:
            return
        if not prior:
            return
        try:
            view.Visibility = False
        except Exception:
            return
        hidden.append((obj.Name, prior))

    try:
        import FreeCADGui as Gui  # noqa: F401  (Gui must exist)
    except Exception:
        return hidden
    affected_bodies = set()
    for dep in dependents:
        try:
            obj = doc.getObject(dep["name"])
        except Exception:
            obj = None
        if obj is None:
            continue
        try:
            body_name = _body_name_of(doc, obj)
        except Exception:
            body_name = None
        if body_name:
            affected_bodies.add(body_name)
        if _is_invalid(obj) and _has_solids(obj):
            _hide(obj)
    for body_name in sorted(affected_bodies):
        try:
            body = doc.getObject(body_name)
            tip = body.Tip if body is not None else None
        except Exception:
            tip = None
        if tip is None:
            continue
        try:
            if _is_invalid(tip) and _has_solids(body):
                _hide(tip)
        except Exception:
            continue
    return hidden


def _restore_hidden(doc, hidden):
    """Restore the visibilities _hide_stale_shapes recorded (Remove
    path, after the undo). Resolves by name — the stored objects were
    destroyed by the delete and re-created by the undo."""
    for name, prior in hidden:
        try:
            obj = doc.getObject(name)
            if obj is not None and obj.ViewObject is not None:
                obj.ViewObject.Visibility = prior
        except Exception:
            continue


def _make_delete_warning_dialog(doc, deleted, dependents, hidden):
    """Build the Remove / Delete Anyway / Cancel dialog. Shown with
    show(), never exec(): the G-DEL gate checks the dialog is VISIBLE
    1.0 s after runCommand returns, and exec() would block runCommand
    until the dialog closed. Returns the dialog (caller stores it in
    _DELETE_DIALOG and shows it)."""
    from PySide import QtWidgets
    import FreeCADGui as Gui

    class DeleteWarningDialog(QtWidgets.QDialog):
        def __init__(self):
            mw = Gui.getMainWindow()
            super().__init__(mw)
            self._doc = doc
            self._deleted_names = [d["name"] for d in deleted]
            self._dependents = list(dependents)
            self._hidden = list(hidden)
            self.setModal(True)
            self.setWindowTitle("Delete protection")
            deleted_label = ", ".join(
                "%s (%s)" % (d["label"], d["name"]) for d in deleted
            )
            assembly_deps = [d for d in dependents
                             if d.get("kind")]
            other_deps = [d for d in dependents
                          if not d.get("kind")]
            lines = []
            if assembly_deps:
                lines.append(
                    "Deleting %s also deletes or breaks the "
                    "following assembly joints/groups, which "
                    "depend on it:" % deleted_label)
                kind_labels = {"joint": "Joint",
                               "ground": "Ground",
                               "rigid": "Rigid group"}
                for dep in assembly_deps:
                    fate = ("deleted with it"
                            if dep.get("deleted_with")
                            else "left broken")
                    lines.append(
                        "  %s %s (%s) — %s"
                        % (kind_labels.get(dep["kind"],
                                           dep["kind"]),
                           dep["label"], dep["name"], fate))
            if other_deps:
                lines.append(
                    "Deleting %s will break the following "
                    "associated features, which depend on it:"
                    % deleted_label)
                for dep in other_deps:
                    try:
                        owner = doc.getObject(dep["name"])
                        body = (_body_name_of(doc, owner)
                                if owner else None)
                    except Exception:
                        body = None
                    where = ("%s — " % body) if body else ""
                    lines.append("  %s%s (%s)"
                                 % (where, dep["label"],
                                    dep["name"]))
            if assembly_deps and not other_deps:
                lines.append(
                    "Remove undoes the delete and restores the "
                    "component and its joints/groups. Delete "
                    "Anyway keeps the deletion.")
            else:
                lines.append(
                    "Remove undoes the delete and keeps the "
                    "parametric history. Delete Anyway keeps "
                    "the deletion — the broken features stay "
                    "Invalid and their stale shapes stay hidden."
                )
            self._label = QtWidgets.QLabel("\n".join(lines), self)
            self._label.setWordWrap(True)
            self._status = QtWidgets.QLabel("", self)
            self._status.setWordWrap(True)
            self._btn_remove = QtWidgets.QPushButton("Remove", self)
            self._btn_remove.setDefault(True)
            self._btn_anyway = QtWidgets.QPushButton("Delete Anyway",
                                                     self)
            self._btn_cancel = QtWidgets.QPushButton("Cancel", self)
            self._btn_remove.clicked.connect(self._on_remove)
            self._btn_anyway.clicked.connect(self.accept)
            self._btn_cancel.clicked.connect(self.reject)
            row = QtWidgets.QHBoxLayout()
            row.addWidget(self._btn_remove)
            row.addWidget(self._btn_anyway)
            row.addWidget(self._btn_cancel)
            layout = QtWidgets.QVBoxLayout(self)
            layout.addWidget(self._label)
            layout.addWidget(self._status)
            layout.addLayout(row)

        def _on_remove(self):
            """Undo the Std_Delete transaction and restore the hidden
            shapes. The undo restores the deleted objects (the "Delete"
            transaction is on top — the dialog is modal, so nothing
            else could have run). Visibility is NOT a transaction
            participant, so it is restored explicitly."""
            doc = self._doc
            # R-15: the document this delete happened in may have
            # closed (and a same-named one opened) while the dialog
            # sat open — undoing then would hit the wrong document.
            if not _doc_is_live(doc):
                self._status.setText(
                    "That document has closed — there is nothing "
                    "to undo here. Use Delete Anyway to dismiss.")
                return
            try:
                doc.undo()
                doc.recompute()
            except Exception as exc:
                self._status.setText(
                    "Could not undo the delete (%s) — the deletion "
                    "stands. Use Delete Anyway to keep it." % exc
                )
                return
            missing = [n for n in self._deleted_names
                       if doc.getObject(n) is None]
            bad = []
            for dep in self._dependents:
                try:
                    obj = doc.getObject(dep["name"])
                except Exception:
                    obj = None
                if obj is None or "Invalid" in list(obj.State):
                    bad.append(dep["name"])
            if missing or bad:
                self._status.setText(
                    "Undo did not restore everything (missing: %s; "
                    "still Invalid: %s) — the deletion stands. Use "
                    "Delete Anyway to keep it."
                    % (", ".join(missing) or "none",
                       ", ".join(bad) or "none")
                )
                return
            _restore_hidden(doc, self._hidden)
            self.accept()

    return DeleteWarningDialog()


class _DeleteGuardObserver(object):
    """App document observer: records every deletion's direct
    dependents (InList at signal time — links are intact then;
    breakDependency runs after the signal) and defers the warning to
    the next event-loop idle, so the Std_Delete transaction is
    committed before any undo is offered. One dialog per cascade
    (coalesced by _DELETE_GUARD_PENDING); a second delete while a
    dialog is open is hidden + logged, never stacked."""

    def slotDeletedObject(self, obj):
        try:
            self._record_deleted(obj)
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: delete guard record failed (%s)\n" % exc
            )

    def slotDeletedDocument(self, doc):
        # R-15: drop only THIS live document's record — a
        # same-named reopened document's record is not ours to pop.
        record = _DELETE_GUARD_RECORDS.get(id(doc))
        if record is not None and record.get("doc") is doc:
            _DELETE_GUARD_RECORDS.pop(id(doc), None)

    def _record_deleted(self, obj):
        global _DELETE_GUARD_PENDING
        try:
            doc = obj.Document
            doc_name = doc.Name
        except Exception:
            return
        try:
            body_name = _body_name_of(doc, obj)
        except Exception:
            body_name = None
        record = _DELETE_GUARD_RECORDS.get(id(doc))
        if record is None or record.get("doc") is not doc:
            record = {"doc": doc, "deleted": {}, "dependents": {}}
            _DELETE_GUARD_RECORDS[id(doc)] = record
        record["deleted"][obj.Name] = {
            "label": obj.Label, "type": obj.TypeId, "body": body_name,
            # ASM-4: joint-like classification + outbound targets
            # captured at signal time (links intact); the handler
            # warns when a component and a joint-like object
            # referencing it die in the same cascade (stock
            # pre-deletes unsuppressed joints and grounds, which
            # the already-deleted drop used to silence).
            "kind": _joint_like_kind(obj),
            "targets": _joint_like_targets(obj),
            "assembly": bool(obj.isDerivedFrom(
                "Assembly::AssemblyObject")),
        }
        try:
            in_list = list(obj.InList)
        except Exception:
            in_list = []
        for dep in in_list:
            try:
                entry = record["dependents"].get(dep.Name)
                if entry is None:
                    entry = {"label": dep.Label, "type": dep.TypeId,
                             "via_bodies": set(),
                             "via_names": set(),
                             "kind": _joint_like_kind(dep)}
                    record["dependents"][dep.Name] = entry
                entry["via_bodies"].add(body_name)
                entry["via_names"].add(obj.Name)
            except Exception:
                continue
        if not _DELETE_GUARD_PENDING:
            _DELETE_GUARD_PENDING = True
            try:
                from PySide import QtCore

                QtCore.QTimer.singleShot(0, _delete_guard_handle_all)
            except Exception as exc:
                _DELETE_GUARD_PENDING = False
                _visible_refusal(
                    "ModernDisplay: delete guard could not defer the "
                    "warning (%s)\n" % exc
                )


def _delete_guard_handle_all():
    """Deferred handler: drain every pending delete record (one dialog
    per document at most). Runs after Std_Delete returned, so the
    transaction is committed and doc.undo() is safe."""
    global _DELETE_GUARD_PENDING
    _DELETE_GUARD_PENDING = False
    records = dict(_DELETE_GUARD_RECORDS)
    _DELETE_GUARD_RECORDS.clear()
    for _key, record in records.items():
        try:
            _delete_guard_handle_record(record)
        except Exception as exc:
            _visible_refusal(
                "ModernDisplay: delete guard handling failed (%s)\n"
                % exc
            )


def _delete_guard_handle_record(record):
    """One pending delete (one document): scrub the rollback set,
    resolve the external dependents, hide stale shapes, show the
    dialog when the decision says so.

    R-15 stale-document guard: the record acts only on the exact
    live document the delete happened in. If that document closed
    before this deferred handler ran — even if a same-named
    document has since opened — the record is dropped untouched:
    no scrub, no hiding, no dialog offering undo in the wrong
    document."""
    doc = record.get("doc")
    if not _doc_is_live(doc):
        return
    deleted_names = set(record["deleted"])
    try:
        mode_on = (_active_workbench_name() == "ModernDisplayWorkbench")
    except Exception:
        mode_on = False
    guard_on = delete_guard_enabled()
    # R-7: the safety scrub is ungated — workbench and the
    # DeleteGuard toggle gate only the warning dialog below.
    _scrub_deleted_from_rollback(doc, deleted_names)
    dependents = []
    # ASM-4 assembly dependents.  Two shapes, both silent
    # before: (a) a component and a joint-like object
    # referencing it in the same deleted set (stock
    # ViewProviderAssembly pre-deletes unsuppressed joints and
    # grounded joints, so the already-deleted drop silenced
    # them); (b) a surviving broken joint-like dependent
    # (suppressed joint, rigid group -- its containing group is
    # the assembly itself, so the external-Body filter dropped
    # it).  No warning for a joint deleted alone (its targets
    # survive), a component without joints, or a whole-assembly
    # cascade (everything referencing the parts dies with it).
    assembly_deleted = any(
        entry.get("assembly")
        for entry in record["deleted"].values())
    if not assembly_deleted:
        for name, entry in record["deleted"].items():
            if not entry.get("kind"):
                continue
            if any(target in deleted_names and target != name
                   for target in entry.get("targets") or []):
                dependents.append({
                    "name": name, "label": entry["label"],
                    "type": entry["type"], "kind": entry["kind"],
                    "deleted_with": True})
    for name, entry in record["dependents"].items():
        if name in deleted_names:
            continue
        try:
            obj = doc.getObject(name)
        except Exception:
            obj = None
        if obj is None:
            continue
        if entry.get("kind") and not assembly_deleted and \
                (entry.get("via_names") or set()) & deleted_names:
            dependents.append({
                "name": name, "label": entry["label"],
                "type": entry["type"], "kind": entry["kind"],
                "deleted_with": False})
            continue
        try:
            dep_body = _body_name_of(doc, obj)
        except Exception:
            dep_body = None
        if _is_external_dependent(name, dep_body,
                                   entry.get("via_bodies") or set()):
            dependents.append({"name": name, "label": entry["label"],
                               "type": entry["type"]})
    dependents.sort(key=lambda d: d["name"])
    show, reason = delete_guard_should_show(
        dependents, mode_on, guard_on,
        _delete_guard_panel_active(), _delete_guard_dialog_open())
    if not show:
        App.Console.PrintMessage(
            "ModernDisplay: delete guard skipped (%s).\n" % reason
        )
        return
    hidden = _hide_stale_shapes(doc, dependents)
    deleted = [{"name": n, "label": record["deleted"][n]["label"],
                "type": record["deleted"][n]["type"]}
               for n in sorted(deleted_names) if n in record["deleted"]]
    global _DELETE_DIALOG
    try:
        _DELETE_DIALOG = _make_delete_warning_dialog(
            doc, deleted, dependents, hidden)
        _DELETE_DIALOG.finished.connect(_on_delete_dialog_closed)
        _DELETE_DIALOG.show()
    except Exception as exc:
        _visible_refusal(
            "ModernDisplay: delete warning dialog failed (%s)\n" % exc
        )
        _DELETE_DIALOG = None


def _on_delete_dialog_closed(_result=None):
    global _DELETE_DIALOG
    _DELETE_DIALOG = None


_DELETE_GUARD_OBSERVER = None


def install_delete_guard():
    """Install the delete-guard document observer once per session
    (GUI only). It stays installed for the session; the persisted
    Mod/ModernDisplay/DeleteGuard parameter (default ON) and the
    active workbench gate the warning dialog only — the rollback
    safety scrub always runs (R-7). Returns True if newly
    installed, False if already installed or no GUI is available."""
    global _DELETE_GUARD_OBSERVER
    if _DELETE_GUARD_OBSERVER is not None:
        return False
    try:
        import FreeCADGui as Gui  # noqa: F401  (Gui must exist)
    except Exception:
        return False
    _DELETE_GUARD_OBSERVER = _DeleteGuardObserver()
    App.addDocumentObserver(_DELETE_GUARD_OBSERVER)
    return True


def delete_guard_installed():
    return _DELETE_GUARD_OBSERVER is not None
