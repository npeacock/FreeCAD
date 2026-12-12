# SPDX-License-Identifier: LGPL-2.1-or-later
"""Thin guided task-panel base (R-9).

``GuidedTaskPanelBase`` is the dialog shell every guided panel
shares, with no PartDesign assumptions: it knows a document, a
transaction, pick rows, a status line, OK-greying, and teardown.
It does NOT know a Body, a feature, a profile sketch, or an
operation -- those live in the PartDesign subclass
(``ModernDisplayGuided.GuidedPanelBase``), and an assembly panel
can subclass this base directly with its own object model.

What the base owns:

* lifecycle flags (closed / torn down / accepted / reap
  suppression) and the exception-safe teardown template: reap
  first (subclass hook), then cosmetic steps, each guarded so one
  throwing step never strands the rest (R-6);
* transaction commit/abort seams and commit honesty (a failed
  commit refuses OK, dialog stays open, flag stays set);
* pick-row plumbing: register rows with a hide policy, activate
  a row, restore forced/hidden visibility on teardown;
* status + apply-error reporting and OK-greying;
* the form-destroyed reap hook (external closeDialog never calls
  reject(), so the form's destruction reaps the panel);
* the active-panel registry (ground truth for "a panel is
  open": registered, not closed, and a task dialog showing).

Subclass hooks (defaults are safe no-ops / refuse):
``_is_valid()``, ``_refresh_status()``, ``_sync_feature()``,
``_apply_pick_visibility()``, ``_hide_incanvas_input()``,
``_reap_uncommitted()``, ``_teardown_extra_steps()``,
``_after_teardown()``, ``_after_reject()``,
``_ok_blocked_reason()``, ``_is_registered_active()``.

Headless-safe: importing this module needs no Gui.  The class is
defined either way; Gui-only behaviour guards on availability.
Gui-layer Python only; imports the leaf events module and
nothing else from Modern Display.
"""

import FreeCAD as App

import ModernDisplayEvents as _Events

try:
    import FreeCADGui as Gui
except Exception:  # noqa: BLE001 - FreeCADCmd has no Gui
    Gui = None

try:
    from PySide import QtCore, QtWidgets
except Exception:  # noqa: BLE001 - headless
    QtCore = None
    QtWidgets = None


# ---------------------------------------------------------------------------
# Active-panel registry
# ---------------------------------------------------------------------------

_ACTIVE_PANEL = None


def get_active_panel():
    return _ACTIVE_PANEL


def set_active_panel(panel):
    global _ACTIVE_PANEL
    _ACTIVE_PANEL = panel


def clear_active_panel(panel=None):
    """Clear the registry; with ``panel``, only if it names it."""
    global _ACTIVE_PANEL
    if panel is None or _ACTIVE_PANEL is panel:
        _ACTIVE_PANEL = None


def guided_task_panel_open():
    """True when a guided task panel is genuinely open: the
    registry names a not-closed panel AND a task dialog is
    actually showing (R-6 ground truth -- the registry alone can
    go stale when closeDialog does not destroy the form)."""
    panel = _ACTIVE_PANEL
    if panel is None or getattr(panel, "_closed", True):
        return False
    if Gui is None:
        return False
    try:
        return Gui.Control.activeTaskDialog() is not None
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Shared dialog helpers
# ---------------------------------------------------------------------------

def find_ok_button():
    """The task view's OK button, or None.

    Prefer a VISIBLE Ok button: after a sketch-edit round-trip
    the pre-edit dialog's button box can linger invisible under
    the main window, and findChildren() returns it first --
    measured Dec 5 (Hole gate phase 6): the OK click then hits
    an enabled-but-invisible button and the dialog never closes.
    Fall back to the first Ok button found when none is visible,
    so pre-show greying keeps working."""
    if Gui is None or QtWidgets is None:
        return None
    try:
        mw = Gui.getMainWindow()
    except Exception:
        return None
    if mw is None:
        return None
    first = None
    for box in mw.findChildren(QtWidgets.QDialogButtonBox):
        btn = box.button(QtWidgets.QDialogButtonBox.Ok)
        if btn is None:
            continue
        if first is None:
            first = btn
        try:
            if btn.isVisible():
                return btn
        except Exception:
            return btn
    return first


def suspend_selection_switching():
    """Suspend selection-driven workbench switching while a
    guided panel is open (picking would otherwise switch the
    ribbon mid-dialog).  Returns True when suspended.  Logs a
    warning when the observer is not found: a silent miss would
    leave switching live mid-panel with no trail."""
    if Gui is None:
        return False
    try:
        import ModernDisplayCmd as Cmd
        obs = getattr(Cmd, "_SELECTION_OBSERVER", None)
        if obs is None:
            App.Console.PrintWarning(
                "Modern guided panel: selection observer not found "
                "— workbench switching stays live while the panel "
                "is open (architect SF-6)\n")
            return False
        Gui.Selection.removeObserver(obs)
        return True
    except Exception as exc:  # noqa: BLE001 - warn, don't crash
        App.Console.PrintWarning(
            "Modern guided panel: could not suspend selection "
            "switching (%s)\n" % exc)
        return False


def resume_selection_switching(suspended):
    if not suspended or Gui is None:
        return
    try:
        import ModernDisplayCmd as Cmd
        obs = getattr(Cmd, "_SELECTION_OBSERVER", None)
        if obs is None:
            App.Console.PrintWarning(
                "Modern guided panel: selection observer not found "
                "on resume — switching stays suspended\n")
            return
        Gui.Selection.addObserver(obs)
    except Exception as exc:  # noqa: BLE001 - warn, don't crash
        App.Console.PrintWarning(
            "Modern guided panel: could not resume selection "
            "switching (%s)\n" % exc)


def scrub_rollback_or_warn(doc, obj):
    """Scrub ``obj`` from the rollback set before deleting it
    (F11 rule; R-7 fail-closed, via the leaf events service).
    Returns True only when the object is provably out of the
    set -- the caller must NOT delete on False."""
    if obj is None:
        return True
    try:
        _Events.scrub_rollback(doc, obj)
        return True
    except Exception as exc:  # noqa: BLE001 - warn, abort delete
        try:
            App.Console.PrintWarning(
                "ModernDisplay: rollback scrub failed for %s (%s) "
                "-- delete aborted\n"
                % (getattr(obj, "Name", obj), exc))
        except Exception:
            pass
        return False


# ---------------------------------------------------------------------------
# The thin base
# ---------------------------------------------------------------------------

class GuidedTaskPanelBase:
    """Dialog lifecycle / teardown / status / pick-row shell.

    Constructor takes only the document (plus wording/kind);
    subclasses add their own object model after ``super()``."""

    def __init__(self, doc, command_name="Modern",
                 panel_kind="panel"):
        self.doc = doc
        self._command_name = command_name
        self._panel_kind = panel_kind
        self._closed = False
        self._torn_down = False
        # True while the panel is closed to leave for an external
        # edit (sketch edit on the PartDesign path): the work was
        # committed on leaving and must survive the close.
        self._leaving_for_sketch = False
        # R-6 lifecycle outcome flags.  _accepted is set only
        # after the commit succeeds; _suppress_reap is set by the
        # launch guard when a panel that does not own its object
        # fails to show; _reaped makes the reap idempotent.
        self._accepted = False
        self._suppress_reap = False
        self._reaped = False
        self._txn_open = True
        self._applying = False
        # F4 (D6): the last loud commit-path failure, or None.
        # While set, OK is greyed and the status line shows it.
        self._apply_error = None
        # Pick rows: name -> hide-solid policy; the active row.
        self._pick_rows = {}
        self._current_pick_row = None
        self._pick_filter = None
        # Visibility bookkeeping: (obj, was_visible) pairs hidden
        # or forced visible for picking; restored on teardown.
        self._hidden_for_pick = []
        self._shown_for_pick = []
        # The workbench the panel opened from (flow return).
        self._open_wb = None
        self._switching_suspended = False
        self._observer = None
        self.form = None
        self.status_label = None

    # -- subclass hooks (safe defaults) ------------------------------
    def _is_valid(self):
        return False

    def _refresh_status(self):
        pass

    def _sync_feature(self):
        pass

    def _apply_pick_visibility(self):
        pass

    def _hide_incanvas_input(self):
        pass

    def _reap_uncommitted(self):
        """Remove whatever the panel created but never committed.
        The PartDesign subclass owns the real reap (R-6); a panel
        that creates nothing inherits this no-op."""
        self._reaped = True

    def _teardown_extra_steps(self):
        """Extra (name, callable) teardown steps, run after the
        observer removal and before selection switching resumes."""
        return []

    def _after_teardown(self):
        pass

    def _after_reject(self):
        pass

    def _ok_blocked_reason(self):
        """A reason OK must stay greyed, or None.  Default: a
        loud apply failure blocks; subclasses add their own."""
        return self._apply_error

    def _is_registered_active(self):
        return _ACTIVE_PANEL is self

    # -- transaction seams -------------------------------------------
    def _commit_transaction(self):
        """Commit the panel transaction (seam: the gate injects
        a failure here).  Raises on failure so the caller can
        report it and keep the dialog open (R-6)."""
        self.doc.commitTransaction()

    def _abort_transaction(self):
        self.doc.abortTransaction()

    def _commit_open_transaction_or_refuse(self):
        """Commit if a transaction is open; on failure refuse OK
        inline (dialog stays open, _txn_open stays True, nothing
        reports success).  True when committed / nothing open."""
        if not self._txn_open:
            return True
        try:
            self._commit_transaction()
        except Exception as exc:  # noqa: BLE001 - loud (R-6)
            return self._refuse_accept(
                "Commit failed (%s) — the feature is not "
                "committed; the panel is still open." % exc)
        self._txn_open = False
        return True

    def _scrub_rollback(self, obj):
        """Scrub before delete (F11/R-7); False = do not delete."""
        return scrub_rollback_or_warn(
            getattr(self, "doc", None), obj)

    def _is_live_panel(self):
        """Ground truth for "this panel is the open dialog":
        registered active, not closed, task dialog showing."""
        if getattr(self, "_closed", True):
            return False
        if not self._is_registered_active():
            return False
        if Gui is None:
            return False
        try:
            return Gui.Control.activeTaskDialog() is not None
        except Exception:
            return False

    # -- pick-row plumbing -------------------------------------------
    def _register_pick_row(self, name, hide_solid):
        """Register a pick row's hide policy: True hides the
        solid while that row is picking, False keeps it visible."""
        self._pick_rows[name] = bool(hide_solid)
        if self._current_pick_row is None:
            self._current_pick_row = name

    def _set_pick_row(self, name):
        """Activate a pick row, applying its hide policy now."""
        if name not in self._pick_rows:
            return
        # An in-canvas overlay belongs to the previous row's
        # value -- a row change hides it.
        self._hide_incanvas_input()
        self._current_pick_row = name
        self._apply_pick_visibility()

    def _restore_shown_for_pick(self):
        """Undo forced-visible picks: back to the recorded state."""
        for obj, was_visible in self._shown_for_pick:
            try:
                if obj.ViewObject is not None:
                    obj.ViewObject.Visibility = bool(was_visible)
            except Exception:
                pass
        self._shown_for_pick = []

    def _restore_hidden_for_pick(self):
        for obj, _was in self._hidden_for_pick:
            try:
                if obj.ViewObject is not None:
                    obj.ViewObject.Visibility = True
            except Exception:
                pass
        self._hidden_for_pick = []

    # -- status / OK-greying -----------------------------------------
    def _set_status(self, text):
        try:
            if self.status_label is not None:
                self.status_label.setText(text)
        except Exception:
            pass

    def _update_ok_button(self):
        btn = find_ok_button()
        if btn is not None:
            try:
                btn.setEnabled(
                    self._is_valid()
                    and self._ok_blocked_reason() is None)
            except Exception:
                pass

    def _report_apply_error(self, detail):
        """A commit-path write failed -- say so loudly in the
        status line and grey OK instead of swallowing it."""
        self._apply_error = detail
        self._set_status(detail)
        self._update_ok_button()

    def _clear_apply_error(self):
        self._apply_error = None

    def _refresh_status_apply_error(self):
        """When a commit-path write failed, show it instead of
        the normal status.  True when it handled the status."""
        if getattr(self, "_apply_error", None) is None:
            return False
        self._set_status(self._apply_error)
        try:
            volume_label = getattr(self, "volume_label", None)
            if volume_label is not None:
                volume_label.setText(
                    "Volume: — (settings could not be applied)")
        except Exception:
            pass
        self._update_ok_button()
        return True

    def _refuse_accept(self, reason):
        """Refuse OK with the reason inline (R-6 commit honesty):
        dialog stays open, transaction state untouched."""
        self._set_status(reason)
        try:
            App.Console.PrintWarning(
                "Modern guided panel: %s\n" % reason)
        except Exception:
            pass
        return False

    # -- form-destroyed reap -----------------------------------------
    def _arm_form_destroyed_hook(self):
        """Connect the form's destroyed signal to teardown:
        closeDialog() never calls reject(), so a panel closed
        from outside would otherwise leave the active registry
        pointing at deleted widgets.  Idempotent via _teardown."""
        if self._closed or self._torn_down:
            return
        form = getattr(self, "form", None)
        if form is None:
            return
        try:
            form.destroyed.connect(self._on_form_destroyed)
        except Exception:
            pass

    def _on_form_destroyed(self, _obj=None):
        try:
            self._teardown()
        except Exception:
            pass

    # -- TaskDialog protocol -----------------------------------------
    def getStandardButtons(self):
        if QtWidgets is None:
            return 0
        return (QtWidgets.QDialogButtonBox.Ok
                | QtWidgets.QDialogButtonBox.Cancel)

    def isAllowedAlterDocument(self):
        return True

    # -- teardown template -------------------------------------------
    def _safe_teardown_step(self, name, fn):
        """Run one teardown step; a failure warns and the rest
        still runs (R-6 exception-safe teardown)."""
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 - warn, continue
            try:
                App.Console.PrintWarning(
                    "Modern guided panel: teardown step %s "
                    "failed (%s)\n" % (name, exc))
            except Exception:
                pass

    def _teardown(self, restore_hidden=True):
        if getattr(self, "_torn_down", False):
            return
        self._torn_down = True
        self._closed = True
        # Reap FIRST, before any cosmetic step can throw: every
        # close path (OK after commit, Cancel, X, Esc, external
        # closeDialog, form-destroyed, launch failure) leaves no
        # stranded transaction and no leaked object.
        self._safe_teardown_step("reap", self._reap_uncommitted)
        # An in-canvas overlay is a child of the GL widget, not
        # the panel form -- it would outlive the panel.
        self._safe_teardown_step(
            "hide in-canvas input", self._hide_incanvas_input)

        def _drop_overlay():
            if getattr(self, "_incanvas_box", None) is not None:
                self._incanvas_box.deleteLater()
                self._incanvas_box = None
        self._safe_teardown_step("drop overlay", _drop_overlay)

        def _remove_observer():
            observer = getattr(self, "_observer", None)
            if observer is not None and Gui is not None:
                Gui.Selection.removeObserver(observer)
        self._safe_teardown_step(
            "remove observer", _remove_observer)
        for _name, _fn in self._teardown_extra_steps():
            self._safe_teardown_step(_name, _fn)
        self._safe_teardown_step(
            "resume selection switching",
            lambda: resume_selection_switching(
                getattr(self, "_switching_suspended", False)))
        # Always un-force a shown solid; hidden-restore is gated
        # on restore_hidden (OK keeps the base hidden behind the
        # new Tip; Cancel restores it).
        self._safe_teardown_step(
            "restore shown solid", self._restore_shown_for_pick)
        if restore_hidden:
            self._safe_teardown_step(
                "restore hidden solid",
                self._restore_hidden_for_pick)

        def _hide_preview():
            feature = getattr(self, "feature", None)
            if feature is None:
                return
            # The reap may have deleted it; touching a deleted
            # object warns (or worse).
            try:
                if self.doc.getObject(feature.Name) is None:
                    return
            except Exception:
                return
            feature.ViewObject.showPreview(False)
        self._safe_teardown_step("hide preview", _hide_preview)
        clear_active_panel(self)
        self._safe_teardown_step(
            "after teardown", self._after_teardown)

    def reject(self):
        if getattr(self, "_torn_down", False):
            # Already torn down (X / Esc / external close, or
            # left for external edit) -- teardown already reaped
            # or deliberately kept the work.
            return True
        # Teardown reaps uncommitted work on every close path,
        # Cancel included (R-6) -- no per-panel reject copies.
        self._teardown(restore_hidden=True)
        self._after_reject()
        return True
