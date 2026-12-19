# verify_ui5_gui.py -- UI-5 view cube and navigation bar.
# View-cube switch default ON (chrome switch still default
# OFF); chrome on: drawn cube top-right of the canvas with
# labelled faces, canvas's own cube hidden (no double cube),
# placeholder label gone, navigation pill bottom-centre in
# inventory order.  Cube face/edge/corner clicks snap the
# camera (direction proved), drag orbits, home returns.
# Pill orbit/pan/zoom/fit really move the camera; display
# menu changes visual style, lighting and projection;
# views menu goes to standard and saved views; grid and
# windows are disabled with plain-words reasons.  Switch
# OFF is the UI-4 window exactly (placeholder back, no cube
# or pill, canvas cube restored), then re-on; chrome OFF
# restores.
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
    "ui5_gui", "VERIFY_UI5_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui5_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_ui5")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayRegistry as R

    mw = Gui.getMainWindow()

    def dock(name):
        return mw.findChild(QtWidgets.QDockWidget, name)

    def visibility():
        snap = {"menubar": mw.menuBar().isVisible()
                if mw.menuBar() is not None else None}
        for bar in mw.findChildren(QtWidgets.QToolBar):
            snap["tb:" + bar.objectName()] = bar.isVisible()
        for d in mw.findChildren(QtWidgets.QDockWidget):
            snap["dock:" + d.objectName()] = d.isVisible()
        return snap

    def direction():
        return Gui.ActiveDocument.ActiveView.getViewDirection()

    def close_to(vec, target, tol=0.02):
        return all(abs(a - b) <= tol
                   for a, b in zip((vec.x, vec.y, vec.z),
                                   target))

    def menu_action(menu, text):
        for action in menu.actions():
            if action.text() == text:
                return action
        return None

    # -- defaults: view cube ON, chrome OFF ---------------------
    check("ui5_viewcube_default_on",
          Chrome.viewcube_enabled() is True)
    toggle = R.toggle("modern_chrome_viewcube")
    check("ui5_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"]
          == "View cube and navigation bar"
          and toggle["object_name"] == "ModernStrip_ViewCubeNav"
          and toggle["strip_setting"] is True)
    check("ui5_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)
    check("ui5_no_overlay_off",
          Chrome.viewcube_nav() is None
          and dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None)
    check("ui5_ensure_noop_off",
          Chrome.ensure_chrome() is False
          and Chrome.viewcube_nav() is None)

    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI5Doc")
    body = doc.addObject("PartDesign::Body", "Body")
    box = doc.addObject("PartDesign::AdditiveBox", "Box")
    box.Length = 40
    box.Width = 30
    box.Height = 20
    body.addObject(box)
    doc.recompute()
    wait(0.8)
    view = Gui.ActiveDocument.ActiveView
    view.fitAll()
    view.viewIsometric()
    wait(0.8)
    canvas_cube_before = view.getViewer().isEnabledNaviCube()
    before = visibility()

    # -- chrome ON: cube + pill, no double cube ------------------
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    nav = Chrome.viewcube_nav()
    check("ui5_chrome_on_applied",
          Chrome.chrome_is_applied() is True
          and nav is not None)
    check("ui5_cube_visible", nav.cube.isVisible())
    check("ui5_pill_visible", nav.pill.isVisible())
    mdi = mw.centralWidget()
    rect = mdi.activeSubWindow().geometry()
    check("ui5_cube_top_right",
          nav.cube.x() > rect.left() + rect.width() // 2
          and nav.cube.y() < rect.top() + 60,
          "cube=%r rect=%r" % (nav.cube.geometry(), rect))
    pill_centre = nav.pill.x() + nav.pill.width() // 2
    check("ui5_pill_bottom_centre",
          abs(pill_centre
              - (rect.left() + rect.width() // 2)) < 4
          and nav.pill.y() > rect.top() + rect.height() - 80,
          "pill=%r rect=%r" % (nav.pill.geometry(), rect))
    labels = nav.cube.visible_face_labels()
    check("ui5_cube_face_labels",
          set(labels) == {"TOP", "FRONT", "RIGHT"},
          "%r" % (labels,))
    placeholder = mw.findChild(
        QtWidgets.QPushButton, "ModernChromeViewCube")
    check("ui5_placeholder_gone",
          placeholder is not None
          and not placeholder.isVisible())
    check("ui5_no_double_cube",
          view.getViewer().isEnabledNaviCube() is False
          and canvas_cube_before is True)
    order = [label for label, _n, _t in Chrome._NAV_BUTTONS]
    xs = [nav.buttons[label].x() for label in order]
    check("ui5_pill_order",
          order == ["Orbit", "Fit", "Pan", "Zoom", "Display",
                    "Views", "Grid", "Windows"]
          and xs == sorted(xs)
          and all(nav.buttons[label].isEnabled()
                  for label in order),
          "%r %r" % (order, xs))

    # -- cube clicks: face, edge, corner, drag, home -------------
    faces, corners, edges = nav.cube._geometry()
    top = [c for _f, label, _n, _p, c in faces
           if label == "TOP"][0]
    QTest.mouseClick(nav.cube, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(int(top.x()), int(top.y())))
    wait(0.5)
    check("ui5_cube_face_click_top",
          close_to(direction(), (0, 0, -1)),
          "%r" % (direction(),))
    # From top, the front-top edge midpoint is a click target.
    nav.cube.update()
    _faces, _corners, edges = nav.cube._geometry()
    edge_mid = None
    for _key, (mid, projected, _a, _b) in edges.items():
        if mid == (0.0, -1.0, 1.0):
            edge_mid = projected
    QTest.mouseClick(
        nav.cube, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
        QtCore.QPoint(int(edge_mid.x()), int(edge_mid.y())))
    wait(0.5)
    check("ui5_cube_edge_click",
          close_to(direction(), (0, 0.7071, -0.7071)),
          "%r" % (direction(),))
    _faces, corners, _edges = nav.cube._geometry()
    corner = corners[(1, -1, 1)]
    QTest.mouseClick(
        nav.cube, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
        QtCore.QPoint(int(corner.x()), int(corner.y())))
    wait(0.5)
    check("ui5_cube_corner_click",
          close_to(direction(),
                   (-0.5774, 0.5774, -0.5774)),
          "%r" % (direction(),))
    dir_before_drag = direction()
    QTest.mousePress(nav.cube, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(68, 64))
    QTest.mouseMove(nav.cube, QtCore.QPoint(88, 64))
    QTest.mouseMove(nav.cube, QtCore.QPoint(108, 74))
    QTest.mouseRelease(nav.cube, QtCore.Qt.LeftButton,
                       QtCore.Qt.NoModifier,
                       QtCore.QPoint(108, 74))
    wait(0.5)
    check("ui5_cube_drag_orbits",
          not close_to(direction(),
                       (dir_before_drag.x, dir_before_drag.y,
                        dir_before_drag.z), tol=0.05),
          "%r -> %r" % (dir_before_drag, direction()))
    nav.cube.home_button.click()
    wait(0.9)
    check("ui5_cube_home",
          close_to(direction(),
                   (-0.5774, 0.5774, -0.5774)),
          "%r" % (direction(),))

    # -- pill: orbit / pan / zoom / fit ---------------------------
    dir0 = direction()
    menu_action(nav.menus["Orbit"], "Orbit left").trigger()
    wait(0.4)
    check("ui5_nav_orbit_real",
          not close_to(direction(), (dir0.x, dir0.y, dir0.z),
                       tol=0.05),
          "%r -> %r" % (dir0, direction()))
    pos0 = view.viewPosition().Base
    menu_action(nav.menus["Pan"], "Pan right").trigger()
    wait(0.4)
    pos1 = view.viewPosition().Base
    check("ui5_nav_pan_real",
          (pos1.sub(pos0)).Length > 1.0,
          "%r -> %r" % (pos0, pos1))
    camera0 = view.getCamera()
    menu_action(nav.menus["Zoom"], "Zoom in").trigger()
    wait(0.4)
    check("ui5_nav_zoom_real", view.getCamera() != camera0)
    camera1 = view.getCamera()
    nav.buttons["Fit"].click()
    wait(0.5)
    check("ui5_nav_fit_real", view.getCamera() != camera1)

    # -- display menu ----------------------------------------------
    nav.menus["Display"].aboutToShow.emit()
    display_texts = [a.text()
                     for a in nav.menus["Display"].actions()]
    check("ui5_display_menu_rows",
          display_texts[:4] == ["Shaded with edges", "Shaded",
                                 "Wireframe", "Points"]
          and "Perspective" in display_texts
          and "Flat projection" in display_texts,
          "%r" % (display_texts,))
    menu_action(nav.menus["Display"], "Wireframe").trigger()
    wait(0.4)
    check("ui5_display_style_real",
          body.ViewObject.DisplayMode == "Wireframe")
    nav.menus["Display"].aboutToShow.emit()
    menu_action(nav.menus["Display"],
                "Shaded with edges").trigger()
    wait(0.4)
    check("ui5_display_style_back",
          body.ViewObject.DisplayMode == "Flat Lines")
    nav.menus["Display"].aboutToShow.emit()
    menu_action(nav.menus["Display"],
                "Lighting from one side").trigger()
    wait(0.4)
    check("ui5_display_lighting_real",
          body.ViewObject.Lighting == "One side")
    nav.menus["Display"].aboutToShow.emit()
    env = menu_action(nav.menus["Display"],
                      "Environment lighting")
    check("ui5_display_env_disabled_reason",
          env is not None and not env.isEnabled()
          and "not available yet" in env.toolTip())
    nav.menus["Display"].aboutToShow.emit()
    menu_action(nav.menus["Display"], "Perspective").trigger()
    wait(0.4)
    check("ui5_display_perspective_real",
          view.getCameraType() == "Perspective")
    nav.menus["Display"].aboutToShow.emit()
    menu_action(nav.menus["Display"],
                "Flat projection").trigger()
    wait(0.4)
    check("ui5_display_flat_real",
          view.getCameraType() == "Orthographic")

    # -- views menu: standard + saved ------------------------------
    check("ui5_store_saved_view",
          nav.store_saved_view("Corner view") is True)
    nav.menus["Views"].aboutToShow.emit()
    view_texts = [a.text()
                  for a in nav.menus["Views"].actions()]
    check("ui5_views_menu_rows",
          view_texts[:7] == ["Home", "Top", "Front", "Right",
                              "Back", "Left", "Bottom"]
          and "Corner view" in view_texts
          and "Save current view..." in view_texts,
          "%r" % (view_texts,))
    menu_action(nav.menus["Views"], "Front").trigger()
    wait(0.9)
    check("ui5_views_standard_real",
          close_to(direction(), (0, 1, 0)),
          "%r" % (direction(),))
    nav.menus["Views"].aboutToShow.emit()
    menu_action(nav.menus["Views"], "Corner view").trigger()
    wait(0.5)
    check("ui5_views_saved_real",
          not close_to(direction(), (0, 1, 0), tol=0.05),
          "%r" % (direction(),))

    # -- grid / windows disabled with reasons -----------------------
    grid = nav.menus["Grid"].actions()[0]
    check("ui5_grid_disabled_reason",
          not grid.isEnabled()
          and "sketch" in grid.toolTip())
    windows = nav.menus["Windows"].actions()[0]
    check("ui5_windows_disabled_reason",
          not windows.isEnabled()
          and "not available yet" in windows.toolTip())

    # -- switch OFF: UI-4 exactly ------------------------------------
    Chrome.set_viewcube_enabled(False)
    wait(0.8)
    check("ui5_off_param",
          Chrome.viewcube_enabled() is False)
    check("ui5_off_no_cube_no_pill",
          not nav.cube.isVisible()
          and not nav.pill.isVisible())
    check("ui5_off_placeholder_back",
          placeholder.isVisible()
          and "not available yet" in placeholder.text())
    check("ui5_off_canvas_cube_restored",
          view.getViewer().isEnabledNaviCube()
          == canvas_cube_before)

    # -- re-on, then chrome OFF restores ------------------------------
    Chrome.set_viewcube_enabled(True)
    wait(0.8)
    check("ui5_reon_cube_and_pill",
          nav.cube.isVisible() and nav.pill.isVisible()
          and not placeholder.isVisible()
          and view.getViewer().isEnabledNaviCube() is False)
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui5_chrome_off_overlay_hidden",
          not nav.cube.isVisible()
          and not nav.pill.isVisible()
          and view.getViewer().isEnabledNaviCube()
          == canvas_cube_before)
    after = visibility()
    check("ui5_chrome_off_restores",
          all(after.get(k) == v for k, v in before.items()),
          ";".join("%s %s->%s" % (k, v, after.get(k))
                   for k, v in before.items()
                   if after.get(k) != v))
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui5", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui5")
_rec.finish()
