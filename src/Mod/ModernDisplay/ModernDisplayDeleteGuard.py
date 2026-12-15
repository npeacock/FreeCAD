# SPDX-License-Identifier: LGPL-2.1-or-later
"""Delete protection and the Settings toggle accessors.

Split out of ModernDisplayCmd.py in R-18 slice 2 (file splits,
sliced as touched).  ModernDisplayCmd re-exports every name
defined here, so existing ModernDisplayCmd.<name> paths keep
resolving to the same objects; new code may import this module
directly.  Shim direction is Cmd -> DeleteGuard only: this
module must never import ModernDisplayCmd.

The cluster is the F13 delete guard (post-delete repair dialog,
observer, rollback scrub) plus the persisted toggle getter/setter
pairs the Settings home and the strip read through the registry
(the registry still names ModernDisplayCmd as the owning module;
the shim resolves those paths).  The three small helpers at the
top (_moderndisplay_param_group, _active_workbench_name,
_visible_refusal) moved with the cluster because both it and the
code staying in Cmd call them; hosting them here keeps either
side from importing the other.  Cmd re-exports them too.

State note: _DELETE_GUARD_OBSERVER, _DELETE_DIALOG and
_DELETE_GUARD_PENDING are rebound by the guard at runtime, so a
plain re-export would freeze stale values in Cmd.  Cmd therefore
delegates reads of those three names to this module (module
__getattr__), and ModernDisplayCmd._DELETE_DIALOG always reads
the live dialog.  _DELETE_GUARD_RECORDS is only ever mutated in
place, so the re-exported dict is the same object on both paths.

GUI imports stay lazy inside the functions that need them,
exactly as before the split, so this module imports cleanly
from FreeCADCmd.
"""

import FreeCAD as App

import ModernDisplayRegistry as _Registry

# --- Shared helpers (moved with the cluster; see module docstring) ---


def _moderndisplay_param_group():
    return App.ParamGet(_Registry.PARAM_GROUP)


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


def _visible_refusal(message):
    """R-12: a user-invoked command failure is seen in the status
    bar, not only in the report view."""
    try:
        import ModernDisplayPanelBase as _PanelBase
        _PanelBase.visible_refusal(str(message).strip())
    except Exception:
        App.Console.PrintWarning(str(message))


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
