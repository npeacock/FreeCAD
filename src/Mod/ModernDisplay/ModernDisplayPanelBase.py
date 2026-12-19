# SPDX-License-Identifier: LGPL-2.1-or-later
"""Thin guided task-panel base (R-9/R-10).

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
* pick-row plumbing: a declarative row table (hide policy,
  button/label, pick/unpick handlers), row activation, and
  forced/hidden visibility restore on teardown;
* the status template (blocked-state check, render hook,
  status/readout writes, after-callbacks) plus apply-error
  reporting and OK-greying;
* snapshot/restore from a declarative field spec (combo, spin,
  check, attribute, object/pair, custom), so panels state their
  fields once instead of copying snapshot/restore bodies;
* a visibility service (record/force/hide/restore + named
  re-assert timers) shared by every pick surface;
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
Gui-layer Python only; imports the leaf rollback and
assumption-log modules and nothing else from Modern Display.
"""

import re

import FreeCAD as App

import ModernDisplayAssumptions as _Assumptions
import ModernDisplayRollback as _Rollback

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
# Assumption log switch (R-14 D8)
# ---------------------------------------------------------------------------

ASSUMPTION_LOG_PARAM = "AssumptionLog"
_PARAM_GROUP = "User parameter:BaseApp/Preferences/Mod/ModernDisplay"


def assumption_log_enabled():
    """Guided-panel assumption log on/off (persisted, default ON).

    On: guided inference (automatic operation, tangent-chain
    expansion, linked-sketch offers, whole-sketch profile, ...)
    is listed in the panel with per-entry Undo and No+ decline.
    Off: silent inference exactly as before R-14 -- no rows, no
    suppression, the same choices made the same way.  The sketch
    assumption log predates this switch and is not governed by it.
    """
    try:
        return bool(App.ParamGet(_PARAM_GROUP).GetBool(
            ASSUMPTION_LOG_PARAM, True))
    except Exception:
        return True


def set_assumption_log(enabled):
    """Set the assumption-log switch and persist it (D8).  A panel
    already open follows it on its next status refresh: off hides
    the section and stops recording/suppressing at once."""
    App.ParamGet(_PARAM_GROUP).SetBool(
        ASSUMPTION_LOG_PARAM, bool(enabled))
    App.saveParameter()
    panel = get_active_panel()
    if panel is not None:
        try:
            panel._refresh_assumption_section()
        except Exception:
            pass
    return bool(enabled)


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
    set -- the caller must NOT delete on False.

    R-18 slice 44: the implementation moved verbatim to the
    headless leaf ModernDisplayRollback (App + Events only)
    so the guided core can scrub without importing this
    Gui-layer module; this delegate keeps the PanelBase path
    resolving for every panel and assembly caller, identical
    behaviour, and looks the leaf function up at call time.
    """
    return _Rollback.scrub_rollback_or_warn(doc, obj)



# ---------------------------------------------------------------------------
# R-12: plain-words user text, visible refusals, unavailable reasons
# ---------------------------------------------------------------------------

LAST_VISIBLE_MESSAGE = {"text": None}

_INTERNAL_CODE_RE = re.compile(
    r"\s*\(?\bC-(?:SH|ASM|SK)\d+(?:\s*/\s*C-(?:SH|ASM|SK)\d+)?\)?")
_COMMAND_ID_RE = re.compile(r"\bModern(?:Display)?_[A-Za-z][A-Za-z0-9_]*\b")
_TYPE_ID_RE = re.compile(r"\b[A-Za-z][A-Za-z0-9]*::[A-Za-z][A-Za-z0-9]*\b")
_STOCK_RE = re.compile(r"\bstock\b", re.I)


def plain_user_text(text):
    """User-visible text with internal codes/names removed (R-12).

    Source strings are written in plain words; this is the safety
    net for dynamic text (exceptions, fallback reasons) so an
    internal piece code, command id, type id, or the word for the
    built-in tools can never reach a panel, tooltip, or the status
    bar.  Meaning is preserved: the built-in tools become "the
    standard tools", a type id becomes its plain tail word.
    """
    if text is None:
        return ""
    out = str(text)
    out = _INTERNAL_CODE_RE.sub("", out)
    out = _COMMAND_ID_RE.sub("this tool", out)
    out = _TYPE_ID_RE.sub(
        lambda m: m.group(0).split("::", 1)[1], out)
    out = _STOCK_RE.sub("standard", out)
    out = out.replace("ShapeBinder", "linked sketch")
    out = out.replace("UpToFace", "up to face")
    out = out.replace("TransformMode", "what to transform")
    out = re.sub(r"\s+([.,;:])", r"\1", out)
    out = re.sub(r"\(\s*\)", "", out)
    out = re.sub(r"[ \t]{2,}", " ", out)
    return out.strip()


def show_visible_message(text, timeout_ms=8000):
    """Show ``text`` in the main-window status bar (R-12).

    Every refusal that used to go only to the report view goes
    through here as well, so the user sees why nothing happened
    where they acted.  Records LAST_VISIBLE_MESSAGE for gates.
    Returns the plain text shown.
    """
    plain = plain_user_text(text)
    LAST_VISIBLE_MESSAGE["text"] = plain
    if Gui is not None and plain:
        try:
            mw = Gui.getMainWindow()
            if mw is not None:
                mw.statusBar().showMessage(plain, int(timeout_ms))
        except Exception:
            pass
    return plain


def visible_refusal(text, timeout_ms=8000):
    """A refusal the user can see: status bar + console trail."""
    plain = show_visible_message(text, timeout_ms)
    try:
        App.Console.PrintWarning("ModernDisplay: %s\n" % plain)
    except Exception:
        pass
    return plain


def mark_unavailable(widget, reason, keep_tooltip=False):
    """Mark a disabled/placeholder control with its visible reason.

    The reason rides on the widget as a Qt property; the panel's
    always-visible notes line (see ``_refresh_unavailable_notes``)
    lists every marked control that is currently disabled, so the
    reason is readable without hovering.  The tooltip carries the
    same plain words.  Returns the widget.
    """
    plain = plain_user_text(reason)
    try:
        widget.setProperty("modernUnavailableReason", plain)
        if not keep_tooltip:
            widget.setToolTip(plain)
    except Exception:
        pass
    return widget


def mark_unavailable_item(combo, item_text, reason):
    """Mark one disabled combo entry (e.g. Two dimensions) so the
    panel notes line names it and why it cannot be picked."""
    plain = plain_user_text(reason)
    try:
        idx = combo.findText(item_text)
        model = combo.model()
        item = model.item(idx) if hasattr(model, "item") else None
        if item is not None:
            item.setEnabled(False)
            item.setToolTip(plain)
        existing = combo.property("modernUnavailableItems") or ""
        entry = "%s: %s" % (item_text, plain)
        combo.setProperty(
            "modernUnavailableItems",
            (existing + "\n" + entry) if existing else entry)
    except Exception:
        pass
    return combo


def unavailable_notes(form):
    """Visible-reason lines for every marked disabled control and
    disabled combo entry in ``form`` (R-12 sweep, gate-readable)."""
    notes = []
    if form is None or QtWidgets is None:
        return notes
    try:
        widgets = form.findChildren(QtWidgets.QWidget)
    except Exception:
        return notes
    for widget in widgets:
        try:
            if not widget.isVisibleTo(form):
                continue
            items = widget.property("modernUnavailableItems")
            if items:
                for line in str(items).split("\n"):
                    if line and line not in notes:
                        notes.append(line)
            reason = widget.property("modernUnavailableReason")
            if reason and not widget.isEnabled():
                line = str(reason)
                if line not in notes:
                    notes.append(line)
            elif not widget.isEnabled() and isinstance(
                    widget, (QtWidgets.QPushButton,
                             QtWidgets.QCheckBox)):
                # Conditional controls (Clear with nothing picked,
                # Edit sketch with no sketch, ...) still get a
                # visible reason, not a silent grey button (R-12).
                text = widget.text().strip().rstrip("\u2026")
                if text:
                    line = ("%s is not applicable with the "
                            "current settings or selection." % text)
                    if line not in notes:
                        notes.append(line)
        except Exception:
            continue
    return notes


# ---------------------------------------------------------------------------
# Form fitting (HX-1 (d))
# ---------------------------------------------------------------------------

def fit_panel_form(form):
    """Make a guided panel form fit the task dock's width.

    Neal's video: the refusal reason was truncated at the panel's
    right edge mid-sentence.  Measured live: the form's minimum
    width (514 px) exceeded the task dock's scroll viewport
    (477 px), so the status label wrapped at its own 496 px width
    and the right ~55 px — the end of every wrapped line — sat
    off-screen behind a horizontal scroll.  Word-wrap alone
    cannot fix a form that is wider than its viewport.

    The fit: labels wrap and may shrink below their text width,
    combos size to a short minimum instead of their longest
    item, lists may shrink, and the form itself has no minimum
    width.  Idempotent; called from the shared status template
    so every guided/assembly panel gets it without restating it.
    """
    if form is None or QtWidgets is None:
        return False
    try:
        form.setMinimumWidth(0)
        policy = form.sizePolicy()
        policy.setHorizontalPolicy(QtWidgets.QSizePolicy.Ignored)
        form.setSizePolicy(policy)
        for label in form.findChildren(QtWidgets.QLabel):
            label.setWordWrap(True)
            pol = label.sizePolicy()
            pol.setHorizontalPolicy(QtWidgets.QSizePolicy.Ignored)
            label.setSizePolicy(pol)
            label.setMinimumWidth(0)
        for combo in form.findChildren(QtWidgets.QComboBox):
            combo.setSizeAdjustPolicy(
                QtWidgets.QComboBox
                .AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(6)
            combo.setMinimumWidth(0)
        for lst in form.findChildren(QtWidgets.QListWidget):
            pol = lst.sizePolicy()
            pol.setHorizontalPolicy(QtWidgets.QSizePolicy.Ignored)
            lst.setSizePolicy(pol)
            lst.setMinimumWidth(0)
        for btn in form.findChildren(QtWidgets.QPushButton):
            btn.setMinimumWidth(0)
        for check in form.findChildren(QtWidgets.QCheckBox):
            check.setMinimumWidth(0)
        return True
    except Exception:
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
        self._form_fitted = False
        # F4 (D6): the last loud commit-path failure, or None.
        # While set, OK is greyed and the status line shows it.
        self._apply_error = None
        # R-16: snapshot fields that could not be restored, in
        # plain words. While non-empty the status line carries
        # the warning on every refresh, so an edit panel never
        # opens with wrong values unannounced.
        self._restore_failures = []
        # Pick rows: name -> hide-solid policy (the long-standing
        # lookup every panel reads) plus the R-10 row table with
        # button/label/handler facts; the active row.
        self._pick_rows = {}
        self._pick_row_specs = {}
        self._current_pick_row = None
        self._pick_filter = None
        # Visibility bookkeeping: (obj, was_visible) pairs hidden
        # or forced visible for picking; restored on teardown.
        # Named record lists cover secondary surfaces (body
        # sketches hidden for a solid pick, and the like).
        self._hidden_for_pick = []
        self._shown_for_pick = []
        self._named_hidden_for_pick = {}
        self._visibility_timers = {}
        # The workbench the panel opened from (flow return).
        self._open_wb = None
        self._switching_suspended = False
        self._observer = None
        self.form = None
        self.status_label = None
        self._unavailable_label = None
        self._d_hint_label = None
        # R-14: this panel operation's assumption log (leaf
        # engine).  Suppressions live and die with the panel:
        # teardown closes the log, lifting every No+.
        self._assumption_engine = _Assumptions.AssumptionLog()
        self._assumption_section = None
        self._assumption_rows_layout = None
        self._assumption_signature = None

    # -- subclass hooks (safe defaults) ------------------------------
    def _is_valid(self):
        return False

    def _render_status(self):
        """Status render hook for ``_refresh_status``: return
        ``(messages, readout, after)`` -- messages is a list of
        status sentences (or one string, or None to leave the
        status), readout is the volume/readout label text (or a
        callable producing it after the status write, or None),
        after is a list of callables/method names run last
        (profile-button refresh, OK-greying, offers).  Returning
        None leaves every label untouched."""
        return None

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

    # -- pick-row table ----------------------------------------------
    def _register_pick_row(self, name, hide_solid=False, button=None,
                           label=None, on_pick=None, on_unpick=None,
                           on_activate=None, prompt=None,
                           before_activate=None):
        """Register one pick row in the shared table.

        ``hide_solid`` is the row's hide policy (True hides the
        solid while the row is picking).  ``button`` is a widget
        or the name of the panel attribute holding it; ``label``
        is its text or a callable(panel) -> text, refreshed by
        ``_update_pick_row_buttons``.  ``on_pick``/``on_unpick``
        are callables(target, sub) dispatched by
        ``_dispatch_canvas_pick``/``_dispatch_canvas_unpick`` when
        this row is current; ``on_activate`` runs after the row
        becomes current via its button."""
        self._pick_rows[name] = bool(hide_solid)
        self._pick_row_specs[name] = {
            "name": name,
            "hide_solid": bool(hide_solid),
            "button": button,
            "label": label,
            "on_pick": on_pick,
            "on_unpick": on_unpick,
            "on_activate": on_activate,
            "prompt": prompt,
            "before_activate": before_activate,
        }
        if self._current_pick_row is None:
            self._current_pick_row = name
        return self._pick_row_specs[name]

    def _register_pick_rows(self, rows):
        """Register a pick-row table: an iterable of dicts (the
        ``_register_pick_row`` keywords) or ``(name, hide_solid)``
        pairs, in row order."""
        for row in rows or ():
            if isinstance(row, dict):
                self._register_pick_row(**row)
            else:
                self._register_pick_row(row[0], row[1])

    def _pick_row_spec(self, name=None):
        if name is None:
            name = self._current_pick_row
        return self._pick_row_specs.get(name)

    def _set_pick_row(self, name):
        """Activate a pick row, applying its hide policy now."""
        if name not in self._pick_rows:
            return
        # An in-canvas overlay belongs to the previous row's
        # value -- a row change hides it.
        self._hide_incanvas_input()
        self._current_pick_row = name
        self._apply_pick_visibility()

    def _pick_row_button(self, spec):
        button = spec.get("button") if spec else None
        if isinstance(button, str):
            return getattr(self, button, None)
        return button

    def _update_pick_row_buttons(self):
        """Refresh every registered row button's label from the
        table (rows without a button/label are skipped)."""
        for spec in self._pick_row_specs.values():
            button = self._pick_row_button(spec)
            label = spec.get("label")
            if button is None or label is None:
                continue
            try:
                text = label(self) if callable(label) else label
                if text is not None:
                    button.setText(text)
            except Exception:
                pass

    def _connect_pick_row_button(self, name, button=None):
        """Wire a row's button: click activates the row, then
        runs the row's ``on_activate`` hook if it has one."""
        spec = self._pick_row_specs.get(name)
        if spec is None:
            return None
        if button is not None:
            spec["button"] = button
        widget = self._pick_row_button(spec)
        if widget is None:
            return None

        widget.clicked.connect(
            lambda _checked=False, _name=name:
            self._activate_pick_row(_name))
        return widget

    def _activate_pick_row(self, name):
        """Button activation for a pick row: before-hook, row
        change, status prompt, after-hook -- the sequence every
        per-panel button handler copy ran."""
        spec = self._pick_row_specs.get(name) or {}
        before = spec.get("before_activate")
        if before is not None:
            before()
        self._set_pick_row(name)
        prompt = spec.get("prompt")
        if prompt is not None:
            text = prompt(self) if callable(prompt) else prompt
            if text is not None and self.status_label is not None:
                self.status_label.setText(text)
        hook = spec.get("on_activate")
        if hook is not None:
            hook()

    def _on_canvas_pick(self, target, sub):
        """Default pick handler: no row handler, nothing picked."""
        return None

    def _on_canvas_unpick(self, target, sub):
        return None

    def _dispatch_canvas_pick(self, target, sub):
        """Route a canvas pick through the current row's handler,
        falling back to the panel's ``_on_canvas_pick``."""
        spec = self._pick_row_spec()
        handler = spec.get("on_pick") if spec else None
        if handler is not None:
            return handler(target, sub)
        return self._on_canvas_pick(target, sub)

    def _dispatch_canvas_unpick(self, target, sub):
        spec = self._pick_row_spec()
        handler = spec.get("on_unpick") if spec else None
        if handler is not None:
            return handler(target, sub)
        return self._on_canvas_unpick(target, sub)

    # -- visibility service ------------------------------------------
    @staticmethod
    def _visibility_recorded(records, obj):
        return any(o is obj for o, _was in records)

    def _set_object_visibility(self, obj, visible):
        """Set one object's visibility; True when it took."""
        try:
            vobj = obj.ViewObject
            if vobj is None:
                return False
            vobj.Visibility = bool(visible)
            return True
        except Exception:
            return False

    def _force_visible_for_pick(self, obj, records=None,
                                flush=False,
                                reassert_recorded=False):
        """Force ``obj`` visible for picking, recording its prior
        state in ``records`` (default ``_shown_for_pick``) so
        teardown restores it.  ``flush`` runs the Gui update that
        lets a view provider's one-shot Tip enforcement fire,
        then re-asserts (the measured P2 dance).  An already
        recorded object is left alone unless
        ``reassert_recorded`` -- some surfaces are re-hidden by
        later polls and must be forced again."""
        if obj is None:
            return False
        if records is None:
            records = self._shown_for_pick
        try:
            vobj = obj.ViewObject
            if vobj is None:
                return False
            if self._visibility_recorded(records, obj):
                if reassert_recorded:
                    vobj.Visibility = True
                    return True
                return False
            records.append((obj, bool(vobj.Visibility)))
            vobj.Visibility = True
            if flush and Gui is not None:
                try:
                    Gui.updateGui()
                except Exception:
                    pass
                vobj.Visibility = True
            return True
        except Exception:
            return False

    def _hide_object_for_pick(self, obj, records=None):
        """Hide ``obj`` for picking, recording it only when it
        was visible (restore then puts back exactly that)."""
        if obj is None:
            return False
        if records is None:
            records = self._hidden_for_pick
        try:
            vobj = obj.ViewObject
            if vobj is None or not vobj.Visibility:
                return False
            if not self._visibility_recorded(records, obj):
                records.append((obj, True))
            vobj.Visibility = False
            return True
        except Exception:
            return False

    def _hide_objects_for_pick(self, objects, records):
        for obj in objects or ():
            self._hide_object_for_pick(obj, records)

    def _restore_visibility_records(self, records,
                                    default_visible=None):
        """Restore every recorded object and clear the list in
        place.  ``default_visible`` forces that state instead of
        the recorded one (the hidden-solid restore)."""
        for obj, was_visible in list(records):
            self._set_object_visibility(
                obj, was_visible if default_visible is None
                else default_visible)
        del records[:]

    def _named_hidden_records(self, name):
        return self._named_hidden_for_pick.setdefault(name, [])

    def _hide_named_objects_for_pick(self, name, objects):
        self._hide_objects_for_pick(
            objects, self._named_hidden_records(name))

    def _restore_named_hidden_for_pick(self, name):
        records = self._named_hidden_for_pick.get(name)
        if records:
            self._restore_visibility_records(records)

    def _start_visibility_timer(self, name, interval_ms, callback,
                                attr=None):
        """Start (once) a named visibility re-assert timer.
        ``attr`` optionally mirrors the timer on a panel
        attribute existing code/teardown already reads."""
        if name in self._visibility_timers:
            return self._visibility_timers[name]
        if getattr(self, "_closed", False) \
                or getattr(self, "_torn_down", False):
            return None
        if QtCore is None:
            return None
        try:
            timer = QtCore.QTimer()
            timer.setInterval(int(interval_ms))
            timer.timeout.connect(callback)
            timer.start()
        except Exception:
            if attr:
                setattr(self, attr, None)
            return None
        self._visibility_timers[name] = timer
        if attr:
            setattr(self, attr, timer)
        return timer

    def _stop_visibility_timer(self, name, attr=None):
        timer = self._visibility_timers.pop(name, None)
        if attr and getattr(self, attr, None) is timer:
            setattr(self, attr, None)
        if timer is not None:
            try:
                timer.stop()
            except Exception:
                pass

    def _stop_all_visibility_timers(self):
        for name in list(self._visibility_timers):
            self._stop_visibility_timer(name)

    def _restore_shown_for_pick(self):
        """Undo forced-visible picks: back to the recorded state."""
        self._restore_visibility_records(self._shown_for_pick)

    def _restore_hidden_for_pick(self):
        self._restore_visibility_records(
            self._hidden_for_pick, default_visible=True)

    # -- status / OK-greying -----------------------------------------
    def _set_status(self, text):
        try:
            if self.status_label is not None:
                self.status_label.setText(plain_user_text(text))
        except Exception:
            pass
        self._append_restore_failure_note()
        self._refresh_unavailable_notes()

    def _apply_chrome_panel_placement(self):
        """UI-8: ask the chrome layer to place this panel at
        the right edge of the view (title, OK/Cancel at the
        bottom right) while the modern chrome and its panel
        placement switch are on.  Call-time import, same Mod,
        Gui layer; with either switch off this does nothing
        and the panel keeps its earlier placement exactly."""
        if Gui is None or QtWidgets is None:
            return
        try:
            import ModernDisplayChrome as _Chrome

            if _Chrome.chrome_is_applied() \
                    and _Chrome.panel_placement_enabled():
                _Chrome.apply_panel_placement(self)
        except Exception:
            pass

    def _update_ok_button(self):
        self._apply_chrome_panel_placement()
        btn = find_ok_button()
        if btn is not None:
            try:
                btn.setEnabled(
                    self._is_valid()
                    and self._ok_blocked_reason() is None)
            except Exception:
                pass
        self._refresh_d_hint()
        self._refresh_unavailable_notes()

    def _ensure_r12_labels(self):
        """Insert the always-visible unavailable-reasons line and
        the D-confirm hint directly under the status line (R-12),
        once per form.  Both wrap and shrink with the form (HX-1
        fitting), so reasons never truncate at the dock edge."""
        if QtWidgets is None:
            return False
        form = getattr(self, "form", None)
        status = getattr(self, "status_label", None)
        if form is None or status is None:
            return False
        if self._unavailable_label is not None:
            return True
        try:
            layout = status.parentWidget().layout() \
                if status.parentWidget() is not None else None
            if layout is None:
                layout = form.layout()
            if layout is None:
                return False
            index = layout.indexOf(status)
            notes = QtWidgets.QLabel("", form)
            notes.setObjectName("ModernUnavailableNotes")
            notes.setWordWrap(True)
            hint = QtWidgets.QLabel("", form)
            hint.setObjectName("ModernDConfirmHint")
            hint.setWordWrap(True)
            if index >= 0:
                layout.insertWidget(index + 1, hint)
                layout.insertWidget(index + 1, notes)
            else:
                layout.addWidget(notes)
                layout.addWidget(hint)
            self._unavailable_label = notes
            self._d_hint_label = hint
            fit_panel_form(form)
            return True
        except Exception:
            return False

    def _refresh_unavailable_notes(self):
        if not self._ensure_r12_labels():
            return
        try:
            notes = unavailable_notes(getattr(self, "form", None))
            text = " ".join(notes)
            if self._unavailable_label.text() != text:
                self._unavailable_label.setText(text)
            self._unavailable_label.setVisible(bool(text))
        except Exception:
            pass

    def _d_confirm_enabled(self):
        try:
            import ModernDisplayQuickBar as _QuickBar
            return bool(_QuickBar.confirm_key_enabled())
        except Exception:
            return False

    def _refresh_d_hint(self):
        """Teach D-confirm in-panel (R-12): what D does, and --
        when OK is greyed -- that D cannot confirm yet and the
        status line above says what to fix first.  Hidden when
        the D-key confirm switch is off (D then does nothing)."""
        if not self._ensure_r12_labels():
            return
        try:
            if not self._d_confirm_enabled():
                self._d_hint_label.hide()
                return
            ready = bool(self._is_valid()) \
                and self._ok_blocked_reason() is None
            if ready:
                text = ("Press D to raise the \u2713 check at the "
                        "cursor, then click \u2713 to confirm \u2014 "
                        "or click OK.")
            else:
                text = ("D raises the \u2713 confirmation check "
                        "once this panel is ready; OK is greyed "
                        "for the reason above, so D cannot "
                        "confirm yet.")
            if self._d_hint_label.text() != text:
                self._d_hint_label.setText(text)
            self._d_hint_label.show()
        except Exception:
            pass

    def _status_blocked(self):
        """True when a blocked state owns the status line (the
        apply-error state here; the PartDesign base adds the
        broken-profile state)."""
        return self._refresh_status_apply_error()

    def _refresh_status(self):
        """The shared status template: blocked state first, then
        the panel's ``_render_status`` hook, then the status and
        readout writes in that order (a readout callable runs
        after the status write, exactly where the per-panel
        copies computed their volume), then the after-callbacks
        (profile button, OK-greying, offers)."""
        if not getattr(self, "_form_fitted", False):
            # HX-1 (d): fit the form to the dock before the first
            # status write, so wrapped text wraps inside the
            # visible width (see fit_panel_form).
            self._form_fitted = fit_panel_form(
                getattr(self, "form", None))
        if self._status_blocked():
            self._append_restore_failure_note()
            self._refresh_d_hint()
            self._refresh_unavailable_notes()
            self._refresh_assumption_section()
            self._reapply_preview()
            return
        result = self._render_status()
        if result is None:
            self._append_restore_failure_note()
            self._refresh_assumption_section()
            return
        if isinstance(result, dict):
            messages = result.get("messages")
            readout = result.get("readout")
            after = result.get("after") or ()
        else:
            messages = result[0] if len(result) > 0 else None
            readout = result[1] if len(result) > 1 else None
            after = result[2] if len(result) > 2 else ()
        if messages is not None:
            text = (messages if isinstance(messages, str)
                    else " ".join(messages))
            if self.status_label is not None:
                self.status_label.setText(plain_user_text(text))
            self._append_restore_failure_note()
        if callable(readout):
            readout = readout()
        if readout is not None:
            label = getattr(self, "volume_label", None)
            if label is not None:
                label.setText(readout)
        for callback in after or ():
            if isinstance(callback, str):
                callback = getattr(self, callback)
            callback()
        self._refresh_d_hint()
        self._refresh_unavailable_notes()
        self._refresh_assumption_section()
        self._reapply_preview()

    def _reapply_preview(self):
        """HX-1 (e): re-assert preview colour/honesty after the
        sync+recompute that preceded this status refresh.  The
        panels apply preview colour BEFORE recomputing (the
        colour must be set when the preview node builds), so a
        feature that was invalid a moment ago and just built
        would keep its preview hidden without this second pass.
        Panels without a preview colour hook are untouched."""
        apply_preview = getattr(self, "_apply_preview_color", None)
        if apply_preview is None:
            return
        try:
            apply_preview()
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
        show_visible_message(reason)
        try:
            App.Console.PrintWarning(
                "Modern guided panel: %s\n" % plain_user_text(reason))
        except Exception:
            pass
        return False


    # -- assumption log (R-14) ---------------------------------------
    # Guided inference is recorded here, in plain words, with a
    # per-entry Undo and a No+ decline scoped to this panel
    # operation.  The engine is the leaf AssumptionLog; this base
    # owns the section widget and the D8 switch check, so every
    # guided/assembly panel gets the log without restating it.
    # Recording never changes the inference: callers infer first,
    # exactly as before, then record what they did.  With the
    # switch off, record/suppression are no-ops and inference is
    # silent exactly as before R-14.
    def assumption_entries(self):
        """This operation's log entries, oldest first (copies)."""
        try:
            return [dict(e) for e in self._assumption_engine.entries]
        except Exception:
            return []

    def assumption_suppressed(self, rule):
        """True when ``rule`` was declined (No+) in this panel and
        the log switch is on.  Callers check this before inferring;
        off means never suppressed -- silent inference exactly."""
        if not assumption_log_enabled():
            return False
        try:
            return self._assumption_engine.is_suppressed(rule)
        except Exception:
            return False

    def record_assumption(self, rule, note, key=None, undo=None,
                          rule_label=None, suppress_rule=None,
                          reenable=None, supersede=True,
                          on_decline=None):
        """Record one guided inference in plain words.  Returns the
        entry, or None when the switch is off or the rule was
        declined for this panel.  ``undo`` reverts the choice;
        ``reenable`` runs if the user lifts a No+ suppression."""
        if not assumption_log_enabled():
            return None
        try:
            entry = self._assumption_engine.record(
                rule, plain_user_text(note), key=key, undo=undo,
                suppress_rule=suppress_rule, supersede=supersede,
                on_decline=on_decline)
        except Exception:
            return None
        if entry is not None:
            labels = getattr(self, "_assumption_rule_labels", None)
            if labels is None:
                labels = self._assumption_rule_labels = {}
            labels[entry["suppress_rule"]] = (
                rule_label or plain_user_text(note))
            if reenable is not None:
                hooks = getattr(self, "_assumption_reenable", None)
                if hooks is None:
                    hooks = self._assumption_reenable = {}
                hooks[entry["suppress_rule"]] = reenable
            self._refresh_assumption_section()
        return entry

    def undo_assumption(self, entry_id):
        """Undo one logged assumption only; the rule stays on."""
        try:
            ok = self._assumption_engine.undo_entry(entry_id)
        except Exception:
            ok = False
        self._schedule_assumption_refresh()
        return ok

    def decline_assumption(self, entry_id):
        """Decline one assumption for this panel (No+): revert it
        and do not infer it again until the panel closes."""
        try:
            ok = self._assumption_engine.decline_entry(entry_id)
        except Exception:
            ok = False
        self._schedule_assumption_refresh()
        return ok

    def reenable_assumption(self, rule):
        """Lift one No+ suppression in this panel (Allow again)."""
        try:
            ok = self._assumption_engine.unsuppress(rule)
        except Exception:
            ok = False
        hooks = getattr(self, "_assumption_reenable", {}) or {}
        hook = hooks.pop(rule, None)
        if hook is not None:
            try:
                hook()
            except Exception:
                pass
        self._schedule_assumption_refresh()
        return ok

    def _schedule_assumption_refresh(self):
        # Deferred: a button click must not rebuild the row that
        # is handling the click.
        if QtCore is not None:
            try:
                QtCore.QTimer.singleShot(
                    0, self._refresh_assumption_section)
                return
            except Exception:
                pass
        self._refresh_assumption_section()

    def _ensure_assumption_section(self):
        """Append the Assumptions section at the end of the form,
        once per form.  Hidden until there is an entry or a
        suppression to show.  End-of-form on purpose: a row
        appearing mid-panel must never push the controls the user
        is about to click down the dock (measured: it moved the
        Pattern Symmetric checkbox out from under its click)."""
        if QtWidgets is None:
            return False
        if self._assumption_section is not None:
            return True
        form = getattr(self, "form", None)
        status = getattr(self, "status_label", None)
        if form is None or status is None:
            return False
        try:
            layout = form.layout()
            if layout is None and status.parentWidget() is not None:
                layout = status.parentWidget().layout()
            if layout is None:
                return False
            section = QtWidgets.QGroupBox("Assumptions", form)
            section.setObjectName("ModernAssumptionLogSection")
            rows = QtWidgets.QVBoxLayout(section)
            rows.setContentsMargins(6, 6, 6, 6)
            # Before a trailing stretch, so the section sits with
            # the controls instead of below the empty space.
            index = layout.count()
            if index > 0 and layout.itemAt(index - 1).spacerItem() \
                    is not None:
                index -= 1
            layout.insertWidget(index, section)
            section.hide()
            self._assumption_section = section
            self._assumption_rows_layout = rows
            fit_panel_form(form)
            return True
        except Exception:
            return False

    def _refresh_assumption_section(self):
        """Rebuild the Assumptions rows when anything changed.
        Never raises -- the status template calls this on every
        refresh, and the signature guard keeps that cheap."""
        try:
            engine = self._assumption_engine
            enabled = assumption_log_enabled()
            signature = (
                enabled,
                tuple((e.get("id"), e.get("status"),
                       e.get("note")) for e in engine.entries),
                tuple(engine.suppressed_rules()))
            if signature == self._assumption_signature:
                return
            if not self._ensure_assumption_section():
                return
            self._assumption_signature = signature
            section = self._assumption_section
            rows = self._assumption_rows_layout
            while rows.count():
                item = rows.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            entries = list(engine.entries)
            suppressed = engine.suppressed_rules()
            if not enabled or (not entries and not suppressed):
                section.hide()
                return
            labels = getattr(self, "_assumption_rule_labels", {})
            for entry in entries:
                rows.addWidget(self._assumption_row(entry))
            for rule in suppressed:
                rows.addWidget(self._assumption_suppressed_row(
                    rule, labels.get(rule, rule)))
            section.show()
            fit_panel_form(getattr(self, "form", None))
        except Exception:
            pass

    def _assumption_row(self, entry):
        row = QtWidgets.QWidget(self._assumption_section)
        row.setObjectName(
            "ModernAssumptionRow%s" % entry.get("id"))
        layout = QtWidgets.QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        status = str(entry.get("status") or "active")
        text = str(entry.get("note") or "")
        if status != "active":
            text = "%s [%s]" % (text, status)
        label = QtWidgets.QLabel(text, row)
        label.setObjectName(
            "ModernAssumptionNote%s" % entry.get("id"))
        label.setWordWrap(True)
        policy = label.sizePolicy()
        policy.setHorizontalPolicy(QtWidgets.QSizePolicy.Ignored)
        label.setSizePolicy(policy)
        label.setMinimumWidth(0)
        if status != "active":
            label.setEnabled(False)
        layout.addWidget(label, 1)
        eid = entry.get("id")
        undo_btn = QtWidgets.QPushButton("Undo", row)
        undo_btn.setObjectName("ModernAssumptionUndo%s" % eid)
        undo_btn.setToolTip(
            "Undo this choice only \u2014 it can happen again.")
        undo_btn.setEnabled(status == "active")
        undo_btn.clicked.connect(
            lambda _c=False, _e=eid: self.undo_assumption(_e))
        layout.addWidget(undo_btn)
        decline_btn = QtWidgets.QPushButton("No+", row)
        decline_btn.setObjectName(
            "ModernAssumptionDecline%s" % eid)
        decline_btn.setToolTip(
            "Undo this, and do not do it again in this panel.")
        decline_btn.setEnabled(status == "active")
        decline_btn.clicked.connect(
            lambda _c=False, _e=eid: self.decline_assumption(_e))
        layout.addWidget(decline_btn)
        return row

    def _assumption_suppressed_row(self, rule, rule_label):
        row = QtWidgets.QWidget(self._assumption_section)
        safe = re.sub(r"[^A-Za-z0-9]+", "_", str(rule))
        row.setObjectName("ModernAssumptionSuppressed_%s" % safe)
        layout = QtWidgets.QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QtWidgets.QLabel(
            "Not again in this panel: %s" % rule_label, row)
        label.setWordWrap(True)
        policy = label.sizePolicy()
        policy.setHorizontalPolicy(QtWidgets.QSizePolicy.Ignored)
        label.setSizePolicy(policy)
        label.setMinimumWidth(0)
        label.setEnabled(False)
        layout.addWidget(label, 1)
        btn = QtWidgets.QPushButton("Allow again", row)
        btn.setObjectName("ModernAssumptionAllow_%s" % safe)
        btn.setToolTip(
            "Allow this again in this panel.")
        btn.clicked.connect(
            lambda _c=False, _r=rule:
                self.reenable_assumption(_r))
        layout.addWidget(btn)
        return row

    # -- restore-failure reporting (R-16) ----------------------------
    def _restore_failure_note(self):
        failures = getattr(self, "_restore_failures", None)
        if not failures:
            return ""
        return ("Some panel settings could not be restored "
                "(%s) — check the values before pressing OK."
                % ", ".join(str(f) for f in failures))

    def _append_restore_failure_note(self):
        note = self._restore_failure_note()
        label = getattr(self, "status_label", None)
        if not note or label is None:
            return
        try:
            current = label.text() or ""
            if note not in current:
                label.setText((current + " " + note).strip())
        except Exception:
            pass

    # -- snapshot field spec -----------------------------------------
    # A panel states its snapshot fields once, as tuples (or dicts
    # with the same keys):
    #   ("combo", key, widget_attr, default)
    #   ("spin", key, widget_attr, default[, "int"|"float"])
    #   ("check", key, widget_attr, default)
    #   ("attr", key, attr[, default[, converter]])
    #   ("bool_attr"/"float_attr"/"int_attr"/"list_attr", key, attr)
    #   ("set_attr", key, attr)      sorted snapshot, int set back
    #   ("object", key, attr)        document object by Name
    #   ("pair", key, attr)          (object, sub) as [Name, sub]
    #   ("pair_tuple", key, attr)    (object, sub) as (Name, sub)
    #   ("custom", key, getter, setter)
    #   ("call", method)             restore-only, in sequence
    #   ("group", [spec, ...])       one restore try for the group
    # Dict specs may add "snapshot_default" (catch a getter
    # failure and store it), "restore_fallback" (attribute value
    # when restore throws), "stringify" (combo findText of str),
    # and "sub_default" (pair subname when missing/not a string),
    # "keep_if_missing" (pair: leave the current value when the
    # snapshot has none), and "sync_attr" (combo: also store the
    # restored text on that attribute).
    _SNAPSHOT_MISSING = object()

    def _snapshot_fields(self):
        """Subclass hook: the panel's snapshot field spec."""
        return ()

    @classmethod
    def _normalise_snapshot_spec(cls, spec):
        if isinstance(spec, dict):
            return dict(spec)
        kind = spec[0]
        if kind == "group":
            return {"kind": kind, "fields": list(spec[1])}
        if kind == "call":
            return {"kind": kind, "method": spec[1]}
        out = {"kind": kind, "key": spec[1], "attr": spec[2]}
        if kind == "custom":
            # ("custom", key, getter, setter): the fourth item
            # is the restore setter, not a default.  Reading it
            # as a default left every tuple-custom restore
            # calling None, swallowed by the best-effort field
            # guard -- Loft profiles / Sweep profile+path /
            # Split tool silently never restored (R-11).
            out["getter"] = spec[2]
            if len(spec) > 3:
                out["setter"] = spec[3]
            return out
        if len(spec) > 3:
            out["default"] = spec[3]
        if len(spec) > 4:
            out["converter"] = spec[4]
        return out

    def _snapshot_one_field(self, spec):
        kind = spec["kind"]
        if kind == "call":
            return self._SNAPSHOT_MISSING
        if kind == "custom":
            getter = spec.get("getter") or spec.get("attr")
            if isinstance(getter, str):
                getter = getattr(self, getter)
            return getter()
        value = getattr(self, spec["attr"])
        if kind == "combo":
            return value.currentText()
        if kind == "spin":
            return value.value()
        if kind == "check":
            return bool(value.isChecked())
        if kind == "bool_attr":
            return bool(value)
        if kind == "float_attr":
            return float(value)
        if kind == "int_attr":
            return int(value)
        if kind == "list_attr":
            return list(value)
        if kind == "set_attr":
            return sorted(value)
        if kind == "object":
            return value.Name if value is not None else None
        if kind in ("pair", "pair_tuple"):
            if value is None:
                return None
            pair = [value[0].Name, value[1]]
            return tuple(pair) if kind == "pair_tuple" else pair
        return value

    def _snapshot_field_values(self, fields, params=None):
        if params is None:
            params = {}
        for raw in fields or ():
            spec = self._normalise_snapshot_spec(raw)
            if spec["kind"] == "group":
                self._snapshot_field_values(spec["fields"], params)
                continue
            if spec["kind"] == "call":
                continue
            try:
                value = self._snapshot_one_field(spec)
            except Exception:
                if "snapshot_default" not in spec:
                    raise
                value = spec["snapshot_default"]
            if value is not self._SNAPSHOT_MISSING:
                params[spec["key"]] = value
        return params

    def _snapshot_params(self):
        """Snapshot the panel's declared fields (subclasses with
        genuinely custom state override and merge ``super()``)."""
        return self._snapshot_field_values(self._snapshot_fields())

    def _restore_one_field(self, spec, params):
        kind = spec["kind"]
        if kind == "call":
            method = spec["method"]
            if isinstance(method, str):
                method = getattr(self, method)
            method()
            return []
        key = spec["key"]
        default = spec.get("default", self._SNAPSHOT_MISSING)
        if kind == "custom":
            setter = spec.get("setter") or spec.get("converter")
            if isinstance(setter, str):
                setter = getattr(self, setter)
            result = setter(params.get(key), params)
            return list(result) if result else []
        attr = spec["attr"]
        if kind == "combo":
            value = params.get(key)
            if default is not self._SNAPSHOT_MISSING \
                    and default is not None:
                value = value or default
            if value is None:
                return []
            if spec.get("stringify"):
                value = str(value)
            widget = getattr(self, attr)
            idx = widget.findText(value)
            if idx >= 0:
                widget.setCurrentIndex(idx)
            if spec.get("sync_attr") and (
                    idx >= 0 or spec.get("sync_always")):
                setattr(self, spec["sync_attr"], value)
            if idx < 0:
                # R-16: the saved choice is not offered any
                # more; leaving the current one silently would
                # open the panel with a value nobody chose.
                return ["%s (%r is not available)" % (key, value)]
            return []
        if kind == "spin":
            converter = spec.get("converter") or float
            if converter == "int":
                converter = int
            elif converter == "float":
                converter = float
            fallback = 0.0 if default is self._SNAPSHOT_MISSING \
                else default
            getattr(self, attr).setValue(
                converter(params.get(key, fallback)))
            return []
        if kind == "check":
            fallback = False if default is self._SNAPSHOT_MISSING \
                else default
            getattr(self, attr).setChecked(
                bool(params.get(key, fallback)))
            return []
        if kind == "object":
            name = params.get(key)
            restored = self.doc.getObject(name) if name else None
            setattr(self, attr, restored)
            if name and restored is None:
                return ["%s (%s is gone)" % (key, name)]
            return []
        if kind in ("pair", "pair_tuple"):
            pair = params.get(key)
            if not pair and spec.get("keep_if_missing"):
                return []
            restored = None
            if pair:
                obj = self.doc.getObject(pair[0])
                if obj is not None:
                    sub = pair[1] if len(pair) > 1 else ""
                    if not isinstance(sub, str):
                        sub = spec.get("sub_default", "")
                    restored = (obj, sub)
            setattr(self, attr, restored)
            if pair and restored is None:
                return ["%s (%s is gone)" % (key, pair[0])]
            return []
        if kind == "list_attr":
            setattr(self, attr, list(params.get(key) or []))
            return []
        if kind == "set_attr":
            setattr(self, attr, set(
                int(i) for i in (params.get(key) or [])))
            return []
        # Plain attribute kinds.
        if key not in params \
                and default is self._SNAPSHOT_MISSING:
            return []
        value = params.get(
            key, None if default is self._SNAPSHOT_MISSING
            else default)
        converter = spec.get("converter")
        if kind == "bool_attr":
            value = bool(value)
        elif kind == "float_attr":
            value = float(value or 0.0)
        elif kind == "int_attr":
            value = int(value or 0)
        elif converter is not None:
            if converter == "int":
                converter = int
            elif converter == "float":
                converter = float
            value = converter(value)
        setattr(self, attr, value)
        return []

    def _restore_field_values(self, fields, params):
        """Restore declared fields; returns the failures.

        Best-effort per field: one bad field never blocks the
        rest of the panel coming back. R-16: failures are no
        longer swallowed -- each is collected in plain words,
        stored on ``_restore_failures`` for the status line,
        and returned to the caller.
        """
        params = params or {}
        failures = []

        def _restore_one(spec):
            try:
                result = self._restore_one_field(spec, params)
                if result:
                    failures.extend(result)
            except Exception as exc:
                key = spec.get("key") or spec.get("kind") or "field"
                failures.append("%s (%s)" % (key, exc))
                if "restore_fallback" in spec \
                        and spec.get("attr"):
                    try:
                        fallback = spec["restore_fallback"]
                        if callable(fallback):
                            fallback = fallback()
                        setattr(self, spec["attr"], fallback)
                    except Exception as fexc:
                        failures.append(
                            "%s fallback (%s)" % (key, fexc))

        for raw in fields or ():
            spec = self._normalise_snapshot_spec(raw)
            if spec["kind"] == "group":
                for child in spec["fields"]:
                    _restore_one(
                        self._normalise_snapshot_spec(child))
            else:
                _restore_one(spec)
        self._restore_failures = failures
        return failures

    def _restore_params(self, params):
        """Restore the panel's declared fields; returns failures."""
        return self._restore_field_values(
            self._snapshot_fields(), params)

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
        # R-14: the operation closed -- No+ suppressions lift.
        self._safe_teardown_step(
            "close assumption log",
            lambda: self._assumption_engine.close())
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
            "stop visibility timers",
            self._stop_all_visibility_timers)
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

        def _chrome_panel_closed():
            # UI-8: the chrome title bar / placement state for
            # this panel ends with the panel; the overlay
            # container itself snaps back on close (measured).
            if Gui is None:
                return
            import ModernDisplayChrome as _Chrome

            _Chrome.panel_placement_closed(self)
        self._safe_teardown_step(
            "chrome panel closed", _chrome_panel_closed)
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
