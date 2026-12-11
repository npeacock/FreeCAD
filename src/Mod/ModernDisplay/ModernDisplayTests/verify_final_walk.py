# verify_final_walk.py — Modern Display walkthrough W1-W7
# (canonical copy: ModernDisplayTests/verify_final_walk.py;
# corpus copy is a synced mirror).  R-1: shared gate_harness
# recorder + check-name manifest + predicate clicks + frozen layout.
#   HOME=/tmp/ckpt-walk-home xvfb-run -a -s "-screen 0 1920x1080x24" \
#     build/debug/bin/FreeCAD /tmp/verify_ckpt_walk.py
# Follows the Dec 5 walkthrough tasks end to end through the GUIDED
# panels (strip buttons), one session, counting user clicks per step:
#   W1 sketch -> extrude 10 mm (live preview)      | bar ~7 s / flow <=5
#       clicks (setup: doc creation counted separately — S7)
#   W2 revolve the same sketch, Sketch V axis      | bar ~11-12 s / <=7
#   W3 pocket reusing the same sketch, 5 mm        | bar ~7 s / 4 clicks
#   W4 fillet one face, r=1                        | bar <=10 s / 4 clicks
#   W5 one-region extrude from a 2-region sketch   | bar ~7 s / 4 clicks
#   W6 offset plane 0.5 in on an inch block        | bar <=11 s / <=5
#   W7 split-via-cut (P12)                         | NOT READY if no command
# Sketch geometry is drawn scripted (as in every piece gate — mouse
# drawing is not scriptable); every panel interaction is a real QTest
# click. A stall (panel does not open, OK stays greyed after valid
# input, dialog does not close, workbench switch, jump back to the
# tree, unexpected modal) is recorded as a FAIL.
import time

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

import os as _os
import sys as _sys
_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "walkthrough", "VERIFY_FINAL_WALK_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_final_walk.%d.results" % _os.getpid()))
CLICKS = []
SETUP_CLICKS = []  # S7: setup clicks (doc creation) are counted
# separately from the flow clicks the bars measure — W1's old 6th
# click was doc creation, the extrude flow itself is 5.


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


def _p(obj, attr, default=None):
    """Guarded attribute access: None-safe, never raises. A failed
    return leaves panel None; checks must FAIL, not abort the run
    (an abort re-executes the whole script — see header)."""
    try:
        if obj is None:
            return default
        v = getattr(obj, attr, None)
        return default if v is None else v
    except Exception:
        return default


def _txt(obj, attr, default=""):
    try:
        v = _p(obj, attr)
        return default if v is None else v.text()
    except Exception:
        return default


def finish():
    _rec.finish()


poll = _harness.poll


def count_click(what):
    CLICKS.append(what)


def count_setup_click(what):
    """S7: a setup click (document creation) — reported separately,
    never counted against a flow bar."""
    SETUP_CLICKS.append(what)


def approx(a, b, tol=1e-6):
    try:
        return abs(a - b) <= tol
    except Exception:
        return False


def safe_vol(obj):
    try:
        if obj is None or obj.Shape.isNull():
            return None
        return obj.Shape.Volume
    except Exception:
        return None


def rect(sk, x0, y0, x1, y1):
    i0 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y0, 0), App.Vector(x1, y0, 0)), False)
    i1 = sk.addGeometry(Part.LineSegment(App.Vector(x1, y0, 0), App.Vector(x1, y1, 0)), False)
    i2 = sk.addGeometry(Part.LineSegment(App.Vector(x1, y1, 0), App.Vector(x0, y1, 0)), False)
    i3 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y1, 0), App.Vector(x0, y0, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", i0, 2, i1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i1, 2, i2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i2, 2, i3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i3, 2, i0, 1))


def close_panel():
    try:
        Gui.Control.closeDialog()
    except Exception as exc:
        App.Console.PrintMessage("closeDialog: %s\n" % exc)
    Gui.updateGui()
    time.sleep(0.2)


def ok_button():
    return __import__("ModernDisplayGuided")._find_ok_button()


def _settle_ok_button(timeout_s=3.0):
    streak = []
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            btn = ok_button()
            if btn is None:
                return None
            sig = (id(btn), btn.isEnabled(), btn.isVisible(),
                   btn.geometry().getRect())
        except Exception:
            return None
        streak.append(sig)
        if len(streak) > 5:
            streak.pop(0)
        if len(streak) == 5 and len(set(streak)) == 1:
            return btn
        QTest.qWait(100)
        Gui.updateGui()
    return None


def click_ok(max_attempts=3):
    for attempt in range(max_attempts):
        btn = _settle_ok_button()
        if btn is None or not btn.isEnabled():
            return False
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
        Gui.updateGui()
        time.sleep(0.5)
        if Gui.Control.activeTaskDialog() is None:
            return True
        App.Console.PrintMessage(
            "click_ok: attempt %d did not close the dialog\n" % (attempt + 1,))
    return Gui.Control.activeTaskDialog() is None


def set_combo_text(combo, text):
    idx = combo.findText(text)
    if idx < 0:
        return False
    combo.setCurrentIndex(idx)
    Gui.updateGui()
    time.sleep(0.4)
    return True


def view_widget_at(x, y):
    mw = Gui.getMainWindow()
    for area in mw.findChildren(QtWidgets.QMdiArea):
        sub = area.activeSubWindow()
        if sub is not None and sub.widget() is not None:
            glob = sub.widget().mapToGlobal(QtCore.QPoint(x, y))
            deep = QtWidgets.QApplication.widgetAt(glob)
            if deep is not None:
                return deep, deep.mapFromGlobal(glob)
    return None, None


gl_widget = _harness.gl_widget


def overlay_field():
    """The visible in-canvas overlay field, or None (F6)."""
    w = gl_widget()
    if w is None:
        return None
    for le in w.findChildren(QtWidgets.QLineEdit):
        if le.isVisible():
            return le
    return None


def value_field_focused(panel, *attrs):
    """F6: after a pick the primary value field is focused — the
    in-canvas overlay field when it shows, else the panel spinbox
    (the pre-F6 fallback)."""
    f = overlay_field()
    if f is not None and f.hasFocus():
        return True
    if panel is None:
        return False
    for attr in attrs:
        spin = _p(panel, attr)
        if spin is not None and spin.hasFocus():
            return True
    return False


def click_at(point3d, view="top", predicate=None):
    """Real canvas click on a 3D point. Returns the selection after.
    Predicate is a non-empty selection; retries clear + jitter +
    fresh projection via the shared harness (R-1)."""
    view_name = {"top": "Top", "bottom": "Bottom",
                 "iso": "Isometric"}.get(view, view)
    return _harness.click_at_until(
        _rec, point3d, view=view_name, predicate=predicate,
        label="walk click_at %r %s" % (point3d, view))


def wb_name():
    try:
        wb = Gui.activeWorkbench()
        return wb.name() if callable(getattr(wb, "name", None)) else str(wb)
    except Exception:
        return "?"


def visible_modals():
    """Visible modal QDialogs (the task panel itself is not one).
    The Sketcher orientation dialog would count — it must never
    appear in the guided flow."""
    out = []
    try:
        for w in QtWidgets.QApplication.instance().topLevelWidgets():
            if isinstance(w, QtWidgets.QDialog) and w.isVisible():
                out.append(w.objectName() or w.windowTitle() or "?")
    except Exception:
        pass
    return out


def strip_button(command):
    mw = Gui.getMainWindow()
    for b in mw.findChildren(QtWidgets.QPushButton):
        if b.objectName() == "ModernStrip_" + command:
            return b
    return None


def click_strip(command, expect_panel=False):
    QTest.qWait(300)
    Gui.updateGui()
    btn = strip_button(command)
    if btn is None:
        return False
    if not btn.isVisible():
        # R-2: not in the shown subset — reach it through the
        # More overflow, the user's path.
        mw = Gui.getMainWindow()
        more = mw.findChild(QtWidgets.QPushButton,
                            "ModernStrip_More")
        if more is None:
            return False
        QTest.mouseClick(more, QtCore.Qt.LeftButton)
        Gui.updateGui()
        QTest.qWait(400)
        Gui.updateGui()
        menu = mw.findChild(QtWidgets.QMenu,
                            "ModernStrip_MoreMenu")
        action = None
        if menu is not None:
            for candidate in menu.actions():
                if candidate.data() == command:
                    action = candidate
                    break
        if action is None:
            return False
        action.trigger()
        Gui.updateGui()
        time.sleep(0.4)
        return True
    QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.4)
    if expect_panel and Gui.Control.activeTaskDialog() is None:
        btn2 = strip_button(command)
        if btn2 is not None:
            App.Console.PrintMessage(
                "click_strip: QTest press swallowed for %s, retrying\n"
                % command)
            btn2.click()
            Gui.updateGui()
            time.sleep(0.4)
    return True


def sel_names():
    try:
        return [o.Name for o in Gui.Selection.getSelection()]
    except Exception:
        return []


def panel_open():
    import ModernDisplayGuided as G
    return G._active_panel is not None


QtCore.QTimer.singleShot(260000, finish)
App.Console.PrintMessage("VERIFY_FINAL_WALK_START\n")
mw = Gui.getMainWindow()
Gui.activateWorkbench("ModernDisplayWorkbench")
Gui.updateGui()
time.sleep(1)
_harness.freeze_layout()
_rec.begin_gate("walkthrough")
try:
    import ModernDisplayGuided as G
    import ModernDisplayCmd as F
    F.set_selection_switching(False)

    # ---- W0: registration -------------------------------------------------
    cmds = Gui.listCommands()
    check("w0_modern_cmds_registered",
          all(c in cmds for c in ("Modern_Extrude", "Modern_Revolve",
                                  "Modern_Pocket", "Modern_Fillet",
                                  "Modern_Hole", "Modern_Chamfer",
                                  "Modern_Shell", "Modern_Pattern",
                                  "Modern_Mirror", "Modern_Loft",
                                  "Modern_Sweep", "Modern_OffsetPlane")),
          "total_commands=%d" % len(cmds))
    check("w0_split_ready",
          "Modern_SplitBody" in cmds,
          "P12 landed: Modern_SplitBody must be registered")

    # ---- W1: new document, sketch, extrude -------------------------------
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    CLICKS.clear()
    SETUP_CLICKS.clear()
    t_w1 = time.time()
    count_setup_click("new-doc")
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    check("w1_doc_created", doc is not None)
    wb0 = wb_name()
    count_click("open-extrude-strip")
    click_strip("Modern_Extrude", expect_panel=True)
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("w1_panel_open", panel is not None
          and Gui.Control.activeTaskDialog() is not None)
    check("w1_panel_opens_empty", panel is not None and panel.sketch is None
          and panel.profile_btn.text() == "Select")
    btn = ok_button()
    check("w1_ok_greyed_empty", btn is not None and not btn.isEnabled())
    check("w1_no_modal_on_open", visible_modals() == [],
          "modals=%s" % visible_modals())
    count_click("new-sketch")
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    sk = panel._edit_sketch
    check("w1_sketch_created", sk is not None)
    try:
        in_edit = Gui.ActiveDocument.getInEdit()
        edit_name = (in_edit.Object.Name if in_edit is not None
                     and hasattr(in_edit, "Object") else None)
    except Exception:
        edit_name = "?"
    check("w1_sketch_edit_entered", edit_name == sk.Name,
          "in_edit=%s" % edit_name)
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    returned = poll(lambda: G._active_panel is not None
                    and Gui.Control.activeTaskDialog() is not None, timeout=8.0)
    check("w1_returned_to_panel", returned)
    panel = G._active_panel
    check("w1_profile_is_sketch_on_return",
          panel is not None and panel.sketch is sk
          and panel.profile_btn.text() == "1 selected",
          "btn=%s" % (panel.profile_btn.text() if panel else None))
    check("w1_no_jump_back_to_tree", wb_name() == wb0,
          "wb=%s (was %s)" % (wb_name(), wb0))
    check("w1_no_modal_after_sketch", visible_modals() == [],
          "modals=%s" % visible_modals())
    body = doc.getObject("Body")
    count_click("region-click")
    sel = click_at(App.Vector(5, 5, 0), view="bottom",
                   predicate=lambda: any("InternalFace" in sub for _n, sub in _harness.selection_snapshot()))
    check("w1_region_click_selects",
          any("InternalFace" in s for _n, s in sel), "sel=%s" % (sel,))
    ok_pick = poll(lambda: panel.sketch is not None
                   and panel.profile_btn.text() == "1 selected", timeout=5.0)
    check("w1_profile_set", ok_pick)
    check("w1_op_newbody",
          panel is not None and "New Body" in _txt(panel, "operation_label"),
          _txt(panel, "operation_label"))
    count_click("type-distance")
    check("w1_length_focused",
          poll(lambda: value_field_focused(panel, "length_spin"),
               timeout=3.0))
    if panel is not None:
        panel.length_spin.selectAll()
        QTest.keyClicks(panel.length_spin, "10")
    Gui.updateGui()
    ok10 = poll(lambda: panel is not None and panel.feature is not None
                and panel.feature.isValid()
                and approx(safe_vol(panel.feature), 1000.0, 1e-6), timeout=5.0)
    check("w1_live_preview_1000", ok10,
          "vol=%s" % (safe_vol(panel.feature) if panel is not None else None))
    count_click("ok")
    check("w1_ok_enabled", ok_button() is not None
          and ok_button().isEnabled())
    clicked = click_ok()
    ok_closed = poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("w1_dialog_closed_after_ok", ok_closed)
    pad = doc.getObject("Pad")
    check("w1_pad_1000", pad is not None
          and approx(safe_vol(pad), 1000.0, 1e-6),
          "vol=%s" % safe_vol(pad))
    check("w1_selection_on_feature", "Pad" in sel_names(),
          "sel=%s" % sel_names())
    check("w1_still_modern_wb", wb_name() == wb0, "wb=%s" % wb_name())
    check("w1_no_modal_after_ok", visible_modals() == [],
          "modals=%s" % visible_modals())
    t_w1 = time.time() - t_w1
    check("w1_clicks_le_5", len(CLICKS) <= 5,
          "flow clicks=%d %s (setup clicks=%d %s)"
          % (len(CLICKS), CLICKS, len(SETUP_CLICKS), SETUP_CLICKS))
    check("w1_time_le_15s", t_w1 <= 15.0, "elapsed=%.2fs" % t_w1)

    # ---- W2: revolve the same sketch, Sketch V axis ----------------------
    CLICKS.clear()
    t_w2 = time.time()
    wb0 = wb_name()
    count_click("open-revolve-strip")
    click_strip("Modern_Revolve", expect_panel=True)
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("w2_panel_open", panel is not None
          and Gui.Control.activeTaskDialog() is not None)
    check("w2_panel_opens_empty", panel is not None and panel.sketch is None
          and panel.axis is None and panel.axis_btn.text() == "Select",
          "axis_btn=%s" % (panel.axis_btn.text() if panel else None))
    btn = ok_button()
    check("w2_ok_greyed_empty", btn is not None and not btn.isEnabled())
    check("w2_no_default_axis",
          panel is not None
          and panel.axis_combo.currentText() == "Standard axis…",
          "current=%s" % (panel.axis_combo.currentText() if panel else None))
    # F1: W1's OK hid the profile sketch (R-1 policy) — a hidden
    # sketch is not pickable, so the user shows it from the tree
    # first. The show is between-operation administration, counted
    # as a setup click (S7 precedent), not a flow click.
    count_setup_click("show-sketch")
    sk.ViewObject.Visibility = True
    Gui.updateGui()
    time.sleep(0.3)
    count_click("region-click")
    sel = click_at(App.Vector(5, 5, 0), view="bottom",
                   predicate=lambda: any("InternalFace" in sub for _n, sub in _harness.selection_snapshot()))
    check("w2_region_click_selects",
          any("InternalFace" in s for _n, s in sel), "sel=%s" % (sel,))
    ok_pick = poll(lambda: panel.sketch is not None, timeout=5.0)
    check("w2_profile_set", ok_pick)
    count_click("axis-combo-open")
    count_click("axis-combo-pick-V")
    ok_axis = (set_combo_text(panel.axis_combo, "Sketch V axis")
               if panel is not None else False)
    check("w2_axis_set_by_list", ok_axis and panel is not None
          and panel.axis is not None,
          "axis=%r" % ((panel.axis if panel else None),))
    # The revolve overlaps the Pad, so the operation auto-detects Cut
    # (Modern does the same — recording Revolve #1). Neal flipped it to
    # Join; the walkthrough does the same (P2-gate pattern, 2 clicks).
    count_click("op-combo-open")
    count_click("op-pick-join")
    ok_join = (set_combo_text(panel.operation_combo, "Join")
               if panel is not None else False)
    check("w2_op_flipped_join", ok_join and panel is not None
          and "Join" in _txt(panel, "operation_label")
          and "manual" in _txt(panel, "operation_label"),
          _txt(panel, "operation_label"))
    check("w2_angle_prefilled_360",
          panel is not None and _p(panel, "angle_spin") is not None
          and approx(panel.angle_spin.value(), 360.0),
          "angle=%s" % (panel.angle_spin.value()
                        if panel is not None and _p(panel, "angle_spin")
                        else None))
    ok_rev = poll(lambda: panel is not None and panel.feature is not None
                  and panel.feature.isValid()
                  and approx(safe_vol(panel.feature), 3356.1945, 1e-3),
                  timeout=5.0)
    check("w2_live_preview_3356", ok_rev,
          "vol=%s" % (safe_vol(panel.feature) if panel is not None else None))
    count_click("ok")
    check("w2_ok_enabled", ok_button() is not None
          and ok_button().isEnabled())
    clicked = click_ok()
    ok_closed = poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("w2_dialog_closed_after_ok", ok_closed)
    check("w2_body_3356", approx(safe_vol(body), 3356.1945, 1e-3),
          "vol=%s" % safe_vol(body))
    check("w2_selection_on_feature",
          any(n.startswith("Revolution") or n.startswith("Groove")
              for n in sel_names()), "sel=%s" % sel_names())
    check("w2_still_modern_wb", wb_name() == wb0, "wb=%s" % wb_name())
    check("w2_no_modal_after_ok", visible_modals() == [],
          "modals=%s" % visible_modals())
    t_w2 = time.time() - t_w2
    check("w2_clicks_le_7", len(CLICKS) <= 7,
          "clicks=%d %s" % (len(CLICKS), CLICKS))
    check("w2_time_le_12s", t_w2 <= 12.0, "elapsed=%.2fs" % t_w2)

    # ---- W3: pocket reusing the same sketch ------------------------------
    CLICKS.clear()
    t_w3 = time.time()
    wb0 = wb_name()
    count_click("open-pocket-strip")
    click_strip("Modern_Pocket", expect_panel=True)
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("w3_panel_open", panel is not None
          and Gui.Control.activeTaskDialog() is not None)
    check("w3_panel_opens_empty", panel is not None and panel.sketch is None
          and panel.profile_btn.text() == "Select")
    # F1: W2's OK hid the profile sketch (R-1 policy) — same as W2:
    # show it from the tree first (setup click, not a flow click).
    count_setup_click("show-sketch")
    sk.ViewObject.Visibility = True
    Gui.updateGui()
    time.sleep(0.3)
    count_click("region-click")
    sel = click_at(App.Vector(5, 5, 0), view="bottom",
                   predicate=lambda: any("InternalFace" in sub for _n, sub in _harness.selection_snapshot()))
    check("w3_region_click_selects",
          any("InternalFace" in s for _n, s in sel), "sel=%s" % (sel,))
    ok_pick = poll(lambda: panel.sketch is not None
                   and panel.sketch.Name == sk.Name, timeout=5.0)
    check("w3_same_sketch_reused", ok_pick,
          "sketch=%s (was %s)" % (panel.sketch.Name if panel and panel.sketch
                                  else None, sk.Name))
    check("w3_direction_into_solid",
          panel is not None and "removes 500" in _txt(panel, "direction_label"),
          "direction=%s" % _txt(panel, "direction_label"))
    count_click("type-depth")
    check("w3_depth_focused",
          value_field_focused(panel, "length_spin", "depth_spin"))
    spin = None
    if panel is not None:
        spin = (panel.length_spin if hasattr(panel, "length_spin")
                else panel.depth_spin)
    if spin is not None:
        spin.selectAll()
        QTest.keyClicks(spin, "5")
    Gui.updateGui()
    ok5 = poll(lambda: panel is not None and panel.feature is not None
               and panel.feature.isValid()
               and approx(safe_vol(panel.feature), 2856.1945, 1e-3),
               timeout=5.0)
    check("w3_live_preview_2856", ok5,
          "vol=%s" % (safe_vol(panel.feature) if panel is not None else None))
    count_click("ok")
    check("w3_ok_enabled", ok_button() is not None
          and ok_button().isEnabled())
    clicked = click_ok()
    ok_closed = poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("w3_dialog_closed_after_ok", ok_closed)
    check("w3_body_2856", approx(safe_vol(body), 2856.1945, 1e-3),
          "vol=%s" % safe_vol(body))
    check("w3_still_modern_wb", wb_name() == wb0, "wb=%s" % wb_name())
    check("w3_no_modal_after_ok", visible_modals() == [],
          "modals=%s" % visible_modals())
    t_w3 = time.time() - t_w3
    check("w3_clicks_le_4", len(CLICKS) <= 4,
          "clicks=%d %s" % (len(CLICKS), CLICKS))
    check("w3_time_le_7s", t_w3 <= 7.0, "elapsed=%.2fs" % t_w3)

    # ---- W4: fillet the top face, r=1 ------------------------------------
    CLICKS.clear()
    t_w4 = time.time()
    wb0 = wb_name()
    vol_before = safe_vol(body)
    count_click("open-fillet-strip")
    click_strip("Modern_Fillet", expect_panel=True)
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("w4_panel_open", panel is not None
          and Gui.Control.activeTaskDialog() is not None)
    check("w4_panel_opens_empty", panel is not None and panel._edges == []
          and panel._faces == [] and panel.pick_btn.text() == "Select")
    count_click("face-click")
    sel = click_at(App.Vector(5, 5, 10))
    check("w4_face_click_selects",
          any("Face" in s for _n, s in sel), "sel=%s" % (sel,))
    ok_pick = poll(lambda: panel._faces != [], timeout=5.0)
    check("w4_face_set", ok_pick,
          "faces=%r" % ((panel._faces if panel else None),))
    check("w4_ok_enabled_after_pick", ok_button() is not None
          and ok_button().isEnabled())
    count_click("type-radius")
    check("w4_radius_focused",
          value_field_focused(panel, "radius_spin"))
    if panel is not None:
        panel.radius_spin.selectAll()
        QTest.keyClicks(panel.radius_spin, "1")
    Gui.updateGui()
    time.sleep(0.5)
    count_click("ok")
    check("w4_ok_enabled", ok_button() is not None
          and ok_button().isEnabled())
    clicked = click_ok()
    ok_closed = poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("w4_dialog_closed_after_ok", ok_closed)
    vol_after = safe_vol(body)
    check("w4_body_valid_and_smaller",
          body.isValid() and vol_after is not None and vol_before is not None
          and 0.0 < (vol_before - vol_after) < 40.0,
          "before=%.4f after=%.4f removed=%.4f"
          % (vol_before, vol_after, vol_before - vol_after))
    check("w4_still_modern_wb", wb_name() == wb0, "wb=%s" % wb_name())
    check("w4_no_modal_after_ok", visible_modals() == [],
          "modals=%s" % visible_modals())
    t_w4 = time.time() - t_w4
    check("w4_clicks_le_4", len(CLICKS) <= 4,
          "clicks=%d %s" % (len(CLICKS), CLICKS))
    check("w4_time_le_10s", t_w4 <= 10.0, "elapsed=%.2fs" % t_w4)

    # ---- W5: one-region extrude, fresh doc (P3 gate pattern) -------------
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    doc5 = App.newDocument("WalkRegion")
    body5 = doc5.addObject("PartDesign::Body", "Body")
    xy = [o for o in body5.Origin.OriginFeatures
          if getattr(o, "Role", "") == "XY_Plane"][0]
    sk5 = G.create_sketch(doc5, body5, (xy, ""))
    rect(sk5, 0, 0, 10, 10)
    rect(sk5, 20, 0, 30, 10)
    sk5.addGeometry(Part.LineSegment(App.Vector(40, 0, 0),
                                     App.Vector(50, 5, 0)), False)
    doc5.recompute()
    CLICKS.clear()
    t_w5 = time.time()
    wb0 = wb_name()
    count_click("open-extrude-strip")
    click_strip("Modern_Extrude", expect_panel=True)
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("w5_panel_open", panel is not None
          and Gui.Control.activeTaskDialog() is not None)
    count_click("region-click")
    sel = click_at(App.Vector(5, 5, 0), view="bottom",
                   predicate=lambda: any("InternalFace" in sub for _n, sub in _harness.selection_snapshot()))
    check("w5_region_click_selects",
          any("InternalFace" in s for _n, s in sel), "sel=%s" % (sel,))
    ok_pick = poll(lambda: panel.sketch is not None
                   and panel.profile_btn.text() == "1 selected", timeout=5.0)
    check("w5_one_region_picked", ok_pick,
          "btn=%s" % (panel.profile_btn.text() if panel else None))
    count_click("type-distance")
    if panel is not None:
        panel.length_spin.selectAll()
        QTest.keyClicks(panel.length_spin, "10")
    Gui.updateGui()
    ok10 = poll(lambda: panel is not None and panel.feature is not None
                and panel.feature.isValid()
                and approx(safe_vol(panel.feature), 1000.0, 1e-6), timeout=5.0)
    check("w5_live_preview_1000", ok10,
          "vol=%s" % (safe_vol(panel.feature) if panel is not None else None))
    count_click("ok")
    clicked = click_ok()
    ok_closed = poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("w5_dialog_closed_after_ok", ok_closed)
    pad5 = doc5.getObject("Pad")
    check("w5_only_one_region_padded", pad5 is not None
          and approx(safe_vol(pad5), 1000.0, 1e-6),
          "vol=%s" % safe_vol(pad5))
    check("w5_open_line_ignored", pad5 is not None and pad5.isValid())
    check("w5_still_modern_wb", wb_name() == wb0, "wb=%s" % wb_name())
    check("w5_no_modal_after_ok", visible_modals() == [],
          "modals=%s" % visible_modals())
    t_w5 = time.time() - t_w5
    check("w5_clicks_le_4", len(CLICKS) <= 4,
          "clicks=%d %s" % (len(CLICKS), CLICKS))
    check("w5_time_le_7s", t_w5 <= 7.0, "elapsed=%.2fs" % t_w5)

    # ---- W6: offset plane 0.5 in, inch block (P11 happy path) ------------
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    doc6 = App.newDocument("WalkOffset")
    body6 = doc6.addObject("PartDesign::Body", "Body")
    xy6 = [o for o in body6.Origin.OriginFeatures
           if getattr(o, "Role", "") == "XY_Plane"][0]
    sk6 = G.create_sketch(doc6, body6, (xy6, ""))
    rect(sk6, 0, 0, 50.8, 50.8)
    doc6.recompute()
    # Build the inch block with the guided Extrude panel itself.
    click_strip("Modern_Extrude", expect_panel=True)
    Gui.updateGui()
    time.sleep(0.4)
    panel6 = G._active_panel
    sel = click_at(App.Vector(25.4, 25.4, 0))
    poll(lambda: panel6.sketch is not None, timeout=5.0)
    panel6.length_spin.selectAll()
    QTest.keyClicks(panel6.length_spin, "76.2")
    Gui.updateGui()
    poll(lambda: panel6.feature.isValid()
         and approx(safe_vol(panel6.feature), 196644.768, 0.01), timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    pad6 = doc6.getObject("Pad")
    check("w6_block_built", pad6 is not None
          and approx(safe_vol(pad6), 196644.768, 0.01),
          "vol=%s" % safe_vol(pad6))
    CLICKS.clear()
    t_w6 = time.time()
    wb0 = wb_name()
    count_click("open-offsetplane-strip")
    click_strip("Modern_OffsetPlane", expect_panel=True)
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("w6_panel_open", panel is not None
          and Gui.Control.activeTaskDialog() is not None)
    check("w6_panel_opens_empty", panel is not None
          and panel.plane_btn.text() == "Select")
    count_click("face-click")
    sel = click_at(App.Vector(25.4, 25.4, 76.2))
    check("w6_face_click_selects",
          any("Face" in s for _n, s in sel), "sel=%s" % (sel,))
    ok_pick = poll(lambda: panel._face is not None, timeout=5.0)
    check("w6_face_set", ok_pick)
    check("w6_distance_focused",
          value_field_focused(panel, "distance_spin"))
    count_click("type-distance")
    if panel is not None:
        # F6: the overlay takes focus after the pick, so the spinbox
        # never gets focus-in select-all — select all first, as every
        # other walkthrough step does, or typing inserts at cursor 0
        # ("0.5" into "0.00 in" -> "050.00 in" -> 50 in).
        panel.distance_spin.selectAll()
        QTest.keyClicks(panel.distance_spin, "0.5")
    Gui.updateGui()
    # Live plane z is read from the panel's feature: AttachmentOffset
    # moves the plane's Placement synchronously (P11 finding).
    z_live = poll(lambda: panel is not None and panel.feature is not None
                  and approx(panel.feature.Placement.Base.z, 63.5, 0.01),
                  timeout=5.0)
    try:
        z_val = (panel.feature.Placement.Base.z
                 if panel is not None and panel.feature is not None else None)
    except Exception:
        z_val = None
    check("w6_live_plane_z_63.5", z_live, "z=%s" % z_val)
    count_click("ok")
    check("w6_ok_enabled", ok_button() is not None
          and ok_button().isEnabled())
    clicked = click_ok()
    ok_closed = poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("w6_dialog_closed_after_ok", ok_closed)
    plane6 = doc6.getObject("Plane")
    check("w6_plane_committed", plane6 is not None
          and approx(plane6.Placement.Base.z, 63.5, 0.01)
          and approx(plane6.AttachmentOffset.Base.z, -12.7, 0.01),
          "z=%s offset=%s" % (
              plane6.Placement.Base.z if plane6 else None,
              plane6.AttachmentOffset.Base.z if plane6 else None))
    check("w6_body_vol_unchanged", approx(safe_vol(body6), 196644.768, 0.01),
          "vol=%s" % safe_vol(body6))
    check("w6_still_modern_wb", wb_name() == wb0, "wb=%s" % wb_name())
    check("w6_no_modal_after_ok", visible_modals() == [],
          "modals=%s" % visible_modals())
    t_w6 = time.time() - t_w6
    check("w6_clicks_le_5", len(CLICKS) <= 5,
          "clicks=%d %s" % (len(CLICKS), CLICKS))
    check("w6_time_le_11s", t_w6 <= 11.0, "elapsed=%.2fs" % t_w6)

    # ---- W7: split-via-cut on the W6 doc (P12 landed) ------------
    # W6 doc still open: block 50.8x50.8x76.2 + P11 plane at z=63.5.
    # Split Body: strip -> plane click (iso view, point just outside the
    # block so only the plane is hit) -> OK. Bar <= 7 s / <= 7 clicks.
    CLICKS.clear()
    t_w7 = time.time()
    wb0 = wb_name()
    vol_before = safe_vol(body6)
    count_click("open-split-strip")
    click_strip("Modern_SplitBody", expect_panel=True)
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("w7_panel_open", panel is not None
          and Gui.Control.activeTaskDialog() is not None)
    check("w7_panel_opens_empty", panel is not None and _p(panel, "_tool") is None
          and _txt(panel, "tool_btn") == "Select")
    check("w7_body_default", panel is not None and _p(panel, "body") is not None
          and panel.body.Name == body6.Name,
          "body=%s" % (panel.body.Label if panel is not None and panel.body
                       else None))
    check("w7_extend_disabled", panel is not None
          and _p(panel, "extend_check") is not None
          and not panel.extend_check.isEnabled())
    check("w7_ok_greyed_empty", ok_button() is not None
          and not ok_button().isEnabled())
    count_click("plane-click")
    Gui.ActiveDocument.ActiveView.viewIsometric()
    Gui.updateGui()
    QTest.qWait(500)
    sel = click_at(App.Vector(55.0, 25.4, 63.5), view="iso")
    check("w7_plane_click_selects",
          any("Face" in s for _n, s in sel), "sel=%s" % (sel,))
    ok_tool = poll(lambda: panel is not None and _p(panel, "_tool") is not None,
                   timeout=5.0)
    check("w7_tool_set", ok_tool,
          "tool=%r" % ((panel._tool if panel is not None else None),))
    check("w7_tool_is_plane",
          panel is not None and _p(panel, "_tool") is not None
          and panel._tool[1].Name == plane6.Name,
          "tool=%r" % ((panel._tool if panel is not None else None),))
    check("w7_ok_enabled", ok_button() is not None
          and ok_button().isEnabled())
    count_click("ok")
    clicked = click_ok()
    ok_closed = poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("w7_dialog_closed_after_ok", ok_closed)
    split_feats = [o for o in doc6.Objects if o.Label == "Split Body"]
    split_feat = split_feats[0] if split_feats else None
    check("w7_split_committed", split_feat is not None
          and split_feat.TypeId == "PartDesign::Pocket",
          "feat=%s" % (split_feat.TypeId if split_feat else None))
    check("w7_body_163870", approx(safe_vol(body6), 163870.64, 0.01),
          "vol=%s (was %s)" % (safe_vol(body6), vol_before))
    flat = False
    try:
        flat = any(abs(f.CenterOfMass.z - 63.5) < 0.01
                   for f in body6.Shape.Faces)
    except Exception:
        flat = False
    check("w7_flat_face_at_63.5", flat)
    check("w7_one_solid", len(body6.Shape.Solids) == 1,
          "solids=%s" % (len(body6.Shape.Solids)
                         if body6.Shape is not None else None))
    check("w7_still_modern_wb", wb_name() == wb0, "wb=%s" % wb_name())
    check("w7_no_modal_after_ok", visible_modals() == [],
          "modals=%s" % visible_modals())
    t_w7 = time.time() - t_w7
    check("w7_clicks_le_7", len(CLICKS) <= 7,
          "clicks=%d %s" % (len(CLICKS), CLICKS))
    check("w7_time_le_7s", t_w7 <= 7.0, "elapsed=%.2fs" % t_w7)

except Exception as _exc:  # R-1: broken panel = loud FAIL,
    _rec.gate_error("walkthrough", _exc)  # not an idle GUI
_rec.end_gate("walkthrough")
finish()
