# verify_ui6_gui.py -- UI-6 contextual Sketch tab.
# Sketch-tab switch default ON (chrome switch still default
# OFF); chrome on + sketch edit appends the Sketch tab and
# makes it current, panels Create / Modify / Constraints /
# Dimensions / Configure / Inspect / Insert / Select /
# Finish Sketch in reference order, mapped to the existing
# sketch tools (constraint buttons arm the palette's
# constraint modes, unbuilt tools disabled with plain-words
# reasons), Finish Sketch prominent green and really
# closing the edit, finishing restoring the earlier tab.
# The sketch palette stays beside it.  The view cube
# flattens to the facing plane label in sketch edit; a
# click looks face-on, drag does not orbit.  Switch OFF is
# the UI-5 window exactly (no Sketch tab, cube unflattened,
# palette still the sketch home), then re-on; chrome OFF in
# sketch edit hides the ribbon and keeps the palette.
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "ui6_gui", "VERIFY_UI6_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui6_gui.%d.results" % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


def wait(seconds=0.8):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


try:
    QtCore.QTimer.singleShot(300000, _rec.finish)
except Exception:
    pass

Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_ui6")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayGuided as Guided
    import ModernDisplayRegistry as R
    import ModernDisplaySketch as Sketch

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    def dock(name):
        return mw.findChild(QtWidgets.QDockWidget, name)

    def direction():
        return Gui.ActiveDocument.ActiveView.getViewDirection()

    def close_to(vec, target, tol=0.02):
        return all(abs(a - b) <= tol
                   for a, b in zip((vec.x, vec.y, vec.z),
                                   target))

    # -- defaults: sketch tab ON, chrome OFF --------------------
    check("ui6_sketch_tab_default_on",
          Chrome.sketch_tab_enabled() is True)
    toggle = R.toggle("modern_chrome_sketch_tab")
    check("ui6_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Sketch tab"
          and toggle["object_name"] == "ModernStrip_SketchTab"
          and toggle["strip_setting"] is True)
    check("ui6_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)
    check("ui6_no_ribbon_off",
          Chrome.ribbon_widget() is None
          and dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None)
    check("ui6_ensure_noop_off",
          Chrome.ensure_chrome() is False
          and Chrome.ribbon_widget() is None)
    check("ui6_plane_labels",
          Chrome.sketch_plane_label((0, 0, 1)) == "TOP"
          and Chrome.sketch_plane_label((0, -1, 0)) == "FRONT"
          and Chrome.sketch_plane_label((1, 0, 0)) == "RIGHT"
          and Chrome.sketch_plane_label((0, 0, -1)) == "BOTTOM"
          and Chrome.sketch_plane_label((1, 1, 1)) == "SKETCH")

    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI6Doc")
    body = Guided.ensure_body(doc)
    planes = {o.Name: o for o in body.Origin.OriginFeatures}
    sk = Guided.create_sketch(
        doc, body, (planes["XY_Plane"], ""))
    import Part

    for a, b in (((-20, -15), (20, -15)),
                 ((20, -15), (20, 15)),
                 ((20, 15), (-20, 15)),
                 ((-20, 15), (-20, -15))):
        sk.addGeometry(Part.LineSegment(
            App.Vector(a[0], a[1], 0),
            App.Vector(b[0], b[1], 0)), False)
    doc.recompute()
    wait(0.8)
    view = Gui.ActiveDocument.ActiveView
    view.viewIsometric()
    wait(0.5)

    # -- chrome ON, no edit: no Sketch tab showing --------------
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    ribbon = Chrome.ribbon_widget()
    sketch_btn = ribbon._tab_buttons.get("Sketch")
    check("ui6_chrome_on_applied",
          Chrome.chrome_is_applied() is True
          and ribbon is not None)
    check("ui6_sketch_tab_hidden_no_edit",
          sketch_btn is not None
          and not sketch_btn.isVisible()
          and ribbon.current_tab == "Solid")
    check("ui6_tab_order",
          Chrome.ribbon_tab_names() == (
              "Solid", "Surface", "Mesh", "Sheet Metal",
              "Plastic", "Manage", "Utilities", "Automation",
              "Sketch"),
          "%r" % (Chrome.ribbon_tab_names(),))
    # Remember a non-Solid tab: finishing must restore it.
    ribbon.show_tab("Surface")
    wait(0.4)
    check("ui6_pre_sketch_tab_surface",
          ribbon.current_tab == "Surface")

    # -- enter sketch edit: Sketch tab current -------------------
    Gui.ActiveDocument.setEdit(sk.Name, 0)
    wait(1.2)
    check("ui6_in_sketch_edit",
          Sketch.sketch_in_edit() is sk)
    check("ui6_sketch_tab_shows_current",
          sketch_btn.isVisible() and sketch_btn.isChecked()
          and ribbon.current_tab == "Sketch",
          "current=%r" % (ribbon.current_tab,))
    panel_names = [info["name"] for info in ribbon._panel_info]
    check("ui6_panel_order",
          panel_names == ["Create", "Modify", "Constraints",
                          "Dimensions", "Configure", "Inspect",
                          "Insert", "Select", "Finish Sketch"],
          "%r" % (panel_names,))
    panels = dict(Chrome.ribbon_panels("Sketch"))
    create_labels = [t[0] for t in panels["Create"]]
    check("ui6_create_tools_order",
          create_labels == [
              "Line", "Rectangle", "Circle", "Arc", "Polygon",
              "Ellipse", "Slot", "Spline", "Conic Curve",
              "Point", "Text", "Centreline", "Mirror",
              "Circular Pattern", "Rectangular Pattern",
              "Project / Include"],
          "%r" % (create_labels,))
    modify_labels = [t[0] for t in panels["Modify"]]
    check("ui6_modify_tools_order",
          modify_labels == ["Fillet", "Chamfer", "Trim",
                            "Extend", "Break", "Offset",
                            "Sketch Scale", "Move", "Copy"],
          "%r" % (modify_labels,))
    constraint_labels = [t[0] for t in panels["Constraints"]]
    check("ui6_constraint_tools_order",
          constraint_labels == [
              "Coincident", "Parallel", "Perpendicular",
              "Horizontal/Vertical", "Equal", "Midpoint",
              "Symmetry", "Tangent", "Concentric",
              "Fix/UnFix", "Collinear", "Curvature"],
          "%r" % (constraint_labels,))
    dimension_labels = [t[0] for t in panels["Dimensions"]]
    check("ui6_dimension_tools",
          dimension_labels == ["Dimension", "Toggle Driving",
                               "Clean Up Sketch"],
          "%r" % (dimension_labels,))
    # Every mapped command is a real registered command.
    unmapped = []
    for _panel, tools in Chrome.ribbon_panels("Sketch"):
        for label, command, _reason in tools:
            if command is None:
                continue
            if command.startswith("ModernChrome"):
                continue
            if Gui.Command.get(command) is None:
                unmapped.append((label, command))
    check("ui6_tools_map_to_real_commands",
          not unmapped, "%r" % (unmapped,))
    # Unbuilt tools disabled with plain-words reasons.
    conic = None
    curvature = None
    for info in ribbon._panel_info:
        for action in info["dropdown_actions"]:
            if action.text() == "Conic Curve":
                conic = action
            if action.text() == "Curvature":
                curvature = action
    check("ui6_conic_disabled_reason",
          conic is not None and not conic.isEnabled()
          and "not available yet" in conic.toolTip())
    check("ui6_curvature_disabled_reason",
          curvature is not None and not curvature.isEnabled()
          and "not available yet" in curvature.toolTip())
    insert_actions = [a for info in ribbon._panel_info
                      if info["name"] == "Insert"
                      for a in info["dropdown_actions"]]
    check("ui6_insert_disabled_reasons",
          len(insert_actions) == 3
          and all(not a.isEnabled()
                  and "not" in a.toolTip()
                  and "available yet" in a.toolTip()
                  for a in insert_actions),
          "%r" % ([a.toolTip() for a in insert_actions],))
    palette_dock = dock("ModernSketchPaletteDock")
    check("ui6_palette_stays_beside",
          palette_dock is not None
          and palette_dock.isVisible())
    tasks_dock = dock("Tasks")
    check("ui6_tasks_hidden_in_edit",
          tasks_dock is None or not tasks_dock.isVisible())

    # -- Finish Sketch prominent ---------------------------------
    finish_btn = ribbon._tool_buttons.get("Finish Sketch")
    check("ui6_finish_prominent",
          finish_btn is not None and finish_btn.isVisible()
          and finish_btn.isEnabled()
          and "#2e7d32" in finish_btn.styleSheet()
          and finish_btn.width() >= 76,
          "btn=%r" % (finish_btn,))
    metrics = ribbon.layout_metrics()
    _rec.log("UI6_METRICS_1920 %r" % (metrics,))
    check("ui6_panels_fit_1920",
          metrics["scroll_maximum"] == 0
          and all(w > 0 for w in metrics["panel_widths"])
          and sum(metrics["panel_widths"]) <= 1920,
          "%r" % (metrics,))

    # -- view cube flattened to TOP ------------------------------
    nav = Chrome.viewcube_nav()
    check("ui6_cube_flat_top",
          nav is not None and nav.cube.flat_label == "TOP"
          and nav.cube.visible_face_labels() == ["TOP"],
          "flat=%r labels=%r" % (
              nav.cube.flat_label if nav else None,
              nav.cube.visible_face_labels() if nav else None))
    Chrome.orbit_view(35, 20)
    wait(0.5)
    dir_orbited = direction()
    # Drag on the flat cube does not orbit.
    QTest.mousePress(nav.cube, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(68, 58))
    QTest.mouseMove(nav.cube, QtCore.QPoint(108, 78))
    QTest.mouseRelease(nav.cube, QtCore.Qt.LeftButton,
                       QtCore.Qt.NoModifier,
                       QtCore.QPoint(108, 78))
    wait(0.4)
    check("ui6_flat_cube_drag_no_orbit",
          close_to(direction(),
                   (dir_orbited.x, dir_orbited.y,
                    dir_orbited.z), tol=0.01),
          "%r -> %r" % (dir_orbited, direction()))
    # Click looks straight at the sketch plane.
    QTest.mouseClick(nav.cube, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(68, 58))
    wait(0.5)
    check("ui6_flat_cube_click_face_on",
          close_to(direction(), (0, 0, -1)),
          "%r" % (direction(),))

    # -- constraint button arms the palette mode -----------------
    manager = Sketch.dimension_manager()
    coincident_btn = ribbon._tool_buttons.get("Coincident")
    check("ui6_coincident_button",
          coincident_btn is not None
          and coincident_btn.isEnabled())
    coincident_btn.click()
    wait(0.6)
    check("ui6_constraint_arms",
          manager.constraint_tool_active()
          and manager.constraint_tool_key() == "coincident",
          "key=%r" % (manager.constraint_tool_key(),))
    ribbon.refresh_sketch_tab()
    check("ui6_constraint_button_checked",
          bool(coincident_btn.isChecked()))
    coincident_btn.click()
    wait(0.6)
    check("ui6_constraint_disarms",
          not manager.constraint_tool_active())

    # -- create tool button starts the real tool -----------------
    line_btn = ribbon._tool_buttons.get("Line")
    line_btn.click()
    wait(0.8)
    check("ui6_line_tool_starts",
          manager.create_tool_active(),
          "tool=%r" % (manager.create_tool_name(),))
    manager.cancel_create_tool()
    wait(0.4)

    # -- other tabs stay clickable; poll does not yank back ------
    ribbon._tab_buttons["Solid"].click()
    wait(0.9)
    check("ui6_other_tab_clickable_in_edit",
          ribbon.current_tab == "Solid"
          and sketch_btn.isVisible()
          and Sketch.sketch_in_edit() is sk)
    sketch_btn.click()
    wait(0.6)
    check("ui6_sketch_tab_clickable_back",
          ribbon.current_tab == "Sketch")

    # -- narrow window: panels still fit, Finish reachable -------
    mw.resize(1366, 768)
    wait(0.9)
    metrics_1366 = ribbon.layout_metrics()
    _rec.log("UI6_METRICS_1366 %r" % (metrics_1366,))
    check("ui6_panels_fit_1366",
          ribbon.current_tab == "Sketch"
          and metrics_1366["scroll_maximum"] == 0
          and all(w > 0
                  for w in metrics_1366["panel_widths"]),
          "%r" % (metrics_1366,))
    mw.resize(1920, 1080)
    wait(0.9)

    # -- sizing OFF: UI-1-style sketch panels, Finish green ------
    Chrome.set_ribbon_sizing_enabled(False)
    wait(0.7)
    finish_ui1 = ribbon._tool_buttons.get("Finish Sketch")
    check("ui6_sizing_off_finish_green",
          ribbon.current_tab == "Sketch"
          and finish_ui1 is not None
          and "#2e7d32" in finish_ui1.styleSheet())
    Chrome.set_ribbon_sizing_enabled(True)
    wait(0.7)
    check("ui6_sizing_back_on",
          ribbon.current_tab == "Sketch"
          and ribbon.visible_compact is not None)

    # -- switch OFF in edit: UI-5 exactly -------------------------
    Chrome.set_sketch_tab_enabled(False)
    wait(0.9)
    check("ui6_off_param",
          Chrome.sketch_tab_enabled() is False)
    check("ui6_off_no_sketch_tab",
          not sketch_btn.isVisible()
          and ribbon.current_tab == "Surface",
          "current=%r" % (ribbon.current_tab,))
    check("ui6_off_cube_unflattened",
          nav.cube.flat_label is None)
    check("ui6_off_palette_fallback",
          palette_dock.isVisible()
          and Sketch.sketch_in_edit() is sk)
    check("ui6_off_tasks_back",
          tasks_dock is not None and tasks_dock.isVisible())
    dir_before_drag = direction()
    QTest.mousePress(nav.cube, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(68, 64))
    QTest.mouseMove(nav.cube, QtCore.QPoint(108, 74))
    QTest.mouseRelease(nav.cube, QtCore.Qt.LeftButton,
                       QtCore.Qt.NoModifier,
                       QtCore.QPoint(108, 74))
    wait(0.5)
    check("ui6_off_cube_drag_orbits_again",
          not close_to(direction(),
                       (dir_before_drag.x, dir_before_drag.y,
                        dir_before_drag.z), tol=0.05),
          "%r -> %r" % (dir_before_drag, direction()))

    # -- re-on in edit, then Finish Sketch really finishes -------
    Chrome.set_sketch_tab_enabled(True)
    wait(0.9)
    check("ui6_reon_sketch_current_flat",
          ribbon.current_tab == "Sketch"
          and sketch_btn.isVisible()
          and nav.cube.flat_label == "TOP")
    check("ui6_reon_tasks_hidden",
          tasks_dock is None or not tasks_dock.isVisible())
    finish_btn = ribbon._tool_buttons.get("Finish Sketch")
    finish_btn.click()
    wait(1.2)
    check("ui6_finish_closes_edit",
          Sketch.sketch_in_edit() is None)
    check("ui6_finish_restores_tab",
          ribbon.current_tab == "Surface"
          and not sketch_btn.isVisible(),
          "current=%r" % (ribbon.current_tab,))
    check("ui6_finish_cube_unflattened",
          nav.cube.flat_label is None)

    # -- chrome OFF in edit: palette fallback, ribbon gone -------
    Gui.ActiveDocument.setEdit(sk.Name, 0)
    wait(1.2)
    check("ui6_reenter_sketch_current",
          ribbon.current_tab == "Sketch"
          and Sketch.sketch_in_edit() is sk)
    Chrome.set_chrome_enabled(False)
    wait(1.0)
    check("ui6_chrome_off_ribbon_hidden",
          not dock(Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible()
          and Sketch.sketch_in_edit() is sk)
    check("ui6_chrome_off_palette_fallback",
          palette_dock.isVisible())
    check("ui6_chrome_off_cube_hidden",
          not nav.cube.isVisible()
          and not nav.pill.isVisible())
    check("ui6_finish_without_chrome",
          Sketch.finish_sketch() is True)
    wait(0.8)
    Chrome.set_chrome_enabled(True)
    wait(0.9)
    check("ui6_chrome_reon_restores_tab",
          ribbon.current_tab == "Surface"
          and not sketch_btn.isVisible(),
          "current=%r" % (ribbon.current_tab,))
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui6_chrome_off_final",
          Chrome.chrome_is_applied() is False)
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui6", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui6")
_rec.finish()
