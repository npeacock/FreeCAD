# verify_s8_gui.py — Modern Display sketch S8 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s8-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s8_gui.py
# Modelled on verify_s7_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S8 DoD (plan §S8): I1 rectangle auto H/V; I2 hover-suggest + snap
# legend; I3 tangent line + escape hatch; I4 glyph click + Delete;
# I5 constraint buttons grey out per selection; every snap target
# (endpoint / midpoint / centre / intersection / tangent /
# perpendicular / on-curve / grid) inferred while drawing. Camera
# height 400: episodes are laid out in zones y 55..150 around the
# origin; the snap tolerance at this zoom is ~3.7 mm, so clicks aim
# ~0.5 mm off their target.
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s8_gui.results"), "w")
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
        "VERIFY_S8_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S8_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
    check("s8_manager_started", m is not None and m._timer.isActive())
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(400.0)
    check("s8_session_started",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))

    # --- (1) snap legend + S8b mounting point untouched --------------------
    check("s8_palette_present",
          poll(lambda: palette() is not None, timeout=5.0))
    pal = palette()
    check("s8_legend_present", getattr(pal, "snap_legend", None) is not None)
    legend = pal.snap_legend.text() if pal.snap_legend is not None else ""
    check("s8_legend_words",
          all(w in legend for w in ("lock", "triangle", "circle",
                                    "cross", "square")),
          "legend=%r" % legend)
    check("s8_legend_visible", pal.snap_legend.isVisible())
    # R-1 stale-check fix: S8b populated the assumption mount, so
    # the S8-era "mount empty" expectation is retired; pin that the
    # mount exists and carries the log UI.
    check("s8_assumption_mount_populated",
          pal.assumption_group.layout().count() > 0)
    check("s8_snap_on_by_default", S.snap_checkbox_state())

    # --- (2) base geometry (direct adds; indices are the episodes') -------
    # L0 geo 0: (0,100)-(60,100); L1 geo 1: (0,60)-(60,60);
    # L2 geo 2: (100,60)-(150,100); L3 geo 3: (105,100)-(145,55);
    # C0 geo 4: centre (90,100) r10; C1 geo 5: centre (150,100) r5.
    # L2 x L3 cross at (123.70, 78.96) — neither line's midpoint
    # (L2 mid (125,80), L3 mid (125,77.5)), so the intersection snap
    # is the nearest tier-1 candidate there.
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
    check("s8_base_placed", len(sk.Geometry) == 6,
          "n=%d" % len(sk.Geometry))

    # --- (3) I5 grey-out: buttons follow the selection ---------------------
    def grey(key):
        try:
            return pal._constraint_buttons[key].isEnabled()
        except Exception:
            return None

    def select(subs):
        Gui.Selection.clearSelection()
        settle(0.3)
        for sub in subs:
            Gui.Selection.addSelection(sk, sub)
        settle(0.6)
        try:
            pal._refresh(sk)
        except Exception:
            pass
        settle(0.3)

    select([])
    check("s8_grey_empty_all_on",
          all(grey(k) for k in ("horver", "coincident", "parallel",
                                "perpendicular", "tangent", "symmetric",
                                "midpoint", "concentric", "colinear",
                                "fixed", "equal"))
          and grey("curvature") is False,
          "grey=%s" % {k: grey(k) for k in pal._constraint_buttons})
    select(["Edge1"])
    check("s8_grey_one_line",
          grey("horver") and grey("fixed")
          and not grey("parallel") and not grey("coincident")
          and not grey("midpoint"),
          "grey=%s" % {k: grey(k) for k in pal._constraint_buttons})
    select(["Vertex1", "Vertex2"])
    check("s8_grey_two_points",
          grey("coincident") and not grey("parallel")
          and not grey("horver"),
          "grey=%s" % {k: grey(k) for k in pal._constraint_buttons})
    select(["Edge1", "Edge2"])
    check("s8_grey_two_lines",
          grey("parallel") and grey("perpendicular")
          and not grey("coincident") and not grey("concentric"),
          "grey=%s" % {k: grey(k) for k in pal._constraint_buttons})
    select(["Edge5", "Edge6"])
    check("s8_grey_two_circles",
          grey("concentric") and not grey("parallel")
          and not grey("horver"),
          "grey=%s" % {k: grey(k) for k in pal._constraint_buttons})
    select([])

    # --- (4) I1 rectangle auto H/V (grid snap: corners are grid points) ---
    t0 = time.time()
    h_before = count_constraints(sk, "Horizontal")
    v_before = count_constraints(sk, "Vertical")
    n_geo_before = len(sk.Geometry)
    run_rectangle(App.Vector(0, 150, 0), App.Vector(40, 120, 0))
    check("s8_rect_placed",
          poll(lambda: len(sk.Geometry) == n_geo_before + 4, timeout=5.0),
          "n=%d" % len(sk.Geometry))
    check("s8_rect_hv",
          count_constraints(sk, "Horizontal") == h_before + 2
          and count_constraints(sk, "Vertical") == v_before + 2,
          "H=%d V=%d" % (count_constraints(sk, "Horizontal"),
                         count_constraints(sk, "Vertical")))
    rect_geos = sk.Geometry[n_geo_before:n_geo_before + 4]
    corners = set()
    for g in rect_geos:
        corners.add((round(g.StartPoint.x, 1), round(g.StartPoint.y, 1)))
        corners.add((round(g.EndPoint.x, 1), round(g.EndPoint.y, 1)))
    check("s8_rect_corners",
          corners == {(0.0, 150.0), (40.0, 150.0),
                      (0.0, 120.0), (40.0, 120.0)},
          "corners=%r" % (corners,))
    check("s8_rect_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))

    # --- (5) snap episodes: one Line each, end near the target -------------
    def line_episode(name, p1, p2, check_fn, time_bar=7.0):
        t0 = time.time()
        n_geo = len(sk.Geometry)
        run_line(p1, p2)
        ok_geo = poll(lambda: len(sk.Geometry) == n_geo + 1, timeout=5.0)
        check("s8_%s_placed" % name, ok_geo, "n=%d" % len(sk.Geometry))
        if not ok_geo:
            check("s8_%s_result" % name, False, "no geometry")
            return
        new_geo = len(sk.Geometry) - 1
        check("s8_%s_result" % name, check_fn(new_geo),
              "geo=%d end=%s cons=%d" % (
                  new_geo, sk.getPoint(new_geo, 2),
                  len(sk.Constraints)))
        check("s8_%s_time_le_7s" % name, time.time() - t0 <= time_bar,
              "%.2fs" % (time.time() - t0))

    # endpoint: end onto L0 start (0,100).
    c0 = count_constraints(sk, "Coincident")
    line_episode(
        "snap_endpoint", App.Vector(60, 130, 0), App.Vector(0.5, 100.5, 0),
        lambda g: pt_near(sk.getPoint(g, 2), App.Vector(0, 100, 0))
        and count_constraints(sk, "Coincident") == c0 + 1)
    # midpoint: end onto L0 midpoint (30,100).
    s0 = count_constraints(sk, "Symmetric")
    line_episode(
        "snap_midpoint", App.Vector(70, 130, 0), App.Vector(30.5, 100.5, 0),
        lambda g: pt_near(sk.getPoint(g, 2), App.Vector(30, 100, 0))
        and count_constraints(sk, "Symmetric") == s0 + 1)
    # centre: end onto C0 centre (90,100). Start (80,140) — NOT the
    # midpoint episode's start (70,130): a second line starting on
    # the first line's endpoint would snap to it and infer a second
    # Coincident at the start, breaking the exact count.
    c0 = count_constraints(sk, "Coincident")
    line_episode(
        "snap_center", App.Vector(80, 140, 0), App.Vector(90.5, 100.5, 0),
        lambda g: pt_near(sk.getPoint(g, 2), App.Vector(90, 100, 0))
        and count_constraints(sk, "Coincident") == c0 + 1)
    # on-curve: end onto C0 rim at 45 degrees.
    p0 = count_constraints(sk, "PointOnObject")
    line_episode(
        "snap_oncurve", App.Vector(110, 130, 0), App.Vector(97.5, 107.5, 0),
        lambda g: abs((sk.getPoint(g, 2).sub(
            App.Vector(90, 100, 0))).Length - 10.0) < 0.5
        and count_constraints(sk, "PointOnObject") == p0 + 1)
    # intersection: end onto L2 x L3 at (123.70, 78.96).
    p0 = count_constraints(sk, "PointOnObject")
    line_episode(
        "snap_intersection", App.Vector(140, 130, 0),
        App.Vector(124.0, 79.3, 0),
        lambda g: pt_near(sk.getPoint(g, 2),
                          App.Vector(123.70, 78.96, 0))
        and count_constraints(sk, "PointOnObject") == p0 + 2)
    # perpendicular: end onto the foot (20,60) from (20,90).
    p0 = count_constraints(sk, "PointOnObject")
    r0 = count_constraints(sk, "Perpendicular")
    line_episode(
        "snap_perpendicular", App.Vector(20, 90, 0),
        App.Vector(20.5, 60.5, 0),
        lambda g: pt_near(sk.getPoint(g, 2), App.Vector(20, 60, 0))
        and count_constraints(sk, "PointOnObject") == p0 + 1
        and count_constraints(sk, "Perpendicular") == r0 + 1)

    # --- (6) I2 hover-suggest: Line armed, hover L1 midpoint ---------------
    # L1's midpoint (30,60) — NOT L0's (30,100): the midpoint episode's
    # line ends exactly on L0's midpoint, so hovering there snaps to
    # that line's endpoint (correctly — endpoint outranks midpoint).
    Gui.runCommand("Modern_Line")
    settle(0.5)
    move_to(App.Vector(200, 0, 0))
    settle(0.5)
    move_to(App.Vector(30, 60, 0))
    check("s8_hover_midpoint_hint",
          poll(lambda: "midpoint" in create_prompt_text().lower(),
               timeout=5.0), "prompt=%r" % (create_prompt_text(),))
    move_to(App.Vector(200, 0, 0))
    check("s8_hover_hint_clears",
          poll(lambda: "midpoint" not in create_prompt_text().lower(),
               timeout=5.0), "prompt=%r" % (create_prompt_text(),))
    esc_tool()

    # --- (7) I3 tangent line: rim click, then direction --------------------
    # Rim click at the TOP of C0 (90,110): the on-curve episode's line
    # ends at the 45-degree rim point (97.07,107.07), so a click there
    # would snap to that line's endpoint instead of the rim.
    t0 = time.time()
    tan0 = count_constraints(sk, "Tangent")
    n_geo = len(sk.Geometry)
    Gui.runCommand("Modern_Line")
    settle(0.5)
    click_at(App.Vector(90, 110, 0))
    check("s8_tangent_armed",
          poll(lambda: "Tangent line" in create_prompt_text(),
               timeout=5.0), "prompt=%r" % (create_prompt_text(),))
    click_at(App.Vector(130, 150, 0))
    dblclick_at(App.Vector(130, 150, 0))
    check("s8_tangent_placed",
          poll(lambda: len(sk.Geometry) == n_geo + 1, timeout=5.0),
          "n=%d" % len(sk.Geometry))
    if len(sk.Geometry) == n_geo + 1:
        tg = len(sk.Geometry) - 1
        start = sk.getPoint(tg, 1)
        end = sk.getPoint(tg, 2)
        d = (end.sub(start)).Length
        try:
            dist_c = abs((App.Vector(90, 100, 0).sub(start)).cross(
                end.sub(start))).Length / d if d > 0 else 999.0
        except Exception:
            dist_c = 999.0
        check("s8_tangent_start_on_circle",
              abs((start.sub(App.Vector(90, 100, 0))).Length - 10.0) < 0.5,
              "start=%s" % (start,))
        check("s8_tangent_line_tangent",
              abs(dist_c - 10.0) < 0.5,
              "dist=%.3f (tangent = radius 10 from the centre)" % dist_c)
        check("s8_tangent_constraint",
              count_constraints(sk, "Tangent") == tan0 + 1,
              "n=%d" % count_constraints(sk, "Tangent"))
        check("s8_tangent_inferred_action",
              any(a.get("snap_rule") == "snap-tangent"
                  for a in m.inferred_actions()),
              "actions=%r" % (m.inferred_actions()[-1:],))
    check("s8_tangent_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))

    # --- (8) I3 escape hatch: rim click, same spot, then a plain line ------
    # Rim click at the LEFTMOST point of C0 (80,100): the tangent
    # episode's line starts at (83.3,107.4), ~8 mm from the 135-degree
    # rim point, so that spot would snap to the tangent line's endpoint.
    t0 = time.time()
    p0 = count_constraints(sk, "PointOnObject")
    n_geo = len(sk.Geometry)
    Gui.runCommand("Modern_Line")
    settle(0.5)
    click_at(App.Vector(80, 100, 0))
    check("s8_escape_armed",
          poll(lambda: "Tangent line" in create_prompt_text(),
               timeout=5.0), "prompt=%r" % (create_prompt_text(),))
    time.sleep(0.5)
    click_at(App.Vector(80, 100, 0))
    click_at(App.Vector(60, 140, 0))
    dblclick_at(App.Vector(60, 140, 0))
    check("s8_escape_placed",
          poll(lambda: len(sk.Geometry) == n_geo + 1, timeout=5.0),
          "n=%d" % len(sk.Geometry))
    if len(sk.Geometry) == n_geo + 1:
        eg = len(sk.Geometry) - 1
        check("s8_escape_start_on_rim",
              pt_near(sk.getPoint(eg, 1), App.Vector(80, 100, 0)),
              "start=%s" % (sk.getPoint(eg, 1),))
        check("s8_escape_point_on_object",
              count_constraints(sk, "PointOnObject") == p0 + 1,
              "n=%d" % count_constraints(sk, "PointOnObject"))
    check("s8_escape_time_le_7s", time.time() - t0 <= 7.0,
          "%.2fs" % (time.time() - t0))

    # --- (9) snap off: the same click does NOT snap -------------------------
    pal.snap_check.click()
    settle(0.5)
    check("s8_snap_off_state", S.snap_checkbox_state() is False)
    s0 = count_constraints(sk, "Symmetric")
    n_geo = len(sk.Geometry)
    run_line(App.Vector(70, 140, 0), App.Vector(31.5, 101.0, 0))
    check("s8_snapoff_placed",
          poll(lambda: len(sk.Geometry) == n_geo + 1, timeout=5.0),
          "n=%d" % len(sk.Geometry))
    if len(sk.Geometry) == n_geo + 1:
        og = len(sk.Geometry) - 1
        check("s8_snapoff_no_snap",
              pt_near(sk.getPoint(og, 2), App.Vector(31.5, 101.0, 0),
                      tol=0.6)
              and not pt_near(sk.getPoint(og, 2), App.Vector(30, 100, 0),
                              tol=0.6),
              "end=%s" % (sk.getPoint(og, 2),))
        check("s8_snapoff_no_inference",
              count_constraints(sk, "Symmetric") == s0,
              "n=%d" % count_constraints(sk, "Symmetric"))
    pal.snap_check.click()
    settle(0.5)
    check("s8_snap_back_on", S.snap_checkbox_state() is True)

    # --- (10) I4 glyph click + Delete ---------------------------------------
    # The Horizontal glyph for the rectangle's bottom edge sits
    # ABOVE the edge, inside the rectangle (probed 2026-12-11 with
    # corrected portrait aim: dy +6..+8, dx 0..+5 selects the
    # Horizontal constraint; the old below-edge scan only worked
    # because the aim itself was offset).
    h_before = count_constraints(sk, "Horizontal")
    hit = None
    last_sel = None
    for dy in (6.0, 8.0, 10.0, 4.0, 12.0, 0.0, -5.0, -8.0,
               -12.0, 16.0, 20.0, -16.0, -20.0):
        for dx in (0.0, 5.0, -5.0, 10.0, -10.0, 20.0, -20.0):
            Gui.Selection.clearSelection()
            settle(0.2)
            click_at(App.Vector(20 + dx, 120 + dy, 0))
            sel = sel_ex()
            last_sel = sel
            # Only a Horizontal glyph counts: the tangent glyph
            # near (40, 104) also selects a Constraint, and
            # deleting it leaves the H count unchanged.
            for _, subs in sel:
                for sub in subs:
                    if str(sub).startswith("Constraint"):
                        try:
                            idx = int(str(sub)[10:]) - 1
                            ctype = sk.Constraints[idx].Type
                        except Exception:
                            ctype = None
                        if ctype == "Horizontal":
                            hit = (dx, dy, sel)
            if hit is not None:
                break
        if hit is not None:
            break
    check("s8_glyph_selected", hit is not None,
          "hit=%r last_sel=%r" % (hit, last_sel))
    if hit is None:
        check("s8_glyph_deleted", False, "no glyph selected")
    else:
        # Focus the canvas first: with focus elsewhere the
        # synthetic Delete never reaches the sketch handler
        # (glyph selected, H count unchanged).
        try:
            gl_widget().window().activateWindow()
        except Exception:
            pass
        gl_widget().setFocus()
        settle(0.3)
        QTest.keyClick(gl_widget(), QtCore.Qt.Key_Delete)
        settle(0.5)
        check("s8_glyph_deleted",
              poll(lambda: count_constraints(sk, "Horizontal")
                   == h_before - 1, timeout=5.0),
              "H=%d vs %d" % (count_constraints(sk, "Horizontal"),
                              h_before))

    App.Console.PrintMessage(
        "VERIFY_S8_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S8_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
        check("s8_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
