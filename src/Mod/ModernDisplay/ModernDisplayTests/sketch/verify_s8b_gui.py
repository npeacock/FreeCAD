# verify_s8b_gui.py — Modern Display sketch S8b Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s8b-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s8b_gui.py
# Modelled on verify_s8_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S8b DoD (plan §S8b): every inferred action appears in the log
# with its rule; Undo reverts exactly that action and nothing else;
# each decline level suppresses exactly its scope and no wider
# (No = this instance, No+ = this feature/session, No++ = this
# part/document, No+++ = never again, user settings); No+++ survives
# a restart (proven headless in s8b_core.py); the log is inspectable
# while sketching without leaving the sketch. Camera height 400:
# episodes are laid out in zones y 55..150 around the origin; the
# snap tolerance at this zoom is ~3.7 mm, so clicks aim ~0.5 mm off
# their target. HOME must be a fresh dir: the No+++ episode writes
# a user parameter, and re-enables it again before the gate ends.
import math
import os
import time

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

PASS = []
FAIL = []
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s8b_gui.results"), "w")
_finished = [False]
T0 = time.time()


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    line = "CHECK %s %s %s\n" % ("PASS" if cond else "FAIL", name, extra)
    App.Console.PrintMessage(line)
    _RESULTS.write(line)
    _RESULTS.flush()


def poll(fn, timeout=5.0, step=0.1):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        Gui.updateGui()
        time.sleep(step)
    return False


def settle(s=0.5):
    Gui.updateGui()
    time.sleep(s)
    Gui.updateGui()


def finish():
    if _finished[0]:
        return
    _finished[0] = True
    App.Console.PrintMessage(
        "VERIFY_S8B_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S8B_GUI_RESULT PASS=%d FAIL=%d %s\n"
                   % (len(PASS), len(FAIL), FAIL))
    _RESULTS.close()
    try:
        import ModernDisplaySketch as _S
        if _S.sketch_in_edit() is not None:
            _S.finish_sketch()
    except Exception:
        pass
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    try:
        for name in list(App.listDocuments()):
            App.closeDocument(name)
    except Exception:
        pass
    QtWidgets.QApplication.quit()


def mw():
    return Gui.getMainWindow()


def gl_widget():
    for area in mw().findChildren(QtWidgets.QMdiArea):
        sub = area.activeSubWindow()
        if sub is not None and sub.widget() is not None:
            for w in sub.widget().findChildren(QtWidgets.QWidget):
                if w.metaObject().className() == "QOpenGLWidget":
                    return w
            return sub.widget()
    return None


def view():
    return Gui.ActiveDocument.ActiveView


def set_camera(height=400.0):
    cam = ("#Inventor V2.1 ascii\n\nOrthographicCamera {\n"
           "  viewportMapping ADJUST_CAMERA\n"
           "  position 0 0 100\n  orientation 0 0 1  0\n"
           "  nearDistance 1\n  farDistance 200\n"
           "  aspectRatio 1\n"
           "  focalDistance 100\n"
           "  height %s\n}\n" % height)
    view().setCamera(cam)
    settle(0.5)


def to_gl_local(v3d):
    px = view().getPointOnViewport(v3d)
    try:
        x, y = int(px[0]), int(px[1])
    except Exception:
        x, y = int(px.x), int(px.y)
    gl = gl_widget()
    try:
        dpr = gl.devicePixelRatio() or 1.0
    except Exception:
        dpr = 1.0
    # Portrait GL: getPointOnViewport overstates offsets from the
    # centre by height/width; the renderer scales by the smaller
    # dimension.  Correct so aim lands where the point draws.
    if gl.width() < gl.height():
        k = gl.width() / float(gl.height())
        x = gl.width() * dpr / 2.0 + (x - gl.width() * dpr / 2.0) * k
        y = gl.height() * dpr / 2.0 + (y - gl.height() * dpr / 2.0) * k
    return QtCore.QPoint(int(round(x / dpr)),
                         int(round(gl.height() - y / dpr - 1)))


def click_at(v3d):
    QTest.mouseClick(gl_widget(), QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier, to_gl_local(v3d))
    settle(0.3)



def send_mouse_move(gl, pos, buttons=QtCore.Qt.NoButton):
    """Deliver a MouseMove straight to the GL widget.

    QTest.mouseMove drives the system cursor, so in the sketch
    layout (main window taller than the screen, floating Tasks
    dock over the GL) moves to covered or offscreen targets
    never reach the GL and the recorded cursor goes stale --
    live boxes then read zero/stale values that look like
    product bugs.  Clicks already deliver synthetically to the
    widget; moves now do the same (S13 ep-4 precedent).  Do
    NOT also QCursor.setPos: offscreen targets clamp to the
    screen edge and the queued X motion event then overwrites
    the recorded position with the clamped one.
    """
    ev = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, pos,
                           QtCore.Qt.NoButton, buttons,
                           QtCore.Qt.NoModifier)
    QtWidgets.QApplication.sendEvent(gl, ev)


def move_to(v3d):
    send_mouse_move(gl_widget(), to_gl_local(v3d))
    settle(0.3)


def dblclick_at(v3d):
    QTest.mouseDClick(gl_widget(), QtCore.Qt.LeftButton,
                      QtCore.Qt.NoModifier, to_gl_local(v3d))
    settle(0.5)


def esc_tool():
    QTest.keyClick(gl_widget(), QtCore.Qt.Key_Escape)
    settle(0.5)


def count_constraints(sk, ctype):
    return sum(1 for c in sk.Constraints if c.Type == ctype)


def pt_near(a, b, tol=0.5):
    try:
        return (App.Vector(a).sub(App.Vector(b))).Length <= tol
    except Exception:
        return False


def palette():
    import ModernDisplaySketch as S
    return S.sketch_palette()


def mgr():
    import ModernDisplaySketch as S
    return S.dimension_manager()


def sel_ex():
    try:
        out = []
        for sel in Gui.Selection.getSelectionEx():
            out.append((sel.ObjectName, list(sel.SubElementNames)))
        return out
    except Exception as exc:
        return [("ERR", str(exc))]


def create_prompt_text():
    # The Line tool's prompt lives in the palette's Feature Options
    # note (show_feature_options note=...); the variant-widget tools
    # use the manager's _create_prompt_label. Read the note first.
    try:
        pal = palette()
        note = getattr(pal, "_options_note", None)
        if note is not None and note.text():
            return note.text()
    except Exception:
        pass
    try:
        m = mgr()
        label = getattr(m, "_create_prompt_label", None)
        if label is not None:
            return label.text() or ""
    except Exception:
        pass
    return ""


def run_line(p1, p2):
    Gui.runCommand("Modern_Line")
    settle(0.5)
    click_at(p1)
    click_at(p2)
    dblclick_at(p2)


def run_rectangle(p1, p2):
    Gui.runCommand("Modern_Rectangle")
    settle(0.5)
    click_at(p1)
    click_at(p2)
    esc_tool()



# --- S8b log helpers -------------------------------------------------------
def entries_table():
    try:
        return mgr()._assumption_entries
    except Exception:
        return None


def suppressed_table():
    try:
        return mgr()._assumption_suppressed
    except Exception:
        return None


def entry_texts():
    t = entries_table()
    if t is None:
        return []
    out = []
    for r in range(t.rowCount()):
        try:
            item = t.item(r, 0)
            out.append(item.text() if item is not None else "")
        except Exception:
            out.append("")
    return out


def entry_button(row, col):
    """The QPushButton at (row, col) of the entries table, or None.
    Cols: 1 Undo, 2 No, 3 No+, 4 No++, 5 No+++."""
    try:
        return entries_table().cellWidget(row, col)
    except Exception:
        return None


def click_entry_button(row, col):
    btn = entry_button(row, col)
    if btn is None:
        return False
    try:
        palette().ensure_visible(btn)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    except Exception:
        return False
    settle(0.5)
    return True


def suppressed_rows():
    t = suppressed_table()
    if t is None:
        return []
    out = []
    for r in range(t.rowCount()):
        try:
            out.append((t.item(r, 0).text(), t.item(r, 1).text()))
        except Exception:
            out.append(("", ""))
    return out


def click_suppressed_reenable(row):
    try:
        btn = suppressed_table().cellWidget(row, 2)
        if btn is None:
            return False
    except Exception:
        return False
    try:
        palette().ensure_visible(btn)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    except Exception:
        return False
    settle(0.5)
    return True


def find_suppressed_row(rule, scope_label):
    for r, (ru, sc) in enumerate(suppressed_rows()):
        if ru == rule and sc == scope_label:
            return r
    return None


def actions():
    try:
        return mgr().inferred_actions()
    except Exception:
        return []


def draw_endpoint_line(sk, p1):
    """A Line from p1 onto L0's start endpoint (0,100); returns the
    new geometry index, or None when nothing was placed."""
    n_geo = len(sk.Geometry)
    run_line(p1, App.Vector(0.5, 100.5, 0))
    if not poll(lambda: len(sk.Geometry) == n_geo + 1, timeout=5.0):
        return None
    return len(sk.Geometry) - 1


def main():
    import ModernDisplayGuided as G
    import ModernDisplaySketch as S

    Gui.activateWorkbench("ModernDisplayWorkbench")
    settle(1.0)
    doc = G.ensure_document()
    body = G.ensure_body(doc)
    doc.recompute()
    settle(0.5)

    # --- (0) manager + sketch in edit, camera fixed ------------------------
    m = mgr()
    check("s8b_manager_started", m is not None and m._timer.isActive())
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(400.0)
    check("s8b_session_started",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))

    # --- (1) log section starts hidden/empty -------------------------------
    check("s8b_palette_present",
          poll(lambda: palette() is not None, timeout=5.0))
    pal = palette()
    check("s8b_log_starts_hidden",
          pal.assumption_group.isHidden()
          and pal.assumption_group.layout().count() == 1,
          "layout=%d" % pal.assumption_group.layout().count())
    check("s8b_snap_on_by_default", S.snap_checkbox_state())

    # --- (2) base geometry (direct adds; same layout as the S8 gate) -------
    # L0 geo 0: (0,100)-(60,100); L1 geo 1: (0,60)-(60,60);
    # L2 geo 2: (100,60)-(150,100); L3 geo 3: (105,100)-(145,55);
    # C0 geo 4: centre (90,100) r10; C1 geo 5: centre (150,100) r5.
    sk.addGeometry(Part.LineSegment(App.Vector(0, 100, 0),
                                    App.Vector(60, 100, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(0, 60, 0),
                                    App.Vector(60, 60, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(100, 60, 0),
                                    App.Vector(150, 100, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(105, 100, 0),
                                    App.Vector(145, 55, 0)), False)
    sk.addGeometry(Part.Circle(App.Vector(90, 100, 0),
                               App.Vector(0, 0, 1), 10.0), False)
    sk.addGeometry(Part.Circle(App.Vector(150, 100, 0),
                               App.Vector(0, 0, 1), 5.0), False)
    sk.solve()
    doc.recompute()
    settle(0.5)
    check("s8b_base_placed", len(sk.Geometry) == 6,
          "n=%d" % len(sk.Geometry))

    # --- (3) endpoint snap -> one log entry, section visible ---------------
    c0 = count_constraints(sk, "Coincident")
    g = draw_endpoint_line(sk, App.Vector(60, 130, 0))
    check("s8b_ep_line_placed", g is not None, "n=%d" % len(sk.Geometry))
    check("s8b_ep_coincident",
          count_constraints(sk, "Coincident") == c0 + 1,
          "n=%d" % count_constraints(sk, "Coincident"))
    check("s8b_ep_entry_recorded",
          poll(lambda: len(actions()) == 1, timeout=5.0),
          "actions=%r" % (actions(),))
    if actions():
        a = actions()[0]
        check("s8b_ep_entry_shape",
              a.get("snap_rule") == "snap-endpoint"
              and a.get("status") == "active"
              and a.get("id") == 1,
              "a=%r" % (a,))
    check("s8b_ep_section_visible",
          not pal.assumption_group.isHidden(),
          "hidden=%s" % pal.assumption_group.isHidden())
    check("s8b_ep_table_row",
          poll(lambda: len(entry_texts()) == 1, timeout=5.0),
          "rows=%r" % (entry_texts(),))
    if entry_texts():
        check("s8b_ep_row_text",
              "endpoint" in entry_texts()[0].lower()
              and "coincident" in entry_texts()[0].lower(),
              "row=%r" % (entry_texts()[0],))
    check("s8b_ep_buttons_enabled",
          all(entry_button(0, c) is not None
              and entry_button(0, c).isEnabled() for c in range(1, 6)),
          "enabled=%r" % [entry_button(0, c).isEnabled()
                           if entry_button(0, c) is not None else None
                           for c in range(1, 6)])

    # --- (4) Undo reverts exactly that constraint --------------------------
    end_before = sk.getPoint(g, 2)
    start_before = sk.getPoint(g, 1)
    check("s8b_undo_click", click_entry_button(0, 1))
    check("s8b_undo_removes_constraint",
          count_constraints(sk, "Coincident") == c0,
          "n=%d" % count_constraints(sk, "Coincident"))
    check("s8b_undo_geometry_untouched",
          pt_near(sk.getPoint(g, 1), start_before)
          and pt_near(sk.getPoint(g, 2), end_before),
          "start=%s end=%s" % (sk.getPoint(g, 1), sk.getPoint(g, 2)))
    check("s8b_undo_status",
          poll(lambda: actions() and actions()[0].get("status") == "undone",
               timeout=5.0),
          "actions=%r" % (actions(),))
    check("s8b_undo_row_greyed",
          poll(lambda: entry_texts()
               and "[undone]" in entry_texts()[0], timeout=5.0),
          "rows=%r" % (entry_texts(),))
    check("s8b_undo_buttons_disabled",
          all(entry_button(0, c) is not None
              and not entry_button(0, c).isEnabled()
              for c in range(1, 6)))

    # --- (5) No (once): reverts, suppresses nothing further ---------------
    c0 = count_constraints(sk, "Coincident")
    g = draw_endpoint_line(sk, App.Vector(70, 140, 0))
    check("s8b_no_line_placed", g is not None)
    check("s8b_no_coincident",
          count_constraints(sk, "Coincident") == c0 + 1)
    check("s8b_no_entry",
          poll(lambda: len(actions()) == 2, timeout=5.0),
          "actions=%r" % (actions(),))
    check("s8b_no_click", click_entry_button(1, 2))
    check("s8b_no_reverts",
          count_constraints(sk, "Coincident") == c0,
          "n=%d" % count_constraints(sk, "Coincident"))
    check("s8b_no_status",
          poll(lambda: len(actions()) == 2
               and actions()[1].get("status") == "declined-once",
               timeout=5.0),
          "actions=%r" % (actions(),))
    check("s8b_no_suppresses_nothing",
          not m.is_suppressed("snap-endpoint"))
    g = draw_endpoint_line(sk, App.Vector(80, 140, 0))
    check("s8b_no_next_line_placed", g is not None)
    check("s8b_no_next_infers_again",
          count_constraints(sk, "Coincident") == c0 + 1
          and len(actions()) == 3,
          "cons=%d actions=%d" % (count_constraints(sk, "Coincident"),
                                   len(actions())))

    # --- (6) No+ (feature): suppresses for this session only --------------
    c0 = count_constraints(sk, "Coincident")
    g = draw_endpoint_line(sk, App.Vector(90, 140, 0))
    check("s8b_noplus_line_placed", g is not None)
    check("s8b_noplus_coincident",
          count_constraints(sk, "Coincident") == c0 + 1)
    check("s8b_noplus_entry",
          poll(lambda: len(actions()) == 4, timeout=5.0))
    check("s8b_noplus_click", click_entry_button(3, 3))
    check("s8b_noplus_reverts",
          count_constraints(sk, "Coincident") == c0,
          "n=%d" % count_constraints(sk, "Coincident"))
    check("s8b_noplus_status",
          poll(lambda: actions()[3].get("status") == "declined-feature",
               timeout=5.0),
          "actions=%r" % (actions(),))
    check("s8b_noplus_suppressed",
          m.is_suppressed("snap-endpoint")
          and m.suppression_scope("snap-endpoint") == "feature")
    check("s8b_noplus_suppressed_row",
          poll(lambda: ("snap-endpoint", "this feature")
               in suppressed_rows(), timeout=5.0),
          "rows=%r" % (suppressed_rows(),))
    # The point still lands on the endpoint; no constraint, no entry.
    g = draw_endpoint_line(sk, App.Vector(100, 140, 0))
    check("s8b_noplus_next_placed", g is not None)
    check("s8b_noplus_next_lands",
          g is not None
          and pt_near(sk.getPoint(g, 2), App.Vector(0, 100, 0)),
          "end=%s" % (sk.getPoint(g, 2) if g is not None else None,))
    check("s8b_noplus_next_no_inference",
          count_constraints(sk, "Coincident") == c0
          and len(actions()) == 4,
          "cons=%d actions=%d" % (count_constraints(sk, "Coincident"),
                                   len(actions())))
    # Hover hint names the suppression while it lasts.
    Gui.runCommand("Modern_Line")
    settle(0.5)
    move_to(App.Vector(0.5, 100.5, 0))
    check("s8b_noplus_hint_suppressed",
          poll(lambda: "suppressed" in create_prompt_text().lower(),
               timeout=5.0), "prompt=%r" % (create_prompt_text(),))
    esc_tool()
    # A new session lifts the No+ suppression.
    S.finish_sketch()
    settle(1.0)
    check("s8b_noplus_session_ended",
          poll(lambda: m._session_sketch is None, timeout=5.0))
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    check("s8b_noplus_session_restarted",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))
    check("s8b_noplus_lifted_on_new_session",
          not m.is_suppressed("snap-endpoint")
          and suppressed_rows() == []
          and actions() == [],
          "suppressed=%r actions=%r" % (suppressed_rows(), actions()))
    check("s8b_noplus_log_hidden_again",
          pal.assumption_group.isHidden())
    c0 = count_constraints(sk, "Coincident")
    # Fresh start: (60,130) is already the episode-3 line's start,
    # and the start would snap to it (a second, correct inference).
    # (65,135) is no good either — it sits 1.86 mm from line B
    # (70,140)-(0,100), inside snap tolerance, so the start snapped
    # on-curve. The fan of diagonals out of (0,100) makes the whole
    # x 60..100 / y 130..145 region unsafe; (150,140) is 35+ mm
    # clear of every target.
    g = draw_endpoint_line(sk, App.Vector(150, 140, 0))
    check("s8b_noplus_reinfers",
          g is not None
          and count_constraints(sk, "Coincident") == c0 + 1
          and len(actions()) == 1,
          "cons=%d actions=%d" % (count_constraints(sk, "Coincident"),
                                   len(actions())))

    # --- (7) No++ (document): suppresses for the whole part ---------------
    c0 = count_constraints(sk, "Coincident")
    check("s8b_noplusplus_entry",
          poll(lambda: len(actions()) == 1, timeout=5.0))
    check("s8b_noplusplus_click", click_entry_button(0, 4))
    check("s8b_noplusplus_reverts",
          count_constraints(sk, "Coincident") == c0 - 1,
          "n=%d c0=%d" % (count_constraints(sk, "Coincident"), c0))
    check("s8b_noplusplus_status",
          poll(lambda: actions()[0].get("status") == "declined-document",
               timeout=5.0),
          "actions=%r" % (actions(),))
    check("s8b_noplusplus_doc_prop",
          "snap-endpoint" in S.doc_suppressed_rules(doc))
    check("s8b_noplusplus_scope",
          m.suppression_scope("snap-endpoint") == "document")
    check("s8b_noplusplus_suppressed_row",
          poll(lambda: ("snap-endpoint", "this part")
               in suppressed_rows(), timeout=5.0),
          "rows=%r" % (suppressed_rows(),))
    g = draw_endpoint_line(sk, App.Vector(70, 140, 0))
    check("s8b_noplusplus_next_placed", g is not None)
    check("s8b_noplusplus_next_no_inference",
          g is not None
          and pt_near(sk.getPoint(g, 2), App.Vector(0, 100, 0))
          and count_constraints(sk, "Coincident") == c0 - 1
          and len(actions()) == 1,
          "cons=%d actions=%d" % (count_constraints(sk, "Coincident"),
                                   len(actions())))
    # A second sketch in the same document is suppressed too.
    sk2 = doc.addObject("Sketcher::SketchObject", "Sketch2")
    body.addObject(sk2)
    sk2.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk2.MapMode = "FlatFace"
    sk2.addGeometry(Part.LineSegment(App.Vector(0, 100, 0),
                                     App.Vector(60, 100, 0)), False)
    sk2.solve()
    doc.recompute()
    settle(0.5)
    S.finish_sketch()
    settle(1.0)
    Gui.ActiveDocument.setEdit(sk2.Name)
    settle(1.0)
    check("s8b_noplusplus_sk2_session",
          poll(lambda: m._session_sketch == sk2.Name, timeout=5.0))
    check("s8b_noplusplus_sk2_suppressed_row",
          poll(lambda: ("snap-endpoint", "this part")
               in suppressed_rows(), timeout=5.0),
          "rows=%r" % (suppressed_rows(),))
    n_geo = len(sk2.Geometry)
    run_line(App.Vector(70, 140, 0), App.Vector(0.5, 100.5, 0))
    check("s8b_noplusplus_sk2_placed",
          poll(lambda: len(sk2.Geometry) == n_geo + 1, timeout=5.0))
    check("s8b_noplusplus_sk2_no_inference",
          count_constraints(sk2, "Coincident") == 0
          and actions() == [],
          "cons=%d actions=%r" % (count_constraints(sk2, "Coincident"),
                                   actions()))
    # Re-enable at document scope: the inference comes back.
    row = find_suppressed_row("snap-endpoint", "this part")
    check("s8b_noplusplus_reenable_found", row is not None)
    if row is not None:
        check("s8b_noplusplus_reenable_click",
              click_suppressed_reenable(row))
    check("s8b_noplusplus_reenabled",
          "snap-endpoint" not in S.doc_suppressed_rules(doc)
          and not m.is_suppressed("snap-endpoint"),
          "doc=%r" % (S.doc_suppressed_rules(doc),))
    n_geo = len(sk2.Geometry)
    run_line(App.Vector(80, 140, 0), App.Vector(0.5, 100.5, 0))
    check("s8b_noplusplus_reenable_infers",
          poll(lambda: count_constraints(sk2, "Coincident") == 1
               and len(actions()) == 1, timeout=5.0),
          "cons=%d actions=%d" % (count_constraints(sk2, "Coincident"),
                                   len(actions())))

    # --- (8) No+++ (never): survives in the user settings ------------------
    c0 = count_constraints(sk2, "Coincident")
    check("s8b_noplusplusplus_entry",
          poll(lambda: len(actions()) == 1, timeout=5.0))
    check("s8b_noplusplusplus_click", click_entry_button(0, 5))
    check("s8b_noplusplusplus_reverts",
          count_constraints(sk2, "Coincident") == c0 - 1,
          "n=%d c0=%d" % (count_constraints(sk2, "Coincident"), c0))
    check("s8b_noplusplusplus_status",
          poll(lambda: actions()[0].get("status") == "declined-never",
               timeout=5.0),
          "actions=%r" % (actions(),))
    check("s8b_noplusplusplus_param",
          "snap-endpoint" in S.never_suppressed_rules())
    check("s8b_noplusplusplus_scope",
          m.suppression_scope("snap-endpoint") == "never")
    check("s8b_noplusplusplus_suppressed_row",
          poll(lambda: ("snap-endpoint", "never again")
               in suppressed_rows(), timeout=5.0),
          "rows=%r" % (suppressed_rows(),))
    n_geo = len(sk2.Geometry)
    run_line(App.Vector(90, 140, 0), App.Vector(0.5, 100.5, 0))
    check("s8b_noplusplusplus_next_placed",
          poll(lambda: len(sk2.Geometry) == n_geo + 1, timeout=5.0))
    check("s8b_noplusplusplus_next_no_inference",
          count_constraints(sk2, "Coincident") == c0 - 1
          and len(actions()) == 1,
          "cons=%d actions=%d" % (count_constraints(sk2, "Coincident"),
                                   len(actions())))
    row = find_suppressed_row("snap-endpoint", "never again")
    check("s8b_noplusplusplus_reenable_found", row is not None)
    if row is not None:
        check("s8b_noplusplusplus_reenable_click",
              click_suppressed_reenable(row))
    check("s8b_noplusplusplus_reenabled",
          "snap-endpoint" not in S.never_suppressed_rules()
          and not m.is_suppressed("snap-endpoint"))
    n_geo = len(sk2.Geometry)
    run_line(App.Vector(100, 140, 0), App.Vector(0.5, 100.5, 0))
    check("s8b_noplusplusplus_reenable_infers",
          poll(lambda: count_constraints(sk2, "Coincident") == 1
               and len(actions()) == 2, timeout=5.0),
          "cons=%d actions=%d" % (count_constraints(sk2, "Coincident"),
                                   len(actions())))

    # --- (9) perpendicular: one entry, two constraints, one Undo ----------
    # sk2's line is (0,100)-(60,100); start (20,130), foot (20,100).
    p0 = count_constraints(sk2, "PointOnObject")
    r0 = count_constraints(sk2, "Perpendicular")
    n_geo = len(sk2.Geometry)
    run_line(App.Vector(20, 130, 0), App.Vector(20.5, 100.5, 0))
    check("s8b_perp_placed",
          poll(lambda: len(sk2.Geometry) == n_geo + 1, timeout=5.0))
    check("s8b_perp_two_constraints",
          count_constraints(sk2, "PointOnObject") == p0 + 1
          and count_constraints(sk2, "Perpendicular") == r0 + 1,
          "poo=%d perp=%d" % (count_constraints(sk2, "PointOnObject"),
                              count_constraints(sk2, "Perpendicular")))
    check("s8b_perp_one_entry",
          poll(lambda: len(actions()) == 3, timeout=5.0),
          "actions=%d" % len(actions()))
    if len(actions()) == 3:
        check("s8b_perp_entry_two_steps",
              len(actions()[2].get("applied") or []) == 2,
              "applied=%r" % (actions()[2].get("applied"),))
    g_perp = len(sk2.Geometry) - 1
    end_before = sk2.getPoint(g_perp, 2)
    check("s8b_perp_undo_click", click_entry_button(2, 1))
    check("s8b_perp_undo_removes_both",
          count_constraints(sk2, "PointOnObject") == p0
          and count_constraints(sk2, "Perpendicular") == r0,
          "poo=%d perp=%d" % (count_constraints(sk2, "PointOnObject"),
                              count_constraints(sk2, "Perpendicular")))
    check("s8b_perp_undo_geometry_untouched",
          pt_near(sk2.getPoint(g_perp, 2), end_before),
          "end=%s" % (sk2.getPoint(g_perp, 2),))

    # --- (10) grid snap makes no log entry ---------------------------------
    rows_before = len(entry_texts())
    # Corners (0,160)-(40,130): 13 mm clear of every diagonal in
    # the sketch (the old (40,120) sat 3.68 mm from one — inside
    # snap tolerance — and correctly inferred an on-curve).
    run_rectangle(App.Vector(0, 160, 0), App.Vector(40, 130, 0))
    check("s8b_grid_rect_placed",
          poll(lambda: len(sk2.Geometry) >= n_geo + 5, timeout=5.0),
          "n=%d" % len(sk2.Geometry))
    check("s8b_grid_no_entry",
          len(entry_texts()) == rows_before,
          "rows=%d before=%d" % (len(entry_texts()), rows_before))

    # --- (11) tangent line: entry with a recorded index, Undo works -------
    sk2.addGeometry(Part.Circle(App.Vector(90, 100, 0),
                                App.Vector(0, 0, 1), 10.0), False)
    sk2.solve()
    doc.recompute()
    settle(0.5)
    tan0 = count_constraints(sk2, "Tangent")
    n_geo = len(sk2.Geometry)
    Gui.runCommand("Modern_Line")
    settle(0.5)
    click_at(App.Vector(90, 110, 0))
    check("s8b_tangent_armed",
          poll(lambda: "Tangent line" in create_prompt_text(),
               timeout=5.0), "prompt=%r" % (create_prompt_text(),))
    click_at(App.Vector(130, 150, 0))
    dblclick_at(App.Vector(130, 150, 0))
    check("s8b_tangent_placed",
          poll(lambda: len(sk2.Geometry) == n_geo + 1, timeout=5.0),
          "n=%d" % len(sk2.Geometry))
    check("s8b_tangent_constraint",
          count_constraints(sk2, "Tangent") == tan0 + 1,
          "n=%d" % count_constraints(sk2, "Tangent"))
    check("s8b_tangent_entry",
          poll(lambda: any(a.get("snap_rule") == "snap-tangent"
                           for a in actions()), timeout=5.0),
          "actions=%r" % (actions()[-1:],))
    tan_row = None
    for r, a in enumerate(actions()):
        if a.get("snap_rule") == "snap-tangent":
            tan_row = r
    check("s8b_tangent_row_found", tan_row is not None)
    if tan_row is not None:
        check("s8b_tangent_undo_click",
              click_entry_button(tan_row, 1))
        check("s8b_tangent_undo_removes",
              count_constraints(sk2, "Tangent") == tan0,
              "n=%d" % count_constraints(sk2, "Tangent"))

    App.Console.PrintMessage(
        "VERIFY_S8B_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S8B_GUI_RESULT PASS=%d FAIL=%d %s\n"
                   % (len(PASS), len(FAIL), FAIL))
    _RESULTS.close()
    try:
        if S.sketch_in_edit() is not None:
            S.finish_sketch()
    except Exception:
        pass
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    try:
        for name in list(App.listDocuments()):
            App.closeDocument(name)
    except Exception:
        pass
    QtWidgets.QApplication.quit()



try:
    main()
except Exception:
    import traceback as _tb
    try:
        check("s8b_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
