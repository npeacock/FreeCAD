# verify_s14_gui.py — Modern Display sketch S14 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s14-home xvfb-run -a -s "-screen 0 1920x1600x24"
#     build/debug/bin/FreeCAD /tmp/verify_s14_gui.py
# The 1600-tall screen is REQUIRED (probe6, 2026-12-08): FreeCAD's
# default main window is 1800x1454, so on a 1080-tall screen the
# palette's Visibility/View groups sit below the screen bottom and
# QTest clicks on their checkboxes never land (probe5: the click
# leaves checked=True, while the same handler called directly moves
# the layer). On 1920x1600 the whole window fits and real mouse
# clicks reach every S14 row. Slice camera centres on (-90, 140):
# the Pad is built from BaseSketch (-100,135)-(-80,145), and the
# run-3 camera (10, 5) left it out of frame (probe9).
# Modelled on verify_s13_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S14 DoD (plan §S14): per-category visibility checkboxes (Profile /
# Points / Dimensions / Constraints / Projected / Construction) that
# really toggle their category; Slice (clip above the sketch plane)
# and Look At (camera normal to the sketch plane); 3D Sketch shown
# disabled with the reason; X toggles construction while a create
# tool is active (N1); the clone centreline tool works (N2);
# construction geometry usable as references (N3, core-gated).
# Fixture (all in the LEFT half of the view — the S9
# _last_mouse_qt right-half recording gap): Sketch with rect A
# (-100,60)-(-60,80) geos 0-3, construction line (-100,70)-(-60,70)
# geo 4, point (-80,90) geo 5, Distance on geo 0, Horizontal on geo
# 0; BaseSketch (-100,135)-(-80,145) + Pad 5 mm (the Slice target).
# The arm click and the commit click are always > 5 px apart (the
# double-click fallback in _on_create_click swallows a second click
# within 350 ms / 5 px) and the gate settles 0.5 s between clicks.
import re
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
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s14_gui.results"), "w")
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
        "VERIFY_S14_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S14_GUI_RESULT PASS=%d FAIL=%d %s\n"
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


def cam_orientation():
    """(axis, angle) of the camera orientation, or None."""
    try:
        m = re.search(r"orientation\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+"
                      r"([-+0-9.eE]+)\s+([-+0-9.eE]+)", view().getCamera())
        if m is None:
            return None
        return ((float(m.group(1)), float(m.group(2)),
                 float(m.group(3))), float(m.group(4)))
    except Exception:
        return None


def is_face_on():
    ori = cam_orientation()
    if ori is None:
        return False
    _axis, angle = ori
    return abs(angle) < 0.1 or abs(angle - 2.0 * 3.14159265) < 0.1


def is_tilted():
    ori = cam_orientation()
    if ori is None:
        return False
    _axis, angle = ori
    return 0.4 < abs(angle) < 0.8


def set_camera(height=400.0, cx=0.0, cy=0.0, tilt=False):
    """Face-on (or tilted, 0.6 rad about X) orthographic camera.
    Poll-retry: probe4 showed the first setCamera after edit entry
    can be reverted once (reads face-on at 0.5 s, sticks on the
    second set) — so set until the orientation reads as requested
    (up to 6 tries)."""
    if tilt:
        ori = "  orientation 1 0 0  0.6\n"
    else:
        ori = "  orientation 0 0 1  0\n"
    cam = ("#Inventor V2.1 ascii\n\nOrthographicCamera {\n"
           "  viewportMapping ADJUST_CAMERA\n"
           "  position %s %s 100\n" % (cx, cy)
           + ori +
           "  nearDistance 1\n"
           "  farDistance 500\n"
           "  aspectRatio 1\n"
           "  focalDistance 100\n"
           "  height %s\n}\n" % height)
    want = is_tilted if tilt else is_face_on
    for _attempt in range(6):
        view().setCamera(cam)
        settle(0.5)
        if want():
            return True
    return want()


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
    settle(0.5)


def click_at_noclear(v3d):
    QTest.mouseClick(gl_widget(), QtCore.Qt.LeftButton,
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


def create_prompt():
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


def v(x, y, z=0):
    return App.Vector(x, y, z)


def seg(sk, p1, p2, construction=False):
    return sk.addGeometry(Part.LineSegment(v(*p1), v(*p2)), construction)


def line_ends(sk, geo):
    g = sk.Geometry[geo]
    return (g.StartPoint, g.EndPoint)


def vis_box(cat):
    try:
        pal = palette()
        return pal._visibility_checks[cat]
    except Exception:
        return None


def click_checkbox(box):
    """QTest click on a real checkbox (the honest UI path). The click
    goes to QPoint(10, 10) — the indicator — NOT the widget centre:
    probe7 showed a centre click on these 330 px-wide checkboxes
    delivers NO mouse events at all (spy empty, checked unchanged),
    while an indicator click fires pressed/toggled/released/clicked
    and moves the layer. (widgetAt(centre) is the checkbox itself,
    so the cause is a QTest/checkbox quirk, not an overlay.)"""
    try:
        box.show()
        palette().ensure_visible(box)
        Gui.updateGui()
        time.sleep(0.2)
        QTest.mouseClick(box, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier, QtCore.QPoint(10, 10))
        settle(0.5)
        return True
    except Exception:
        return False


def layer_of(sk, gid):
    import ModernDisplaySketch as S
    return S.geometry_visual_layer(sk, gid)


def shot(path):
    view().saveImage(path)
    time.sleep(0.3)


def nonbg_pixels(path, thr=12):
    """Non-background pixel count (step 2) — the probe3 metric."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    bg = im.getpixel((5, 5))
    w, h = im.size
    n = 0
    px = im.load()
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            p = px[x, y]
            if (abs(p[0] - bg[0]) + abs(p[1] - bg[1])
                    + abs(p[2] - bg[2]) > thr):
                n += 1
    return n


def img_diff_count(path_a, path_b, box):
    """Pixels differing (sum > 30) inside a screen box
    (x0, y0, x1, y1) between two screenshots."""
    from PIL import Image
    a = Image.open(path_a).convert("RGB")
    b = Image.open(path_b).convert("RGB")
    pa = a.load()
    pb = b.load()
    x0, y0, x1, y1 = box
    n = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            qa = pa[x, y]
            qb = pb[x, y]
            if (abs(qa[0] - qb[0]) + abs(qa[1] - qb[1])
                    + abs(qa[2] - qb[2]) > 30):
                n += 1
    return n


def pad_top_pixels(path, target=(146, 152, 158), tol=12):
    """Step-2 count of pixels near the Pad top-face colour (the
    probe3/probe9 metric: face-on plain-doc shot gave 745; the
    tilted probe3 shot gave 8174 full-res). The Pad's top face is
    the only thing in that colour, so the count is the pad."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    px = im.load()
    w, h = im.size
    n = 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            p = px[x, y]
            if (abs(p[0] - target[0]) <= tol
                    and abs(p[1] - target[1]) <= tol
                    and abs(p[2] - target[2]) <= tol):
                n += 1
    return n


def pad_screen_box():
    """Screen box (GL-local px) around the Pad's top face, from
    getPointOnViewport of its four top corners, expanded 10 px.
    The Pad is built from BaseSketch (-100,135)-(-80,145) — those
    are the corners (probe9: the run-3 box used the probe3 pad
    location (0..20, 0..10) and measured empty space)."""
    pts = [to_gl_local(v(x, y, 5)) for x, y in
           [(-100, 135), (-80, 135), (-80, 145), (-100, 145)]]
    xs = [p.x() for p in pts]
    ys = [p.y() for p in pts]
    return (min(xs) - 10, min(ys) - 10, max(xs) + 10, max(ys) + 10)


def main():
    import ModernDisplayGuided as G
    import ModernDisplaySketch as S

    Gui.activateWorkbench("ModernDisplayWorkbench")
    settle(1.0)
    doc = G.ensure_document()
    body = G.ensure_body(doc)
    doc.recompute()
    settle(0.5)

    # --- fixture ----------------------------------------------------------
    base = doc.addObject("Sketcher::SketchObject", "BaseSketch")
    body.addObject(base)
    base.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    base.MapMode = "FlatFace"
    for a, b in [((-100, 135), (-80, 135)), ((-80, 135), (-80, 145)),
                 ((-80, 145), (-100, 145)), ((-100, 145), (-100, 135))]:
        seg(base, a, b)
    doc.recompute()
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = (base, [""])
    pad.Length = 5
    body.Tip = pad
    doc.recompute()
    check("s14_pad_valid", pad.isValid() and len(pad.Shape.Solids) == 1)

    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    seg(sk, (-100, 60), (-60, 60))    # geo 0
    seg(sk, (-60, 60), (-60, 80))     # geo 1
    seg(sk, (-60, 80), (-100, 80))    # geo 2
    seg(sk, (-100, 80), (-100, 60))   # geo 3
    seg(sk, (-100, 70), (-60, 70), construction=True)  # geo 4
    sk.addGeometry(Part.Point(v(-80, 90)), False)       # geo 5
    c_dim = sk.addConstraint(Sketcher.Constraint("Distance", 0, 40.0))
    c_h = sk.addConstraint(Sketcher.Constraint("Horizontal", 0))
    doc.recompute()
    settle(0.5)
    check("s14_fixture", len(sk.Geometry) == 6
          and len(sk.Constraints) == 2)

    # --- (0) session + camera ----------------------------------------------
    m = mgr()
    check("s14_manager_started", m is not None and m._timer.isActive())
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    check("s14_session_started",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))
    check("s14_camera_face_on", set_camera(400.0))

    # --- (1) palette rows present / disabled-with-reason --------------------
    pal = palette()
    check("s14_palette_rows",
          pal is not None
          and all(vis_box(c) is not None
                  for c in S._VIS_CATEGORIES)
          and getattr(pal, "slice_check", None) is not None
          and getattr(pal, "look_at_btn", None) is not None
          and getattr(pal, "sketch3d_check", None) is not None,
          "vis=%s" % ([c for c in S._VIS_CATEGORIES
                       if vis_box(c) is not None],))
    check("s14_projected_disabled_reason",
          vis_box("Projected") is not None
          and not vis_box("Projected").isEnabled()
          and "cannot be hidden" in vis_box("Projected").toolTip()
          and "rebuilt from its link" in vis_box("Projected").toolTip(),
          "tip=%r" % (vis_box("Projected").toolTip(),))
    check("s14_3dsketch_disabled_reason",
          not pal.sketch3d_check.isEnabled()
          and "not available yet" in pal.sketch3d_check.toolTip(),
          "tip=%r" % (pal.sketch3d_check.toolTip(),))
    check("s14_vis_initial_all_checked",
          all(vis_box(c).isChecked() for c in S._VIS_CATEGORIES))

    # --- (2) visibility toggles move the mechanism --------------------------
    def vis_toggle(cat, checked):
        t0 = time.time()
        box = vis_box(cat)
        if box.isChecked() != checked:
            click_checkbox(box)
        ok = poll(lambda: box.isChecked() == checked, timeout=5.0)
        return ok, time.time() - t0

    t0 = time.time()
    ok, dt = vis_toggle("Construction", False)
    check("s14_hide_construction_layer",
          ok and poll(lambda: layer_of(sk, 4) == 2, timeout=5.0)
          and layer_of(sk, 0) == 0 and layer_of(sk, 1) == 0,
          "layer4=%s layer0=%s" % (layer_of(sk, 4), layer_of(sk, 0)))
    check("s14_hide_construction_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)
    ok, dt = vis_toggle("Construction", True)
    check("s14_show_construction_layer",
          ok and poll(lambda: layer_of(sk, 4) == 0, timeout=5.0),
          "layer4=%s" % (layer_of(sk, 4),))
    check("s14_show_construction_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)

    ok, dt = vis_toggle("Profile", False)
    check("s14_hide_profile_layer",
          ok and poll(lambda: all(layer_of(sk, g) == 2
                                  for g in range(4)), timeout=5.0)
          and layer_of(sk, 4) == 0 and layer_of(sk, 5) == 0,
          "layers=%s" % ([layer_of(sk, g) for g in range(6)],))
    check("s14_hide_profile_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)
    ok, dt = vis_toggle("Profile", True)
    check("s14_show_profile_layer",
          ok and poll(lambda: all(layer_of(sk, g) == 0
                                  for g in range(4)), timeout=5.0),
          "layers=%s" % ([layer_of(sk, g) for g in range(4)],))
    check("s14_show_profile_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)

    ok, dt = vis_toggle("Points", False)
    check("s14_hide_points_layer",
          ok and poll(lambda: layer_of(sk, 5) == 2, timeout=5.0)
          and layer_of(sk, 0) == 0,
          "layer5=%s" % (layer_of(sk, 5),))
    check("s14_hide_points_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)
    ok, dt = vis_toggle("Points", True)
    check("s14_show_points_layer",
          ok and poll(lambda: layer_of(sk, 5) == 0, timeout=5.0),
          "layer5=%s" % (layer_of(sk, 5),))
    check("s14_show_points_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)

    ok, dt = vis_toggle("Dimensions", False)
    check("s14_hide_dimensions_vspace",
          ok and poll(lambda: sk.getVirtualSpace(c_dim), timeout=5.0)
          and not sk.getVirtualSpace(c_h),
          "dim=%s h=%s" % (sk.getVirtualSpace(c_dim),
                           sk.getVirtualSpace(c_h)))
    check("s14_hide_dimensions_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)
    ok, dt = vis_toggle("Dimensions", True)
    check("s14_show_dimensions_vspace",
          ok and poll(lambda: not sk.getVirtualSpace(c_dim), timeout=5.0),
          "dim=%s" % (sk.getVirtualSpace(c_dim),))
    check("s14_show_dimensions_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)

    ok, dt = vis_toggle("Constraints", False)
    check("s14_hide_constraints_vspace",
          ok and poll(lambda: sk.getVirtualSpace(c_h), timeout=5.0)
          and not sk.getVirtualSpace(c_dim),
          "h=%s dim=%s" % (sk.getVirtualSpace(c_h),
                           sk.getVirtualSpace(c_dim)))
    check("s14_hide_constraints_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)
    ok, dt = vis_toggle("Constraints", True)
    check("s14_show_constraints_vspace",
          ok and poll(lambda: not sk.getVirtualSpace(c_h), timeout=5.0),
          "h=%s" % (sk.getVirtualSpace(c_h),))
    check("s14_show_constraints_time_le_7s", dt <= 7.0, "t=%.2fs" % dt)

    # --- (3) pixel proof: hiding geometry really hides pixels --------------
    # Baseline (all visible), then hide all three geometry categories
    # (the dimension text + axes + grid stay), then restore. The
    # count must drop materially and come back — the layer switch
    # moves pixels, not just state. Same for the dimensions hide.
    # R-12: palette notes/D-hint shrink the canvas, so zoom
    # closer for the same material pixel drop.
    set_camera(200.0)
    shot("/tmp/s14_vis_base.png")
    n_base = nonbg_pixels("/tmp/s14_vis_base.png")
    for cat in ("Profile", "Points", "Construction"):
        if vis_box(cat).isChecked():
            click_checkbox(vis_box(cat))
    check("s14_vis_all_geo_hidden_state",
          poll(lambda: all(layer_of(sk, g) == 2 for g in range(6)),
               timeout=5.0),
          "layers=%s" % ([layer_of(sk, g) for g in range(6)],))
    shot("/tmp/s14_vis_hidden.png")
    n_hidden = nonbg_pixels("/tmp/s14_vis_hidden.png")
    check("s14_vis_pixels_drop",
          n_hidden < n_base - 50,
          "base=%d hidden=%d" % (n_base, n_hidden))
    for cat in ("Profile", "Points", "Construction"):
        if not vis_box(cat).isChecked():
            click_checkbox(vis_box(cat))
    check("s14_vis_all_geo_shown_state",
          poll(lambda: all(layer_of(sk, g) == 0 for g in range(6)),
               timeout=5.0),
          "layers=%s" % ([layer_of(sk, g) for g in range(6)],))
    shot("/tmp/s14_vis_restored.png")
    n_restored = nonbg_pixels("/tmp/s14_vis_restored.png")
    check("s14_vis_pixels_restore",
          abs(n_restored - n_base) <= max(20, int(0.02 * n_base)),
          "base=%d restored=%d" % (n_base, n_restored))
    if vis_box("Dimensions").isChecked():
        click_checkbox(vis_box("Dimensions"))
    check("s14_vis_dims_hidden_state",
          poll(lambda: sk.getVirtualSpace(c_dim), timeout=5.0))
    shot("/tmp/s14_vis_nodim.png")
    n_nodim = nonbg_pixels("/tmp/s14_vis_nodim.png")
    check("s14_vis_dims_pixels_drop",
          n_nodim < n_restored - 10,
          "restored=%d nodim=%d" % (n_restored, n_nodim))
    if not vis_box("Dimensions").isChecked():
        click_checkbox(vis_box("Dimensions"))
    check("s14_vis_dims_shown_state",
          poll(lambda: not sk.getVirtualSpace(c_dim), timeout=5.0))

    # --- (4) Slice: the Pad above the plane is cut away ---------------------
    # The Pad sits at (-100..-80, 135..145) (from BaseSketch), so the
    # slice camera centres on (-90, 140) — probe9 showed the run-3
    # camera (10, 5) left the pad out of frame (y 135..145 vs the
    # visible -95..105). Metric is the probe3/probe9 pad-top colour
    # count (face-on plain-doc shot: 745 at step 2); the box diff is
    # a diagnostic only.
    set_camera(200.0, -90.0, 140.0)
    box = pad_screen_box()
    shot("/tmp/s14_slice_off.png")
    shot("/tmp/s14_slice_off2.png")
    n_off = pad_top_pixels("/tmp/s14_slice_off.png")
    n_off2 = pad_top_pixels("/tmp/s14_slice_off2.png")
    check("s14_slice_pad_visible",
          n_off > 300 and abs(n_off2 - n_off) <= max(20, n_off // 5),
          "off=%d off2=%d" % (n_off, n_off2))
    t0 = time.time()
    if not pal.slice_check.isChecked():
        click_checkbox(pal.slice_check)
    check("s14_slice_on",
          poll(lambda: S.slice_active(), timeout=5.0))
    check("s14_slice_on_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    shot("/tmp/s14_slice_on.png")
    n_on = pad_top_pixels("/tmp/s14_slice_on.png")
    d_on = img_diff_count("/tmp/s14_slice_off.png",
                          "/tmp/s14_slice_on.png", box)
    check("s14_slice_cuts_pad",
          n_on < 50,
          "on=%d off=%d boxdiff=%d box=%s" % (n_on, n_off, d_on, box))
    t0 = time.time()
    if pal.slice_check.isChecked():
        click_checkbox(pal.slice_check)
    check("s14_slice_off",
          poll(lambda: not S.slice_active(), timeout=5.0))
    check("s14_slice_off_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    shot("/tmp/s14_slice_off3.png")
    n_off3 = pad_top_pixels("/tmp/s14_slice_off3.png")
    check("s14_slice_restores_pad", n_off3 > 300,
          "off3=%d off=%d" % (n_off3, n_off))

    # --- (5) Look At: tilt, click, camera goes face-on ----------------------
    set_camera(400.0)
    check("s14_lookat_tilt_set", set_camera(400.0, 0.0, 0.0, tilt=True)
          and is_tilted(),
          "ori=%r" % (cam_orientation(),))
    t0 = time.time()
    pal.ensure_visible(pal.look_at_btn)
    QTest.mouseClick(pal.look_at_btn, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier)
    check("s14_lookat_face_on",
          poll(is_face_on, timeout=6.0),
          "ori=%r" % (cam_orientation(),))
    check("s14_lookat_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    set_camera(400.0)

    # --- (6) X toggles construction (N1) ------------------------------------
    t0 = time.time()
    m.start_create_tool("Line")
    settle(0.5)
    check("s14_x_line_tool", tool_active() == "Line",
          "tool=%r" % (tool_active(),))
    QTest.keyClick(gl_widget(), QtCore.Qt.Key_X)
    settle(0.5)
    check("s14_x_toggle_on",
          m.construction_mode() is True
          and "Construction" in create_prompt(),
          "mode=%s prompt=%r" % (m.construction_mode(), create_prompt()))
    check("s14_x_toggle_once",
          m.construction_mode() is True,
          "one keyClick must toggle exactly once (press+release dedup)")
    click_at_noclear(v(-90, 110))
    click_at_noclear(v(-70, 110))
    # Fixture has 6 geos (0-5): the new segment is geo 6.
    check("s14_x_segment_construction",
          poll(lambda: len(sk.Geometry) >= 7
               and sk.getConstruction(6), timeout=5.0),
          "geo6 constr=%s geos=%d"
          % (sk.getConstruction(6) if len(sk.Geometry) > 6 else None,
             len(sk.Geometry)))
    QTest.keyClick(gl_widget(), QtCore.Qt.Key_X)
    settle(0.5)
    check("s14_x_toggle_off",
          m.construction_mode() is False
          and "Construction" not in create_prompt(),
          "mode=%s prompt=%r" % (m.construction_mode(), create_prompt()))
    click_at_noclear(v(-50, 110))
    # Segment 2 (the chain continues from (-70,110)) is geo 7.
    check("s14_x_segment_regular",
          poll(lambda: len(sk.Geometry) >= 8
               and not sk.getConstruction(7), timeout=5.0),
          "geo7 constr=%s geos=%d"
          % (sk.getConstruction(7) if len(sk.Geometry) > 7 else None,
             len(sk.Geometry)))
    check("s14_x_solve_ok", sk.solve() == 0)
    check("s14_x_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    esc_tool()
    check("s14_x_esc_still_ends_tool", tool_active() is None)

    # --- (7) Centreline tool (N2) -------------------------------------------
    t0 = time.time()
    Gui.runCommand("Modern_SketchCentreline")
    settle(0.5)
    check("s14_centreline_tool", tool_active() == "Centreline",
          "tool=%r" % (tool_active(),))
    check("s14_centreline_prompt",
          "centreline" in create_prompt().lower(),
          "prompt=%r" % (create_prompt(),))
    # Snap off: at the R-5 1080p-fit zoom the grid-snap radius
    # pulls y=95 onto the y=100 grid line (measured).
    S.set_snap(False)
    click_at_noclear(v(-90, 95))
    check("s14_centreline_box",
          poll(box_visible, timeout=3.0),
          "box visible after first click")
    click_at_noclear(v(-70, 95))
    # Fixture 6 + 2 line segments = 8 geos: centreline is geo 8.
    check("s14_centreline_created",
          poll(lambda: len(sk.Geometry) >= 9, timeout=5.0),
          "geos=%d" % len(sk.Geometry))
    try:
        g = sk.Geometry[8]
        ends = line_ends(sk, 8)
        ok = (sk.getConstruction(8)
              and g.TypeId == "Part::GeomLineSegment"
              and ((ends[0].sub(v(-90, 95))).Length < 0.5
                   and (ends[1].sub(v(-70, 95))).Length < 0.5)
              or ((ends[0].sub(v(-70, 95))).Length < 0.5
                  and (ends[1].sub(v(-90, 95))).Length < 0.5))
    except Exception:
        ok = False
    check("s14_centreline_is_construction_line", ok,
          "ends=%r" % (line_ends(sk, 8) if len(sk.Geometry) > 8 else None,))
    check("s14_centreline_stays_active", tool_active() == "Centreline")
    check("s14_centreline_time_le_7s", time.time() - t0 <= 7.0,
          "t=%.2fs" % (time.time() - t0))
    esc_tool()
    S.set_snap(True)
    check("s14_centreline_esc_ends", tool_active() is None)
    check("s14_final_solve_ok", sk.solve() == 0)

    finish()



try:
    main()
except Exception:
    import traceback as _tb
    try:
        check("s14_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
