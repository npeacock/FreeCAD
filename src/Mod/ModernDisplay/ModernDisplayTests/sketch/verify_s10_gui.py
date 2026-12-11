# verify_s10_gui.py — Modern Display sketch S10 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s10-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s10_gui.py
# Modelled on verify_s9b_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S10 DoD (plan §S10): Trim completes with the click gesture (click
# an edge, or hold-and-drag across edges); Extend-to-next-geometry
# works on a click; Break splits an edge at the clicked point.
# Camera height 400; fixture geometry lives in the x -100..0, y
# 100..160 zone — the LEFT half of the view, because of the S9
# _last_mouse_qt right-half recording gap (moves to the right half
# are never recorded; the Trim drag reads _last_mouse_qt).
import time
import os

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

PASS = []
FAIL = []
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s10_gui.results"), "w")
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
        "VERIFY_S10_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S10_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
           "  position 0 0 100\n"
           "  orientation 0 0 1  0\n"
           "  nearDistance 1\n"
           "  farDistance 200\n"
           "  aspectRatio 1\n"
           "  focalDistance 100\n"
           "  height %s\n}\n" % height)
    view().setCamera(cam)
    settle(0.5)


def to_gl_local(v3d):
    if v3d is None:
        return None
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


def clear_selection():
    try:
        Gui.Selection.clearSelection()
    except Exception:
        pass
    Gui.updateGui()


def click_at(v3d):
    clear_selection()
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


def esc_tool():
    QTest.keyClick(gl_widget(), QtCore.Qt.Key_Escape)
    settle(0.5)


def palette():
    import ModernDisplaySketch as S
    return S.sketch_palette()


def mgr():
    import ModernDisplaySketch as S
    return S.dimension_manager()


def create_prompt():
    try:
        return palette()._options_note.text()
    except Exception:
        return ""


def tool_active():
    # Returns the active create-tool name, or None when no create
    # tool is active. (The old form returned False for "no tool"
    # — `m._create is not None and ...` — so every `is None`
    # esc check failed even when Esc had worked.)
    try:
        m = mgr()
        if m._create is None:
            return None
        return m._create.get("tool")
    except Exception:
        return None


def v(x, y):
    return App.Vector(x, y, 0)


def seg(sk, p1, p2):
    return sk.addGeometry(Part.LineSegment(v(*p1), v(*p2)), False)


def line_ends(sk, geo):
    g = sk.Geometry[geo]
    return (g.StartPoint, g.EndPoint)


def ends_near(sk, geo, p1, p2, tol=0.01):
    try:
        s, e = line_ends(sk, geo)
        return ((s.sub(v(*p1))).Length < tol
                and (e.sub(v(*p2))).Length < tol)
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

    # --- (0) manager + sketch in edit, camera fixed ----------------------
    m = mgr()
    check("s10_manager_started", m is not None and m._timer.isActive())
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(400.0)
    check("s10_session_started",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))

    # --- base geometry (direct adds; no inferences fire) -----------------
    # L0 (-100,100)-(-20,100) crossed by verticals at x=-80 (L1) and
    # x=-40 (L2); L3 (-100,140)-(-70,140) extends to L4 (x=-40,
    # y 120..160) at (-40,140); C0 circle centre (-70,120) r=10.
    seg(sk, (-100, 100), (-20, 100))   # geo 0
    seg(sk, (-80, 80), (-80, 120))     # geo 1
    seg(sk, (-40, 80), (-40, 120))     # geo 2
    seg(sk, (-100, 140), (-70, 140))   # geo 3
    seg(sk, (-40, 120), (-40, 160))    # geo 4
    sk.addGeometry(Part.Circle(v(-70, 120), App.Vector(0, 0, 1), 10),
                   False)               # geo 5
    doc.recompute()
    settle(0.5)
    check("s10_base_placed", len(sk.Geometry) == 6)

    # --- (1) Trim click: middle segment of L0 ---------------------------
    Gui.runCommand("Modern_Trim")
    settle(0.5)
    check("s10_trim_armed", tool_active() == "Trim",
          "tool=%r" % (tool_active(),))
    check("s10_trim_prompt", "trim" in create_prompt().lower(),
          "prompt=%r" % (create_prompt(),))
    t0 = time.time()
    click_at(v(-60, 100))
    check("s10_trim_click_middle", poll(
        lambda: ends_near(sk, 0, (-100, 100), (-80, 100)), timeout=5.0),
        "geo0=%s" % (line_ends(sk, 0),))
    check("s10_trim_click_split", len(sk.Geometry) == 7
          and ends_near(sk, 6, (-40, 100), (-20, 100)),
          "ngeom=%d geo6=%s" % (len(sk.Geometry),
                                line_ends(sk, 6) if len(sk.Geometry) > 6
                                else None))
    check("s10_trim_click_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s10_trim_stays_active", tool_active() == "Trim")

    # --- (1b) Trim click on empty space: nothing happens -----------------
    n_before = len(sk.Geometry)
    click_at(v(-10, 115))
    check("s10_trim_empty_noop", len(sk.Geometry) == n_before
          and tool_active() == "Trim")

    # --- (2) Trim hold-and-drag across L1 and L2 ------------------------
    # Drag line (-90,115) -> (-30,85) crosses L1 at (-80,110) and L2
    # at (-40,90); both are interior points (L1/L2 span y 80..120).
    # L1 is crossed by L0 at (-80,100): the 100..120 piece goes.
    # L2 is crossed by L0 at (-40,100): the 80..100 piece goes.
    t0 = time.time()
    drag_to([v(-90, 115), v(-80, 110), v(-70, 105), v(-60, 100),
             v(-50, 95), v(-40, 90), v(-30, 85)])
    check("s10_trim_drag_l1", poll(
        lambda: ends_near(sk, 1, (-80, 80), (-80, 100)), timeout=5.0),
        "geo1=%s" % (line_ends(sk, 1),))
    check("s10_trim_drag_l2", ends_near(sk, 2, (-40, 100), (-40, 120)),
          "geo2=%s" % (line_ends(sk, 2),))
    check("s10_trim_drag_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s10_trim_drag_stays_active", tool_active() == "Trim")
    esc_tool()
    check("s10_trim_esc_ends", tool_active() is None)

    # --- (3) Extend click: L3 to L4 --------------------------------------
    Gui.runCommand("Modern_Extend")
    settle(0.5)
    check("s10_extend_armed", tool_active() == "Extend",
          "tool=%r" % (tool_active(),))
    check("s10_extend_prompt", "extend" in create_prompt().lower(),
          "prompt=%r" % (create_prompt(),))
    t0 = time.time()
    click_at(v(-75, 140))
    check("s10_extend_click", poll(
        lambda: ends_near(sk, 3, (-100, 140), (-40, 140)), timeout=5.0),
        "geo3=%s" % (line_ends(sk, 3),))
    check("s10_extend_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s10_extend_stays_active", tool_active() == "Extend")

    # --- (4) Extend with no target: refused, geometry unchanged ----------
    ends_before = line_ends(sk, 4)
    click_at(v(-40, 155))
    settle(0.5)
    check("s10_extend_no_target_prompt",
          create_prompt().startswith(
              "Click an edge near the end to extend"),
          "prompt=%r" % (create_prompt(),))
    check("s10_extend_no_target_unchanged",
          line_ends(sk, 4) == ends_before)
    esc_tool()
    check("s10_extend_esc_ends", tool_active() is None)

    # --- (5) Break click: circle at its top ------------------------------
    Gui.runCommand("Modern_Break")
    settle(0.5)
    check("s10_break_armed", tool_active() == "Break",
          "tool=%r" % (tool_active(),))
    check("s10_break_prompt", "split" in create_prompt().lower()
          or "break" in create_prompt().lower(),
          "prompt=%r" % (create_prompt(),))
    t0 = time.time()
    click_at(v(-70, 130))
    settle(0.5)
    check("s10_break_circle", poll(
        lambda: len(sk.Geometry) == 7
        and sk.Geometry[5].TypeId == "Part::GeomArcOfCircle",
        timeout=5.0), "ngeom=%d type=%s"
        % (len(sk.Geometry),
           sk.Geometry[5].TypeId if len(sk.Geometry) > 5 else None))
    g5 = sk.Geometry[5]
    # The split point is the PROJECTION of the click onto the
    # circle: the QTest click lands up to ~half a pixel off the
    # exact top (0.16 mm here), so the ends are checked at the
    # S4 0.5 mm endpoint tolerance, plus the product claim that
    # the split circle is ONE arc whose start == end.
    check("s10_break_circle_ends",
          (g5.StartPoint.sub(v(-70, 130))).Length < 0.5
          and (g5.EndPoint.sub(v(-70, 130))).Length < 0.5
          and (g5.StartPoint.sub(g5.EndPoint)).Length < 1e-6,
          "%s %s" % (g5.StartPoint, g5.EndPoint))
    check("s10_break_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s10_break_stays_active", tool_active() == "Break")

    # --- (6) Break near an endpoint: refused ------------------------------
    ends_before = line_ends(sk, 3)
    click_at(v(-99.5, 140))
    settle(0.5)
    check("s10_break_endpoint_prompt", "endpoint" in create_prompt(),
          "prompt=%r" % (create_prompt(),))
    check("s10_break_endpoint_unchanged",
          line_ends(sk, 3) == ends_before)
    esc_tool()
    check("s10_break_esc_ends", tool_active() is None)

    # --- (7) commands registered ------------------------------------------
    # FreeCADGui has no getCommand (it is Gui.Command.getCommand);
    # listCommands is the module-level registry read.
    check("s10_commands_registered",
          all("Modern_%s" % name in Gui.listCommands()
              for name in ("Trim", "Extend", "Break")))

    finish()



try:
    main()
except Exception:
    import traceback as _tb
    try:
        check("s10_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
