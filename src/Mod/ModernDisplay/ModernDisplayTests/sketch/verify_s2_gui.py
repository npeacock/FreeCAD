# verify_s2_gui.py — Modern Display sketch S2 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s2-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s2_gui.py
# Modelled on verify_s1_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S2 DoD (plan §4): the S0 rectangle + centreline + dimension-edit
# episodes complete at recording speed (rectangle <=7 s, dimension
# <=4 s, edit <=2 s) with values typed in-canvas, never in a dialog.
# Plus: live drag boxes, Dimension tool flow, double-click datum edit
# with live reshape, per-step prompts.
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s2_gui.results"), "w")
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
        "VERIFY_S2_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S2_GUI_RESULT PASS=%d FAIL=%d %s\n"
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


def esc_tool():
    """One Esc: exits the active stock tool, keeps the sketch in edit."""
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
    """Float millimetres from a box field text ('50.6107 mm'), or None."""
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


def datum_value(sk, idx):
    try:
        return float(sk.getDatum(idx).Value)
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

    # --- (0) command + manager --------------------------------------------
    check("s2_command_registered",
          Gui.Command.get("Modern_Dimension") is not None)
    mgr = S.dimension_manager()
    check("s2_manager_started", mgr is not None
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
    check("s2_session_started",
          poll(lambda: mgr._session_sketch == sk.Name, timeout=5.0))
    check("s2_palette_visible",
          poll(lambda: S.sketch_palette_dock() is not None
               and S.sketch_palette_dock().isVisible(), timeout=5.0))

    # --- (1b) portrait-GL projection math (triage 2026-12-11) -------
    # The renderer scales by the smaller viewport dimension; in a
    # portrait GL the old height/vp_h scale placed typed sizes
    # scaled by vp_h/vp_w.  Synthetic portrait viewport, camera
    # height 150: pixel offset (100, 100) from centre must land
    # 100 * 150/800 mm out on both axes, not 100 * 150/1200.
    ray = S.camera_ray(view(), 500.0, 700.0, 800.0, 1200.0)
    hit = None
    if ray is not None:
        origin, direction = ray
        if abs(direction.z) > 1e-9:
            t = -origin.z / direction.z
            hit = origin.add(direction.multiply(t))
    check("s2_projection_portrait_ray",
          hit is not None and abs(hit.x - 18.75) < 0.01
          and abs(hit.y - 18.75) < 0.01,
          "hit=%r" % (hit,))
    # _to_gl_local must invert to the pixel the point draws at:
    # round-trip through the gate aim helper within 2 px.
    qpt = S._to_gl_local(App.Vector(30, 20, 0))
    aim = to_gl_local(App.Vector(30, 20, 0))
    check("s2_projection_roundtrip",
          qpt is not None and abs(qpt.x() - aim.x()) <= 2
          and abs(qpt.y() - aim.y()) <= 2,
          "product=%r gate=%r" % (qpt, aim))

    # --- (2) rectangle drag: live W/H boxes --------------------------------
    t_rect = time.time()
    Gui.runCommand("Sketcher_CreateRectangle")
    settle(0.8)
    # First corner OFF the origin (probes: an origin first-corner
    # breaks the stock rect tool).
    click_at(App.Vector(10, 10, 0))
    move_to(App.Vector(60.8, 60.8, 0))
    check("s2_rect_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s2_rect_box_title",
          dim_box() is not None
          and "Rectangle" in dim_box().title_label.text(),
          "%r" % (dim_box().title_label.text()
                  if dim_box() is not None else None,))
    # Live values: the box tracks the drag cursor. Pixel rounding
    # moves the projected point by up to ~0.2 mm, so assert within
    # 0.5 mm of the 50.8 target rather than an exact string.
    check("s2_rect_live_values",
          poll(lambda: (
              parse_mm(box_field_text("width")) is not None
              and abs(parse_mm(box_field_text("width")) - 50.8) < 0.5
              and parse_mm(box_field_text("height")) is not None
              and abs(parse_mm(box_field_text("height")) - 50.8) < 0.5),
              timeout=5.0),
          "W=%r H=%r" % (box_field_text("width"),
                         box_field_text("height")))
    # Type W x H in-canvas, Enter commits (click + exact dims).
    check("s2_rect_type_w", type_into_field("width", "25.4"))
    check("s2_rect_type_h", type_into_field("height", "30"))
    press_enter_on_field("width")
    placed = poll(lambda: len(sk.Geometry) == 4, timeout=5.0)
    check("s2_rect_placed", placed, "geo=%d" % len(sk.Geometry))
    exact = poll(lambda: len(sk.Geometry) == 4
                 and abs(line_length(sk, 0) - 25.4) < 0.01
                 and abs(line_length(sk, 1) - 30.0) < 0.01, timeout=5.0)
    check("s2_rect_exact_typed_size", exact,
          "W=%r H=%r" % (line_length(sk, 0) if len(sk.Geometry) > 0
                         else None,
                         line_length(sk, 1) if len(sk.Geometry) > 1
                         else None))
    t_rect_s = time.time() - t_rect
    check("s2_rect_time_le_7s", t_rect_s <= 7.0, "%.2fs" % t_rect_s)
    esc_tool()
    check("s2_rect_tool_exited",
          S.active_sketch_tool() is None
          and S.sketch_in_edit() is not None)

    # --- (3) Dimension tool: pick the line, type, place --------------------
    # A fresh horizontal line, App-built (the tool does not care how
    # the geometry got there): (60,10)-(85.4,10), length 25.4.
    sk.addGeometry(Part.LineSegment(App.Vector(60, 10, 0),
                                    App.Vector(85.4, 10, 0)), False)
    doc.recompute()
    settle(0.5)
    line_geo = len(sk.Geometry) - 1
    check("s2_line_built", abs(line_length(sk, line_geo) - 25.4) < 0.01)
    t_dim = time.time()
    Gui.runCommand("Modern_Dimension")
    settle(0.5)
    pal = S.sketch_palette()
    check("s2_dim_prompt",
          pal is not None and "Select geometry" in pal._options_note.text()
          and pal.options_group.isVisible(),
          "%r" % (pal._options_note.text() if pal is not None else None,))
    # Pick the line at its midpoint.
    click_at(App.Vector(72.7, 10, 0))
    check("s2_dim_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s2_dim_box_value",
          poll(lambda: box_field_text("value") is not None
               and box_field_text("value").startswith("25.4"),
               timeout=5.0),
          "value=%r" % box_field_text("value"))
    check("s2_dim_type", type_into_field("value", "31.75"))
    press_enter_on_field("value")
    dim_idx = None
    for i, con in enumerate(sk.Constraints):
        try:
            if con.Type == "Distance" and abs(float(
                    sk.getDatum(i).Value) - 31.75) < 0.01:
                dim_idx = i
        except Exception:
            continue
    placed_dim = poll(lambda: any(
        True for i, con in enumerate(sk.Constraints)
        if con.Type == "Distance"
        and abs(float(sk.getDatum(i).Value) - 31.75) < 0.01),
        timeout=5.0)
    check("s2_dim_placed_drives_geometry", placed_dim
          and abs(line_length(sk, line_geo) - 31.75) < 0.01,
          "len=%r" % line_length(sk, line_geo))
    t_dim_s = time.time() - t_dim
    check("s2_dim_time_le_4s", t_dim_s <= 4.0, "%.2fs" % t_dim_s)
    # Esc (GL focused) exits the Dimension tool.
    QTest.keyClick(gl_widget(), QtCore.Qt.Key_Escape)
    settle(0.5)
    check("s2_dim_tool_exited_esc",
          mgr.dim_tool_active() is False
          and S.sketch_in_edit() is not None)

    # --- (4) double-click datum edit, live reshape --------------------------
    # Find the placed dimension's index + anchor, double-click there.
    dim_idx = None
    for i, con in enumerate(sk.Constraints):
        try:
            if con.Type == "Distance" and abs(float(
                    sk.getDatum(i).Value) - 31.75) < 0.01:
                dim_idx = i
        except Exception:
            continue
    check("s2_dim_idx_found", dim_idx is not None)
    anchor = S.dimension_anchor(sk, dim_idx) if dim_idx is not None else None
    check("s2_dim_anchor", anchor is not None, "%r" % (anchor,))
    t_edit = time.time()
    QTest.mouseDClick(gl_widget(), QtCore.Qt.LeftButton,
                      QtCore.Qt.NoModifier,
                      to_gl_local(App.Vector(anchor)))
    settle(0.5)
    check("s2_edit_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s2_edit_box_value",
          poll(lambda: box_field_text("value") is not None
               and box_field_text("value").startswith("31.75"),
               timeout=5.0),
          "value=%r" % box_field_text("value"))
    # Typing applies LIVE (before Enter): length follows the keystrokes.
    check("s2_edit_type", type_into_field("value", "25.4"))
    check("s2_edit_live_reshape",
          poll(lambda: abs(line_length(sk, line_geo) - 25.4) < 0.01,
               timeout=5.0),
          "len=%r" % line_length(sk, line_geo))
    press_enter_on_field("value")
    check("s2_edit_committed",
          poll(lambda: not box_visible(), timeout=5.0)
          and abs(line_length(sk, line_geo) - 25.4) < 0.01)
    t_edit_s = time.time() - t_edit
    check("s2_edit_time_le_2s", t_edit_s <= 2.0, "%.2fs" % t_edit_s)
    # Esc restores: double-click, type 40, Esc -> back to 25.4.
    QTest.mouseDClick(gl_widget(), QtCore.Qt.LeftButton,
                      QtCore.Qt.NoModifier,
                      to_gl_local(App.Vector(
                          S.dimension_anchor(sk, dim_idx))))
    settle(0.5)
    check("s2_edit_reopen",
          poll(lambda: box_visible(), timeout=5.0))
    check("s2_edit_type_40", type_into_field("value", "40"))
    check("s2_edit_live_40",
          poll(lambda: abs(line_length(sk, line_geo) - 40.0) < 0.01,
               timeout=5.0))
    edit = box_field_edit("value")
    QTest.keyClick(edit, QtCore.Qt.Key_Escape)
    settle(0.5)
    check("s2_edit_esc_restores",
          poll(lambda: not box_visible(), timeout=5.0)
          and abs(line_length(sk, line_geo) - 25.4) < 0.01,
          "len=%r" % line_length(sk, line_geo))

    # --- (5) arc chord: live chord box + typed override ---------------------
    t_arc = time.time()
    Gui.runCommand("Sketcher_Create3PointArc")
    settle(0.8)
    click_at(App.Vector(100, 10, 0))
    move_to(App.Vector(127.94, 10, 0))
    check("s2_arc_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    # Live chord: pixel rounding again — assert within 0.5 mm of 27.94.
    check("s2_arc_live_chord",
          poll(lambda: (
              parse_mm(box_field_text("chord")) is not None
              and abs(parse_mm(box_field_text("chord")) - 27.94) < 0.5),
              timeout=5.0),
          "chord=%r" % box_field_text("chord"))
    check("s2_arc_type_chord", type_into_field("chord", "30"))
    press_enter_on_field("chord")
    # Apex phase: click the apex to complete the arc.
    click_at(App.Vector(115, 25, 0))
    settle(0.5)
    arc_geo = None
    for i, g in enumerate(sk.Geometry):
        if g.TypeId == "Part::GeomArcOfCircle":
            arc_geo = i
    check("s2_arc_placed", arc_geo is not None)
    # Unconditional: a conditional check shrinks the manifest
    # total exactly when the arc fails to place.
    chord = None
    if arc_geo is not None:
        g = sk.Geometry[arc_geo]
        chord = (g.EndPoint.sub(g.StartPoint)).Length
    check("s2_arc_exact_chord",
          arc_geo is not None and poll(
              lambda: abs((sk.Geometry[arc_geo].EndPoint.sub(
                  sk.Geometry[arc_geo].StartPoint)).Length - 30.0) < 0.01,
              timeout=5.0),
          "chord=%r" % chord)
    t_arc_s = time.time() - t_arc
    check("s2_arc_time_le_7s", t_arc_s <= 7.0, "%.2fs" % t_arc_s)
    esc_tool()

    # --- (6) Dimension tool: second pick makes a pair -----------------------
    Gui.runCommand("Modern_Dimension")
    settle(0.5)
    g_line = sk.Geometry[line_geo]
    mid_line = g_line.StartPoint.add(g_line.EndPoint).multiply(0.5)
    click_at(mid_line)
    check("s2_pair_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    # Second pick: the rectangle's RIGHT edge (vertical) -> the pair
    # with the horizontal line is a 90-degree angle. (The rect is
    # fully pinned by its exact dims, so its edges never move.)
    click_at(App.Vector(35.4, 25, 0))
    check("s2_pair_angle",
          poll(lambda: box_field_text("value") is not None
               and box_field_text("value").startswith("90.00")
               and dim_box() is not None
               and "Angle" in dim_box().title_label.text(),
               timeout=5.0),
          "title=%r value=%r" % (
              dim_box().title_label.text() if dim_box() is not None
              else None, box_field_text("value")))
    QTest.keyClick(gl_widget(), QtCore.Qt.Key_Escape)
    settle(0.5)
    check("s2_pair_tool_exited", mgr.dim_tool_active() is False)

    finish()


try:
    main()
except Exception:
    import traceback as _tb
    check("s2_gate_exception", False, _tb.format_exc())
    finish()
