# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay command logic: the Gui command classes, selection-
driven workbench switching, and the selection status readout.

Two clusters were split out in R-18 (file splits, sliced as
touched) and are re-exported below, so ModernDisplayCmd.<name>
paths keep resolving to the same objects as the new homes:
the preference-pack / addon-defaults cluster in
ModernDisplayPacks.py (slice 1), and the delete guard plus the
Settings toggle accessors in ModernDisplayDeleteGuard.py
(slice 2).  Shim direction is Cmd -> Packs / DeleteGuard only;
neither module imports Cmd.  The delete guard's rebound state
(_DELETE_GUARD_OBSERVER, _DELETE_DIALOG, _DELETE_GUARD_PENDING)
is delegated live via module __getattr__ below, never copied.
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

# R-18 slice 2 shim: re-export the delete guard + Settings toggle
# accessors from their new home.  These are the same objects, not
# copies.  The three rebound state names are NOT imported here
# (that would freeze stale values); __getattr__ below delegates
# reads of them to ModernDisplayDeleteGuard live.
from ModernDisplayDeleteGuard import (  # noqa: F401
    _moderndisplay_param_group,
    _active_workbench_name,
    _visible_refusal,
    _DELETE_GUARD_RECORDS,
    _doc_is_live,
    delete_guard_enabled,
    set_delete_guard,
    tree_double_click_guided_edit_enabled,
    set_tree_double_click_guided_edit,
    versions_enabled,
    set_versions_panel,
    macros_enabled,
    set_macros_panel,
    quick_bar_enabled,
    form_tools_enabled,
    assembly_tools_enabled,
    set_assembly_tools,
    guided_joint_panel_enabled,
    set_guided_joint_panel,
    assembly_status_banner_enabled,
    set_assembly_status_banner,
    assembly_interference_on_solve_enabled,
    set_assembly_interference_on_solve,
    set_form_tools,
    set_quick_bar,
    shell_table_validation_enabled,
    set_shell_table_validation,
    confirm_key_enabled,
    set_confirm_key,
    _body_name_of,
    _is_external_dependent,
    _joint_like_kind,
    _joint_like_targets,
    find_delete_dependents,
    delete_guard_should_show,
    _delete_guard_panel_active,
    _delete_guard_dialog_open,
    _scrub_deleted_from_rollback,
    _hide_stale_shapes,
    _restore_hidden,
    _make_delete_warning_dialog,
    _DeleteGuardObserver,
    _delete_guard_handle_all,
    _delete_guard_handle_record,
    _on_delete_dialog_closed,
    install_delete_guard,
    delete_guard_installed,
)

# Rebound delete-guard state, delegated live (see shim note above).
_DELETE_GUARD_STATE_NAMES = frozenset((
    "_DELETE_GUARD_OBSERVER",
    "_DELETE_DIALOG",
    "_DELETE_GUARD_PENDING",
))


def __getattr__(name):
    if name in _DELETE_GUARD_STATE_NAMES:
        import ModernDisplayDeleteGuard as _DeleteGuard
        return getattr(_DeleteGuard, name)
    raise AttributeError(
        "module %r has no attribute %r" % (__name__, name))


def __dir__():
    return sorted(set(globals()) | _DELETE_GUARD_STATE_NAMES)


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
