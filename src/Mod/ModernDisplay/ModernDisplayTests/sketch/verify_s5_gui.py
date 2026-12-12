# verify_s5_gui.py — Modern Display sketch S5 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s5-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s5_gui.py
# Modelled on verify_s4_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S5 DoD (plan §S5): Ellipse with its auto construction axes; Slot
# variants Center-to-Center / Overall Length / Center-to-End; Polygon
# with Inscribed/Circumscribed toggle + Sides; Text typed in-canvas
# (no font-picker dialog). Each variant completes with the Modern
# option present and working; text is typed where the cursor is.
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s5_gui.results"), "w")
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
        "VERIFY_S5_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S5_GUI_RESULT PASS=%d FAIL=%d %s\n"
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


def count_constraints(sk, ctype):
    return sum(1 for c in sk.Constraints if c.Type == ctype)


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


def spinbox(name):
    for sb in mw().findChildren(QtWidgets.QSpinBox):
        if sb.objectName() == name:
            return sb
    return None


def set_sides(n):
    sb = spinbox("ModernPolygonSides")
    if sb is None:
        return False
    sb.setValue(n)
    settle(0.5)
    return True


def ellipses(sk):
    return [i for i, g in enumerate(sk.Geometry)
            if g.TypeId == "Part::GeomEllipse"]


def arcs(sk):
    return [i for i, g in enumerate(sk.Geometry)
            if g.TypeId == "Part::GeomArcOfCircle"]


def lines(sk):
    return [i for i, g in enumerate(sk.Geometry)
            if g.TypeId == "Part::GeomLineSegment"]


def circles(sk):
    return [i for i, g in enumerate(sk.Geometry)
            if g.TypeId == "Part::GeomCircle"]


def face_area(sk):
    # Total area of all closed profiles in the sketch. A sketch
    # accumulates profiles, so a single placement is checked as the
    # DELTA against the total recorded before it (faces[0] is not
    # the newest face).
    try:
        sk.Document.recompute()
        return sum(f.Area for f in sk.InternalShape.Faces)
    except Exception:
        return None


def slot_geo_area(sk, arc_ids):
    """Stadium area from the two arc geometries: centres distance
    x width + the two semicircles."""
    try:
        a1 = sk.Geometry[arc_ids[0]]
        a2 = sk.Geometry[arc_ids[1]]
        r = a1.Radius
        d = (a2.Location.sub(a1.Location)).Length
        return d * 2.0 * r + math.pi * r * r
    except Exception:
        return None


def poly_geo_area(sk, circle_id, sides):
    """Regular-polygon area from the construction-circle radius."""
    try:
        R = sk.Geometry[circle_id].Radius
        n = int(sides)
        return (n / 2.0) * R * R * math.sin(2.0 * math.pi / n)
    except Exception:
        return None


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
    for cmd in ("Modern_Ellipse", "Modern_Slot", "Modern_Polygon",
                "Modern_Text"):
        check("s5_command_%s" % cmd,
              Gui.Command.get(cmd) is not None)
    mgr = S.dimension_manager()
    check("s5_manager_started", mgr is not None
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
    check("s5_session_started",
          poll(lambda: mgr._session_sketch == sk.Name, timeout=5.0))

    # --- (2) Ellipse: click place, live Major/Angle/Minor ------------------
    t_el = time.time()
    Gui.runCommand("Modern_Ellipse")
    settle(0.8)
    check("s5_el_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Ellipse", timeout=5.0))
    click_at(App.Vector(1, 1, 0))
    move_to(App.Vector(50, 0, 0))
    check("s5_el_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s5_el_live_major",
          poll(lambda: (
              parse_mm(box_field_text("major")) is not None
              and abs(parse_mm(box_field_text("major")) - 50.0) < 0.5
              and parse_mm(box_field_text("angle")) is not None
              and abs(parse_mm(box_field_text("angle")) - 0.0) < 0.5),
              timeout=5.0),
          "Major=%r Angle=%r" % (box_field_text("major"),
                                 box_field_text("angle")))
    click_at(App.Vector(50, 0, 0))
    move_to(App.Vector(0, 30, 0))
    check("s5_el_live_minor",
          poll(lambda: (
              parse_mm(box_field_text("minor")) is not None
              and abs(parse_mm(box_field_text("minor")) - 30.0) < 0.5),
              timeout=5.0),
          "Minor=%r" % (box_field_text("minor"),))
    click_at(App.Vector(0, 30, 0))
    check("s5_el_placed",
          poll(lambda: len(ellipses(sk)) == 1, timeout=5.0),
          "ellipses=%d" % len(ellipses(sk)))
    # Guarded: an unguarded index aborted the gate here and the
    # manifest pin silently encoded the truncated total.
    g0 = sk.Geometry[ellipses(sk)[0]] if ellipses(sk) else None
    check("s5_el_major",
          g0 is not None and abs(g0.MajorRadius - 50.0) < 0.5,
          "a=%r" % (g0.MajorRadius if g0 is not None else None,))
    check("s5_el_minor",
          g0 is not None and abs(g0.MinorRadius - 30.0) < 0.5,
          "b=%r" % (g0.MinorRadius if g0 is not None else None,))
    check("s5_el_center_origin",
          g0 is not None and abs(g0.Location.x) < 0.01
          and abs(g0.Location.y) < 0.01,
          "c=%r" % (g0.Location if g0 is not None else None,))
    check("s5_el_axes_geo", len(sk.Geometry) == 3)
    check("s5_el_axes_constr",
          count_constraints(sk, "InternalAlignment") == 2)
    check("s5_el_axes_construction",
          sk.getConstruction(1) is True
          and sk.getConstruction(2) is True)
    check("s5_el_area",
          face_area(sk) is not None
          and abs(face_area(sk) - math.pi * 50.0 * 30.0)
          < 0.015 * math.pi * 50.0 * 30.0,
          "A=%r" % (face_area(sk),))
    check("s5_el_solve", sk.solve() == 0)
    t_el_s = time.time() - t_el
    check("s5_el_time_le_7s", t_el_s <= 7.0, "%.2fs" % t_el_s)
    check("s5_el_tool_stays_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Ellipse")
    esc_tool()
    check("s5_el_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (3) Ellipse: typed Major + rotated ---------------------------------
    t_el2 = time.time()
    Gui.runCommand("Modern_Ellipse")
    settle(0.8)
    click_at(App.Vector(100, 0, 0))
    move_to(App.Vector(130, 40, 0))
    check("s5_el2_type_major", type_into_field("major", "50.8"))
    press_enter_on_field("major")
    check("s5_el2_major_placed",
          poll(lambda: len(mgr._create.get("pts") or []) == 2,
               timeout=5.0))
    move_to(App.Vector(100, 30, 0))
    click_at(App.Vector(100, 30, 0))
    check("s5_el2_placed",
          poll(lambda: len(ellipses(sk)) == 2, timeout=5.0),
          "ellipses=%d" % len(ellipses(sk)))
    g1 = sk.Geometry[ellipses(sk)[1]]         if len(ellipses(sk)) > 1 else None
    check("s5_el2_major",
          g1 is not None and abs(g1.MajorRadius - 50.8) < 0.01,
          "a=%r" % (g1.MajorRadius if g1 is not None else None,))
    check("s5_el2_angle", g1 is not None and abs(math.degrees(
        math.atan2(g1.XAxis.y, g1.XAxis.x)) - 53.13) < 1.0,
        "XAxis=%r" % (g1.XAxis if g1 is not None else None,))
    check("s5_el2_major_dim",
          count_constraints(sk, "Distance") == 1,
          "D=%d" % count_constraints(sk, "Distance"))
    check("s5_el2_solve", sk.solve() == 0)
    t_el2_s = time.time() - t_el2
    check("s5_el2_time_le_7s", t_el2_s <= 7.0, "%.2fs" % t_el2_s)
    esc_tool()
    check("s5_el2_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (4) Slot center-to-center: live Length/Width + click place ---------
    # R-5: snap off -- at the coarser 1080p-fit zoom the pixel
    # snap radius reaches further in mm and pulls these exact
    # placements onto grid/point candidates (measured).
    S.set_snap(False)
    t_sl = time.time()
    area_before = face_area(sk)
    lines_before = len(lines(sk))
    Gui.runCommand("Modern_Slot")
    settle(0.8)
    check("s5_sl_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Slot", timeout=5.0))
    check("s5_sl_variant_default",
          mgr._create.get("variant") == "center-to-center")
    click_at(App.Vector(0, 0, 0))
    move_to(App.Vector(60, 0, 0))
    check("s5_sl_live_length",
          poll(lambda: (
              parse_mm(box_field_text("length")) is not None
              and abs(parse_mm(box_field_text("length")) - 60.0) < 0.5),
              timeout=5.0),
          "L=%r" % (box_field_text("length"),))
    click_at(App.Vector(60, 0, 0))
    move_to(App.Vector(30, 12, 0))
    check("s5_sl_live_width",
          poll(lambda: (
              parse_mm(box_field_text("width")) is not None
              and abs(parse_mm(box_field_text("width")) - 24.0) < 0.5),
              timeout=5.0),
          "W=%r" % (box_field_text("width"),))
    click_at(App.Vector(30, 12, 0))
    check("s5_sl_placed",
          poll(lambda: len(arcs(sk)) == 2, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    check("s5_sl_geo", len(lines(sk)) - lines_before == 3,
          "lines=%d before=%d" % (len(lines(sk)), lines_before))
    check("s5_sl_constr",
          count_constraints(sk, "Tangent") == 4
          and count_constraints(sk, "Equal") == 1
          and count_constraints(sk, "Coincident") == 3,
          "T=%d E=%d C=%d" % (count_constraints(sk, "Tangent"),
                              count_constraints(sk, "Equal"),
                              count_constraints(sk, "Coincident")))
    check("s5_sl_area",
          slot_geo_area(sk, arcs(sk)[:2]) is not None
          and abs(slot_geo_area(sk, arcs(sk)[:2])
                  - (60.0 * 24.0 + math.pi * 144.0))
          < 0.02 * (60.0 * 24.0 + math.pi * 144.0),
          "A=%r" % (slot_geo_area(sk, arcs(sk)[:2]),))
    check("s5_sl_solve", sk.solve() == 0)
    t_sl_s = time.time() - t_sl
    check("s5_sl_time_le_7s", t_sl_s <= 7.0, "%.2fs" % t_sl_s)
    check("s5_sl_tool_stays_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Slot")
    esc_tool()
    check("s5_sl_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (5) Slot center-to-center: typed Width ------------------------------
    Gui.runCommand("Modern_Slot")
    settle(0.8)
    click_at(App.Vector(100, 0, 0))
    click_at(App.Vector(160, 0, 0))
    move_to(App.Vector(130, 12, 0))
    check("s5_sl2_type_w", type_into_field("width", "30"))
    press_enter_on_field("width")
    check("s5_sl2_placed",
          poll(lambda: len(arcs(sk)) == 4, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    a1 = sk.Geometry[arcs(sk)[3]]
    check("s5_sl2_radius", abs(a1.Radius - 15.0) < 0.01,
          "R=%r" % (a1.Radius,))
    check("s5_sl2_radius_dim",
          count_constraints(sk, "Radius") == 1,
          "R=%d" % count_constraints(sk, "Radius"))
    check("s5_sl2_solve", sk.solve() == 0)
    esc_tool()
    check("s5_sl2_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (6) Slot Overall Length ----------------------------------------------
    t_ov = time.time()
    area_before = face_area(sk)
    Gui.runCommand("Modern_Slot")
    settle(0.8)
    check("s5_ov_radio", click_radio("ModernSlotVariant_overall"))
    check("s5_ov_variant",
          poll(lambda: mgr._create.get("variant") == "overall",
               timeout=5.0))
    click_at(App.Vector(0, 40, 0))
    click_at(App.Vector(60, 40, 0))
    click_at(App.Vector(30, 52, 0))
    check("s5_ov_placed",
          poll(lambda: len(arcs(sk)) == 6, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    a2 = sk.Geometry[arcs(sk)[4]]
    a3 = sk.Geometry[arcs(sk)[5]]
    cents = sorted([(a2.Location.x, a2.Location.y),
                    (a3.Location.x, a3.Location.y)])
    check("s5_ov_centers",
          abs(cents[0][0] - 12.0) < 0.5
          and abs(cents[0][1] - 40.0) < 0.5
          and abs(cents[1][0] - 48.0) < 0.5
          and abs(cents[1][1] - 40.0) < 0.5,
          "%r" % (cents,))
    check("s5_ov_area",
          slot_geo_area(sk, arcs(sk)[-2:]) is not None
          and abs(slot_geo_area(sk, arcs(sk)[-2:])
                  - (36.0 * 24.0 + math.pi * 144.0))
          < 0.02 * (36.0 * 24.0 + math.pi * 144.0),
          "A=%r" % (slot_geo_area(sk, arcs(sk)[-2:]),))
    check("s5_ov_solve", sk.solve() == 0)
    t_ov_s = time.time() - t_ov
    check("s5_ov_time_le_7s", t_ov_s <= 7.0, "%.2fs" % t_ov_s)
    esc_tool()
    check("s5_ov_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (7) Slot Center-to-End -----------------------------------------------
    area_before = face_area(sk)
    Gui.runCommand("Modern_Slot")
    settle(0.8)
    check("s5_c2e_radio",
          click_radio("ModernSlotVariant_center-to-end"))
    check("s5_c2e_variant",
          poll(lambda: mgr._create.get("variant") == "center-to-end",
               timeout=5.0))
    click_at(App.Vector(0, 60, 0))
    click_at(App.Vector(60, 60, 0))
    click_at(App.Vector(30, 72, 0))
    check("s5_c2e_placed",
          poll(lambda: len(arcs(sk)) == 8, timeout=5.0),
          "arcs=%d" % len(arcs(sk)))
    a4 = sk.Geometry[arcs(sk)[6]]
    a5 = sk.Geometry[arcs(sk)[7]]
    cents = sorted([(a4.Location.x, a4.Location.y),
                    (a5.Location.x, a5.Location.y)])
    check("s5_c2e_centers",
          abs(cents[0][0] - 0.0) < 0.5
          and abs(cents[0][1] - 60.0) < 0.5
          and abs(cents[1][0] - 48.0) < 0.5
          and abs(cents[1][1] - 60.0) < 0.5,
          "%r" % (cents,))
    check("s5_c2e_area",
          slot_geo_area(sk, arcs(sk)[-2:]) is not None
          and abs(slot_geo_area(sk, arcs(sk)[-2:])
                  - (48.0 * 24.0 + math.pi * 144.0))
          < 0.02 * (48.0 * 24.0 + math.pi * 144.0),
          "A=%r" % (slot_geo_area(sk, arcs(sk)[-2:]),))
    check("s5_c2e_solve", sk.solve() == 0)
    esc_tool()
    check("s5_c2e_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    S.set_snap(True)
    # --- (8) Slot variant switch resets partial state --------------------------
    Gui.runCommand("Modern_Slot")
    settle(0.8)
    click_at(App.Vector(5, 5, 0))
    check("s5_reset_partial",
          len(mgr._create.get("pts") or []) == 1)
    check("s5_reset_radio",
          click_radio("ModernSlotVariant_overall"))
    check("s5_reset_pts",
          poll(lambda: len(mgr._create.get("pts") or []) == 0,
               timeout=5.0))
    esc_tool()
    check("s5_reset_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (9) Polygon Inscribed: live Radius + click place ----------------------
    t_pg = time.time()
    area_before = face_area(sk)
    lines_before = len(lines(sk))
    Gui.runCommand("Modern_Polygon")
    settle(0.8)
    check("s5_pg_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Polygon", timeout=5.0))
    check("s5_pg_variant_default",
          mgr._create.get("variant") == "inscribed")
    check("s5_pg_sides_default",
          mgr._create.get("sides") == 6)
    click_at(App.Vector(0, -60, 0))
    move_to(App.Vector(25, -60, 0))
    check("s5_pg_live_radius",
          poll(lambda: (
              parse_mm(box_field_text("radius")) is not None
              and abs(parse_mm(box_field_text("radius")) - 25.0) < 0.5),
              timeout=5.0),
          "R=%r" % (box_field_text("radius"),))
    click_at(App.Vector(25, -60, 0))
    check("s5_pg_placed",
          poll(lambda: len(circles(sk)) == 1, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    check("s5_pg_lines", len(lines(sk)) - lines_before == 6,
          "lines=%d before=%d" % (len(lines(sk)), lines_before))
    check("s5_pg_area",
          poly_geo_area(sk, circles(sk)[-1], 6) is not None
          and abs(poly_geo_area(sk, circles(sk)[-1], 6) - 1623.7976)
          < 0.02 * 1623.7976,
          "A=%r" % (poly_geo_area(sk, circles(sk)[-1], 6),))
    check("s5_pg_solve", sk.solve() == 0)
    t_pg_s = time.time() - t_pg
    check("s5_pg_time_le_7s", t_pg_s <= 7.0, "%.2fs" % t_pg_s)
    check("s5_pg_tool_stays_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Polygon")
    esc_tool()
    check("s5_pg_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (10) Polygon: typed Radius + Sides spinbox (triangle) ------------------
    area_before = face_area(sk)
    lines_before = len(lines(sk))
    Gui.runCommand("Modern_Polygon")
    settle(0.8)
    check("s5_pg2_sides", set_sides(3))
    check("s5_pg2_sides_state",
          poll(lambda: mgr._create.get("sides") == 3, timeout=5.0))
    click_at(App.Vector(100, -60, 0))
    move_to(App.Vector(125, -60, 0))
    check("s5_pg2_type_r", type_into_field("radius", "25.4"))
    press_enter_on_field("radius")
    check("s5_pg2_placed",
          poll(lambda: len(circles(sk)) == 2, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    c1 = sk.Geometry[circles(sk)[1]]
    check("s5_pg2_radius", abs(c1.Radius - 25.4) < 0.01,
          "R=%r" % (c1.Radius,))
    check("s5_pg2_radius_dim",
          count_constraints(sk, "Radius") == 2,
          "R=%d" % count_constraints(sk, "Radius"))
    check("s5_pg2_lines", len(lines(sk)) - lines_before == 3,
          "lines=%d before=%d" % (len(lines(sk)), lines_before))
    check("s5_pg2_area",
          poly_geo_area(sk, circles(sk)[-1], 3) is not None
          and abs(poly_geo_area(sk, circles(sk)[-1], 3)
                  - (3.0 * math.sqrt(3.0) / 4.0) * 25.4 ** 2)
          < 0.02 * (3.0 * math.sqrt(3.0) / 4.0) * 25.4 ** 2,
          "A=%r" % (poly_geo_area(sk, circles(sk)[-1], 3),))
    check("s5_pg2_solve", sk.solve() == 0)
    esc_tool()
    check("s5_pg2_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (11) Polygon Circumscribed ----------------------------------------------
    t_ci = time.time()
    area_before = face_area(sk)
    Gui.runCommand("Modern_Polygon")
    settle(0.8)
    check("s5_ci_radio",
          click_radio("ModernPolygonVariant_circumscribed"))
    check("s5_ci_variant",
          poll(lambda: mgr._create.get("variant") == "circumscribed",
               timeout=5.0))
    click_at(App.Vector(60, -60, 0))
    move_to(App.Vector(85, -60, 0))
    check("s5_ci_live_radius",
          poll(lambda: (
              parse_mm(box_field_text("radius")) is not None
              and abs(parse_mm(box_field_text("radius")) - 25.0) < 0.5),
              timeout=5.0),
          "R=%r" % (box_field_text("radius"),))
    click_at(App.Vector(85, -60, 0))
    check("s5_ci_placed",
          poll(lambda: len(circles(sk)) == 3, timeout=5.0),
          "circles=%d" % len(circles(sk)))
    check("s5_ci_area",
          poly_geo_area(sk, circles(sk)[-1], 6) is not None
          and abs(poly_geo_area(sk, circles(sk)[-1], 6) - 2165.0635)
          < 0.02 * 2165.0635,
          "A=%r" % (poly_geo_area(sk, circles(sk)[-1], 6),))
    check("s5_ci_solve", sk.solve() == 0)
    t_ci_s = time.time() - t_ci
    check("s5_ci_time_le_7s", t_ci_s <= 7.0, "%.2fs" % t_ci_s)
    esc_tool()
    check("s5_ci_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    # --- (12) Text: click anchor, type in the box, Enter --------------------------
    t_tx = time.time()
    Gui.runCommand("Modern_Text")
    settle(0.8)
    check("s5_tx_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Text", timeout=5.0))
    n_geo_before = len(sk.Geometry)
    n_text_before = count_constraints(sk, "Text")
    click_at(App.Vector(-60, -60, 0))
    check("s5_tx_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s5_tx_fields",
          box_field_text("text") is not None
          and box_field_text("height") is not None)
    check("s5_tx_type", type_into_field("text", "Hi"))
    check("s5_tx_type_h", type_into_field("height", "5"))
    press_enter_on_field("text")
    check("s5_tx_placed",
          poll(lambda: count_constraints(sk, "Text")
               == n_text_before + 1, timeout=5.0),
          "Text=%d" % count_constraints(sk, "Text"))
    check("s5_tx_geo",
          len(sk.Geometry) > n_geo_before + 1,
          "geo=%d before=%d" % (len(sk.Geometry), n_geo_before))
    check("s5_tx_solve", sk.solve() == 0)
    t_tx_s = time.time() - t_tx
    check("s5_tx_time_le_7s", t_tx_s <= 7.0, "%.2fs" % t_tx_s)
    check("s5_tx_tool_stays_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Text")
    # Empty text is refused: the box marks it invalid and stays.
    click_at(App.Vector(-60, 40, 0))
    check("s5_tx2_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s5_tx2_empty_type", type_into_field("text", ""))
    press_enter_on_field("text")
    check("s5_tx2_refused",
          poll(lambda: count_constraints(sk, "Text")
               == n_text_before + 1, timeout=2.0))
    check("s5_tx2_still_active",
          mgr._create is not None
          and mgr._create.get("tool") == "Text")
    esc_tool()
    check("s5_tx_esc_ends",
          poll(lambda: mgr._create is None, timeout=5.0))

    finish()


if __name__ == "__main__" or True:
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - report, quit cleanly
        try:
            check("s5_gate_exception", False, repr(exc))
        except Exception:
            pass
        App.Console.PrintMessage(
            "VERIFY_S5_GUI_ERROR %s\n" % (exc,))
        _RESULTS.write("VERIFY_S5_GUI_ERROR %s\n" % (exc,))
        finish()
