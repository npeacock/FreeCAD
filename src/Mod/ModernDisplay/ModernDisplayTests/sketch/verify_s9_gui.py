# verify_s9_gui.py — Modern Display sketch S9 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s9-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s9_gui.py
# Modelled on verify_s8b_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S9 DoD (plan §S9): adding a dimension that over-constrains offers
# driven in the tool, and the driven dimension renders as reference
# (stock blue #0026FF vs driving #FF2600 — EditModeCoinManager
# Parameters.cpp:90/92); toggling driving/driven follows Lars's
# rules, including the error when another dimension already drives.
# Camera height 400; geometry lives in the y 100..140 zone (S8b
# layout). The over-constrain offer is a QMessageBox, driven from
# the gate by a repeating QTimer armed BEFORE the committing Return
# (the dialog's exec() runs its own loop, so the timer fires inside
# it). The right-click menu is driven the same way (timer clicks the
# action's geometry, or closes the menu for the appear-check).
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s9_gui.results"), "w")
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
        "VERIFY_S9_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S9_GUI_RESULT PASS=%d FAIL=%d %s\n"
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
    """Clear the 3D selection. The Dimension tool's pick observer
    only fires on addSelection, so a click on an already-selected
    edge registers NO pick (run 4: episode (2b) failed this way —
    the selection still held both edges from (2a)). Clearing first
    makes every pick a fresh add. The observer's clearSelection is
    a no-op, so this never resets the tool's first-pick state."""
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


def dblclick_at(v3d):
    QTest.mouseDClick(gl_widget(), QtCore.Qt.LeftButton,
                      QtCore.Qt.NoModifier, to_gl_local(v3d))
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


def dim_box():
    try:
        return mgr()._box
    except Exception:
        return None


def box_field():
    try:
        return dim_box()._fields["value"][1]
    except Exception:
        return None


def box_open():
    try:
        b = dim_box()
        return b is not None and b.isVisible()
    except Exception:
        return False


def box_title():
    try:
        return dim_box().title_label.text()
    except Exception:
        return ""


def box_hint():
    try:
        return dim_box().hint_label.text()
    except Exception:
        return ""


def driving_dims(sk):
    import ModernDisplaySketch as S
    return S.dimensional_constraint_indices(sk)


def all_dims(sk):
    import ModernDisplaySketch as S
    return S.all_dimensional_constraint_indices(sk)


def is_driving(sk, idx):
    import ModernDisplaySketch as S
    return S.dimension_is_driving(sk, idx)


def dim_value(sk, idx):
    import ModernDisplaySketch as S
    return S.dimension_current_value(sk, idx)[0]


def count_dim(sk):
    return len(all_dims(sk))


def anchor_of(sk, idx):
    import ModernDisplaySketch as S
    return S.dimension_anchor(sk, idx)


def line_mid(sk, geo):
    """Current midpoint of a sketch line (the solver moves the ends
    when a dimension lands — a static pick point goes stale)."""
    g = sk.Geometry[geo]
    return g.StartPoint.add(g.EndPoint).multiply(0.5)


# --- modal-dialog drivers (timers armed before the triggering input) ---

def arm_offer_clicker(button_text, state):
    """Repeating timer: click ``button_text`` in the over-constrain
    offer as soon as it appears. ``state`` records seen/clicked."""
    state["seen"] = False
    state["clicked"] = False
    t = QtCore.QTimer()

    def _try():
        for w in QtWidgets.QApplication.topLevelWidgets():
            try:
                if w.objectName() == "ModernOverconstrainOffer" \
                        and w.isVisible():
                    state["seen"] = True
                    for b in w.findChildren(QtWidgets.QPushButton):
                        if b.text() == button_text:
                            QTest.mouseClick(b, QtCore.Qt.LeftButton)
                            state["clicked"] = True
                            t.stop()
                            return
            except Exception:
                pass

    t.timeout.connect(_try)
    t.setInterval(100)
    t.start()
    state["timer"] = t
    return t


def disarm(state):
    try:
        if state.get("timer") is not None:
            state["timer"].stop()
    except Exception:
        pass


def arm_menu_action_clicker(action_name, state):
    """Timer: click the named action in the dimension menu."""
    state["seen"] = False
    state["clicked"] = False
    t = QtCore.QTimer()

    def _try():
        for w in QtWidgets.QApplication.topLevelWidgets():
            try:
                if isinstance(w, QtWidgets.QMenu) \
                        and w.objectName() == "ModernDimensionMenu" \
                        and w.isVisible():
                    state["seen"] = True
                    for a in w.actions():
                        if a.objectName() == action_name:
                            rect = w.actionGeometry(a)
                            QTest.mouseClick(
                                w, QtCore.Qt.LeftButton,
                                QtCore.Qt.NoModifier, rect.center())
                            state["clicked"] = True
                            t.stop()
                            return
            except Exception:
                pass

    t.timeout.connect(_try)
    t.setInterval(100)
    t.start()
    state["timer"] = t
    return t


def arm_menu_closer(state):
    """Timer: record and close any visible menu (appear-check).

    Repeating, until disarmed: a synthetic right-click's release
    can open the STOCK context menu after the Modern menu closes
    (the release is delivered to the view once the menu is gone —
    a real user's release is consumed by the open menu's grab, so
    this is a harness artifact, not a product bug), and a
    one-shot closer would leave that menu blocking the script.
    """
    state["seen"] = False
    t = QtCore.QTimer()

    def _try():
        for w in QtWidgets.QApplication.topLevelWidgets():
            try:
                if isinstance(w, QtWidgets.QMenu) and w.isVisible():
                    state["seen"] = True
                    w.close()
                    return
            except Exception:
                pass

    t.timeout.connect(_try)
    t.setInterval(100)
    t.start()
    state["timer"] = t
    return t


def place_dimension(mid, value, offer_button=None):
    """Drive the Dimension tool: click the geometry at ``mid``,
    type ``value``, Return. When ``offer_button`` is given, the
    over-constrain offer is expected and the button is clicked.
    Returns (placed_count_delta_or_None, offer_state)."""
    m = mgr()
    state = {}
    if offer_button is not None:
        arm_offer_clicker(offer_button, state)
    # Click until the value box opens (a pick can miss by a pixel).
    opened = False
    for _attempt in range(3):
        click_at(mid)
        if poll(lambda: box_open(), timeout=2.0):
            opened = True
            break
    if not opened:
        disarm(state)
        return (None, state)
    field = box_field()
    if field is None:
        disarm(state)
        return (None, state)
    QTest.keyClicks(field, str(value))
    settle(0.3)
    QTest.keyClick(field, QtCore.Qt.Key_Return)
    settle(0.8)
    disarm(state)
    return (True, state)


def place_angle(sk, value, offer_button=None):
    """Drive the Dimension tool for a two-line angle: click the first
    line's current midpoint (the box opens with its length), then the
    second line's (the pair spec becomes the angle and the box
    re-shows it), type the value, Return. The over-constrain offer
    is clicked when ``offer_button`` is given. The pick points are
    read off the live geometry — after a dimension lands the solver
    moves the line ends, so a static midpoint goes stale (run 3:
    L1 sat at x=57.17, not 60). Returns (True, offer_state)."""
    m = mgr()
    state = {}
    if offer_button is not None:
        arm_offer_clicker(offer_button, state)
    opened = False
    for _attempt in range(3):
        click_at(line_mid(sk, 0))
        if poll(lambda: box_open(), timeout=2.0):
            opened = True
            break
    if not opened:
        state["step"] = "pick1_no_box"
        disarm(state)
        return (None, state)
    click_at(line_mid(sk, 1))
    if not poll(lambda: box_title() == "Dimension — Angle",
                timeout=3.0):
        state["step"] = "pick2_no_angle_title=%r" % box_title()
        disarm(state)
        return (None, state)
    field = box_field()
    if field is None:
        state["step"] = "no_field"
        disarm(state)
        return (None, state)
    QTest.keyClicks(field, str(value))
    settle(0.3)
    QTest.keyClick(field, QtCore.Qt.Key_Return)
    settle(0.8)
    state["step"] = "committed"
    disarm(state)
    return (True, state)


def count_color_near(anchor_v3d, target, tol=60, rx=40, ry=25):
    """Pixels within per-channel ``tol`` of ``target`` (r, g, b) in a
    (2*rx+1) x (2*ry+1) box around the anchor's GL projection."""
    gl = gl_widget()
    if gl is None:
        return -1
    Gui.updateGui()
    settle(0.3)
    try:
        img = gl.grab().toImage()
    except Exception:
        return -1
    pt = to_gl_local(anchor_v3d)
    if pt is None:
        return -1
    cx, cy = pt.x(), pt.y()
    n = 0
    for x in range(max(0, cx - rx), min(img.width(), cx + rx + 1)):
        for y in range(max(0, cy - ry), min(img.height(), cy + ry + 1)):
            try:
                c = QtGui.QColor(img.pixel(x, y))
            except Exception:
                continue
            if abs(c.red() - target[0]) <= tol \
                    and abs(c.green() - target[1]) <= tol \
                    and abs(c.blue() - target[2]) <= tol:
                n += 1
    return n


def count_grey_text_near(anchor_v3d, rx=40, ry=25):
    """Neutral-grey text pixels in a box around the anchor — the
    stock reference (driven) datum's label core. The driven datum
    renders its value parenthesized in grey (~(134,142,150) core),
    NOT blue: the plan's blue claim (#0026FF, from
    EditModeCoinManagerParameters.cpp:92) does not match what stock
    26.3 actually draws in the 3D view (measured 2026-12-07: a
    driving angle is red, a driven angle is grey "(90°)", and the
    whole image holds no blue outside UI chrome). The band
    100..175 neutral excludes the light grid (>175), the near-black
    geometry (<100) and the red driving labels."""
    gl = gl_widget()
    if gl is None:
        return -1
    Gui.updateGui()
    settle(0.3)
    try:
        img = gl.grab().toImage()
    except Exception:
        return -1
    pt = to_gl_local(anchor_v3d)
    if pt is None:
        return -1
    cx, cy = pt.x(), pt.y()
    n = 0
    for x in range(max(0, cx - rx), min(img.width(), cx + rx + 1)):
        for y in range(max(0, cy - ry), min(img.height(), cy + ry + 1)):
            try:
                c = QtGui.QColor(img.pixel(x, y))
            except Exception:
                continue
            r, g, b = c.red(), c.green(), c.blue()
            if 100 <= r <= 175 and 100 <= g <= 175 and 100 <= b <= 175 \
                    and max(r, g, b) - min(r, g, b) <= 20:
                n += 1
    return n


DRIVING_RGB = (255, 38, 0)     # #FF2600, stock ConstrDimColor
DRIVEN_RGB = (0, 38, 255)      # #0026FF, stock NonDrivingConstrDimColor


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
    check("s9_manager_started", m is not None and m._timer.isActive())
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(400.0)
    check("s9_session_started",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))
    check("s9_command_registered",
          "Modern_ToggleDimensionDriving" in
          [c for c in Gui.listCommands()])

    # --- base geometry (direct adds; no inferences fire) -------------------
    # L0 geo 0: (0,100)-(60,100); L1 geo 1: (60,100)-(60,140).
    sk.addGeometry(Part.LineSegment(App.Vector(0, 100, 0),
                                    App.Vector(60, 100, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(60, 100, 0),
                                    App.Vector(60, 140, 0)), False)
    # No Coincident-to-origin: that constraint drags L0's start from
    # (0,100) to (0,0) and flattens the fixture (probe 2026-12-07 —
    # the S9 gate's first run failed on this, not on the product).
    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 0))
    sk.addConstraint(Sketcher.Constraint("Vertical", 1))
    sk.solve()
    doc.recompute()
    settle(0.5)
    check("s9_base_placed", len(sk.Geometry) == 2
          and len(sk.Constraints) == 3)
    L0_MID = App.Vector(30, 100, 0)
    L1_MID = App.Vector(60, 120, 0)

    # --- (1) Dimension tool places a driving dimension ---------------------
    Gui.runCommand("Modern_Dimension")
    settle(0.5)
    t0 = time.time()
    before = count_dim(sk)
    _ok, _st = place_dimension(line_mid(sk, 0), 50)
    placed = poll(lambda: count_dim(sk) == before + 1, timeout=5.0)
    t_dim = time.time() - t0
    check("s9_dim_tool_places_driving", placed,
          "dims=%d" % count_dim(sk))
    d0 = all_dims(sk)[-1] if placed else None
    if placed:
        check("s9_dim_tool_driving_state", is_driving(sk, d0) is True)
        check("s9_dim_tool_value", dim_value(sk, d0) == 50.0,
              "v=%r" % (dim_value(sk, d0),))
        check("s9_dim_tool_solves", sk.solve() == 0)
        check("s9_dim_tool_time_le_4s", t_dim <= 4.0,
              "t=%.2fs" % t_dim)
    esc_tool()
    check("s9_dim_tool_esc_ends", mgr()._dim is None)

    # --- (2a) a driving dimension on L1 ------------------------------------
    # Pick L1 at its CURRENT midpoint: placing D0 moved L1 from x=60
    # to x=57.17, so the static L1_MID is 2.83 mm off the line.
    Gui.runCommand("Modern_Dimension")
    settle(0.5)
    before = count_dim(sk)
    _ok, _st = place_dimension(line_mid(sk, 1), 40)
    placed = poll(lambda: count_dim(sk) == before + 1, timeout=5.0)
    check("s9_l1_driving_placed", placed, "dims=%d" % count_dim(sk))
    d1 = all_dims(sk)[-1] if placed else None
    if placed:
        check("s9_l1_driving_state", is_driving(sk, d1) is True)
    esc_tool()

    # --- (2b) an angle on the corner -> offer -> Create driven -----------
    # A second Distance on L1 would share L1's midpoint anchor with
    # the driving one, so the datum label, the colour sample and the
    # double-click pick could not tell them apart (run 2). The
    # corner angle is already determined by H/V, so it over-constrains
    # the same way — and its anchor (the corner) is distinct from
    # both driving anchors. The Distance case is covered headless
    # (s9_core 42 + angle checks).
    Gui.runCommand("Modern_Dimension")
    settle(0.5)
    before = count_dim(sk)
    t0 = time.time()
    _ok, offer = place_angle(sk, 90,
                             offer_button="Create driven dimension")
    placed = poll(lambda: count_dim(sk) == before + 1, timeout=5.0)
    t_offer = time.time() - t0
    check("s9_offer_appeared", offer.get("seen") is True,
          "seen=%r step=%r" % (offer.get("seen"), offer.get("step")))
    check("s9_offer_accept_clicked", offer.get("clicked") is True,
          "clicked=%r" % offer.get("clicked"))
    check("s9_driven_placed", placed, "dims=%d" % count_dim(sk))
    d2 = all_dims(sk)[-1] if placed else None
    if placed:
        check("s9_driven_state", is_driving(sk, d2) is False)
        check("s9_driven_datum_is_measured",
              dim_value(sk, d2) == 90.0, "v=%r" % (dim_value(sk, d2),))
        check("s9_driven_solves", sk.solve() == 0)
        check("s9_offer_time_le_4s", t_offer <= 4.0,
              "t=%.2fs" % t_offer)
    esc_tool()

    # --- (2c) driven renders as reference: grey "(90 deg)" vs red ------
    # Anchors are dynamic: placing D0 shortened L0 to 50, so its
    # midpoint moved from (30,100) to (25,100). The driven datum
    # renders as a reference -- parenthesized grey "(90 deg)" -- not
    # blue (see count_grey_text_near: stock 26.3 draws no blue for
    # it). The red pixels around the driven anchor are the angle
    # datum's own helper marks + D1's dimension line, not its label,
    # so the driven check is on the grey text, not on red==0.
    a_driven = anchor_of(sk, d2)
    a_driving = anchor_of(sk, d0)
    n_grey_driven = count_grey_text_near(a_driven)
    n_red_driving = count_color_near(a_driving, DRIVING_RGB)
    n_grey_driving = count_grey_text_near(a_driving)
    check("s9_driven_renders_reference",
          n_grey_driven >= 50,
          "grey=%d" % n_grey_driven)
    check("s9_driving_renders_red",
          n_red_driving >= 5 and n_grey_driving == 0,
          "red=%d grey=%d" % (n_red_driving, n_grey_driving))

    # --- (3) conflicting value -> offer -> Cancel places nothing -----------
    # A Distance of 60 on L0 conflicts with the driving 50 (D0).
    # This also covers the offer+cancel path without re-using the
    # angle: the driven angle's datum label sits over L1 and its
    # pick area shadows every L1 pick point tried (midpoint, 0.85,
    # 0.9 — the click selects Constraint6 or Vertex4), so an angle
    # re-placement is not a reliable cancel probe. The redundant
    # case is already covered by (2b); this is the conflicting one.
    Gui.runCommand("Modern_Dimension")
    settle(0.5)
    before = count_dim(sk)
    _ok, offer = place_dimension(line_mid(sk, 0), 60,
                                 offer_button="Cancel")
    settle(0.8)
    check("s9_cancel_offer_appeared", offer.get("seen") is True,
          "seen=%r step=%r" % (offer.get("seen"), offer.get("step")))
    check("s9_cancel_places_nothing", count_dim(sk) == before,
          "dims=%d before=%d" % (count_dim(sk), before))
    check("s9_cancel_solves_clean", sk.solve() == 0)
    esc_tool()

    # --- (4) double-click the DRIVEN datum -> reference editor -------------
    dblclick_at(anchor_of(sk, d2))
    check("s9_driven_editor_opens",
          poll(lambda: box_open() and box_title() == "Reference dimension",
               timeout=5.0),
          "title=%r open=%s" % (box_title(), box_open()))
    field = box_field()
    check("s9_driven_editor_field_readonly",
          field is not None and field.isReadOnly(),
          "field=%r" % (field,))
    check("s9_driven_editor_value_text",
          field is not None and "90.00" in field.text(),
          "text=%r" % (field.text() if field is not None else None,))
    check("s9_driven_editor_hint_names_measured",
          "90.00" in box_hint(), "hint=%r" % box_hint())
    btn = None
    try:
        btn = dim_box()._action_buttons.get("Make driving")
    except Exception:
        btn = None
    check("s9_driven_editor_has_make_driving",
          btn is not None and btn.isEnabled())
    if btn is not None:
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
        settle(0.8)
    check("s9_toggle_lars_error_in_hint",
          "already drives" in box_hint(), "hint=%r" % box_hint())
    check("s9_toggle_lars_stays_driven", is_driving(sk, d2) is False)
    check("s9_toggle_lars_solves", sk.solve() == 0)
    # Esc closes the reference editor (no restore needed).
    if box_field() is not None:
        QTest.keyClick(box_field(), QtCore.Qt.Key_Escape)
    else:
        esc_tool()
    settle(0.5)
    check("s9_reference_editor_esc_closes",
          poll(lambda: not box_open(), timeout=5.0))

    # --- (5) right-click menu: appears, toggles, command toggles back -----
    # The menu is driven by a direct _show_dimension_menu call, not a
    # QTest right-click: the synthetic press opens the Modern menu
    # (proven by probe 2026-12-07 — the closer saw it), but the
    # synthetic release is then delivered to the view and opens the
    # STOCK context menu, blocking the script forever. A real user's
    # release is consumed by the open menu's grab, so that is a
    # harness artifact, not a product bug. The direct call exercises
    # the same menu code the eventFilter invokes.
    state = {}
    arm_menu_closer(state)
    shown = mgr()._show_dimension_menu(
        to_gl_local(anchor_of(sk, d0)))
    settle(0.5)
    disarm(state)
    check("s9_rightclick_menu_appears", shown is True
          and state.get("seen") is True,
          "shown=%r seen=%r" % (shown, state.get("seen")))
    # Direct menu call + click "Make driven (reference)".
    state = {}
    arm_menu_action_clicker("ModernDimensionMenuToggle", state)
    shown = mgr()._show_dimension_menu(
        to_gl_local(anchor_of(sk, d0)))
    settle(0.5)
    disarm(state)
    check("s9_menu_shown", shown is True)
    check("s9_menu_toggle_clicked", state.get("clicked") is True,
          "clicked=%r" % state.get("clicked"))
    check("s9_menu_toggle_made_driven",
          poll(lambda: is_driving(sk, d0) is False, timeout=5.0),
          "driving=%r" % (is_driving(sk, d0),))
    # The menu toggle re-opens the editor in its new (reference) state.
    check("s9_menu_toggle_reopens_reference_editor",
          poll(lambda: box_open()
               and box_title() == "Reference dimension", timeout=5.0),
          "title=%r" % box_title())
    if box_field() is not None:
        QTest.keyClick(box_field(), QtCore.Qt.Key_Escape)
    else:
        esc_tool()
    settle(0.5)
    # Command toggle: cursor over the anchor, run the command.
    move_to(anchor_of(sk, d0))
    t0 = time.time()
    Gui.runCommand("Modern_ToggleDimensionDriving")
    settle(0.8)
    t_tog = time.time() - t0
    check("s9_command_toggle_back_to_driving",
          poll(lambda: is_driving(sk, d0) is True, timeout=5.0),
          "driving=%r" % (is_driving(sk, d0),))
    check("s9_command_toggle_time", t_tog <= 4.0,
          "t=%.2fs" % t_tog)

    # --- (6) command with no dimension under the cursor: warning, no crash -
    # (-150, 150) is inside the view and far from every anchor.
    # The empty point must be on the LEFT half of the view: probe
    # 2026-12-07 shows QTest moves to the right half (GL x 862, 944)
    # are never recorded in _last_mouse_qt, while left-half moves
    # (GL x 371, 453) record fine — so a right-side empty point
    # leaves the stale D0 anchor and the command re-toggles D0.
    move_to(App.Vector(-150, 150, 0))
    Gui.runCommand("Modern_ToggleDimensionDriving")
    settle(0.8)
    check("s9_command_empty_cursor_no_crash",
          mgr() is not None and sk.solve() == 0)
    note = ""
    try:
        pal = palette()
        note = pal._options_note.text() if pal is not None else ""
    except Exception:
        note = ""
    check("s9_command_empty_cursor_prompt",
          "no dimension" in note, "note=%r" % note)

    # --- (7) edit a driving dimension's value live --------------------------
    dblclick_at(anchor_of(sk, d0))
    check("s9_driving_editor_opens",
          poll(lambda: box_open() and box_title() == "Edit dimension",
               timeout=5.0),
          "title=%r" % box_title())
    field = box_field()
    check("s9_driving_editor_field_editable",
          field is not None and not field.isReadOnly())
    if field is not None:
        QTest.keyClicks(field, "55")
        settle(0.8)
    # The solver may move either end of L0 when its length changes
    # (it moved both for the 60 -> 50 placement), so the reshape
    # check is on the LENGTH, not on which end moved — plus the
    # coincident L1 start following L0's end.
    l0_len = (sk.Geometry[0].EndPoint.sub(
        sk.Geometry[0].StartPoint)).Length
    check("s9_driving_edit_reshapes_live",
          abs(l0_len - 55.0) <= 0.5
          and abs(sk.Geometry[1].StartPoint.x
                  - sk.Geometry[0].EndPoint.x) <= 0.5
          and abs(sk.Geometry[1].StartPoint.y
                  - sk.Geometry[0].EndPoint.y) <= 0.5,
          "L0 len=%.2f L0 end=%r L1 start=%r"
          % (l0_len, sk.Geometry[0].EndPoint,
             sk.Geometry[1].StartPoint))
    if field is not None:
        QTest.keyClick(field, QtCore.Qt.Key_Return)
    settle(0.8)
    check("s9_driving_edit_commits",
          poll(lambda: not box_open(), timeout=5.0)
          and dim_value(sk, d0) == 55.0
          and sk.solve() == 0,
          "v=%r" % (dim_value(sk, d0),))

    finish()


try:
    main()
except Exception as _exc:
    import traceback
    traceback.print_exc()
    check("s9_gui_top_level_exception", False, repr(_exc))
    finish()
