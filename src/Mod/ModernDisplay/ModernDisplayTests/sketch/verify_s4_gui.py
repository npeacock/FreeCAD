# verify_s4_gui.py — Modern Display sketch S4 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s4-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s4_gui.py
# Modelled on verify_s3_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S4 DoD (plan §S4): Center-Diameter circle (diameter semantics on
# the second click), 2-point / 2-tangent / 3-point circles, 3-point /
# center-point / tangent arcs as dedicated tools; live chord readout
# + apex snap; the S0 arcs complete at recording speed (arc <=7 s);
# apex snap to an existing point works; the 2-tangent circle solves
# from two picked lines.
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s4_gui.results"), "w")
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


def ends_match(ends, want, tol=0.5):
    """Set-of-endpoints match with a tolerance (S4 fix: click-derived
    positions quantize by ~0.1 mm, so exact rounded-set equality is a
    gate bug, not a product bug — per the S3 tolerance lesson)."""
    ends = list(ends)
    want = list(want)
    if len(ends) != len(want):
        return False
    used = [False] * len(want)
    for (ex, ey) in ends:
        hit = False
        for i, (wx, wy) in enumerate(want):
            if not used[i] and abs(ex - wx) <= tol and abs(ey - wy) <= tol:
                used[i] = True
                hit = True
                break
        if not hit:
            return False
    return True


def settle(s=0.5):
    Gui.updateGui()
    time.sleep(s)
    Gui.updateGui()


def finish():
    if _finished[0]:
        return
    _finished[0] = True
    App.Console.PrintMessage(
        "VERIFY_S4_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S4_GUI_RESULT PASS=%d FAIL=%d %s\n"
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


def set_camera(height=150.0):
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


def dblclick_at(v3d):
    QTest.mouseDClick(gl_widget(), QtCore.Qt.LeftButton,
                      QtCore.Qt.NoModifier, to_gl_local(v3d))
    settle(0.5)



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


def drag_to(points):
    """Press at points[0], move through the rest, release at the end."""
    gl = gl_widget()
    QTest.mousePress(gl, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
                     to_gl_local(points[0]))
    settle(0.2)
    for p in points[1:]:
        send_mouse_move(gl, to_gl_local(p),
                        QtCore.Qt.LeftButton)
        settle(0.15)
    QTest.mouseRelease(gl, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
                       to_gl_local(points[-1]))
    settle(0.5)


def esc_tool():
    QTest.keyClick(gl_widget(), QtCore.Qt.Key_Escape)
    settle(0.5)


def dim_box():
    import ModernDisplaySketch as S
    mgr = S.dimension_manager()
    try:
        box = mgr._box if mgr is not None else None
        if box is not None:
            box.objectName()
            return box
    except Exception:
        pass
    return None


def box_visible():
    box = dim_box()
    try:
        return box is not None and box.isVisible()
    except Exception:
        return False


def parse_mm(text):
    if text is None:
        return None
    try:
        return float(str(text).replace("mm", "").replace("deg", "").strip())
    except Exception:
        return None


def box_field_text(key):
    box = dim_box()
    try:
        _lab, edit = box._fields[key]
        return edit.text()
    except Exception:
        return None


def box_field_edit(key):
    box = dim_box()
    try:
        _lab, edit = box._fields[key]
        return edit
    except Exception:
        return None


def type_into_field(key, text):
    edit = box_field_edit(key)
    if edit is None:
        return False
    edit.setFocus()
    edit.selectAll()
    QTest.keyClicks(edit, text)
    settle(0.2)
    return True


def press_enter_on_field(key):
    edit = box_field_edit(key)
    if edit is None:
        return False
    QTest.keyClick(edit, QtCore.Qt.Key_Return)
    settle(0.5)
    return True


def line_length(sk, geo_id):
    g = sk.Geometry[geo_id]
    return (g.EndPoint.sub(g.StartPoint)).Length


def count_constraints(sk, ctype):
    return sum(1 for c in sk.Constraints if c.Type == ctype)


def has_origin_coincident(sk, geo_id):
    """True when geo_id has a Coincident to the origin point (-1, 1)."""
    for c in sk.Constraints:
        if c.Type != "Coincident":
            continue
        if (c.First == geo_id and c.Second == -1 and c.SecondPos == 1):
            return True
        if (c.Second == geo_id and c.First == -1 and c.FirstPos == 1):
            return True
    return False


def pt_near(sk, geo_id, x, y, tol=0.5):
    """Point position within tol of (x, y); False (not a crash) when
    the geometry does not exist."""
    try:
        p = sk.getPoint(geo_id, 1)
        return abs(p.x - x) < tol and abs(p.y - y) < tol
    except Exception:
        return False


def radio(name):
    for rb in mw().findChildren(QtWidgets.QRadioButton):
        if rb.objectName() == name:
            return rb
    return None


def click_radio(name):
    rb = radio(name)
    if rb is None:
        return False
    QTest.mouseClick(rb, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
                     QtCore.QPoint(rb.width() // 2, rb.height() // 2))
    settle(0.5)
    return True


def circles(sk):
    return [i for i, g in enumerate(sk.Geometry)
            if g.TypeId == "Part::GeomCircle"]


def arcs(sk):
    return [i for i, g in enumerate(sk.Geometry)
            if g.TypeId == "Part::GeomArcOfCircle"]


def lines(sk):
    return [i for i, g in enumerate(sk.Geometry)
            if g.TypeId == "Part::GeomLineSegment"]


def datum_value(sk, idx):
    try:
        return float(str(sk.getDatum(idx)).split()[0])
    except Exception:
        return None


def main():
    import ModernDisplayGuided as G
    import ModernDisplaySketch as S

    Gui.activateWorkbench("ModernDisplayWorkbench")
    settle(1.0)
    doc = G.ensure_document()
    body = G.ensure_body(doc)
    doc.recompute()
    settle(0.5)

    # --- (0) commands + manager -------------------------------------------
    for cmd in ("Modern_Circle", "Modern_Arc"):
        check("s4_command_%s" % cmd,
              Gui.Command.get(cmd) is not None)
    mgr = S.dimension_manager()
    check("s4_manager_started", mgr is not None
          and mgr._timer.isActive())

    # --- (1) sketch in edit, camera fixed ----------------------------------
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(150.0)
    check("s4_session_started",
          poll(lambda: mgr._session_sketch == sk.Name, timeout=5.0))

    # --- (2) Circle Center-Diameter: live Diameter + typed Diameter --------
    t_cd = time.time()
    Gui.runCommand("Modern_Circle")
    settle(0.8)
    check("s4_cd_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Circle", timeout=5.0))
    check("s4_cd_variant_default",
          mgr._create.get("variant") == "center-diameter")
    click_at(App.Vector(1, 1, 0))
    move_to(App.Vector(30, 0, 0))
    check("s4_cd_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s4_cd_live_diameter",
          poll(lambda: (
              parse_mm(box_field_text("diameter")) is not None
              and abs(parse_mm(box_field_text("diameter")) - 60.0) < 0.5
              and parse_mm(box_field_text("radius")) is not None
              and abs(parse_mm(box_field_text("radius")) - 30.0) < 0.5),
              timeout=5.0),
          "D=%r R=%r" % (box_field_text("diameter"),
                         box_field_text("radius")))
    check("s4_cd_type_d", type_into_field("diameter", "50.8"))
    press_enter_on_field("diameter")
    check("s4_cd_placed",
          poll(lambda: len(circles(sk)) == 1, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    g0 = sk.Geometry[circles(sk)[0]]
    check("s4_cd_radius",
          abs(g0.Radius - 25.4) < 0.01, "R=%r" % (g0.Radius,))
    check("s4_cd_center_origin",
          abs(g0.Center.x) < 0.01 and abs(g0.Center.y) < 0.01,
          "c=%r" % (g0.Center,))
    check("s4_cd_diameter_dim",
          count_constraints(sk, "Diameter") == 1)
    try:
        didx = [i for i, c in enumerate(sk.Constraints)
                if c.Type == "Diameter"][0]
    except Exception:
        didx = None
    check("s4_cd_diameter_value",
          didx is not None and datum_value(sk, didx) is not None
          and abs(datum_value(sk, didx) - 50.8) < 0.01,
          "didx=%r" % (didx,))
    check("s4_cd_solve", sk.solve() == 0)
    t_cd_s = time.time() - t_cd
    check("s4_cd_time_le_7s", t_cd_s <= 7.0, "%.2fs" % t_cd_s)
    check("s4_cd_tool_stays_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Circle")
    esc_tool()
    check("s4_cd_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (3) Circle Center-Diameter: click place, unconstrained ------------
    Gui.runCommand("Modern_Circle")
    settle(0.8)
    click_at(App.Vector(-60, 40, 0))
    click_at(App.Vector(-30, 40, 0))
    check("s4_cd2_placed",
          poll(lambda: len(circles(sk)) == 2, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    g1 = sk.Geometry[circles(sk)[1]]
    check("s4_cd2_radius", abs(g1.Radius - 30.0) < 0.5,
          "R=%r" % (g1.Radius,))
    check("s4_cd2_no_dim", count_constraints(sk, "Diameter") == 1,
          "D=%d" % count_constraints(sk, "Diameter"))
    esc_tool()
    check("s4_cd2_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (4) Circle 2-point: clicks + typed Diameter ------------------------
    Gui.runCommand("Modern_Circle")
    settle(0.8)
    check("s4_c2_radio", click_radio("ModernCircleVariant_2-point"))
    check("s4_c2_variant",
          poll(lambda: mgr._create.get("variant") == "2-point",
               timeout=5.0))
    click_at(App.Vector(10, 10, 0))
    move_to(App.Vector(70, 10, 0))
    check("s4_c2_live_diameter",
          poll(lambda: (
              parse_mm(box_field_text("diameter")) is not None
              and abs(parse_mm(box_field_text("diameter")) - 60.0)
              < 0.5), timeout=5.0),
          "D=%r" % (box_field_text("diameter"),))
    click_at(App.Vector(70, 10, 0))
    check("s4_c2_placed",
          poll(lambda: len(circles(sk)) == 3, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    g2 = sk.Geometry[circles(sk)[2]]
    check("s4_c2_center", abs(g2.Center.x - 40.0) < 0.5
          and abs(g2.Center.y - 10.0) < 0.5, "c=%r" % (g2.Center,))
    check("s4_c2_radius", abs(g2.Radius - 30.0) < 0.5,
          "R=%r" % (g2.Radius,))
    # Typed diameter: first point (10,40), type 50.8 -> second at 60.8.
    click_at(App.Vector(10, 40, 0))
    move_to(App.Vector(70, 40, 0))
    check("s4_c2_type_d", type_into_field("diameter", "50.8"))
    press_enter_on_field("diameter")
    check("s4_c2_typed_placed",
          poll(lambda: len(circles(sk)) == 4, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    g3 = sk.Geometry[circles(sk)[3]]
    check("s4_c2_typed_radius", abs(g3.Radius - 25.4) < 0.01,
          "R=%r" % (g3.Radius,))
    check("s4_c2_typed_center", abs(g3.Center.x - 35.4) < 0.5
          and abs(g3.Center.y - 40.0) < 0.5, "c=%r" % (g3.Center,))
    check("s4_c2_typed_dim", count_constraints(sk, "Diameter") == 2,
          "D=%d" % count_constraints(sk, "Diameter"))
    esc_tool()
    check("s4_c2_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (5) Circle 3-point: circumcircle -----------------------------------
    # R-5: snap off -- at the coarser 1080p-fit zoom the pixel
    # snap radius reaches further in mm and pulls these exact
    # placements onto grid/point candidates (measured).
    S.set_snap(False)
    t_c3 = time.time()
    Gui.runCommand("Modern_Circle")
    settle(0.8)
    check("s4_c3_radio", click_radio("ModernCircleVariant_3-point"))
    check("s4_c3_variant",
          poll(lambda: mgr._create.get("variant") == "3-point",
               timeout=5.0))
    click_at(App.Vector(0, 0, 0))
    click_at(App.Vector(48, 0, 0))
    move_to(App.Vector(0, 64, 0))
    check("s4_c3_live_fields",
          poll(lambda: (
              parse_mm(box_field_text("diameter")) is not None
              and abs(parse_mm(box_field_text("diameter")) - 80.0)
              < 0.5), timeout=5.0),
          "D=%r" % (box_field_text("diameter"),))
    click_at(App.Vector(0, 64, 0))
    check("s4_c3_placed",
          poll(lambda: len(circles(sk)) == 5, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    g4 = sk.Geometry[circles(sk)[4]]
    check("s4_c3_center", abs(g4.Center.x - 24.0) < 0.5
          and abs(g4.Center.y - 32.0) < 0.5, "c=%r" % (g4.Center,))
    check("s4_c3_radius", abs(g4.Radius - 40.0) < 0.5,
          "R=%r" % (g4.Radius,))
    check("s4_c3_solve", sk.solve() == 0)
    t_c3_s = time.time() - t_c3
    check("s4_c3_time_le_7s", t_c3_s <= 7.0, "%.2fs" % t_c3_s)
    esc_tool()
    check("s4_c3_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    S.set_snap(True)
    # --- (6) Two lines, then Circle 2-tangent -------------------------------
    # Line 1: (0,0)-(60,0). Line 2: (0,0)-(0,60). Both via Modern_Line.
    Gui.runCommand("Modern_Line")
    settle(0.8)
    click_at(App.Vector(1, 1, 0))
    click_at(App.Vector(60, 1, 0))
    esc_tool()
    settle(0.5)
    Gui.runCommand("Modern_Line")
    settle(0.8)
    click_at(App.Vector(1, 1, 0))
    click_at(App.Vector(1, 60, 0))
    esc_tool()
    settle(0.5)
    check("s4_tan_lines", len(lines(sk)) == 2,
          "lines=%d" % len(lines(sk)))
    t_tan = time.time()
    Gui.runCommand("Modern_Circle")
    settle(0.8)
    check("s4_tan_radio", click_radio("ModernCircleVariant_2-tangent"))
    check("s4_tan_variant",
          poll(lambda: mgr._create.get("variant") == "2-tangent",
               timeout=5.0))
    n_tan_before = count_constraints(sk, "Tangent")
    click_at(App.Vector(50, 0.5, 0))
    check("s4_tan_line1_picked",
          poll(lambda: len(mgr._create.get("lines") or []) == 1,
               timeout=5.0))
    click_at(App.Vector(0.5, 50, 0))
    check("s4_tan_line2_picked",
          poll(lambda: len(mgr._create.get("lines") or []) == 2,
               timeout=5.0))
    move_to(App.Vector(30, 25, 0))
    check("s4_tan_live_radius",
          poll(lambda: (
              parse_mm(box_field_text("radius")) is not None
              and abs(parse_mm(box_field_text("radius")) - 27.5)
              < 0.5), timeout=5.0),
          "R=%r" % (box_field_text("radius"),))
    click_at(App.Vector(30, 25, 0))
    check("s4_tan_placed",
          poll(lambda: len(circles(sk)) == 6, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    g5 = sk.Geometry[circles(sk)[5]]
    check("s4_tan_center", abs(g5.Center.x - 27.5) < 0.5
          and abs(g5.Center.y - 27.5) < 0.5, "c=%r" % (g5.Center,))
    check("s4_tan_radius", abs(g5.Radius - 27.5) < 0.5,
          "R=%r" % (g5.Radius,))
    check("s4_tan_constraints",
          count_constraints(sk, "Tangent") == n_tan_before + 2,
          "T=%d" % count_constraints(sk, "Tangent"))
    check("s4_tan_solve", sk.solve() == 0)
    t_tan_s = time.time() - t_tan
    check("s4_tan_time_le_7s", t_tan_s <= 7.0, "%.2fs" % t_tan_s)
    # Typed radius 10, cursor near the (10,10) candidate.
    click_at(App.Vector(50, 0.5, 0))
    check("s4_tan2_line1",
          poll(lambda: len(mgr._create.get("lines") or []) == 1,
               timeout=5.0))
    click_at(App.Vector(0.5, 50, 0))
    check("s4_tan2_line2",
          poll(lambda: len(mgr._create.get("lines") or []) == 2,
               timeout=5.0))
    move_to(App.Vector(12, 9, 0))
    check("s4_tan2_type_r", type_into_field("radius", "10"))
    press_enter_on_field("radius")
    check("s4_tan2_placed",
          poll(lambda: len(circles(sk)) == 7, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    g6 = sk.Geometry[circles(sk)[6]]
    check("s4_tan2_center", abs(g6.Center.x - 10.0) < 0.5
          and abs(g6.Center.y - 10.0) < 0.5, "c=%r" % (g6.Center,))
    check("s4_tan2_radius", abs(g6.Radius - 10.0) < 0.01,
          "R=%r" % (g6.Radius,))
    esc_tool()
    check("s4_tan_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (7) Arc 3-point, K03 values -----------------------------------------
    t_a3 = time.time()
    Gui.runCommand("Modern_Arc")
    settle(0.8)
    check("s4_a3_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Arc", timeout=5.0))
    check("s4_a3_variant_default",
          mgr._create.get("variant") == "3-point")
    # Snap off for this episode: 50.8 sits within grid-snap
    # tolerance of the 50 grid point at this zoom, so with snap
    # on the endpoints land on (50, 50)/(50, 0) by design (S8)
    # and the exact-endpoint checks measure snap, not the arc.
    S.set_snap(False)
    click_at(App.Vector(50.8, 50.8, 0))
    click_at(App.Vector(50.8, 0, 0))
    move_to(App.Vector(76.2, 25.4, 0))
    check("s4_a3_live_chord",
          poll(lambda: (
              parse_mm(box_field_text("chord")) is not None
              and abs(parse_mm(box_field_text("chord")) - 50.8)
              < 0.5), timeout=5.0),
          "chord=%r" % (box_field_text("chord"),))
    check("s4_a3_live_radius",
          poll(lambda: (
              parse_mm(box_field_text("radius")) is not None
              and abs(parse_mm(box_field_text("radius")) - 25.4)
              < 0.5), timeout=5.0),
          "R=%r" % (box_field_text("radius"),))
    click_at(App.Vector(76.2, 25.4, 0))
    check("s4_a3_placed",
          poll(lambda: len(arcs(sk)) == 1, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    a0 = sk.Geometry[arcs(sk)[0]]
    check("s4_a3_radius", abs(a0.Radius - 25.4) < 0.5,
          "R=%r" % (a0.Radius,))
    ends = {(round(a0.StartPoint.x, 1), round(a0.StartPoint.y, 1)),
            (round(a0.EndPoint.x, 1), round(a0.EndPoint.y, 1))}
    check("s4_a3_endpoints",
          ends_match(ends, {(50.8, 50.8), (50.8, 0.0)}), "%r" % (ends,))
    check("s4_a3_solve", sk.solve() == 0)
    t_a3_s = time.time() - t_a3
    check("s4_a3_time_le_7s", t_a3_s <= 7.0, "%.2fs" % t_a3_s)
    check("s4_a3_tool_stays_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Arc")
    esc_tool()
    check("s4_a3_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))
    S.set_snap(True)

    # --- (8) Arc 3-point apex snap -------------------------------------------
    # A point at (76.2,-25.4); the arc's apex click lands on it.
    Gui.runCommand("Modern_Point")
    settle(0.8)
    click_at(App.Vector(76.2, -25.4, 0))
    esc_tool()
    settle(0.5)
    n_poo_before = count_constraints(sk, "PointOnObject")
    Gui.runCommand("Modern_Arc")
    settle(0.8)
    click_at(App.Vector(50.8, -50.8, 0))
    click_at(App.Vector(50.8, 0, 0))
    click_at(App.Vector(76.2, -25.4, 0))
    check("s4_snap_placed",
          poll(lambda: len(arcs(sk)) == 2, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    check("s4_snap_poo",
          count_constraints(sk, "PointOnObject")
          == n_poo_before + 1,
          "PoO=%d" % count_constraints(sk, "PointOnObject"))
    a1 = sk.Geometry[arcs(sk)[1]]
    check("s4_snap_radius", abs(a1.Radius - 25.4) < 0.5,
          "R=%r" % (a1.Radius,))
    check("s4_snap_solve", sk.solve() == 0)
    esc_tool()
    check("s4_snap_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (9) Arc center-point: click CCW + typed angle ------------------------
    Gui.runCommand("Modern_Arc")
    settle(0.8)
    check("s4_ac_radio",
          click_radio("ModernArcVariant_center-point"))
    check("s4_ac_variant",
          poll(lambda: mgr._create.get("variant") == "center-point",
               timeout=5.0))
    click_at(App.Vector(0, -60, 0))
    click_at(App.Vector(30, -60, 0))
    move_to(App.Vector(0, -30, 0))
    check("s4_ac_live_radius",
          poll(lambda: (
              parse_mm(box_field_text("radius")) is not None
              and abs(parse_mm(box_field_text("radius")) - 30.0)
              < 0.5), timeout=5.0),
          "R=%r" % (box_field_text("radius"),))
    click_at(App.Vector(0, -30, 0))
    check("s4_ac_placed",
          poll(lambda: len(arcs(sk)) == 3, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    a2 = sk.Geometry[arcs(sk)[2]]
    check("s4_ac_radius", abs(a2.Radius - 30.0) < 0.5,
          "R=%r" % (a2.Radius,))
    ends = {(round(a2.StartPoint.x, 1), round(a2.StartPoint.y, 1)),
            (round(a2.EndPoint.x, 1), round(a2.EndPoint.y, 1))}
    check("s4_ac_endpoints",
          ends_match(ends, {(30.0, -60.0), (0.0, -30.0)}), "%r" % (ends,))
    # Typed angle 90: center (60,-60), start (90,-60) -> end (60,-30).
    click_at(App.Vector(60, -60, 0))
    click_at(App.Vector(90, -60, 0))
    check("s4_ac2_type_a", type_into_field("angle", "90"))
    press_enter_on_field("angle")
    check("s4_ac2_placed",
          poll(lambda: len(arcs(sk)) == 4, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    a3 = sk.Geometry[arcs(sk)[3]]
    ends = {(round(a3.StartPoint.x, 1), round(a3.StartPoint.y, 1)),
            (round(a3.EndPoint.x, 1), round(a3.EndPoint.y, 1))}
    check("s4_ac2_endpoints",
          ends_match(ends, {(90.0, -60.0), (60.0, -30.0)}), "%r" % (ends,))
    check("s4_ac2_solve", sk.solve() == 0)
    esc_tool()
    check("s4_ac_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (10) Arc center-point: CW sweep follows the drag ---------------------
    # S4 fix: the default Arc variant is 3-point — the center-point
    # radio must be selected (as ep9 does), or these clicks place a
    # 3-point arc (270 deg span through the three points).
    Gui.runCommand("Modern_Arc")
    settle(0.8)
    click_radio("ModernArcVariant_center-point")
    settle(0.3)
    click_at(App.Vector(-45, -45, 0))
    click_at(App.Vector(-20, -45, 0))
    move_to(App.Vector(-32, -58, 0))
    move_to(App.Vector(-45, -70, 0))
    click_at(App.Vector(-45, -70, 0))
    check("s4_accw_placed",
          poll(lambda: len(arcs(sk)) == 5, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    a4 = sk.Geometry[arcs(sk)[4]]
    ends = {(round(a4.StartPoint.x, 1), round(a4.StartPoint.y, 1)),
            (round(a4.EndPoint.x, 1), round(a4.EndPoint.y, 1))}
    check("s4_accw_endpoints",
          ends_match(ends, {(-20.0, -45.0), (-45.0, -70.0)}),
          "%r" % (ends,))
    # CW 90 deg, not the CCW 270: the arc's angular span is ~90 deg.
    try:
        span = abs(a4.LastParameter - a4.FirstParameter)
    except Exception:
        span = None
    check("s4_accw_span_90", span is not None
          and abs(math.degrees(span) - 90.0) < 2.0,
          "span=%r" % (span,))
    check("s4_accw_solve", sk.solve() == 0)
    esc_tool()
    check("s4_accw_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (11) Arc tangent: pick a line endpoint, then the end -----------------
    # A line from (-70,-60) to (-20,-60) via Modern_Line.
    Gui.runCommand("Modern_Line")
    settle(0.8)
    click_at(App.Vector(-70, -60, 0))
    click_at(App.Vector(-20, -60, 0))
    esc_tool()
    settle(0.5)
    n_tan_before = count_constraints(sk, "Tangent")
    Gui.runCommand("Modern_Arc")
    settle(0.8)
    check("s4_at_radio", click_radio("ModernArcVariant_tangent"))
    check("s4_at_variant",
          poll(lambda: mgr._create.get("variant") == "tangent",
               timeout=5.0))
    click_at(App.Vector(-20, -60, 0))
    check("s4_at_picked",
          poll(lambda: mgr._create.get("tangent_pick") is not None,
               timeout=5.0))
    check("s4_at_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    click_at(App.Vector(-10, -30, 0))
    check("s4_at_placed",
          poll(lambda: len(arcs(sk)) == 6, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    a5 = sk.Geometry[arcs(sk)[5]]
    check("s4_at_start", abs(a5.StartPoint.x - (-20.0)) < 0.5
          and abs(a5.StartPoint.y - (-60.0)) < 0.5,
          "s=%r" % (a5.StartPoint,))
    check("s4_at_end", abs(a5.EndPoint.x - (-10.0)) < 0.5
          and abs(a5.EndPoint.y - (-30.0)) < 0.5,
          "e=%r" % (a5.EndPoint,))
    check("s4_at_tangent",
          count_constraints(sk, "Tangent") == n_tan_before + 1,
          "T=%d" % count_constraints(sk, "Tangent"))
    check("s4_at_solve", sk.solve() == 0)
    esc_tool()
    check("s4_at_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (12) variant switch resets partial state ------------------------------
    Gui.runCommand("Modern_Circle")
    settle(0.8)
    click_at(App.Vector(5, 5, 0))
    check("s4_reset_partial",
          len(mgr._create.get("pts") or []) == 1)
    check("s4_reset_radio", click_radio("ModernCircleVariant_2-point"))
    check("s4_reset_pts",
          poll(lambda: len(mgr._create.get("pts") or []) == 0,
               timeout=5.0))
    esc_tool()
    check("s4_reset_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    finish()


if __name__ == "__main__" or True:
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - report, quit cleanly
        try:
            check("s4_gate_exception", False, repr(exc))
        except Exception:
            pass
        App.Console.PrintMessage(
            "VERIFY_S4_GUI_ERROR %s\n" % (exc,))
        _RESULTS.write("VERIFY_S4_GUI_ERROR %s\n" % (exc,))
        finish()
