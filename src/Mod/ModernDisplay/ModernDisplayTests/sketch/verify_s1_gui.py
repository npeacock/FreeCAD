# verify_s1_gui.py — Modern Display sketch S1 Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s1-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s1_gui.py
# Modelled on verify_p12_gui.py / s0_harness.py (deepest QOpenGLWidget,
# getPointOnViewport projection, QTest clicks, poll-for-outcome,
# finish() -> QApplication.quit(), never sys.exit).
# S1 DoD (plan §4): create sketch -> palette shows live status -> draw
# -> Finish returns to the feature panel; status flips Constrained ->
# Under-Constrained -> Constrained on the K01/K02/K06/K07 centreline
# episode. Plus: plane pick in the canvas (not the attachment dialog),
# view snaps face-on, per-tool Feature Options appears/vanishes,
# grid+snap one row (defaults on/on), origin-snap prompt on the
# empty sketch, S8b mounting point (hook only, no log content).
import math
import os
import sys
import time

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

PASS = []
FAIL = []
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s1_gui.results"), "w")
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
        "VERIFY_S1_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S1_GUI_RESULT PASS=%d FAIL=%d %s\n"
                   % (len(PASS), len(FAIL), FAIL))
    _RESULTS.close()
    # Shutdown order (probes s1_s4 / s1_s7d, 2026-12-07): quitting
    # with a sketch in edit or a guided panel open does NOT
    # terminate under Xvfb — leave the sketch edit and close any
    # task dialog FIRST, then close the documents.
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


def to_gl_local(v3d):
    """Project a sketch-plane 3D point to GL-widget-local pixel coords.

    CORRECTED mapping (S1 probe, Dec 6): ``getPointOnViewport`` returns
    viewport pixels with Y measured from the BOTTOM (Coin
    ``projectToScreen`` convention) — the C++ ``toQPoint`` flips it
    (``ypos = vps[1] - pnt[1] - 1``). The S0 harness's mapping omits
    the flip: its clicks land mirrored across the horizontal midline
    (it got away with it on big/symmetric targets; the P1 W1
    region-click landing on a Pad face instead of the sketch region
    is plausibly this bug). The subwindow mapToGlobal/mapFromGlobal
    step is the identity here (probe4: raw == mapped) and is skipped.
    """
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


def click_at(v3d, button=QtCore.Qt.LeftButton):
    gl = gl_widget()
    if gl is None:
        return False
    QTest.mouseClick(gl, button, QtCore.Qt.NoModifier, to_gl_local(v3d))
    Gui.updateGui()
    time.sleep(0.3)
    return True


def palette():
    import ModernDisplaySketch as S
    return S.sketch_palette()


def palette_dock():
    import ModernDisplaySketch as S
    return S.sketch_palette_dock()


def status_text():
    pal = palette()
    try:
        return pal.status_label.text() if pal is not None else None
    except Exception:
        return None


def wait_status(want, timeout=5.0):
    return poll(lambda: status_text() == want, timeout=timeout)


def face_on(sketch):
    """True when the camera looks along the sketch normal (face-on).

    Parses the Inventor camera string: view direction = R * (0,0,-1)
    for the orientation quaternion (axis, angle); |dot(view_dir,
    plane_normal)| must be ~1. The sketch normal comes from the
    sketch's Placement rotation applied to +Z.
    """
    try:
        cam = view().getCamera()
        import re
        m = re.search(
            r"orientation\s+([-\d\.eE+]+)\s+([-\d\.eE+]+)\s+"
            r"([-\d\.eE+]+)\s+([-\d\.eE+]+)", cam)
        if not m:
            return False
        ax, ay, az, ang = (float(v) for v in m.groups())
        n = math.sqrt(ax * ax + ay * ay + az * az)
        if n == 0:
            return False
        ax, ay, az = ax / n, ay / n, az / n
        # Rodrigues: rotate (0,0,-1) by (axis, angle).
        vx, vy, vz = 0.0, 0.0, -1.0
        c, s = math.cos(ang), math.sin(ang)
        rx = vx * c + (ay * vz - az * vy) * s + ax * (ax * vx + ay * vy + az * vz) * (1 - c)
        ry = vy * c + (az * vx - ax * vz) * s + ay * (ax * vx + ay * vy + az * vz) * (1 - c)
        rz = vz * c + (ax * vy - ay * vx) * s + az * (ax * vx + ay * vy + az * vz) * (1 - c)
        pl = sketch.Placement.Rotation.multVec(App.Vector(0, 0, 1))
        dot = abs(rx * pl.x + ry * pl.y + rz * pl.z)
        return dot > 0.999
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

    # --- (0) palette dock exists, hidden with no sketch in edit ---------
    dock = palette_dock()
    check("s1_palette_dock_exists", dock is not None)
    check("s1_palette_hidden_no_edit",
          dock is not None and not dock.isVisible())
    check("s1_command_registered",
          Gui.Command.get("Modern_CreateSketch") is not None)
    check("s1_s8b_mounting_point",
          palette() is not None and palette().findChild(
              QtWidgets.QGroupBox, "ModernSketchAssumptionLogSection")
          is not None
          and not palette().findChild(
              QtWidgets.QGroupBox,
              "ModernSketchAssumptionLogSection").isVisible(),
          "named empty section exists, hidden, no content")

    # --- (1) guided create: pick dialog opens ---------------------------
    t_create = time.time()
    Gui.runCommand("Modern_CreateSketch")
    settle(1.0)
    dlg = Gui.Control.activeTaskDialog()
    check("s1_pick_dialog_opens", dlg is not None)
    try:
        labels = [w.text() for w in mw().findChildren(QtWidgets.QLabel)
                  if w.isVisible() and w.text()]
        prompt = [t for t in labels if "origin plane" in t.lower()]
    except Exception:
        prompt = []
    check("s1_pick_prompt", len(prompt) >= 1, "%r" % (prompt[:1],))
    # Plane list fallback rows: XY/XZ/YZ.
    try:
        lst = mw().findChild(QtWidgets.QListWidget,
                             "ModernCreateSketchPlaneList")
        rows = [lst.item(i).text() for i in range(lst.count())]
    except Exception:
        rows = []
    check("s1_pick_list_rows", "XY plane" in rows and "XZ plane" in rows
          and "YZ plane" in rows, "%r" % (rows,))

    # --- (2) canvas click on the XY plane --------------------------------
    # Face-on to XY first (a user picks from whatever view they have;
    # the gate fixes the view so the click point is deterministic),
    # then click the centre of the plane's RENDERED quad. The quad is
    # NOT the infinite App::Plane Shape (BoundBox ±1e100) — the
    # ViewProvider draws [offset, size]^2 in the first quadrant
    # (ViewProviderPlane::updatePlaneSize: offset 8, size =
    # DatumPlaneSize 62 * DatumScale 100% by default), so its centre
    # is (35, 35, 0). (Hovering does NOT expand the quad here: the
    # hover expansion needs a preselection, and the plane face does
    # not ray-pick — probes s1_click10–13 — so the pick observer
    # hit-tests the click against the unhovered [8, 62]^2 quad.)
    xy = [f for f in body.Origin.OriginFeatures
          if getattr(f, "Role", "") == "XY_Plane"][0]
    quad_centre = App.Vector(35, 35, 0)
    try:
        view().viewTop()
        view().fitAll()
    except Exception:
        pass
    settle(0.8)
    gl = gl_widget()
    # Ray self-check: the pick observer builds the camera ray from
    # the click pixel — verify the ray through the projected quad
    # centre meets z=0 at (35, 35, 0) before trusting the click.
    raw = view().getPointOnViewport(quad_centre)
    try:
        rx, ry = int(raw[0]), int(raw[1])
    except Exception:
        rx, ry = int(raw.x), int(raw.y)
    vp = S._viewport_size()
    ray = S.camera_ray(view(), rx, ry, vp[0], vp[1]) if vp else None
    hit = (S.ray_plane_hit(ray[0], ray[1], App.Vector(0, 0, 0),
                           App.Vector(0, 0, 1)) if ray else None)
    check("s1_ray_selfcheck",
          hit is not None and abs(hit[1].x - 35.0) < 1.0
          and abs(hit[1].y - 35.0) < 1.0 and abs(hit[1].z) < 1.0,
          "raw=(%d,%d) vp=%r hit=%r" % (rx, ry, vp, hit))
    # Negative test: a click on empty space (35, -20, 0 — on-screen
    # but outside every quad) must leave the dialog open with the
    # inline "nothing there" status, not create a sketch.
    click_at(App.Vector(35, -20, 0))
    settle(0.8)
    check("s1_empty_click_stays_open",
          S.sketch_in_edit() is None
          and mw().findChild(QtWidgets.QListWidget,
                             "ModernCreateSketchPlaneList") is not None,
          "in_edit=%r" % (S.sketch_in_edit(),))
    try:
        st = mw().findChild(QtWidgets.QLabel,
                            "ModernCreateSketchStatus").text()
    except Exception:
        st = ""
    check("s1_empty_click_status",
          "Nothing to sketch on there" in st, "status=%r" % (st,))
    click_at(quad_centre)
    settle(0.8)
    sk = S.sketch_in_edit()
    check("s1_canvas_pick_creates_sketch", sk is not None,
          "in_edit=%r" % (sk,))
    if sk is None:
        # Canvas pick missed: report and stop (the list fallback is
        # not a substitute for the canvas path in this gate).
        finish()
        return
    check("s1_sketch_on_xy",
          sk.AttachmentSupport[0][0].Name == "XY_Plane"
          if getattr(sk, "AttachmentSupport", None) else False,
          "support=%r" % (getattr(sk, "AttachmentSupport", None),))
    check("s1_pick_dialog_closed",
          mw().findChild(QtWidgets.QListWidget,
                         "ModernCreateSketchPlaneList") is None,
          "the pick list widget is gone — the pick dialog closed")
    check("s1_face_on", face_on(sk),
          "camera=%r" % (view().getCamera()[:160],))
    # NOTE (fixed 2026-12-07): this used to overwrite t_create with
    # the elapsed duration, so t_flow below printed the epoch.
    t_create_s = time.time() - t_create
    App.Console.PrintMessage(
        "S1_TIMING create_sketch=%.2fs\n" % t_create_s)

    # --- (3) palette shows live status on the empty sketch ---------------
    check("s1_palette_visible_in_edit",
          poll(lambda: dock.isVisible(), timeout=3.0))
    check("s1_status_empty_constrained",
          wait_status("Constrained", timeout=3.0),
          "status=%r" % (status_text(),))
    pal = palette()
    check("s1_origin_hint_visible",
          pal is not None and pal.origin_hint.isVisible())
    check("s1_grid_default_on",
          pal is not None and pal.grid_check.isChecked())
    check("s1_snap_default_on",
          pal is not None and pal.snap_check.isChecked())
    try:
        grp = App.ParamGet(S.SKETCH_PARAM_GROUP)
        stg = grp.GetBool("SnapToGrid", False)
    except Exception:
        stg = None
    check("s1_snaptogrid_applied", stg is True, "SnapToGrid=%r" % (stg,))
    check("s1_options_hidden_idle",
          pal is not None and not pal.options_group.isVisible())

    # --- (4) Feature Options appears with a tool, vanishes on exit -------
    Gui.runCommand("Sketcher_CreateLine")
    settle(1.0)
    check("s1_options_shows_for_line",
          poll(lambda: pal.options_group.isVisible(), timeout=3.0)
          and poll(lambda: "Line" in pal.options_group.title(),
                   timeout=3.0),
          "title=%r" % (pal.options_group.title(),))
    from PySide6.QtTest import QTest as _QTest
    gl = gl_widget()
    if gl is not None:
        _QTest.keyClick(gl, QtCore.Qt.Key_Escape)
    settle(0.8)
    check("s1_options_hides_after_esc",
          poll(lambda: not pal.options_group.isVisible(), timeout=3.0))

    # --- (5) status flips on the K01/K02/K06/K07 episode ------------------
    # Geometry is added via the App API (scripted drawing, as in every
    # piece gate); the palette poll must observe the flips.
    sys.path.insert(0, "/mnt/data8tb/freecad-dev/sketch-corpus/common")
    import sketch_lib
    # K02: 2x2-in rectangle, first corner origin-snapped.
    sketch_lib.build_rect(sk, 50.8)
    doc.recompute()
    settle(0.5)
    check("s1_status_rect_constrained",
          wait_status("Constrained", timeout=5.0),
          "status=%r" % (status_text(),))
    check("s1_origin_hint_hidden_after_geo",
          pal is not None and not pal.origin_hint.isVisible())
    # K06: centreline from the right-edge midpoint, 1.00 in as drawn.
    cl = sk.addGeometry(
        Part.LineSegment(App.Vector(50.8, 25.4, 0),
                         App.Vector(76.2, 25.4, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Symmetric", 1, 1, 1, 2, cl, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", cl))
    doc.recompute()
    settle(0.5)
    check("s1_status_centreline_under",
          wait_status("Under-constrained — 1 degree of freedom left", timeout=5.0),
          "status=%r" % (status_text(),))
    # K07: dimension the line 1.25 in -> back to Constrained.
    sk.addConstraint(Sketcher.Constraint("Distance", cl, 31.75))
    doc.recompute()
    settle(0.5)
    check("s1_status_dimensioned_constrained",
          wait_status("Constrained", timeout=5.0),
          "status=%r" % (status_text(),))
    t_flow = time.time() - t_create

    # --- (6) Finish Sketch: standalone path returns to the flow (P9) ------
    pal.finish_btn.click()
    check("s1_finish_ends_edit",
          poll(lambda: S.sketch_in_edit() is None, timeout=5.0))
    check("s1_finish_palette_hides",
          poll(lambda: not dock.isVisible(), timeout=3.0))
    check("s1_flow_return_recorded",
          poll(lambda: G.LAST_FLOW_RETURN.get("sketch") == sk.Name
               and G.LAST_FLOW_RETURN.get("target") == sk.Name,
               timeout=5.0),
          "LAST_FLOW_RETURN=%r" % (G.LAST_FLOW_RETURN,))
    try:
        grp = App.ParamGet(S.SKETCH_PARAM_GROUP)
        # NOTE: GetBool with a None default RAISES (the first version
        # of this check passed None and always failed); False is the
        # fresh-HOME default and the param exists by here (it was set
        # True on entry), so this reads the real restored value.
        stg_after = grp.GetBool("SnapToGrid", False)
    except Exception:
        stg_after = None
    check("s1_snaptogrid_restored", stg_after is False,
          "SnapToGrid after close=%r (fresh HOME default False)" % (stg_after,))
    App.Console.PrintMessage(
        "S1_TIMING create_to_finish=%.2fs\n" % t_flow)

    # --- (7) Finish Sketch: guided-panel path returns to the panel (P5) ---
    Gui.runCommand("Modern_Extrude")
    settle(1.0)
    check("s1_extrude_panel_opens",
          G._active_panel is not None
          and not G._active_panel._closed)
    # The panel's own "New sketch" (plane combo defaults to XY).
    # NOTE (fixed 2026-12-07, probes s1_s7–s7d): a blind findChildren
    # search for a "New sketch" button finds the TASK STRIP's button
    # FIRST (ModernStrip_Modern_CreateSketch) — clicking it runs
    # the guided create flow while the panel is open, and its
    # setEdit blocks indefinitely (the P5-documented failure mode).
    # Click the panel's own button (GuidedPanelBase.new_sketch_btn).
    new_sketch_btn = (G._active_panel.new_sketch_btn
                      if G._active_panel is not None else None)
    check("s1_panel_new_sketch_button",
          new_sketch_btn is not None and new_sketch_btn.isVisible())
    if new_sketch_btn is not None:
        new_sketch_btn.click()
        settle(1.0)
        sk2 = S.sketch_in_edit()
        check("s1_panel_leave_enters_edit", sk2 is not None
              and sk2 is not sk)
        check("s1_palette_visible_panel_sketch",
              poll(lambda: dock.isVisible(), timeout=3.0)
              and wait_status("Constrained", timeout=3.0))
        pal2 = palette()
        pal2.finish_btn.click()
        check("s1_finish_returns_to_panel",
              poll(lambda: G._active_panel is not None
                   and not G._active_panel._closed
                   and Gui.Control.activeTaskDialog() is not None,
                   timeout=5.0))
        check("s1_returned_panel_has_sketch",
              G._active_panel is not None
              and G._active_panel.sketch is not None
              and G._active_panel.sketch.Name == sk2.Name
              if sk2 is not None else False)

    # --- (8) S8b mounting point: hook only, no log content ----------------
    # NOTE (fixed 2026-12-07): at this point no sketch is in edit, so
    # the palette DOCK is hidden (correct — the poll hides it); the
    # section's own state is what the hook owns, so assert
    # isHidden(), not isVisible() (an ancestor-hidden widget is
    # never isVisible(), even when shown).
    pal3 = palette()
    probe_label = QtWidgets.QLabel("probe log entry (gate only)")
    _assump = lambda: pal3.findChild(
        QtWidgets.QGroupBox, "ModernSketchAssumptionLogSection")
    check("s1_s8b_mount_shows_section",
          pal3 is not None
          and pal3.mount_assumption_log(probe_label)
          and _assump() is not None and not _assump().isHidden())
    check("s1_s8b_unmount_hides_section",
          pal3 is not None
          and pal3.unmount_assumption_log()
          and _assump() is not None and _assump().isHidden())
    finish()


try:
    main()
except Exception:
    import traceback as _tb
    check("s1_gate_exception", False, _tb.format_exc())
    finish()
