# verify_s11_gui.py — Modern Display sketch S11 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s11-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s11_gui.py
# Modelled on verify_s10_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S11 DoD (plan §S11): Offset with chain selection (one gesture) +
# drag manipulator + typed distance; sketch fillet / chamfer with
# in-tool radius/distance entry (typed during creation, not guessed
# and fixed afterwards). Camera height 400; fixture geometry lives
# in the x -100..-20, y 100..160 zone — the LEFT half of the view,
# because of the S9 _last_mouse_qt right-half recording gap.
# The arm click and the commit click are always > 5 px apart (the
# double-click fallback in _on_create_click swallows a second click
# within 350 ms / 5 px) and the gate settles between them.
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s11_gui.results"), "w")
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
        "VERIFY_S11_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S11_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
    try:
        m = mgr()
        if m._create is None:
            return None
        return m._create.get("tool")
    except Exception:
        return None


def tool_armed():
    try:
        m = mgr()
        if m._create is None:
            return False
        return bool(m._create.get("armed"))
    except Exception:
        return False


def rec_pt():
    """The tick's recorded cursor point (None when no move was
    ever recorded) — the diagnostic for a live value that does
    not follow a move: if this is stale, the move never reached
    the event filter."""
    try:
        import ModernDisplaySketch as S
        m = mgr()
        sk = S.sketch_in_edit()
        if sk is None:
            return None
        return S._recorded_cursor_sketch_point(
            sk, m._last_mouse_qt, m._last_mouse_vp)
    except Exception:
        return None


def dim_box():
    try:
        m = mgr()
        box = m._box if m is not None else None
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


def box_title():
    box = dim_box()
    try:
        return box.title_label.text()
    except Exception:
        return ""


def parse_mm(text):
    """Float millimetres from a box field text ('5.0000 mm')."""
    if text is None:
        return None
    try:
        return float(str(text).replace("mm", "").replace("deg", "")
                     .strip())
    except Exception:
        return None


def box_field_text(key):
    box = dim_box()
    try:
        _lab, edit = box._fields[key]
        return edit.text()
    except Exception:
        return None


def box_field_value(key):
    return parse_mm(box_field_text(key))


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
                and (e.sub(v(*p2))).Length < tol) or \
            ((s.sub(v(*p2))).Length < tol
             and (e.sub(v(*p1))).Length < tol)
    except Exception:
        return False


def find_arc(sk, radius, tol=0.5):
    for gid, g in enumerate(sk.Geometry):
        if g.TypeId == "Part::GeomArcOfCircle" \
                and abs(float(g.Radius) - radius) < tol:
            return gid
    return None


def find_line(sk, p1, p2, tol=0.5):
    for gid, g in enumerate(sk.Geometry):
        if g.TypeId == "Part::GeomLineSegment" \
                and ends_near(sk, gid, p1, p2, tol):
            return gid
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

    # --- (0) manager + sketch in edit, camera fixed ----------------------
    m = mgr()
    check("s11_manager_started", m is not None and m._timer.isActive())
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(400.0)
    check("s11_session_started",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))

    # --- base geometry (direct adds; no inferences fire) -----------------
    # Rect A (-100,100)-(-60,120), geos 0-3; rect B
    # (-100,140)-(-60,160), geos 4-7; L chain geo 8
    # (-40,100)-(-40,130) + geo 9 (-40,130)-(-20,130) with a
    # Coincident at (-40,130); lone line geo 10
    # (-40,150)-(-20,150).
    seg(sk, (-100, 100), (-60, 100))   # geo 0
    seg(sk, (-60, 100), (-60, 120))    # geo 1
    seg(sk, (-60, 120), (-100, 120))   # geo 2
    seg(sk, (-100, 120), (-100, 100))  # geo 3
    seg(sk, (-100, 140), (-60, 140))   # geo 4
    seg(sk, (-60, 140), (-60, 160))    # geo 5
    seg(sk, (-60, 160), (-100, 160))   # geo 6
    seg(sk, (-100, 160), (-100, 140))  # geo 7
    seg(sk, (-40, 100), (-40, 130))    # geo 8
    seg(sk, (-40, 130), (-20, 130))    # geo 9
    sk.addConstraint(Sketcher.Constraint("Coincident", 8, 2, 9, 1))
    seg(sk, (-40, 150), (-20, 150))    # geo 10
    doc.recompute()
    settle(0.5)
    check("s11_base_placed", len(sk.Geometry) == 11)

    # --- (1) Offset rect A outward, drag ----------------------------------
    Gui.runCommand("Modern_Offset")
    settle(0.5)
    check("s11_offset_armed_tool", tool_active() == "Offset",
          "tool=%r" % (tool_active(),))
    check("s11_offset_prompt", "offset" in create_prompt().lower(),
          "prompt=%r" % (create_prompt(),))
    t0 = time.time()
    click_at(v(-80, 100))
    check("s11_offset_arm_box", poll(box_visible, timeout=5.0))
    check("s11_offset_arm_title", "Offset" in box_title(),
          "title=%r" % (box_title(),))
    check("s11_offset_arm_default", poll(
        lambda: box_field_value("distance") is not None
        and abs(box_field_value("distance") - 5.0) < 0.01, timeout=5.0),
        "field=%r" % (box_field_text("distance"),))
    move_to(v(-70, 95))
    check("s11_offset_live_5", poll(
        lambda: box_field_value("distance") is not None
        and abs(box_field_value("distance") - 5.0) < 0.5, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("distance"), rec_pt()))
    click_at(v(-70, 95))
    check("s11_offset_rect_out", poll(
        lambda: find_line(sk, (-105, 95), (-55, 95)) is not None
        and find_line(sk, (-55, 95), (-55, 125)) is not None
        and find_line(sk, (-55, 125), (-105, 125)) is not None
        and find_line(sk, (-105, 125), (-105, 95)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s11_offset_rect_out_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s11_offset_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s11_offset_stays_active", tool_active() == "Offset"
          and not tool_armed())

    # --- (2) Offset rect A inward, typed ----------------------------------
    click_at(v(-80, 120))
    check("s11_offset_in_arm", poll(tool_armed, timeout=5.0))
    move_to(v(-80, 117))
    check("s11_offset_in_live_3", poll(
        lambda: box_field_value("distance") is not None
        and abs(box_field_value("distance") - 3.0) < 0.5, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("distance"), rec_pt()))
    check("s11_offset_in_type", type_into_field("distance", "3"))
    check("s11_offset_in_enter", press_enter_on_field("distance"))
    check("s11_offset_rect_in", poll(
        lambda: find_line(sk, (-97, 103), (-63, 103)) is not None
        and find_line(sk, (-63, 103), (-63, 117)) is not None
        and find_line(sk, (-63, 117), (-97, 117)) is not None
        and find_line(sk, (-97, 117), (-97, 103)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s11_offset_in_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s11_offset_in_stays_active", tool_active() == "Offset"
          and not tool_armed())

    # --- (3) Offset click on empty space: nothing happens ------------------
    n_before = len(sk.Geometry)
    click_at(v(-70, 110))
    settle(0.5)
    check("s11_offset_empty_prompt", "Click an edge" in create_prompt(),
          "prompt=%r" % (create_prompt(),))
    check("s11_offset_empty_noop", len(sk.Geometry) == n_before
          and tool_active() == "Offset" and not tool_armed())

    # --- (4) Offset L chain, drag ------------------------------------------
    # The drag point (-35,115) is on the CONCAVE side of the elbow
    # (inside the corner: east of the vertical leg, below the
    # horizontal leg), so the wire offsets to its concave side:
    # the vertical leg goes east (x=-35) and the horizontal leg
    # goes SOUTH (y=125), meeting at (-35,125). A convex-side
    # drag point would put the horizontal leg at y=135 instead.
    click_at(v(-40, 115))
    check("s11_offset_L_arm", poll(tool_armed, timeout=5.0))
    move_to(v(-35, 115))
    check("s11_offset_L_live_5", poll(
        lambda: box_field_value("distance") is not None
        and abs(box_field_value("distance") - 5.0) < 0.5, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("distance"), rec_pt()))
    click_at(v(-35, 115))
    check("s11_offset_L", poll(
        lambda: find_line(sk, (-35, 100), (-35, 125)) is not None
        and find_line(sk, (-35, 125), (-20, 125)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s11_offset_L_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s11_offset_L_stays_active", tool_active() == "Offset"
          and not tool_armed())

    # --- (5) Offset lone line, drag, then Esc disarm + Esc exit -----------
    click_at(v(-30, 150))
    check("s11_offset_line_arm", poll(tool_armed, timeout=5.0))
    move_to(v(-30, 155))
    check("s11_offset_line_live_5", poll(
        lambda: box_field_value("distance") is not None
        and abs(box_field_value("distance") - 5.0) < 0.5, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("distance"), rec_pt()))
    click_at(v(-30, 155))
    check("s11_offset_line", poll(
        lambda: find_line(sk, (-40, 155), (-20, 155)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    click_at(v(-30, 150))
    check("s11_offset_rearm", poll(tool_armed, timeout=5.0))
    esc_tool()
    check("s11_offset_esc_disarms", not tool_armed()
          and tool_active() == "Offset" and not box_visible(),
          "armed=%r tool=%r box=%r"
          % (tool_armed(), tool_active(), box_visible()))
    esc_tool()
    check("s11_offset_esc_ends", tool_active() is None)

    # --- (6) Fillet rect B corner (-60,140), drag ---------------------------
    Gui.runCommand("Modern_SketchFillet")
    settle(0.5)
    check("s11_fillet_armed_tool", tool_active() == "Fillet",
          "tool=%r" % (tool_active(),))
    t0 = time.time()
    click_at(v(-61, 141))
    check("s11_fillet_arm_box", poll(box_visible, timeout=5.0))
    check("s11_fillet_arm_title", "Fillet" in box_title(),
          "title=%r" % (box_title(),))
    move_to(v(-65, 145))
    check("s11_fillet_live_707", poll(
        lambda: box_field_value("radius") is not None
        and abs(box_field_value("radius") - 7.07) < 0.5, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("radius"), rec_pt()))
    click_at(v(-65, 145))
    check("s11_fillet_arc", poll(
        lambda: find_arc(sk, 7.07) is not None, timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    arc = find_arc(sk, 7.07)
    check("s11_fillet_arc_ends", arc is not None
          and ends_near(sk, arc, (-67.07, 140), (-60, 147.07), 0.5),
          "arc=%s" % ((line_ends(sk, arc) if arc is not None else None),))
    check("s11_fillet_trims", ends_near(sk, 4, (-100, 140),
                                         (-67.07, 140), 0.5)
          and ends_near(sk, 5, (-60, 147.07), (-60, 160), 0.5),
          "geo4=%s geo5=%s" % (line_ends(sk, 4), line_ends(sk, 5)))
    check("s11_fillet_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s11_fillet_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s11_fillet_stays_active", tool_active() == "Fillet"
          and not tool_armed())

    # --- (7) Fillet rect B corner (-100,160), typed -------------------------
    click_at(v(-99, 159))
    check("s11_fillet_typed_arm", poll(tool_armed, timeout=5.0))
    check("s11_fillet_typed_type", type_into_field("radius", "4"))
    check("s11_fillet_typed_enter", press_enter_on_field("radius"))
    check("s11_fillet_typed_arc", poll(
        lambda: find_arc(sk, 4.0) is not None, timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    arc = find_arc(sk, 4.0)
    check("s11_fillet_typed_ends", arc is not None
          and ends_near(sk, arc, (-96, 160), (-100, 156), 0.5),
          "arc=%s" % ((line_ends(sk, arc) if arc is not None else None),))
    check("s11_fillet_typed_trims", ends_near(sk, 6, (-96, 160),
                                              (-60, 160), 0.5)
          and ends_near(sk, 7, (-100, 156), (-100, 140), 0.5),
          "geo6=%s geo7=%s" % (line_ends(sk, 6), line_ends(sk, 7)))
    check("s11_fillet_typed_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))

    # --- (8) Fillet too big: refused, still armed, Esc x2 ------------------
    n_before = len(sk.Geometry)
    click_at(v(-61, 159))
    check("s11_fillet_big_arm", poll(tool_armed, timeout=5.0))
    check("s11_fillet_big_type", type_into_field("radius", "30"))
    check("s11_fillet_big_enter", press_enter_on_field("radius"))
    settle(0.5)
    check("s11_fillet_big_prompt", "too large" in create_prompt()
          and "max" in create_prompt(),
          "prompt=%r" % (create_prompt(),))
    check("s11_fillet_big_noop", len(sk.Geometry) == n_before
          and tool_armed())
    esc_tool()
    check("s11_fillet_esc_disarms", not tool_armed()
          and tool_active() == "Fillet" and not box_visible())
    esc_tool()
    check("s11_fillet_esc_ends", tool_active() is None)

    # --- (9) Chamfer rect B corner (-100,140), drag -------------------------
    Gui.runCommand("Modern_SketchChamfer")
    settle(0.5)
    check("s11_chamfer_armed_tool", tool_active() == "Chamfer",
          "tool=%r" % (tool_active(),))
    click_at(v(-99, 141))
    check("s11_chamfer_arm_box", poll(box_visible, timeout=5.0))
    move_to(v(-96.46, 143.54))
    check("s11_chamfer_live_5", poll(
        lambda: box_field_value("distance") is not None
        and abs(box_field_value("distance") - 5.0) < 0.5, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("distance"), rec_pt()))
    click_at(v(-96.46, 143.54))
    check("s11_chamfer_line", poll(
        lambda: find_line(sk, (-95, 140), (-100, 145)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    arc = find_arc(sk, 5.0)
    check("s11_chamfer_arc_construction", arc is not None
          and sk.getConstruction(arc) is True,
          "arc=%r" % (arc,))
    check("s11_chamfer_trims", ends_near(sk, 4, (-95, 140),
                                          (-67.07, 140), 0.5)
          and ends_near(sk, 7, (-100, 145), (-100, 156), 0.5),
          "geo4=%s geo7=%s" % (line_ends(sk, 4), line_ends(sk, 7)))
    check("s11_chamfer_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s11_chamfer_stays_active", tool_active() == "Chamfer"
          and not tool_armed())

    # --- (10) Chamfer rect B corner (-60,160), typed ------------------------
    click_at(v(-61, 159))
    check("s11_chamfer_typed_arm", poll(tool_armed, timeout=5.0))
    check("s11_chamfer_typed_type", type_into_field("distance", "4"))
    check("s11_chamfer_typed_enter", press_enter_on_field("distance"))
    check("s11_chamfer_typed_line", poll(
        lambda: find_line(sk, (-60, 156), (-64, 160)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s11_chamfer_typed_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    esc_tool()
    check("s11_chamfer_esc_ends", tool_active() is None)

    # --- (11) commands registered -------------------------------------------
    check("s11_commands_registered",
          all("Modern_%s" % name in Gui.listCommands()
              for name in ("Offset", "SketchFillet", "SketchChamfer")))

    finish()



try:
    main()
except Exception:
    import traceback as _tb
    try:
        check("s11_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
