# verify_s6_gui.py — Modern Display sketch S6 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s6-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s6_gui.py
# Modelled on verify_s5_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S6 DoD (plan §S6): both spline types complete; handles drag and
# reshape the curve live (or the fallback is explicitly recorded —
# not needed: the handles work). Fit-point passes through every
# point; control-point sits inside the polygon.
import math
import os
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

PASS = []
FAIL = []
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s6_gui.results"), "w")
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
        "VERIFY_S6_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S6_GUI_RESULT PASS=%d FAIL=%d %s\n"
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


def drag_to(points):
    gl = gl_widget()
    QTest.mousePress(gl, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
                     to_gl_local(points[0]))
    settle(0.3)
    for p in points[1:]:
        send_mouse_move(gl, to_gl_local(p),
                        QtCore.Qt.LeftButton)
        settle(0.15)
    QTest.mouseRelease(gl, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
                       to_gl_local(points[-1]))
    settle(0.5)


def dblclick_at(v3d):
    QTest.mouseDClick(gl_widget(), QtCore.Qt.LeftButton,
                      QtCore.Qt.NoModifier, to_gl_local(v3d))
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


def press_enter_on_field(key):
    edit = box_field_edit(key)
    if edit is None:
        return False
    edit.setFocus()
    QTest.keyClick(edit, QtCore.Qt.Key_Return)
    settle(0.5)
    return True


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


def count_constraints(sk, ctype):
    return sum(1 for c in sk.Constraints if c.Type == ctype)


def splines(sk):
    return [i for i, g in enumerate(sk.Geometry)
            if g.TypeId == "Part::GeomBSplineCurve"]


def pt_near(a, b, tol=0.5):
    try:
        return (App.Vector(a).sub(App.Vector(b))).Length <= tol
    except Exception:
        return False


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
    check("s6_command_spline", Gui.Command.get("Modern_Spline")
          is not None)
    mgr = S.dimension_manager()
    check("s6_manager_started", mgr is not None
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
    check("s6_session_started",
          poll(lambda: mgr._session_sketch == sk.Name, timeout=5.0))

    # --- (2) Fit-point: 4 clicks, live Length, finish by double-click ----
    t_fit = time.time()
    Gui.runCommand("Modern_Spline")
    settle(0.8)
    check("s6_fit_active",
          poll(lambda: mgr._create is not None
               and mgr._create.get("tool") == "Spline"
               and mgr._create.get("variant") == "fit-point",
               timeout=5.0))
    check("s6_fit_radios",
          radio("ModernSplineVariant_fit-point") is not None
          and radio("ModernSplineVariant_control-point") is not None)
    fit_pts = [App.Vector(0, 0, 0), App.Vector(10, 10, 0),
               App.Vector(20, 0, 0), App.Vector(30, 10, 0)]
    click_at(fit_pts[0])
    click_at(fit_pts[1])
    check("s6_fit_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    check("s6_fit_live_length",
          poll(lambda: parse_mm(box_field_text("length")) is not None
               and abs(parse_mm(box_field_text("length"))
                       - 14.14) < 1.0, timeout=5.0),
          "Length=%r" % (box_field_text("length"),))
    click_at(fit_pts[2])
    click_at(fit_pts[3])
    check("s6_fit_placed",
          poll(lambda: len(splines(sk)) == 1, timeout=5.0),
          "n=%d" % len(splines(sk)))
    g_fit = sk.Geometry[splines(sk)[0]]
    rec_fit = list(mgr._create["pts"])
    check("s6_fit_through",
          S.spline_passes_through(g_fit, rec_fit))
    check("s6_fit_degree", g_fit.Degree == 3, "deg=%r" % g_fit.Degree)
    check("s6_fit_handles",
          getattr(mgr, "_spline_handle_node", None) is not None)
    check("s6_fit_solve", sk.solve() == 0)
    len_fit0 = g_fit.length()
    dblclick_at(fit_pts[3])
    check("s6_fit_finished",
          poll(lambda: mgr._create.get("finished") is True, timeout=5.0))
    check("s6_fit_tool_stays", mgr._create is not None
          and mgr._create.get("tool") == "Spline")
    t_fit_s = time.time() - t_fit
    check("s6_fit_time_le_7s", t_fit_s <= 7.0, "%.2fs" % t_fit_s)

    # --- (3) Fit-point start-handle drag: tangent -> east -----------------
    handles = mgr._spline_handle_points()
    check("s6_fit_handle_pts", handles is not None)
    drag_to([handles["start"][1], App.Vector(4, 2, 0),
             App.Vector(8, 0, 0)])
    check("s6_fit_drag_ended",
          poll(lambda: getattr(mgr, "_handle_drag", None) is None,
               timeout=5.0))
    g_fit2 = sk.Geometry[splines(sk)[0]]
    s_tan = g_fit2.tangent(g_fit2.FirstParameter)[0].normalize()
    check("s6_fit_drag_tangent",
          abs(s_tan.x - 1.0) < 0.1 and abs(s_tan.y) < 0.1,
          "tan=%r" % (s_tan,))
    check("s6_fit_drag_through",
          S.spline_passes_through(g_fit2, list(mgr._create["pts"])))
    check("s6_fit_drag_length",
          abs(g_fit2.length() - len_fit0) > 0.5,
          "%.3f vs %.3f" % (g_fit2.length(), len_fit0))
    check("s6_fit_drag_one_geo", len(splines(sk)) == 1)
    check("s6_fit_drag_txn_closed",
          mgr._create.get("txn_open") is False)

    # --- (4) Control-point: variant radio, 4 poles, Enter to finish ------
    t_ctrl = time.time()
    check("s6_ctrl_radio",
          click_radio("ModernSplineVariant_control-point"))
    check("s6_ctrl_variant",
          poll(lambda: mgr._create.get("variant") == "control-point",
               timeout=5.0))
    ctrl_poles = [App.Vector(0, 0, 0), App.Vector(5, 25, 0),
                  App.Vector(25, 15, 0), App.Vector(35, 0, 0)]
    # The finished fit-point spline's handles must clear on the first
    # click of the new spline (a new spline starts, not a handle drag
    # on the old one — the click is far from any handle).
    click_at(ctrl_poles[0])
    click_at(ctrl_poles[1])
    check("s6_ctrl_box_visible",
          poll(lambda: box_visible(), timeout=5.0))
    click_at(ctrl_poles[2])
    click_at(ctrl_poles[3])
    check("s6_ctrl_placed",
          poll(lambda: len(splines(sk)) == 2, timeout=5.0),
          "n=%d" % len(splines(sk)))
    g_ctrl = sk.Geometry[splines(sk)[1]]
    rec_ctrl = list(mgr._create["pts"])
    check("s6_ctrl_poles",
          all(pt_near(p, q) for p, q in
              zip(g_ctrl.getPoles(), rec_ctrl)),
          "poles=%r" % (g_ctrl.getPoles(),))
    check("s6_ctrl_degree", g_ctrl.Degree == 3,
          "deg=%r" % g_ctrl.Degree)
    samples = g_ctrl.discretize(Number=100)
    d1 = min((s.sub(rec_ctrl[1])).Length for s in samples)
    d2 = min((s.sub(rec_ctrl[2])).Length for s in samples)
    check("s6_ctrl_inside", d1 > 0.5 and d2 > 0.5,
          "d1=%.3f d2=%.3f" % (d1, d2))
    check("s6_ctrl_solve", sk.solve() == 0)
    check("s6_ctrl_enter_finishes", press_enter_on_field("length"))
    check("s6_ctrl_finished",
          poll(lambda: mgr._create.get("finished") is True, timeout=5.0))
    t_ctrl_s = time.time() - t_ctrl
    check("s6_ctrl_time_le_7s", t_ctrl_s <= 7.0, "%.2fs" % t_ctrl_s)
    len_ctrl0 = g_ctrl.length()

    # --- (5) Control-point end-handle drag: pole swings, distance kept ---
    # The end handle sits at P3 + 1.6*(P2-P3) = (19, 24); dragging it
    # to (35, 16) swings P2 onto the north ray from P3 at the same
    # distance |P2-P3| = 18.03 -> P2 = (35, 18.03). The polygon is
    # asymmetric on purpose: the two handles are ~19 mm apart on
    # screen, so the hit test is never knife-edge (a symmetric tent
    # puts both handles ~2 mm apart and the wrong one can win).
    handles = mgr._spline_handle_points()
    check("s6_ctrl_handle_pts", handles is not None)
    h_end = handles["end"][1]
    drag_to([h_end, App.Vector(35, 10, 0), App.Vector(35, 16, 0)])
    check("s6_ctrl_drag_ended",
          poll(lambda: getattr(mgr, "_handle_drag", None) is None,
               timeout=5.0))
    g_ctrl2 = sk.Geometry[splines(sk)[1]]
    poles2 = g_ctrl2.getPoles()
    r_before = (rec_ctrl[-2].sub(rec_ctrl[-1])).Length
    r_after = (poles2[-2].sub(poles2[-1])).Length
    check("s6_ctrl_drag_pole_swung",
          pt_near(poles2[-2], App.Vector(35, 18.03, 0), tol=1.0),
          "P2=%r" % (poles2[-2],))
    check("s6_ctrl_drag_distance_kept",
          abs(r_after - r_before) < 0.5,
          "%.3f vs %.3f" % (r_after, r_before))
    check("s6_ctrl_drag_others_fixed",
          pt_near(poles2[0], rec_ctrl[0])
          and pt_near(poles2[1], rec_ctrl[1])
          and pt_near(poles2[-1], rec_ctrl[-1]))
    check("s6_ctrl_drag_length",
          abs(g_ctrl2.length() - len_ctrl0) > 0.5,
          "%.3f vs %.3f" % (g_ctrl2.length(), len_ctrl0))
    check("s6_ctrl_drag_one_geo", len(splines(sk)) == 2)

    # --- (6) Variant switch resets a partial spline -----------------------
    check("s6_sw_radio",
          click_radio("ModernSplineVariant_fit-point"))
    check("s6_sw_variant",
          poll(lambda: mgr._create.get("variant") == "fit-point",
               timeout=5.0))
    click_at(App.Vector(-40, -40, 0))
    click_at(App.Vector(-30, -30, 0))
    n_before = len(splines(sk))
    check("s6_sw_partial_placed", n_before == 3, "n=%d" % n_before)
    check("s6_sw_radio2",
          click_radio("ModernSplineVariant_control-point"))
    check("s6_sw_reset",
          poll(lambda: (mgr._create.get("pts") == []
                        and mgr._create.get("spline_geo") is None),
               timeout=5.0))
    check("s6_sw_geo_aborted", len(splines(sk)) == 2,
          "n=%d" % len(splines(sk)))
    check("s6_sw_handles_gone",
          getattr(mgr, "_spline_handle_node", None) is None)

    # --- (7) Origin snap: first click near the origin ---------------------
    n_coincident_before = count_constraints(sk, "Coincident")
    click_at(App.Vector(0.5, 0.5, 0))
    click_at(App.Vector(10, 20, 0))
    check("s6_origin_placed",
          poll(lambda: len(splines(sk)) == 3, timeout=5.0),
          "n=%d" % len(splines(sk)))
    g_org = sk.Geometry[splines(sk)[2]]
    check("s6_origin_first_pole",
          pt_near(g_org.getPoles()[0], App.Vector(0, 0, 0), tol=0.01),
          "P0=%r" % (g_org.getPoles()[0],))
    check("s6_origin_coincident",
          count_constraints(sk, "Coincident")
          == n_coincident_before + 1,
          "n=%d" % count_constraints(sk, "Coincident"))
    dblclick_at(App.Vector(10, 20, 0))
    check("s6_origin_finished",
          poll(lambda: mgr._create.get("finished") is True, timeout=5.0))

    # --- (8) Esc ends the tool; handles gone, geometry stays --------------
    esc_tool()
    check("s6_tool_ended", mgr._create is None)
    check("s6_handles_gone",
          getattr(mgr, "_spline_handle_node", None) is None)
    check("s6_geo_stays", len(splines(sk)) == 3)

    App.Console.PrintMessage(
        "VERIFY_S6_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S6_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
        check("s6_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
