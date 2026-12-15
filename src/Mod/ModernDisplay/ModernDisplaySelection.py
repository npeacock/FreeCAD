# SPDX-License-Identifier: LGPL-2.1-or-later
"""Selection-driven workbench switching and the selection readout.

Split out of ModernDisplayCmd.py in R-18 slice 3 (file splits,
sliced as touched).  ModernDisplayCmd re-exports every name
defined here, so existing ModernDisplayCmd.<name> paths keep
resolving to the same objects; new code may import this module
directly.  Shim direction is Cmd -> Selection only: this module
must never import ModernDisplayCmd.

The cluster is the selection -> workbench classification and
switching observer, the selection-switching / Instant3D /
status-readout toggle accessors (the registry still names
ModernDisplayCmd as the owning module; the shim resolves those
paths), the drag-manager install, the S14b command label/icon
helpers, and the A1 status-bar selection readout.  Its only
sibling dependencies are the shared helpers that already live
in ModernDisplayDeleteGuard (_moderndisplay_param_group,
_active_workbench_name, assembly_tools_enabled) and _param_has
in ModernDisplayPacks, so neither side imports the other.

State note: _SELECTION_OBSERVER, _DRAG_MANAGER,
_STATUSBAR_OBSERVER and _STATUSBAR_TIMER are rebound at
runtime, so a plain re-export would freeze stale values in
Cmd.  Cmd therefore delegates reads of those four names to
this module (module __getattr__), and
ModernDisplayCmd._SELECTION_OBSERVER always reads the live
observer (the panel base suspend/resume and the task strip
read it through Cmd).  SURFACE_TYPEIDS, MODERN_COMMAND_ICONS
and _SUBELEMENT_KINDS are never rebound, so the re-exported
objects are the same objects on both paths.

GUI imports stay lazy inside the functions that need them,
exactly as before the split, so this module imports cleanly
from FreeCADCmd.
"""

import FreeCAD as App

import ModernDisplayRegistry as _Registry
from ModernDisplayDeleteGuard import (
    _active_workbench_name,
    _moderndisplay_param_group,
    assembly_tools_enabled,
)
from ModernDisplayPacks import _param_has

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
