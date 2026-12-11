# verify_s12_gui.py — Modern Display sketch S12 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s12-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s12_gui.py
# Modelled on verify_s11_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S12 DoD (plan §S12): Mirror (wire in, symmetry constraints
# offered); Rectangular Pattern in-canvas (parametric stock array);
# Circular Pattern as computed copies with the non-parametric
# limitation stated in the panel (C-SK2); Move / Scale / Copy drag
# behaviour. Camera height 400; fixture geometry lives in the
# x -100..-20, y 100..170 zone — the LEFT half of the view,
# because of the S9 _last_mouse_qt right-half recording gap.
# The arm click and the commit click are always > 5 px apart (the
# double-click fallback in _on_create_click swallows a second click
# within 350 ms / 5 px) and the gate settles between them.
# Includes one probe for the S11 ep-4 move mystery: a QTest move
# to a point covered by the value box (the box is expected to
# swallow it, so _last_mouse_qt stays stale; a move to a free
# point updates it).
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s12_gui.results"), "w")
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
        "VERIFY_S12_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S12_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
    # The prompt lives in the palette note — except for tools
    # with a custom Feature Options widget (Mirror), whose label
    # _set_create_prompt writes to instead. Read the custom
    # label first when it is set, the palette note otherwise.
    try:
        m = mgr()
        lab = getattr(m, "_create_prompt_label", None)
        if lab is not None:
            try:
                lab.objectName()
                return lab.text()
            except Exception:
                pass
    except Exception:
        pass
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


def last_mouse_qt():
    try:
        m = mgr()
        q = m._last_mouse_qt
        if q is None:
            return None
        return (q.x(), q.y())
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
    """Float from a box field text ('5.0000 mm', '360.00 deg', '4')."""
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


def press_enter_capture_prompt(key, needle, timeout=0.5):
    """Press Enter in a box field and capture the prompt text
    before the next tick overwrites it. The commit message is set
    synchronously by the key event, but the 100 ms tick's
    snap-hint refresh rewrites the prompt from the phase text —
    so a settle() after Enter would only ever see the phase
    prompt. The loop sleeps without pumping the event loop, so
    no tick can fire between the Enter and the read. Returns the
    captured text ("" when the needle never appeared)."""
    edit = box_field_edit(key)
    if edit is None:
        return ""
    QTest.keyClick(edit, QtCore.Qt.Key_Return)
    end = time.time() + timeout
    while time.time() < end:
        try:
            txt = create_prompt()
        except Exception:
            txt = ""
        if needle in txt:
            return txt
        time.sleep(0.01)
    return txt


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


def find_line(sk, p1, p2, tol=0.5):
    """First non-construction line with the endpoints (the
    pattern/array displacement lines are construction and must
    not match)."""
    for gid, g in enumerate(sk.Geometry):
        if g.TypeId == "Part::GeomLineSegment":
            try:
                if sk.getConstruction(gid):
                    continue
            except Exception:
                pass
            if ends_near(sk, gid, p1, p2, tol):
                return gid
    return None


def find_circle(sk, center, radius, tol=0.5):
    for gid, g in enumerate(sk.Geometry):
        if g.TypeId == "Part::GeomCircle":
            try:
                if sk.getConstruction(gid):
                    continue
            except Exception:
                pass
            if (g.Center.sub(v(*center))).Length < tol \
                    and abs(float(g.Radius) - radius) < tol:
                return gid
    return None


def symmetric_count(sk):
    return sum(1 for c in sk.Constraints if c.Type == "Symmetric")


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
    check("s12_manager_started", m is not None and m._timer.isActive())
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(400.0)
    check("s12_session_started",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))

    # --- base geometry (direct adds; no inferences fire) -----------------
    # Rect A (-100,100)-(-60,120), geos 0-3; rect B
    # (-100,140)-(-60,160), geos 4-7; mirror line geo 8
    # (-40,100)-(-40,130); pattern line geo 9 (-90,170)-(-70,170);
    # circ line geo 10 (-75,110)-(-65,110); circle geo 11 centre
    # (-30,110) r=5; move/copy line geo 12 (-90,130)-(-70,130).
    seg(sk, (-100, 100), (-60, 100))   # geo 0
    seg(sk, (-60, 100), (-60, 120))    # geo 1
    seg(sk, (-60, 120), (-100, 120))   # geo 2
    seg(sk, (-100, 120), (-100, 100))  # geo 3
    seg(sk, (-100, 140), (-60, 140))   # geo 4
    seg(sk, (-60, 140), (-60, 160))    # geo 5
    seg(sk, (-60, 160), (-100, 160))   # geo 6
    seg(sk, (-100, 160), (-100, 140))  # geo 7
    seg(sk, (-40, 100), (-40, 130))    # geo 8: mirror line
    seg(sk, (-90, 170), (-70, 170))    # geo 9: pattern line
    seg(sk, (-75, 110), (-65, 110))    # geo 10: circ line
    sk.addGeometry(Part.Circle(v(-30, 110), App.Vector(0, 0, 1), 5),
                   False)               # geo 11: circle
    seg(sk, (-90, 130), (-70, 130))    # geo 12: move/copy line
    doc.recompute()
    settle(0.5)
    check("s12_base_placed", len(sk.Geometry) == 13)

    # --- (1) Mirror rect A about x=-40 ------------------------------------
    Gui.runCommand("Modern_SketchMirror")
    settle(0.5)
    check("s12_mirror_tool", tool_active() == "Mirror",
          "tool=%r" % (tool_active(),))
    check("s12_mirror_prompt_line", "mirror about" in
          create_prompt().lower(), "prompt=%r" % (create_prompt(),))
    t0 = time.time()
    click_at(v(-40, 115))
    check("s12_mirror_line_picked", poll(
        lambda: m._create is not None
        and m._create.get("mirror_line") == 8, timeout=5.0),
        "mirror_line=%r" % ((m._create or {}).get("mirror_line"),))
    check("s12_mirror_box", poll(box_visible, timeout=5.0))
    check("s12_mirror_box_title", "Mirror" in box_title(),
          "title=%r" % (box_title(),))
    check("s12_mirror_count_0", poll(
        lambda: box_field_value("selected") == 0, timeout=5.0),
        "field=%r" % (box_field_text("selected"),))
    click_at(v(-80, 100))
    click_at(v(-60, 110))
    click_at(v(-80, 120))
    click_at(v(-100, 110))
    check("s12_mirror_count_4", poll(
        lambda: box_field_value("selected") == 4, timeout=5.0),
        "field=%r" % (box_field_text("selected"),))
    check("s12_mirror_prompt_enter", "Enter" in create_prompt(),
          "prompt=%r" % (create_prompt(),))

    # --- probe: the S11 ep-4 move mystery ---------------------------------
    # The value box is visible near the last click. Move the mouse
    # to a point the box covers: the box is expected to swallow
    # the move, so _last_mouse_qt stays stale (the S11 ep-4
    # observation). A move to a free point must update it.
    box = dim_box()
    try:
        center = box.rect().center()
        gpos = box.mapToGlobal(center)
        gl = gl_widget()
        box_qt = gl.mapFromGlobal(gpos)
    except Exception:
        box_qt = None
    if box_qt is not None:
        before = last_mouse_qt()
        QTest.mouseMove(gl_widget(), box_qt)
        settle(0.5)
        after = last_mouse_qt()
        check("s12_probe_boxcovered_move_stale", after == before,
              "before=%s after=%s (box swallows the move)"
              % (before, after))
        send_mouse_move(gl_widget(), to_gl_local(v(-90, 105)))
        settle(0.5)
        after2 = last_mouse_qt()
        check("s12_probe_boxfree_move_updates", after2 != before
              and after2 is not None,
              "before=%s after=%s" % (before, after2))
    else:
        check("s12_probe_boxcovered_move_stale", False,
              "could not locate the box")

    # The Enter commits the mirror; the commit message is
    # captured before the tick overwrites it (see
    # press_enter_capture_prompt). It carries the free-line
    # warning, which the later check reads from the capture.
    mirror_msg = press_enter_capture_prompt("selected", "Mirrored")
    check("s12_mirror_enter", "Mirrored 4 geometries" in mirror_msg,
          "prompt=%r" % mirror_msg)
    check("s12_mirror_rect", poll(
        lambda: find_line(sk, (-20, 100), (20, 100)) is not None
        and find_line(sk, (-20, 100), (-20, 120)) is not None
        and find_line(sk, (-20, 120), (20, 120)) is not None
        and find_line(sk, (20, 120), (20, 100)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_mirror_symmetric_8", symmetric_count(sk) == 8,
          "symmetric=%d" % symmetric_count(sk))
    check("s12_mirror_warns_free_line", "not constrained" in
          mirror_msg,
          "prompt=%r" % mirror_msg)
    check("s12_mirror_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s12_mirror_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s12_mirror_stays_active", tool_active() == "Mirror")
    esc_tool()
    check("s12_mirror_esc_ends", tool_active() is None)

    # --- (2) Rectangular Pattern: 3 cols x 2 rows, drag + typed ----------
    Gui.runCommand("Modern_SketchRectPattern")
    settle(0.5)
    check("s12_rect_tool", tool_active() == "RectPattern",
          "tool=%r" % (tool_active(),))
    t0 = time.time()
    click_at(v(-80, 170))
    check("s12_rect_selected", poll(
        lambda: len((m._create or {}).get("selection") or []) == 1,
        timeout=5.0))
    check("s12_rect_box", poll(box_visible, timeout=5.0))
    move_to(v(-60, 170))
    check("s12_rect_live_spacing", poll(
        lambda: box_field_value("spacing") is not None
        and abs(box_field_value("spacing") - 20.0) < 0.5, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("spacing"), rec_pt()))
    check("s12_rect_type_cols", type_into_field("columns", "3"))
    check("s12_rect_type_rows", type_into_field("rows", "2"))
    # Type the spacing explicitly before Enter: the live spacing
    # the commit reads can shift under suite timing (19.58 mm
    # instead of 20 after R-3's extra strip buttons changed layout
    # settling, so the anchor click converted a fraction off).
    # The live value itself is asserted above (within 0.5 mm);
    # typed values win at commit, keeping the row geometry exact.
    type_into_field("spacing", "20")
    type_into_field("row_spacing", "20")
    check("s12_rect_enter", press_enter_on_field("spacing"))
    check("s12_rect_cols", poll(
        lambda: find_line(sk, (-70, 170), (-50, 170), 1.0) is not None
        and find_line(sk, (-50, 170), (-30, 170), 1.0) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_rect_rows", poll(
        lambda: find_line(sk, (-90, 150), (-70, 150), 1.0) is not None
        and find_line(sk, (-70, 150), (-50, 150), 1.0) is not None
        and find_line(sk, (-50, 150), (-30, 150), 1.0) is not None,
        timeout=5.0),
        "ngeom=%d cols=%r rows=%r spacing=%r prompt=%r" % (
            len(sk.Geometry), box_field_text("columns"),
            box_field_text("rows"), box_field_text("spacing"),
            create_prompt()))
    check("s12_rect_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s12_rect_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s12_rect_stays_active", tool_active() == "RectPattern")
    esc_tool()
    check("s12_rect_esc_ends", tool_active() is None)

    # --- (3) Circular Pattern: centre + line, 360 deg, count 4 -----------
    Gui.runCommand("Modern_SketchCircPattern")
    settle(0.5)
    check("s12_circ_tool", tool_active() == "CircPattern",
          "tool=%r" % (tool_active(),))
    check("s12_circ_prompt_centre", "centre" in create_prompt().lower(),
          "prompt=%r" % (create_prompt(),))
    t0 = time.time()
    click_at(v(-30, 110))
    check("s12_circ_centre_picked", poll(
        lambda: (m._create or {}).get("center") is not None
        and ((m._create["center"].sub(v(-30, 110))).Length < 0.5),
        timeout=5.0),
        "center=%r" % ((m._create or {}).get("center"),))
    click_at(v(-70, 110))
    check("s12_circ_selected", poll(
        lambda: len((m._create or {}).get("selection") or []) == 1,
        timeout=5.0))
    check("s12_circ_box", poll(box_visible, timeout=5.0))
    check("s12_circ_prompt_limitation", "not parametric" in
          create_prompt(),
          "prompt=%r" % (create_prompt(),))
    check("s12_circ_angle_360", poll(
        lambda: box_field_value("spread") is not None
        and abs(box_field_value("spread") - 360.0) < 0.5, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("spread"), rec_pt()))
    check("s12_circ_enter", press_enter_on_field("spread"))
    check("s12_circ_90", poll(
        lambda: find_line(sk, (-30, 65), (-30, 75), 1.0) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_circ_180", poll(
        lambda: find_line(sk, (5, 110), (15, 110), 1.0) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_circ_270", poll(
        lambda: find_line(sk, (-30, 145), (-30, 155), 1.0) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_circ_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s12_circ_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s12_circ_stays_active", tool_active() == "CircPattern")
    esc_tool()
    check("s12_circ_esc_ends", tool_active() is None)

    # --- (4) Move: drag geo 12 down 15 mm ---------------------------------
    Gui.runCommand("Modern_SketchMove")
    settle(0.5)
    check("s12_move_tool", tool_active() == "Move",
          "tool=%r" % (tool_active(),))
    t0 = time.time()
    drag_to([v(-80, 130), v(-80, 115)])
    check("s12_move_dragged", poll(
        lambda: find_line(sk, (-90, 115), (-70, 115)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_move_drag_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s12_move_drag_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s12_move_drag_stays_active", tool_active() == "Move")

    # --- (5) Move: typed dX=5 ----------------------------------------------
    check("s12_move_box", poll(box_visible, timeout=5.0))
    check("s12_move_type_dx", type_into_field("dx", "5"))
    check("s12_move_type_dy", type_into_field("dy", "0"))
    check("s12_move_enter", press_enter_on_field("dy"))
    check("s12_move_typed", poll(
        lambda: find_line(sk, (-85, 115), (-65, 115)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_move_typed_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    esc_tool()
    check("s12_move_esc_ends", tool_active() is None)

    # --- (6) Scale: base (-30,110), circle x2 ------------------------------
    Gui.runCommand("Modern_SketchScale")
    settle(0.5)
    check("s12_scale_tool", tool_active() == "Scale",
          "tool=%r" % (tool_active(),))
    check("s12_scale_prompt_base", "base point" in
          create_prompt().lower(), "prompt=%r" % (create_prompt(),))
    t0 = time.time()
    click_at(v(-30, 110))
    check("s12_scale_base_picked", poll(
        lambda: (m._create or {}).get("base") is not None
        and ((m._create["base"].sub(v(-30, 110))).Length < 0.5),
        timeout=5.0),
        "base=%r" % ((m._create or {}).get("base"),))
    click_at(v(-30, 115))
    check("s12_scale_selected", poll(
        lambda: len((m._create or {}).get("selection") or []) == 1,
        timeout=5.0))
    check("s12_scale_box", poll(box_visible, timeout=5.0))
    move_to(v(-30, 120))
    # Tolerance 0.15, not 0.05: the live factor divides two
    # pixel-quantised distances (the reference is only 5 mm —
    # the circle's radius — so 1 px of rounding moves it ~0.08).
    check("s12_scale_live_2", poll(
        lambda: box_field_value("factor") is not None
        and abs(box_field_value("factor") - 2.0) < 0.15, timeout=5.0),
        "field=%r rec=%s" % (box_field_text("factor"), rec_pt()))
    check("s12_scale_enter", press_enter_on_field("factor"))
    check("s12_scale_circle", poll(
        lambda: find_circle(sk, (-30, 110), 10) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_scale_old_gone", find_circle(sk, (-30, 110), 5) is None)
    check("s12_scale_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s12_scale_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s12_scale_stays_active", tool_active() == "Scale")
    esc_tool()
    check("s12_scale_esc_ends", tool_active() is None)

    # --- (7) Copy: drag geo 12 up 15 mm --------------------------------------
    Gui.runCommand("Modern_SketchCopy")
    settle(0.5)
    check("s12_copy_tool", tool_active() == "Copy",
          "tool=%r" % (tool_active(),))
    t0 = time.time()
    drag_to([v(-75, 115), v(-75, 130)])
    check("s12_copy_dragged", poll(
        lambda: find_line(sk, (-85, 130), (-65, 130)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_copy_orig_kept", find_line(sk, (-85, 115), (-65, 115))
          is not None)
    check("s12_copy_drag_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    check("s12_copy_drag_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    check("s12_copy_drag_stays_active", tool_active() == "Copy")

    # --- (8) Copy: typed dX=10 (selection kept, repeated copy) ---------------
    check("s12_copy_box", poll(box_visible, timeout=5.0))
    check("s12_copy_type_dx", type_into_field("dx", "10"))
    check("s12_copy_type_dy", type_into_field("dy", "0"))
    check("s12_copy_enter", press_enter_on_field("dy"))
    check("s12_copy_typed", poll(
        lambda: find_line(sk, (-75, 115), (-55, 115)) is not None,
        timeout=5.0),
        "ngeom=%d" % len(sk.Geometry))
    check("s12_copy_typed_solves", sk.solve() == 0
          and "Invalid" not in str(sk.State),
          "%s %s" % (sk.State, sk.solve()))
    esc_tool()
    check("s12_copy_esc_ends", tool_active() is None)

    # --- (9) commands registered -------------------------------------------
    check("s12_commands_registered",
          all("Modern_%s" % name in Gui.listCommands()
              for name in ("SketchMirror", "SketchRectPattern",
                           "SketchCircPattern", "SketchMove",
                           "SketchScale", "SketchCopy")))

    finish()



try:
    main()
except Exception:
    import traceback as _tb
    try:
        check("s12_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
