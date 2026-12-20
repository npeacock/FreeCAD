# verify_ui4_gui.py -- UI-4 browser completeness.
# Browser-tools switch default ON (chrome switch still
# default OFF, window untouched while chrome is off); chrome
# on: BROWSER header, three columns (name, eye, active
# marker), Document Settings (the document's own units
# and Part Design) and Named
# Views nodes, Bodies folder with the origin and its planes
# under each body, eye toggles that really show and hide,
# active-body highlighting and Make active, right-click menu
# (show/hide, isolate with exact restore, rename, move,
# delete through the delete guard), named views that save,
# go and delete, drag reorder of features with the solid
# chain relinked and volume kept, refused reorder while
# rolled back, browser tools OFF is the UI-3 browser exactly
# (one column, no header, no extra nodes, no context menu,
# no drag), tools back ON, chrome OFF restores.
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
    "ui4_gui", "VERIFY_UI4_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui4_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_ui4")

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

    def labels(item):
        return [item.child(i).text(0)
                for i in range(item.childCount())]

    def all_labels(browser):
        found = []

        def walk(item):
            found.append(item.text(0))
            for i in range(item.childCount()):
                walk(item.child(i))

        for i in range(browser.tree.topLevelItemCount()):
            walk(browser.tree.topLevelItem(i))
        return found

    def data(item):
        return item.data(0, 0x0100)

    def menu_action(menu, text):
        for action in menu.actions():
            if action.text() == text:
                return action
        return None

    # -- defaults: browser tools ON, chrome OFF --------------
    check("ui4_browser_default_on",
          Chrome.browser_tools_enabled() is True)
    toggle = R.toggle("modern_chrome_browser")
    check("ui4_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Browser tools"
          and toggle["object_name"] == "ModernStrip_BrowserTools"
          and toggle["strip_setting"] is True)
    check("ui4_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)
    check("ui4_no_chrome_docks_off",
          dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None
          and dock(Chrome.BROWSER_DOCK_OBJECT_NAME) is None)
    check("ui4_ensure_noop_off",
          Chrome.ensure_chrome() is False
          and dock(Chrome.BROWSER_DOCK_OBJECT_NAME) is None)

    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI4Doc")
    doc_name = doc.Name
    Gui.setActiveDocument(doc_name)
    body = doc.addObject("PartDesign::Body", "Body")
    box = doc.addObject("PartDesign::AdditiveBox", "Box")
    body.addObject(box)
    box.Length = 60
    box.Width = 40
    box.Height = 30
    sketch = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sketch)
    cyl = doc.addObject("PartDesign::AdditiveCylinder",
                        "Cylinder")
    body.addObject(cyl)
    cyl.Radius = 10
    cyl.Height = 50
    body.Tip = cyl
    body2 = doc.addObject("PartDesign::Body", "Body2")
    box2 = doc.addObject("PartDesign::AdditiveBox", "Box2")
    body2.addObject(box2)
    body2.Tip = box2
    doc.recompute()
    volume_before = body.Shape.Volume
    view = Gui.ActiveDocument.ActiveView
    view.setActiveObject("Body", body)
    view.viewIsometric()
    view.fitAll()
    mw.resize(1920, 1080)
    wait(0.5)
    before = visibility()

    # -- chrome ON: complete browser structure ----------------
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    browser = Chrome.browser_widget()
    browser.refresh(force=True)
    wait(0.5)
    check("ui4_chrome_on_applied",
          Chrome.chrome_is_applied() is True
          and dock(Chrome.BROWSER_DOCK_OBJECT_NAME).isVisible())
    check("ui4_header_and_columns",
          browser.header.isVisible()
          and browser.header.text() == "BROWSER"
          and browser.tree.columnCount() == 3)
    root = browser.tree.topLevelItem(0)
    check("ui4_root_children_order",
          labels(root) == ["Document Settings", "Named Views",
                           "Bodies"],
          "%r" % (labels(root),))
    settings = root.child(0)
    # Units row follows the document's own unit system:
    # the default document reads mm/kg, and the same row
    # builder on an inches/pounds document reads in/lb --
    # derived, never assumed.  Second row is Part Design.
    units_doc = App.newDocument("UI4Units")
    units_doc.UnitSystem = \
        units_doc.getEnumerationsOfProperty(
            "UnitSystem")[3]  # Imperial decimal (in, lb)
    imperial_units = Chrome._document_units_label(units_doc)
    App.closeDocument(units_doc.Name)
    check("ui4_document_settings_nodes",
          labels(settings) == ["Units: mm, kg",
                               "Part Design"]
          and imperial_units == "Units: in, lb",
          "%r imperial=%r"
          % (labels(settings), imperial_units))
    views_item = root.child(1)
    check("ui4_named_views_standard",
          labels(views_item) == ["Home", "Top", "Front",
                                 "Right", "Back", "Left",
                                 "Bottom"],
          "%r" % (labels(views_item),))
    bodies_folder = root.child(2)
    check("ui4_bodies_folder",
          labels(bodies_folder) == ["Body", "Body2"],
          "%r" % (labels(bodies_folder),))
    body_item = browser.item_for(doc_name, "Body")
    check("ui4_body_children_origin_first",
          labels(body_item) == ["Origin", "Box", "Sketch",
                                "Cylinder"],
          "%r" % (labels(body_item),))
    origin_item = body_item.child(0)
    check("ui4_origin_planes_axes",
          labels(origin_item) == ["X-axis", "Y-axis", "Z-axis",
                                  "XY-plane", "XZ-plane",
                                  "YZ-plane", "Origin-Point"],
          "%r" % (labels(origin_item),))
    check("ui4_origin_eye_off_default",
          data(origin_item)["eye"] is False
          and not body.Origin.ViewObject.Visibility)
    check("ui4_active_body_highlighted",
          data(body_item)["active"] is True
          and body_item.text(2) == "●"
          and body_item.font(0).bold()
          and data(browser.item_for(doc_name, "Body2"))["active"]
          is False)

    # -- eye toggles really show and hide ----------------------
    cyl_item = browser.item_for(doc_name, "Cylinder")
    check("ui4_eye_state_matches_model",
          data(cyl_item)["eye"]
          == bool(cyl.ViewObject.Visibility)
          and not cyl_item.icon(1).isNull())
    was_visible = bool(cyl.ViewObject.Visibility)
    browser.tree.itemClicked.emit(cyl_item, 1)
    wait(0.5)
    check("ui4_eye_click_hides",
          bool(cyl.ViewObject.Visibility) is not was_visible
          and data(browser.item_for(doc_name, "Cylinder"))["eye"]
          is not was_visible)
    browser.tree.itemClicked.emit(
        browser.item_for(doc_name, "Cylinder"), 1)
    wait(0.5)
    check("ui4_eye_click_shows_again",
          bool(cyl.ViewObject.Visibility) is was_visible)
    # Folder eye hides and shows every body's solid only:
    # the body containers stay visible and sketches keep
    # their own visibility (hands-on fix, Dec 19 2026 --
    # hiding the container hid every sketch with it).
    sketch_was = bool(sketch.ViewObject.Visibility)
    browser.tree.itemClicked.emit(
        browser.tree.topLevelItem(0).child(2), 1)
    wait(0.5)
    check("ui4_folder_eye_hides_bodies",
          bool(body.ViewObject.Visibility)
          and bool(body2.ViewObject.Visibility)
          and not box.ViewObject.Visibility
          and not cyl.ViewObject.Visibility
          and not box2.ViewObject.Visibility
          and bool(sketch.ViewObject.Visibility)
          is sketch_was)
    browser.tree.itemClicked.emit(
        browser.tree.topLevelItem(0).child(2), 1)
    wait(0.5)
    check("ui4_folder_eye_shows_bodies",
          bool(body.ViewObject.Visibility)
          and bool(body2.ViewObject.Visibility)
          and bool(cyl.ViewObject.Visibility)
          and bool(box2.ViewObject.Visibility)
          and bool(sketch.ViewObject.Visibility)
          is sketch_was)
    # click on the name still selects
    browser.tree.itemClicked.emit(
        browser.item_for(doc_name, "Box"), 0)
    wait(0.5)
    selection = [o.Name for o in Gui.Selection.getSelection()]
    check("ui4_click_selects", selection == ["Box"],
          "%r" % (selection,))

    # -- context menu shape and disabled reasons ---------------
    box_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Box"))
    box_actions = [a.text() for a in box_menu.actions()
                   if a.text()]
    check("ui4_context_menu_actions",
          box_actions == ["Hide" if box.ViewObject.Visibility
                          else "Show",
                          "Isolate", "Make active", "Rename",
                          "Move up", "Move down", "Delete"],
          "%r" % (box_actions,))
    make_active = menu_action(box_menu, "Make active")
    check("ui4_make_active_disabled_reason",
          make_active is not None
          and not make_active.isEnabled()
          and "Only a body or component"
          in make_active.toolTip())
    body_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Body"))
    check("ui4_body_move_disabled_reason",
          not menu_action(body_menu, "Move up").isEnabled()
          and "order they were created"
          in menu_action(body_menu, "Move up").toolTip()
          and menu_action(body_menu, "Make active").isEnabled())
    origin_menu = browser.menu_for_item(
        browser.item_for(doc_name, body.Origin.Name))
    check("ui4_origin_delete_disabled_reason",
          not menu_action(origin_menu, "Delete").isEnabled()
          and "cannot be deleted"
          in menu_action(origin_menu, "Delete").toolTip())
    settings_menu = browser.menu_for_item(
        browser.tree.topLevelItem(0).child(0))
    check("ui4_settings_menu_preferences",
          [a.text() for a in settings_menu.actions()]
          == ["Open preferences..."]
          and settings_menu.actions()[0].isEnabled())
    views_menu = browser.menu_for_item(
        browser.tree.topLevelItem(0).child(1))
    check("ui4_named_views_menu_save",
          [a.text() for a in views_menu.actions()]
          == ["Save current view..."])

    # -- make active through the menu ---------------------------
    body2_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Body2"))
    menu_action(body2_menu, "Make active").trigger()
    wait(0.5)
    check("ui4_make_active_real",
          view.getActiveObject("Body") is body2
          and data(browser.item_for(doc_name, "Body2"))["active"]
          is True
          and data(browser.item_for(doc_name, "Body"))["active"]
          is False)
    body_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Body"))
    menu_action(body_menu, "Make active").trigger()
    wait(0.5)
    check("ui4_make_active_back",
          view.getActiveObject("Body") is body)

    # -- isolate with exact restore ------------------------------
    body2.ViewObject.Visibility = False
    browser.refresh(force=True)
    body_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Body"))
    menu_action(body_menu, "Isolate").trigger()
    wait(0.5)
    check("ui4_isolate_hides_others",
          bool(body.ViewObject.Visibility)
          and not body2.ViewObject.Visibility)
    body_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Body"))
    show_all = menu_action(body_menu, "Show all again")
    check("ui4_isolate_way_back_offered", show_all is not None)
    show_all.trigger()
    wait(0.5)
    check("ui4_show_all_restores_exact",
          bool(body.ViewObject.Visibility)
          and not body2.ViewObject.Visibility)
    body2.ViewObject.Visibility = True
    browser.refresh(force=True)

    # -- rename inline -------------------------------------------
    sketch_item = browser.item_for(doc_name, "Sketch")
    sketch_item.setText(0, "Profile sketch")
    browser.tree.itemChanged.emit(sketch_item, 0)
    wait(0.5)
    check("ui4_rename_real",
          sketch.Label == "Profile sketch"
          and browser.item_for(doc_name, "Sketch").text(0)
          == "Profile sketch")
    sketch_item = browser.item_for(doc_name, "Sketch")
    sketch_item.setText(0, "Sketch")
    browser.tree.itemChanged.emit(sketch_item, 0)
    wait(0.5)

    # -- named views save / go / delete ---------------------------
    view.viewIsometric()
    view.fitAll()
    wait(1.5)
    check("ui4_save_named_view",
          browser.save_named_view(doc_name, "Gate view")
          and "Gate view" in labels(
              browser.tree.topLevelItem(0).child(1)))
    _rec.log("UI4_SAVED_CAMERA %r dir=%r"
             % (browser._saved_views(doc).get("Gate view", "")[:200],
                view.getViewDirection()))
    top_item = browser.tree.topLevelItem(0).child(1).child(1)
    browser.tree.itemClicked.emit(top_item, 0)
    # Let the view animation finish, or it overrides the
    # saved-view restore that follows.
    wait(1.8)
    top_direction = view.getViewDirection()
    check("ui4_standard_view_click_goes",
          abs(top_direction.z) > 0.9,
          "dir=%r" % (top_direction,))
    saved_item = None
    views_item = browser.tree.topLevelItem(0).child(1)
    for i in range(views_item.childCount()):
        if views_item.child(i).text(0) == "Gate view":
            saved_item = views_item.child(i)
    _rec.log("UI4_SAVED_ITEM %r" % (data(saved_item),))
    browser.tree.itemClicked.emit(saved_item, 0)
    _rec.log("UI4_AFTER_SAVED_CLICK msg=%r dir=%r"
             % (browser.last_message, view.getViewDirection()))
    wait(1.2)
    saved_direction = view.getViewDirection()
    check("ui4_saved_view_click_returns",
          abs(saved_direction.z) < 0.9,
          "dir=%r" % (saved_direction,))
    saved_menu = browser.menu_for_item(saved_item)
    menu_action(saved_menu, "Delete view").trigger()
    wait(0.5)
    check("ui4_delete_saved_view",
          "Gate view" not in labels(
              browser.tree.topLevelItem(0).child(1)))

    # -- drag reorder: flags, move, chain, volume -----------------
    check("ui4_drag_enabled",
          browser.tree.dragDropMode()
          == QtWidgets.QAbstractItemView.InternalMove
          and bool(browser.item_for(doc_name, "Box").flags()
                   & QtCore.Qt.ItemIsDragEnabled)
          and not bool(
              browser.item_for(
                  doc_name, body.Origin.Name).flags()
              & QtCore.Qt.ItemIsDragEnabled))
    moved = browser.move_item(
        browser.item_for(doc_name, "Cylinder"),
        browser.item_for(doc_name, "Box"), after=False)
    wait(0.5)
    check("ui4_reorder_solid_chain",
          moved is True
          and [o.Name for o in body.Group]
          == ["Cylinder", "Box", "Sketch"]
          and cyl.BaseFeature is None
          and box.BaseFeature is cyl
          and body.Tip is box,
          "group=%r tip=%r"
          % ([o.Name for o in body.Group], body.Tip.Name))
    check("ui4_reorder_volume_kept",
          abs(body.Shape.Volume - volume_before) < 1.0
          and body.Shape.isValid(),
          "vol=%r before=%r" % (body.Shape.Volume,
                                volume_before))
    moved_back = browser.move_item(
        browser.item_for(doc_name, "Cylinder"),
        browser.item_for(doc_name, "Box"), after=True)
    wait(0.5)
    check("ui4_reorder_back",
          moved_back is True
          and box.BaseFeature is None
          and cyl.BaseFeature is box
          and body.Tip is cyl)
    # move up/down through the menu (sketch past cylinder)
    sketch_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Sketch"))
    menu_action(sketch_menu, "Move down").trigger()
    wait(0.5)
    check("ui4_move_down_menu",
          [o.Name for o in body.Group]
          == ["Box", "Cylinder", "Sketch"],
          "group=%r" % ([o.Name for o in body.Group],))
    sketch_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Sketch"))
    menu_action(sketch_menu, "Move up").trigger()
    wait(0.5)
    check("ui4_move_up_menu",
          [o.Name for o in body.Group]
          == ["Box", "Sketch", "Cylinder"])
    # refused while rolled back (tip not last)
    body.Tip = box
    doc.recompute()
    browser.refresh(force=True)
    refused = browser.move_item(
        browser.item_for(doc_name, "Cylinder"),
        browser.item_for(doc_name, "Box"), after=False)
    wait(0.5)
    check("ui4_reorder_refused_rolled_back",
          refused is False
          and "rolled back" in browser.last_message
          and [o.Name for o in body.Group]
          == ["Box", "Sketch", "Cylinder"],
          "msg=%r" % (browser.last_message,))
    body.Tip = cyl
    doc.recompute()
    browser.refresh(force=True)
    # origin features refuse
    refused_origin = browser.move_item(
        browser.item_for(doc_name, "XY_Plane"),
        browser.item_for(doc_name, "Box"), after=False)
    check("ui4_reorder_refused_origin",
          refused_origin is False
          and "standard order" in browser.last_message)

    # -- delete through the delete guard ---------------------------
    # The guard warns on external dependents (a feature in
    # another body using this body's sketch as its axis);
    # same-body chain deletes reroute silently in the
    # standard command, so prove the guard with the
    # external case, deleting the whole body from the
    # browser menu.
    import Part

    sketch.addGeometry(
        Part.LineSegment(App.Vector(0, 0, 0),
                         App.Vector(10, 0, 0)), False)
    body3 = doc.addObject("PartDesign::Body", "Body3")
    sketch2 = doc.addObject("Sketcher::SketchObject", "Sketch2")
    body3.addObject(sketch2)
    for x1, y1, x2, y2 in ((0, 0, 10, 0), (10, 0, 10, 10),
                           (10, 10, 0, 10), (0, 10, 0, 0)):
        sketch2.addGeometry(
            Part.LineSegment(App.Vector(x1, y1, 0),
                             App.Vector(x2, y2, 0)), False)
    doc.recompute()
    face = None
    for i, f in enumerate(sketch2.InternalShape.Faces):
        if abs(f.Area - 100.0) < 1.0:
            face = "InternalFace%d" % (i + 1)
            break
    rev = doc.addObject("PartDesign::Revolution", "Revolution")
    body3.addObject(rev)
    rev.Profile = (sketch2, [face] if face else ["InternalFace1"])
    rev.ReferenceAxis = (sketch, ["Edge1"])
    rev.Angle = 360.0
    body3.Tip = rev
    doc.recompute()
    browser.refresh(force=True)
    wait(0.5)

    def answer_dependencies():
        for candidate in mw.findChildren(QtWidgets.QDialog):
            if candidate.isVisible() and candidate.windowTitle() \
                    == "Object Dependencies":
                for btn in candidate.findChildren(
                        QtWidgets.QPushButton):
                    if "Yes" in btn.text():
                        btn.click()
                        return
    body_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Body"))
    # The standard delete first asks about dependents
    # (modal), then the delete guard offers Remove.
    QtCore.QTimer.singleShot(700, answer_dependencies)
    menu_action(body_menu, "Delete").trigger()
    wait(1.0)
    guard = None
    for candidate in mw.findChildren(QtWidgets.QDialog):
        if candidate.isVisible() and candidate.windowTitle() \
                == "Delete protection":
            guard = candidate
    check("ui4_delete_guard_appears",
          guard is not None
          and doc.getObject("Body") is None,
          "guard=%r body=%r" % (guard, doc.getObject("Body")))
    if guard is not None:
        for btn in guard.findChildren(QtWidgets.QPushButton):
            if btn.text() == "Remove":
                btn.click()
                break
        wait(1.0)
    box = doc.getObject("Box")
    cyl = doc.getObject("Cylinder")
    body = doc.getObject("Body")
    check("ui4_delete_guard_remove_restores",
          body is not None and box is not None
          and cyl is not None and cyl.BaseFeature is box,
          "body=%r box=%r cyl=%r" % (body, box, cyl))
    browser.refresh(force=True)
    # plain delete of an unreferenced feature
    box2_menu = browser.menu_for_item(
        browser.item_for(doc_name, "Box2"))
    menu_action(box2_menu, "Delete").trigger()
    wait(1.0)
    check("ui4_delete_unreferenced_real",
          doc.getObject("Box2") is None
          and "Box2" not in all_labels(browser))

    # -- browser tools OFF: UI-3 browser exactly -------------------
    Chrome.set_browser_tools_enabled(False)
    wait(0.8)
    off_labels = all_labels(browser)
    _rec.log("UI4_OFF_LABELS %r" % (off_labels,))
    check("ui4_off_param", Chrome.browser_tools_enabled() is False)
    check("ui4_off_one_column_no_header",
          browser.tree.columnCount() == 1
          and not browser.header.isVisible())
    check("ui4_off_no_extra_nodes",
          "Document Settings" not in off_labels
          and "Named Views" not in off_labels
          and "Bodies" not in off_labels
          and "Body" in off_labels and "Box" in off_labels
          and "Cylinder" in off_labels,
          "%r" % (off_labels,))
    check("ui4_off_no_context_no_drag",
          browser.tree.contextMenuPolicy()
          == QtCore.Qt.DefaultContextMenu
          and browser.tree.dragDropMode()
          == QtWidgets.QAbstractItemView.NoDragDrop)
    root_off = browser.tree.topLevelItem(0)
    check("ui4_off_root_is_document_bodies_first",
          root_off.text(0) == "UI4Doc"
          and set(labels(root_off)[:3])
          == {"Body", "Body2", "Body3"},
          "%r" % (labels(root_off),))

    # -- tools back ON, then chrome OFF restores -------------------
    Chrome.set_browser_tools_enabled(True)
    wait(0.8)
    check("ui4_reon_complete_browser",
          Chrome.browser_tools_enabled() is True
          and browser.header.isVisible()
          and browser.tree.columnCount() == 3
          and "Document Settings" in all_labels(browser))
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui4_browser_hidden_off",
          not dock(Chrome.BROWSER_DOCK_OBJECT_NAME).isVisible()
          and not dock(Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible())
    after = visibility()
    check("ui4_chrome_off_restores",
          all(after.get(k) == v for k, v in before.items()),
          ";".join("%s %s->%s" % (k, v, after.get(k))
                   for k, v in before.items()
                   if after.get(k) != v))
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui4", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui4")
_rec.finish()
