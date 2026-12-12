# verify_s7_gui.py — Modern Display sketch S7 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s7-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s7_gui.py
# Modelled on verify_s6_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S7 DoD (plan §S7): Concentric/Colinear apply and solve; the clone's
# constraint list shows one entry per Modern constraint, the emulation
# labelled as such in the panel, not hidden. Camera height 400: the
# episodes are laid out in zones y -160..160 around the origin.
import math
import os
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

PASS = []
FAIL = []
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s7_gui.results"), "w")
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
        "VERIFY_S7_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S7_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
           "  aspectRatio 1\n  focalDistance 100\n"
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


def constraint_button(key):
    pal = palette()
    try:
        return pal._constraint_buttons[key]
    except Exception:
        return None


def click_constraint(key):
    btn = constraint_button(key)
    if btn is None:
        return False
    palette().ensure_visible(btn)
    QTest.mouseClick(btn, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
                     QtCore.QPoint(btn.width() // 2, btn.height() // 2))
    settle(0.5)
    # R-5: the scroll-area layout can shift under the click while
    # sections re-lay out, losing press/release pairing (measured:
    # Parallel click lost, prompt never armed).  A user clicks
    # again; do the same once when the tool did not arm.
    import ModernDisplaySketch as _S
    if _S.dimension_manager().constraint_tool_key() != key:
        palette().ensure_visible(btn)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier,
                         QtCore.QPoint(btn.width() // 2,
                                       btn.height() // 2))
        settle(0.5)
    return True


def prompt_text():
    pal = palette()
    try:
        return pal.constraint_prompt.text()
    except Exception:
        return None


def run_line(p1, p2):
    Gui.runCommand("Modern_Line")
    settle(0.5)
    click_at(p1)
    click_at(p2)
    dblclick_at(p2)


def run_circle(center, rim):
    Gui.runCommand("Modern_Circle")
    settle(0.5)
    click_at(center)
    click_at(rim)


def run_point(p):
    Gui.runCommand("Modern_Point")
    settle(0.5)
    click_at(p)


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
    mgr = S.dimension_manager()
    check("s7_manager_started", mgr is not None
          and mgr._timer.isActive())
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(400.0)
    check("s7_session_started",
          poll(lambda: mgr._session_sketch == sk.Name, timeout=5.0))
    # Snap off for the constraint episodes: R-5 made the window fit
    # 1080p, so the GL viewport is landscape and coarser in mm/px;
    # the 10 px snap radius now reaches further in mm and infers
    # constraints / equal radii while drawing (measured: the second
    # concentric circle snapped to radius 10 instead of 6).  This
    # gate tests constraints, not snap (S8 owns snap).
    S.set_snap(False)

    # --- (1) Constraints section: 12 rows, names, emulation labels --------
    check("s7_panel_present",
          poll(lambda: palette() is not None
               and palette().constraints_group is not None, timeout=5.0))
    pal = palette()
    keys = [e["key"] for e in S.modern_constraint_catalog()]
    check("s7_panel_12_rows",
          len(pal._constraint_buttons) == 12,
          "n=%d" % len(pal._constraint_buttons))
    check("s7_panel_keys",
          sorted(pal._constraint_buttons.keys()) == sorted(keys))
    check("s7_panel_concentric_label",
          "Coincident on centers" in
          pal._constraint_buttons["concentric"].text())
    check("s7_panel_colinear_label",
          "Parallel + PointOnObject" in
          pal._constraint_buttons["colinear"].text())
    check("s7_panel_midpoint_label",
          "3-point Symmetric" in
          pal._constraint_buttons["midpoint"].text())
    check("s7_panel_fixed_label",
          pal._constraint_buttons["fixed"].text() == "Fixed")
    check("s7_panel_curvature_disabled",
          pal._constraint_buttons["curvature"].isEnabled() is False)
    check("s7_panel_curvature_reason",
          "C-SK1" in pal._constraint_buttons["curvature"].toolTip())
    check("s7_panel_prompt_initial",
          "Pick a constraint" in (prompt_text() or ""))

    # --- (2) Concentric: two circles, rim clicks ---------------------------
    t0 = time.time()
    run_circle(App.Vector(0, 0, 0), App.Vector(10, 0, 0))
    run_circle(App.Vector(30, 0, 0), App.Vector(36, 0, 0))
    check("s7_conc_circles_placed",
          poll(lambda: sum(1 for g in sk.Geometry
                          if g.TypeId == "Part::GeomCircle") == 2,
               timeout=5.0))
    esc_tool()
    check("s7_conc_button", click_constraint("concentric"))
    check("s7_conc_armed",
          poll(lambda: mgr.constraint_tool_key() == "concentric",
               timeout=5.0))
    n_conc_before = len(sk.Constraints)
    click_at(App.Vector(0, 10, 0))
    click_at(App.Vector(30, 6, 0))
    check("s7_conc_applied",
          poll(lambda: len(sk.Constraints) == n_conc_before + 1,
               timeout=5.0),
          "n=%d" % len(sk.Constraints))
    con = sk.Constraints[-1]
    check("s7_conc_type", con.Type == "Coincident" and con.FirstPos == 3)
    c1 = [i for i, g in enumerate(sk.Geometry)
          if g.TypeId == "Part::GeomCircle"][0]
    c2 = [i for i, g in enumerate(sk.Geometry)
          if g.TypeId == "Part::GeomCircle"][1]
    check("s7_conc_centers_equal",
          (sk.getPoint(c1, 3).sub(sk.getPoint(c2, 3))).Length < 1e-6)
    check("s7_conc_solve", sk.solve() == 0)
    check("s7_conc_prompt",
          "Concentric applied (Coincident on centers)" in
          (prompt_text() or ""), "prompt=%r" % (prompt_text(),))
    check("s7_conc_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()
    check("s7_conc_disarmed", mgr._constraint is None)

    # --- (3) Colinear: two lines, body clicks ------------------------------
    # Line 2 is deliberately 8.5 degrees off horizontal: the Line
    # tool auto-adds Horizontal to an axis-aligned line, and
    # Parallel on two Horizontal lines is (correctly) redundant —
    # the colinear emulation would be rejected for the right reason.
    t0 = time.time()
    run_line(App.Vector(0, -40, 0), App.Vector(30, -40, 0))
    run_line(App.Vector(5, -36, 0), App.Vector(25, -33, 0))
    esc_tool()
    check("s7_col_button", click_constraint("colinear"))
    n_col_before = len(sk.Constraints)
    click_at(App.Vector(15, -40, 0))
    click_at(App.Vector(15, -34.5, 0))
    check("s7_col_applied",
          poll(lambda: len(sk.Constraints) == n_col_before + 2,
               timeout=5.0), "n=%d" % len(sk.Constraints))
    types = [c.Type for c in sk.Constraints[-2:]]
    check("s7_col_types", types == ["Parallel", "PointOnObject"],
          "types=%r" % (types,))
    check("s7_col_solve", sk.solve() == 0)
    check("s7_col_prompt",
          "Colinear applied (Parallel + PointOnObject)" in
          (prompt_text() or ""), "prompt=%r" % (prompt_text(),))
    check("s7_col_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()

    # --- (4) Midpoint, point first -----------------------------------------
    t0 = time.time()
    run_line(App.Vector(0, -80, 0), App.Vector(40, -80, 0))
    run_point(App.Vector(5, -73, 0))
    esc_tool()
    check("s7_mid_button", click_constraint("midpoint"))
    n_mid_before = len(sk.Constraints)
    click_at(App.Vector(5, -73, 0))
    check("s7_mid_prompt_progress",
          poll(lambda: "Picked 1 of 2" in (prompt_text() or ""),
               timeout=5.0), "prompt=%r" % (prompt_text(),))
    click_at(App.Vector(20, -80, 0))
    check("s7_mid_applied",
          poll(lambda: len(sk.Constraints) == n_mid_before + 1,
               timeout=5.0), "n=%d" % len(sk.Constraints))
    check("s7_mid_type",
          sk.Constraints[-1].Type == "Symmetric")
    check("s7_mid_solve", sk.solve() == 0)
    check("s7_mid_prompt",
          "Midpoint applied (3-point Symmetric)" in (prompt_text() or ""),
          "prompt=%r" % (prompt_text(),))
    check("s7_mid_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()

    # --- (5) Midpoint, line first ------------------------------------------
    t0 = time.time()
    run_line(App.Vector(0, -120, 0), App.Vector(40, -120, 0))
    run_point(App.Vector(35, -113, 0))
    esc_tool()
    check("s7_mid2_button", click_constraint("midpoint"))
    n_mid2_before = len(sk.Constraints)
    click_at(App.Vector(20, -120, 0))
    click_at(App.Vector(35, -113, 0))
    check("s7_mid2_applied",
          poll(lambda: len(sk.Constraints) == n_mid2_before + 1,
               timeout=5.0), "n=%d" % len(sk.Constraints))
    check("s7_mid2_type",
          sk.Constraints[-1].Type == "Symmetric")
    check("s7_mid2_solve", sk.solve() == 0)
    check("s7_mid2_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()

    # --- (6) Midpoint hover: line-centre suggestion ------------------------
    # Its own fresh line: episode (5)'s line centre moves under
    # the Symmetric solve (the free line and the free point share
    # the move), so hovering the old (20,-120) would miss it.
    run_line(App.Vector(60, -120, 0), App.Vector(100, -120, 0))
    esc_tool()
    check("s7_hover_button", click_constraint("midpoint"))
    # Flush the pending palette-dock layout before aiming: arming
    # grows the dock ~31 px and shifts the viewport centre, and
    # the layout only runs once the mouse moves — a sacrificial
    # move to empty space lets it settle, so the hover target is
    # computed against the settled viewport.
    move_to(App.Vector(200, 0, 0))
    settle(0.5)
    move_to(App.Vector(80, -120, 0))
    check("s7_hover_centre_hint",
          poll(lambda: "centre" in (prompt_text() or "").lower(),
               timeout=5.0), "prompt=%r" % (prompt_text(),))
    move_to(App.Vector(200, 0, 0))
    check("s7_hover_hint_clears",
          poll(lambda: "centre" not in (prompt_text() or "").lower(),
               timeout=5.0), "prompt=%r" % (prompt_text(),))
    esc_tool()

    # --- (7) Fixed: Block, endpoints do not move ---------------------------
    t0 = time.time()
    run_line(App.Vector(0, 150, 0), App.Vector(30, 150, 0))
    esc_tool()
    fix_geo = len(sk.Geometry) - 1
    ends_before = (sk.getPoint(fix_geo, 1), sk.getPoint(fix_geo, 2))
    check("s7_fix_button", click_constraint("fixed"))
    n_fix_before = len(sk.Constraints)
    click_at(App.Vector(15, 150, 0))
    check("s7_fix_applied",
          poll(lambda: len(sk.Constraints) == n_fix_before + 1,
               timeout=5.0), "n=%d" % len(sk.Constraints))
    check("s7_fix_type",
          sk.Constraints[-1].Type == "Block")
    check("s7_fix_solve", sk.solve() == 0)
    check("s7_fix_ends_stay",
          pt_near(sk.getPoint(fix_geo, 1), ends_before[0], tol=1e-6)
          and pt_near(sk.getPoint(fix_geo, 2), ends_before[1], tol=1e-6))
    check("s7_fix_prompt",
          "Fixed applied (stock Block)" in (prompt_text() or ""),
          "prompt=%r" % (prompt_text(),))
    check("s7_fix_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()

    # --- (8) HorVer: 45-degree rule, both outcomes -------------------------
    t0 = time.time()
    run_line(App.Vector(0, 110, 0), App.Vector(30, 115, 0))
    run_line(App.Vector(60, 110, 0), App.Vector(65, 140, 0))
    esc_tool()
    check("s7_hv_button", click_constraint("horver"))
    n_hv_before = len(sk.Constraints)
    click_at(App.Vector(15, 112.5, 0))
    check("s7_hv_horizontal",
          poll(lambda: len(sk.Constraints) == n_hv_before + 1
               and sk.Constraints[-1].Type == "Horizontal", timeout=5.0),
          "type=%r" % (sk.Constraints[-1].Type,))
    click_at(App.Vector(62.5, 125, 0))
    check("s7_hv_vertical",
          poll(lambda: len(sk.Constraints) == n_hv_before + 2
               and sk.Constraints[-1].Type == "Vertical", timeout=5.0),
          "type=%r" % (sk.Constraints[-1].Type,))
    check("s7_hv_solve", sk.solve() == 0)
    check("s7_hv_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()

    # --- (9) Coincident: two endpoints --------------------------------------
    # Snap off: the endpoints are 2.8 mm apart, inside snap
    # tolerance at this zoom, so with snap on (S8) drawing line 2
    # already infers the Coincident and the episode is vacuous.
    S.set_snap(False)
    t0 = time.time()
    run_line(App.Vector(0, 70, 0), App.Vector(30, 70, 0))
    run_line(App.Vector(32, 72, 0), App.Vector(50, 80, 0))
    esc_tool()
    check("s7_coinc_button", click_constraint("coincident"))
    n_cc_before = len(sk.Constraints)
    click_at(App.Vector(30, 70, 0))
    click_at(App.Vector(32, 72, 0))
    check("s7_coinc_applied",
          poll(lambda: len(sk.Constraints) == n_cc_before + 1,
               timeout=5.0), "n=%d" % len(sk.Constraints))
    check("s7_coinc_type",
          sk.Constraints[-1].Type == "Coincident")
    check("s7_coinc_solve", sk.solve() == 0)
    check("s7_coinc_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()

    # --- (10) Symmetry: two points + line -----------------------------------
    t0 = time.time()
    run_point(App.Vector(0, 40, 0))
    run_point(App.Vector(20, 40, 0))
    run_line(App.Vector(10, 30, 0), App.Vector(10, 50, 0))
    esc_tool()
    check("s7_sym_button", click_constraint("symmetric"))
    n_sym_before = len(sk.Constraints)
    click_at(App.Vector(0, 40, 0))
    click_at(App.Vector(20, 40, 0))
    click_at(App.Vector(10, 40, 0))
    check("s7_sym_applied",
          poll(lambda: len(sk.Constraints) == n_sym_before + 1,
               timeout=5.0), "n=%d" % len(sk.Constraints))
    check("s7_sym_type",
          sk.Constraints[-1].Type == "Symmetric")
    check("s7_sym_solve", sk.solve() == 0)
    check("s7_sym_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()

    # --- (11) Redundant: Parallel on two Horizontal lines -------------------
    # Both lines are deliberately 5.7 degrees off horizontal: the
    # Line tool auto-adds Horizontal to an axis-aligned line, so
    # axis-aligned lines would already be Horizontal before the
    # HorVer clicks and the count check would be vacuous.
    # The 7 s bar times the Parallel application only (from the
    # Parallel button click): the HorVer setup is two already-gated
    # applications, timed in episode (8).
    # Snap off: grid snap pulls the -157/-147 ends onto the
    # -160/-150 grid lines at this zoom, making both lines
    # Horizontal before HorVer ever runs (S8 snap, by design).
    S.set_snap(False)
    run_line(App.Vector(0, -160, 0), App.Vector(30, -157, 0))
    run_line(App.Vector(0, -150, 0), App.Vector(30, -147, 0))
    esc_tool()
    check("s7_red_hv_button", click_constraint("horver"))
    n_h_before = count_constraints(sk, "Horizontal")
    click_at(App.Vector(15, -158.5, 0))
    click_at(App.Vector(15, -148.5, 0))
    check("s7_red_horizontal_both",
          poll(lambda: count_constraints(sk, "Horizontal")
               == n_h_before + 2, timeout=5.0),
          "n=%d vs %d" % (count_constraints(sk, "Horizontal"),
                          n_h_before))
    esc_tool()
    # R-5: at the coarser 1080p-fit zoom the HorVer canvas click
    # also selects the Horizontal constraint glyph, and the S8
    # grey-out then disables Parallel (measured: selection
    # Edge+Constraint, parEnabled=False).  Clear the selection, as
    # a user would, before arming Parallel.
    Gui.Selection.clearSelection()
    settle(0.5)
    t0 = time.time()
    check("s7_red_par_button", click_constraint("parallel"))
    n_red_before = len(sk.Constraints)
    click_at(App.Vector(15, -158.5, 0))
    click_at(App.Vector(15, -148.5, 0))
    check("s7_red_not_added",
          poll(lambda: "redundant" in (prompt_text() or "").lower(),
               timeout=5.0), "prompt=%r" % (prompt_text(),))
    check("s7_red_count_unchanged",
          len(sk.Constraints) == n_red_before,
          "n=%d vs %d" % (len(sk.Constraints), n_red_before))
    check("s7_red_solve", sk.solve() == 0)
    check("s7_red_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))
    esc_tool()
    check("s7_red_disarmed", mgr._constraint is None)
    S.set_snap(True)

    App.Console.PrintMessage(
        "VERIFY_S7_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S7_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
        check("s7_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
