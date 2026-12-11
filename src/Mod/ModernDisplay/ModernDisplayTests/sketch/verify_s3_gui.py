# verify_s3_gui.py — Modern Display sketch S3 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s3-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s3_gui.py
# Modelled on verify_s2_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S3 DoD (plan §S3): Line chain click-click with continue, tangent
# arc by click-drag from the chain end, chain ends on double-click /
# Esc; rectangles 2-point / 3-point / Center with auto H/V + origin
# snap; Point; Midpoint Line. Each tool completes at recording
# speed (<=7 s); the rectangle auto-adds its 4 constraints.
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s3_gui.results"), "w")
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
        "VERIFY_S3_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S3_GUI_RESULT PASS=%d FAIL=%d %s\n"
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


def point_pos(sk, geo_id):
    return sk.getPoint(geo_id, 1)


def pt_near(sk, geo_id, x, y, tol=0.5):
    """Point position within tol of (x, y); False (not a crash) when
    the geometry does not exist. Projected click points carry up to
    ~0.15 mm of viewport error, so click-derived positions use the
    0.5 mm tolerance; exact (snapped/typed/computed) positions use
    their own tighter checks."""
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
    for cmd in ("Modern_Line", "Modern_Rectangle", "Modern_Point",
                "Modern_MidpointLine"):
        check("s3_command_%s" % cmd,
              Gui.Command.get(cmd) is not None)
    mgr = S.dimension_manager()
    check("s3_manager_started", mgr is not None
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
    check("s3_session_started",
          poll(lambda: mgr._session_sketch == sk.Name, timeout=5.0))
    check("s3_palette_visible",
          poll(lambda: S.sketch_palette_dock() is not None
               and S.sketch_palette_dock().isVisible(), timeout=5.0))

    # --- (2) Line chain: click-click, continue, double-click ends ---------
    t_line = time.time()
    Gui.runCommand("Modern_Line")
    settle(0.8)
    check("s3_line_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Line", timeout=5.0))
    click_at(App.Vector(10, 10, 0))
    click_at(App.Vector(60, 10, 0))
    check("s3_line_seg1",
          poll(lambda: len(sk.Geometry) == 1, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    click_at(App.Vector(60, 60, 0))
    check("s3_line_seg2",
          poll(lambda: len(sk.Geometry) == 2, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    check("s3_line_box_visible", box_visible())
    check("s3_line_box_title",
          dim_box() is not None and "Line" in dim_box().title_label.text(),
          "%r" % (dim_box().title_label.text()
                  if dim_box() is not None else None,))
    check("s3_line_chain_continues",
          mgr._create is not None
          and mgr._create.get("tool") == "Line"
          and mgr._create.get("current_pt") is not None)
    # Auto H/V: seg1 horizontal, seg2 vertical; one joint Coincident.
    check("s3_line_constraints",
          count_constraints(sk, "Horizontal") == 1
          and count_constraints(sk, "Vertical") == 1
          and count_constraints(sk, "Coincident") == 1,
          "H=%d V=%d C=%d" % (count_constraints(sk, "Horizontal"),
                              count_constraints(sk, "Vertical"),
                              count_constraints(sk, "Coincident")))
    t_line_s = time.time() - t_line
    check("s3_line_time_le_7s", t_line_s <= 7.0, "%.2fs" % t_line_s)
    # Double-click at the chain end ends the chain, keeps geometry.
    dblclick_at(App.Vector(60, 60, 0))
    check("s3_line_dblclick_ends",
          poll(lambda: mgr._create is None, timeout=5.0))
    check("s3_line_kept", len(sk.Geometry) == 2,
          "geo=%d" % len(sk.Geometry))

    # --- (3) Line origin snap + Esc ends -----------------------------------
    Gui.runCommand("Modern_Line")
    settle(0.8)
    click_at(App.Vector(1, 1, 0))
    click_at(App.Vector(50, 1, 0))
    check("s3_line_origin_seg",
          poll(lambda: len(sk.Geometry) == 3, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    g2 = sk.Geometry[2]
    check("s3_line_origin_snapped",
          abs(g2.StartPoint.x) < 0.01 and abs(g2.StartPoint.y) < 0.01,
          "start=%r" % (g2.StartPoint,))
    check("s3_line_origin_coincident", has_origin_coincident(sk, 2))
    # (50,1) is 1.1 deg off horizontal -> axis-snapped to (50,0).
    check("s3_line_axis_snapped",
          abs(g2.EndPoint.x - 50.0) < 0.5
          and abs(g2.EndPoint.y) < 0.05,
          "end=%r" % (g2.EndPoint,))
    esc_tool()
    check("s3_line_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))
    check("s3_line_esc_kept", len(sk.Geometry) == 3,
          "geo=%d" % len(sk.Geometry))

    # --- (4) Tangent arc by click-drag from the chain end ------------------
    t_arc = time.time()
    Gui.runCommand("Modern_Line")
    settle(0.8)
    click_at(App.Vector(100, 10, 0))
    click_at(App.Vector(150, 10, 0))
    check("s3_arc_seg",
          poll(lambda: len(sk.Geometry) == 4, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    # Drag from the chain end (150,10) off the line direction to
    # (180,40). The drag-move interference (S3 probe: the endpoint
    # moves ~35 mm during the drag) must be undone by the restore.
    drag_to([App.Vector(150, 10, 0), App.Vector(160, 18, 0),
             App.Vector(170, 28, 0), App.Vector(180, 40, 0)])
    check("s3_arc_placed",
          poll(lambda: len(sk.Geometry) == 5, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    g3 = sk.Geometry[3]
    check("s3_arc_line_restored",
          abs(g3.EndPoint.x - 150.0) < 0.1
          and abs(g3.EndPoint.y - 10.0) < 0.1,
          "end=%r" % (g3.EndPoint,))
    check("s3_arc_tangent",
          count_constraints(sk, "Tangent") >= 1,
          "T=%d" % count_constraints(sk, "Tangent"))
    g4 = sk.Geometry[4]
    check("s3_arc_is_arc",
          g4.TypeId == "Part::GeomArcOfCircle",
          "%r" % g4.TypeId)
    check("s3_arc_end",
          abs(g4.EndPoint.x - 180.0) < 0.5
          and abs(g4.EndPoint.y - 40.0) < 0.5,
          "end=%r" % (g4.EndPoint,))
    check("s3_arc_chain_continues",
          mgr._create is not None
          and mgr._create.get("tool") == "Line")
    t_arc_s = time.time() - t_arc
    check("s3_arc_time_le_7s", t_arc_s <= 7.0, "%.2fs" % t_arc_s)
    esc_tool()
    check("s3_arc_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))
    check("s3_arc_kept", len(sk.Geometry) == 5,
          "geo=%d" % len(sk.Geometry))

    # --- (5) Rectangle 2-point: origin snap + typed W/H -------------------
    t_rect = time.time()
    Gui.runCommand("Modern_Rectangle")
    settle(0.8)
    check("s3_rect_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Rectangle", timeout=5.0))
    check("s3_rect_variant_default",
          mgr._create.get("variant") == "2-point")
    click_at(App.Vector(1, 1, 0))
    move_to(App.Vector(50, 30, 0))
    check("s3_rect_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s3_rect_live_values",
          poll(lambda: (
              parse_mm(box_field_text("width")) is not None
              and abs(parse_mm(box_field_text("width")) - 50.0) < 0.5
              and parse_mm(box_field_text("height")) is not None
              and abs(parse_mm(box_field_text("height")) - 30.0) < 0.5),
              timeout=5.0),
          "W=%r H=%r" % (box_field_text("width"),
                         box_field_text("height")))
    check("s3_rect_type_w", type_into_field("width", "25.4"))
    check("s3_rect_type_h", type_into_field("height", "30"))
    press_enter_on_field("width")
    check("s3_rect_placed",
          poll(lambda: len(sk.Geometry) == 9, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    r0 = sk.Geometry[5]
    check("s3_rect_origin_corner",
          abs(r0.StartPoint.x) < 0.01 and abs(r0.StartPoint.y) < 0.01,
          "c0=%r" % (r0.StartPoint,))
    check("s3_rect_exact_typed_size",
          abs(line_length(sk, 5) - 25.4) < 0.01
          and abs(line_length(sk, 6) - 30.0) < 0.01,
          "W=%r H=%r" % (line_length(sk, 5), line_length(sk, 6)))
    check("s3_rect_4_constraints",
          count_constraints(sk, "Horizontal") >= 2
          and count_constraints(sk, "Vertical") >= 2
          and count_constraints(sk, "Coincident") >= 4,
          "H=%d V=%d C=%d" % (count_constraints(sk, "Horizontal"),
                              count_constraints(sk, "Vertical"),
                              count_constraints(sk, "Coincident")))
    check("s3_rect_origin_coincident", has_origin_coincident(sk, 5))
    t_rect_s = time.time() - t_rect
    check("s3_rect_time_le_7s", t_rect_s <= 7.0, "%.2fs" % t_rect_s)
    check("s3_rect_tool_stays_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Rectangle")
    esc_tool()
    check("s3_rect_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (6) Rectangle 3-point: rotated, Parallel/Perpendicular -----------
    t_r3 = time.time()
    Gui.runCommand("Modern_Rectangle")
    settle(0.8)
    rb3 = radio("ModernRectVariant_3-point")
    check("s3_rect3_radio_present", rb3 is not None)
    if rb3 is not None:
        QTest.mouseClick(rb3, QtCore.Qt.LeftButton)
        settle(0.5)
    check("s3_rect3_variant",
          mgr._create is not None
          and mgr._create.get("variant") == "3-point")
    click_at(App.Vector(100, 100, 0))
    click_at(App.Vector(150, 120, 0))
    click_at(App.Vector(140, 150, 0))
    check("s3_rect3_placed",
          poll(lambda: len(sk.Geometry) == 13, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    # Width edge (50,20) -> 53.85; height edge -> 31.57.
    check("s3_rect3_sizes",
          abs(line_length(sk, 9) - 53.85) < 0.5
          and abs(line_length(sk, 10) - 31.57) < 0.5,
          "W=%r H=%r" % (line_length(sk, 9), line_length(sk, 10)))
    check("s3_rect3_rotated_constraints",
          count_constraints(sk, "Parallel") >= 2
          and count_constraints(sk, "Perpendicular") >= 1,
          "P=%d Perp=%d" % (count_constraints(sk, "Parallel"),
                            count_constraints(sk, "Perpendicular")))
    t_r3_s = time.time() - t_r3
    check("s3_rect3_time_le_7s", t_r3_s <= 7.0, "%.2fs" % t_r3_s)
    esc_tool()
    check("s3_rect3_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (7) Rectangle Center + center origin snap -------------------------
    t_rc = time.time()
    Gui.runCommand("Modern_Rectangle")
    settle(0.8)
    rbc = radio("ModernRectVariant_center")
    check("s3_rectc_radio_present", rbc is not None)
    if rbc is not None:
        QTest.mouseClick(rbc, QtCore.Qt.LeftButton)
        settle(0.5)
    check("s3_rectc_variant",
          mgr._create is not None
          and mgr._create.get("variant") == "center")
    click_at(App.Vector(200, 200, 0))
    click_at(App.Vector(230, 220, 0))
    check("s3_rectc_placed",
          poll(lambda: len(sk.Geometry) == 18, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    c0 = sk.Geometry[13]
    check("s3_rectc_corners",
          abs(c0.StartPoint.x - 170.0) < 0.5
          and abs(c0.StartPoint.y - 180.0) < 0.5,
          "c0=%r" % (c0.StartPoint,))
    # Geo 17 is the construction centre point (200,200).
    check("s3_rectc_centre_point",
          pt_near(sk, 17, 200.0, 200.0),
          "pt=%r" % (point_pos(sk, 17) if len(sk.Geometry) > 17
                     else None,))
    check("s3_rectc_symmetric",
          count_constraints(sk, "Symmetric") >= 1,
          "S=%d" % count_constraints(sk, "Symmetric"))
    t_rc_s = time.time() - t_rc
    check("s3_rectc_time_le_7s", t_rc_s <= 7.0, "%.2fs" % t_rc_s)
    esc_tool()
    check("s3_rectc_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))
    # Center snapped to the origin: construction point at (0,0).
    Gui.runCommand("Modern_Rectangle")
    settle(0.8)
    rbc = radio("ModernRectVariant_center")
    if rbc is not None:
        QTest.mouseClick(rbc, QtCore.Qt.LeftButton)
        settle(0.5)
    click_at(App.Vector(1, 0.5, 0))
    click_at(App.Vector(31, 20.5, 0))
    check("s3_rectc_origin_placed",
          poll(lambda: len(sk.Geometry) == 23, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    check("s3_rectc_origin_point",
          pt_near(sk, 22, 0.0, 0.0, tol=0.05),
          "pt=%r" % (point_pos(sk, 22) if len(sk.Geometry) > 22
                     else None,))
    check("s3_rectc_origin_coincident", has_origin_coincident(sk, 22))
    esc_tool()
    check("s3_rectc_origin_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (8) Point ----------------------------------------------------------
    Gui.runCommand("Modern_Point")
    settle(0.8)
    click_at(App.Vector(300, 300, 0))
    check("s3_point_placed",
          poll(lambda: len(sk.Geometry) == 24, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    check("s3_point_is_point",
          sk.Geometry[23].TypeId == "Part::GeomPoint",
          "%r" % sk.Geometry[23].TypeId)
    check("s3_point_pos",
          pt_near(sk, 23, 300.0, 300.0),
          "pt=%r" % (point_pos(sk, 23) if len(sk.Geometry) > 23
                     else None,))
    click_at(App.Vector(1, 1, 0))
    check("s3_point_origin_placed",
          poll(lambda: len(sk.Geometry) == 25, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    check("s3_point_origin_snapped",
          pt_near(sk, 24, 0.0, 0.0, tol=0.01),
          "pt=%r" % (point_pos(sk, 24) if len(sk.Geometry) > 24
                     else None,))
    check("s3_point_origin_coincident", has_origin_coincident(sk, 24))
    check("s3_point_tool_stays_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Point")
    esc_tool()
    check("s3_point_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (9) Midpoint Line + typed length -----------------------------------
    t_ml = time.time()
    Gui.runCommand("Modern_MidpointLine")
    settle(0.8)
    click_at(App.Vector(100, -40, 0))
    click_at(App.Vector(140, -40, 0))
    check("s3_midline_placed",
          poll(lambda: len(sk.Geometry) == 27, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    ml = sk.Geometry[25]
    check("s3_midline_endpoints",
          abs(ml.StartPoint.x - 60.0) < 0.5
          and abs(ml.EndPoint.x - 140.0) < 0.5
          and abs(ml.StartPoint.y + 40.0) < 0.5
          and abs(ml.EndPoint.y + 40.0) < 0.5,
          "s=%r e=%r" % (ml.StartPoint, ml.EndPoint))
    check("s3_midline_midpoint",
          pt_near(sk, 26, 100.0, -40.0),
          "pt=%r" % (point_pos(sk, 26) if len(sk.Geometry) > 26
                     else None,))
    check("s3_midline_symmetric",
          count_constraints(sk, "Symmetric") >= 2,
          "S=%d" % count_constraints(sk, "Symmetric"))
    t_ml_s = time.time() - t_ml
    check("s3_midline_time_le_7s", t_ml_s <= 7.0, "%.2fs" % t_ml_s)
    esc_tool()
    check("s3_midline_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))
    # Typed full length: mid (40,-60), drag to (70,-60) = 60, type 40.
    Gui.runCommand("Modern_MidpointLine")
    settle(0.8)
    click_at(App.Vector(40, -60, 0))
    move_to(App.Vector(70, -60, 0))
    check("s3_midline_box_live",
          poll(lambda: (
              parse_mm(box_field_text("length")) is not None
              and abs(parse_mm(box_field_text("length")) - 60.0) < 0.5),
              timeout=5.0),
          "L=%r" % box_field_text("length"))
    check("s3_midline_type_len", type_into_field("length", "40"))
    press_enter_on_field("length")
    check("s3_midline_typed_placed",
          poll(lambda: len(sk.Geometry) == 29, timeout=5.0),
          "geo=%d" % len(sk.Geometry))
    ml2 = sk.Geometry[27]
    check("s3_midline_typed_endpoints",
          abs(ml2.StartPoint.x - 20.0) < 0.5
          and abs(ml2.EndPoint.x - 60.0) < 0.5
          and abs(ml2.StartPoint.y + 60.0) < 0.5
          and abs(ml2.EndPoint.y + 60.0) < 0.5,
          "s=%r e=%r" % (ml2.StartPoint, ml2.EndPoint))
    esc_tool()
    check("s3_midline_typed_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (10) Feature Options + tool switching ------------------------------
    Gui.runCommand("Modern_Rectangle")
    settle(0.8)
    check("s3_options_rect_visible",
          poll(lambda: radio("ModernRectVariant_2-point") is not None
               and radio("ModernRectVariant_2-point").isVisible(),
               timeout=5.0))
    check("s3_options_prompt",
          mgr._create_prompt_label is not None
          and "first corner" in mgr._create_prompt_label.text(),
          "%r" % (mgr._create_prompt_label.text()
                  if mgr._create_prompt_label is not None else None,))
    # Switching tools ends the old one (no strand) and starts the new.
    Gui.runCommand("Modern_Line")
    settle(0.8)
    check("s3_switch_to_line",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Line", timeout=5.0))
    check("s3_switch_options_cleared",
          radio("ModernRectVariant_2-point") is None
          or not radio("ModernRectVariant_2-point").isVisible())
    esc_tool()
    check("s3_switch_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (11) Stock-tool overlay still works (S2 behaviour intact) ---------
    Gui.runCommand("Sketcher_CreateRectangle")
    settle(0.8)
    click_at(App.Vector(10, 10, 0))
    move_to(App.Vector(60.8, 60.8, 0))
    check("s3_stock_rect_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s3_stock_rect_tool_active",
          S.active_sketch_tool() is not None,
          "%r" % S.active_sketch_tool())
    esc_tool()
    check("s3_stock_rect_esc1_cancels_box",
          poll(lambda: not box_visible(), timeout=5.0)
          and S.active_sketch_tool() is not None,
          "tool=%r" % S.active_sketch_tool())
    esc_tool()
    check("s3_stock_rect_tool_exited",
          poll(lambda: S.active_sketch_tool() is None, timeout=5.0)
          and S.sketch_in_edit() is not None,
          "tool=%r" % S.active_sketch_tool())

    # --- (12) final geometry / constraint totals ---------------------------
    check("s3_final_geo_count", len(sk.Geometry) == 29,
          "geo=%d" % len(sk.Geometry))
    check("s3_final_solve_ok", sk.solve() == 0, "rc=%r" % sk.solve())

    finish()


try:
    main()
except Exception as exc:
    import traceback
    traceback.print_exc()
    App.Console.PrintError("VERIFY_S3_GUI_EXCEPTION %s\n" % exc)
    try:
        check("s3_gate_exception", False, repr(exc))
    except Exception:
        pass
    finish()
