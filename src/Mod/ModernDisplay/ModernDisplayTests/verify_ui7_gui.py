# verify_ui7_gui.py -- UI-7 marking menu.
# Marking-menu switch default ON (chrome switch still default
# OFF); chrome off and switch off keep the earlier canvas
# right-click menu exactly (no filter installed).  Chrome on:
# right-click on the canvas opens the radial menu at the
# cursor (Repeat, Press Pull, Redo, Hole, Sketch, Move/Copy,
# Undo, Delete clockwise from the top) plus the linear menu
# below, contextual to face / edge / sketch / body / nothing /
# sketch edit / open panel.  Slots run real commands, Repeat
# names and reruns the last tool, Undo/Redo grey truthfully,
# disabled entries carry plain-words reasons, Esc and
# click-away dismiss, a flick through a slot runs it, the S
# quick bar coexists, and browser-tree / timeline right-click
# behaviour is untouched.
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
    "ui7_gui", "VERIFY_UI7_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui7_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_ui7")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayGuided as Guided
    import ModernDisplayQuickBar as QuickBar
    import ModernDisplayRegistry as R
    import ModernDisplaySketch as Sketch

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    def gl_widget():
        cands = [w for w in mw.findChildren(QtWidgets.QWidget)
                 if w.metaObject().className()
                 == "Gui::View3DInventorViewer"]
        return cands[0] if cands else None

    def visible_menus():
        return [w for w in
                QtWidgets.QApplication.instance()
                .topLevelWidgets()
                if isinstance(w, QtWidgets.QMenu)
                and w.isVisible()]

    def menu_texts():
        texts = []
        for menu in visible_menus():
            texts.extend(a.text() for a in menu.actions())
        return texts

    def dismiss_menus():
        for menu in visible_menus():
            menu.hide()
        wait(0.4)

    def right_click(fx=0.5, fy=0.5):
        gl = gl_widget()
        pos = QtCore.QPoint(int(gl.width() * fx),
                            int(gl.height() * fy))
        QTest.mouseClick(gl, QtCore.Qt.RightButton,
                         QtCore.Qt.NoModifier, pos)
        wait(0.7)
        return pos

    def marking():
        return Chrome.marking_menu()

    def slot(key):
        menu = marking()
        return menu.slot_buttons.get(key) if menu else None

    def linear(key):
        menu = marking()
        return menu.linear_buttons.get(key) if menu else None

    def esc():
        QTest.keyClick(mw, QtCore.Qt.Key_Escape)
        wait(0.5)

    # -- defaults: marking ON, chrome OFF, no filter ------------
    check("ui7_marking_default_on",
          Chrome.marking_menu_enabled() is True)
    toggle = R.toggle("modern_chrome_marking_menu")
    check("ui7_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Marking menu"
          and toggle["object_name"] == "ModernStrip_MarkingMenu"
          and toggle["strip_setting"] is True)
    check("ui7_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)
    check("ui7_no_filter_chrome_off",
          Chrome.marking_filter_installed() is False
          and not Chrome.marking_menu_visible())

    # -- pure mapping table --------------------------------------
    face = Chrome.marking_context(
        "face", "Pad", undo_count=1, redo_count=0,
        has_pick_point=True)
    check("ui7_slot_order",
          [i["key"] for i in face["slots"]]
          == list(Chrome.MARKING_SLOT_ORDER)
          and [i["label"] for i in face["slots"][1:]]
          == ["Press Pull", "Redo", "Hole", "Sketch",
              "Move/Copy", "Undo", "Delete"],
          "%r" % ([i["label"] for i in face["slots"]],))
    check("ui7_linear_order",
          [i["key"] for i in face["linear"]
           if i["key"] != "separator"]
          == ["ok", "cancel", "pan", "zoom", "orbit",
              "set_orbit_centre", "reset_orbit_centre",
              "remove", "show_all", "show_hide", "isolate",
              "unisolate", "workspace", "extrude", "fillet",
              "scripts"],
          "%r" % ([i["key"] for i in face["linear"]],))
    by_key = dict((i["key"], i) for i in face["slots"])
    check("ui7_face_context",
          by_key["press_pull"]["enabled"]
          and by_key["hole"]["enabled"]
          and by_key["sketch"]["enabled"]
          and by_key["delete"]["enabled"]
          and by_key["undo"]["enabled"]
          and not by_key["redo"]["enabled"]
          and "redo" in by_key["redo"]["reason"].lower())
    edge = Chrome.marking_context("edge", "Pad")
    edge_by = dict((i["key"], i) for i in edge["slots"])
    edge_linear = dict((i["key"], i) for i in edge["linear"])
    check("ui7_edge_context",
          edge_by["hole"]["label"] == "Chamfer"
          and edge_by["hole"]["enabled"]
          and not edge_by["press_pull"]["enabled"]
          and edge_linear["fillet"]["enabled"]
          and not edge_linear["extrude"]["enabled"])
    nothing = Chrome.marking_context("nothing")
    nothing_by = dict((i["key"], i) for i in nothing["slots"])
    check("ui7_nothing_context",
          nothing_by["sketch"]["enabled"]
          and not nothing_by["press_pull"]["enabled"]
          and not nothing_by["hole"]["enabled"]
          and not nothing_by["move_copy"]["enabled"]
          and not nothing_by["delete"]["enabled"]
          and not nothing_by["repeat"]["enabled"])
    body_ctx = Chrome.marking_context("body", "Body")
    body_by = dict((i["key"], i) for i in body_ctx["slots"])
    check("ui7_body_context",
          body_by["move_copy"]["enabled"]
          and body_by["delete"]["enabled"]
          and body_by["sketch"]["enabled"]
          and not body_by["hole"]["enabled"])
    sketch_ctx = Chrome.marking_context("sketch", "Sketch")
    sketch_by = dict((i["key"], i)
                     for i in sketch_ctx["slots"])
    check("ui7_sketch_context",
          sketch_by["sketch"]["label"] == "Edit Sketch"
          and sketch_by["press_pull"]["enabled"]
          and sketch_by["hole"]["enabled"])
    edit_ctx = Chrome.marking_context("sketch_edit", "Sketch")
    edit_by = dict((i["key"], i) for i in edit_ctx["slots"])
    check("ui7_sketch_edit_context",
          edit_by["sketch"]["label"] == "Finish Sketch"
          and not edit_by["press_pull"]["enabled"]
          and not edit_by["delete"]["enabled"]
          and "Finish the sketch" in
          edit_by["press_pull"]["reason"])
    panel_ctx = Chrome.marking_context(
        "face", "Pad", panel_open=True, undo_count=1)
    panel_by = dict((i["key"], i) for i in panel_ctx["slots"])
    panel_linear = dict((i["key"], i)
                        for i in panel_ctx["linear"])
    check("ui7_panel_context",
          panel_linear["ok"]["enabled"]
          and panel_linear["cancel"]["enabled"]
          and not panel_by["press_pull"]["enabled"]
          and "panel" in panel_by["press_pull"]["reason"])
    reasons = []
    for ctx in (face, edge, nothing, body_ctx, sketch_ctx,
                edit_ctx, panel_ctx):
        for item in ctx["slots"] + ctx["linear"]:
            if not item["enabled"] \
                    and item["key"] != "separator":
                reasons.append(item["reason"])
    check("ui7_disabled_reasons_plain",
          reasons and all(
              r and "Modern_" not in r and "::" not in r
              and "stock" not in r.lower()
              for r in reasons),
          "%r" % (reasons,))
    mapped = []
    for ctx in (face, edge, nothing, body_ctx, sketch_ctx,
                edit_ctx, panel_ctx):
        for item in ctx["slots"] + ctx["linear"]:
            action = item["action"]
            if action and action[0] == "command":
                mapped.append(action[1])
    check("ui7_items_map_to_real_commands",
          mapped and all(Gui.Command.get(c) is not None
                         for c in mapped),
          "%r" % (mapped,))
    check("ui7_flick_directions",
          Chrome.marking_slot_for_direction(0, -120) == "repeat"
          and Chrome.marking_slot_for_direction(120, 0) == "redo"
          and Chrome.marking_slot_for_direction(0, 120)
          == "sketch"
          and Chrome.marking_slot_for_direction(-120, 0)
          == "undo"
          and Chrome.marking_slot_for_direction(10, 10) is None)

    # -- document: a block ---------------------------------------
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI7Doc")
    Gui.setActiveDocument(doc.Name)
    body = doc.addObject("PartDesign::Body", "Body")
    import Part

    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    for a, b in (((-20, -15), (20, -15)),
                 ((20, -15), (20, 15)),
                 ((20, 15), (-20, 15)),
                 ((-20, 15), (-20, -15))):
        sk.addGeometry(Part.LineSegment(
            App.Vector(a[0], a[1], 0),
            App.Vector(b[0], b[1], 0)), False)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    body.Tip = pad
    doc.recompute()
    wait(0.8)
    view = Gui.ActiveDocument.ActiveView
    view.viewIsometric()
    view.fitAll()
    wait(0.5)

    # -- chrome OFF: earlier right-click menu exactly ------------
    Gui.Selection.clearSelection()
    right_click(0.5, 0.5)
    check("ui7_chrome_off_stock_menu",
          any("Fit All" in t for t in menu_texts())
          and not Chrome.marking_menu_visible(),
          "%r" % (menu_texts(),))
    dismiss_menus()

    # -- chrome ON: marking menu at the cursor, face context -----
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    check("ui7_chrome_on_filter",
          Chrome.chrome_is_applied()
          and Chrome.marking_filter_installed())
    gl = gl_widget()
    centre_global = gl.mapToGlobal(
        QtCore.QPoint(gl.width() // 2, gl.height() // 2))
    right_click(0.5, 0.5)
    menu = marking()
    check("ui7_menu_opens_face",
          Chrome.marking_menu_visible()
          and menu.context["kind"] == "face",
          "kind=%r" % (menu.context["kind"] if menu
                       and menu.context else None,))
    check("ui7_menu_at_cursor",
          abs(menu.widget.geometry().center().x()
              - centre_global.x()) < 40
          and menu.widget.geometry().top()
          < centre_global.y()
          < menu.widget.geometry().bottom(),
          "menu=%r cursor=%r" % (menu.widget.geometry(),
                                 centre_global))
    check("ui7_slots_visible_in_order",
          [menu.slot_buttons[k].text()
           for k in Chrome.MARKING_SLOT_ORDER[1:]]
          == ["Press Pull", "Redo", "Hole", "Sketch",
              "Move/Copy", "Undo", "Delete"]
          and all(menu.slot_buttons[k].isVisible()
                  for k in Chrome.MARKING_SLOT_ORDER))
    check("ui7_linear_visible",
          linear("ok") is not None
          and linear("scripts") is not None
          and linear("scripts").isVisible()
          and not linear("ok").isEnabled()
          and "Nothing to confirm" in linear("ok").toolTip())
    sel = Gui.Selection.getSelectionEx()
    check("ui7_face_selected_under_cursor",
          len(sel) == 1 and sel[0].Object is pad
          and sel[0].SubElementNames
          and sel[0].SubElementNames[0].startswith("Face"),
          "%r" % ([(s.Object.Name, s.SubElementNames)
                    for s in sel],))
    check("ui7_repeat_none_yet",
          Chrome.last_command() is None
          and not slot("repeat").isEnabled()
          and "No tool to repeat" in slot("repeat").toolTip(),
          "last=%r" % (Chrome.last_command(),))
    check("ui7_undo_redo_greyed_truthfully",
          slot("undo").isEnabled() == (doc.UndoCount > 0)
          and slot("redo").isEnabled() == (doc.RedoCount > 0),
          "undo=%d redo=%d" % (doc.UndoCount, doc.RedoCount))
    esc()
    check("ui7_esc_dismisses",
          not Chrome.marking_menu_visible())

    # -- click-away dismisses without invoking --------------------
    right_click(0.5, 0.5)
    check("ui7_reopens", Chrome.marking_menu_visible())
    gl = gl_widget()
    QTest.mouseClick(gl, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(30, 30))
    wait(0.6)
    check("ui7_click_away_dismisses",
          not Chrome.marking_menu_visible()
          and not Guided.guided_panel_open())

    # -- S quick bar coexists --------------------------------------
    right_click(0.5, 0.5)
    QTest.keyClick(marking().widget, QtCore.Qt.Key_S)
    wait(0.8)
    check("ui7_s_bar_coexists",
          Chrome.marking_menu_visible()
          and QuickBar.quick_bar_visible())
    QuickBar.hide_quick_bar()
    wait(0.4)
    esc()
    check("ui7_s_bar_dismissed_cleanly",
          not QuickBar.quick_bar_visible()
          and not Chrome.marking_menu_visible())

    # -- slot runs a real command; panel context; Cancel ----------
    right_click(0.5, 0.5)
    slot("hole").click()
    wait(1.2)
    check("ui7_hole_slot_opens_panel",
          Guided.guided_panel_open()
          and not Chrome.marking_menu_visible())
    check("ui7_repeat_records_hole",
          Chrome.last_command() == ("Modern_Hole", "Hole"),
          "%r" % (Chrome.last_command(),))
    right_click(0.5, 0.5)
    check("ui7_panel_open_context",
          Chrome.marking_menu_visible()
          and not linear("ok").isEnabled()
          and "not ready" in linear("ok").toolTip()
          and linear("cancel").isEnabled()
          and not slot("press_pull").isEnabled())
    linear("cancel").click()
    wait(1.0)
    check("ui7_linear_cancel_closes_panel",
          not Guided.guided_panel_open())

    # -- Repeat names and reruns the last tool ---------------------
    right_click(0.5, 0.5)
    check("ui7_repeat_label_truthful",
          slot("repeat").text() == "Repeat Hole"
          and slot("repeat").isEnabled(),
          "text=%r" % (slot("repeat").text(),))
    slot("repeat").click()
    wait(1.2)
    check("ui7_repeat_reruns_hole",
          Guided.guided_panel_open())
    # OK mirrors the panel OK: greyed until the panel's
    # face pick is made in the canvas, then it confirms.
    right_click(0.5, 0.5)
    ok_greyed = not linear("ok").isEnabled() \
        and "not ready" in linear("ok").toolTip()
    esc()
    gl = gl_widget()
    QTest.mouseClick(gl, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(gl.width() // 2,
                                   gl.height() // 2))
    wait(1.0)
    right_click(0.5, 0.5)
    ok_ready = linear("ok").isEnabled()
    linear("ok").click()
    wait(1.2)
    check("ui7_linear_ok_confirms_panel",
          ok_greyed and ok_ready
          and not Guided.guided_panel_open()
          and any(o.TypeId == "PartDesign::Hole"
                  for o in doc.Objects),
          "%r" % ([o.Name for o in doc.Objects],))

    # -- undo / redo slots truthful --------------------------------
    doc.openTransaction("ui7 probe")
    pad.Length = 14.0
    doc.commitTransaction()
    doc.recompute()
    wait(0.5)
    Gui.Selection.clearSelection()
    right_click(0.05, 0.05)
    check("ui7_nothing_context_live",
          marking().context["kind"] == "nothing"
          and not slot("delete").isEnabled()
          and slot("sketch").isEnabled()
          and slot("undo").isEnabled()
          and not slot("redo").isEnabled(),
          "kind=%r undo=%d redo=%d"
          % (marking().context["kind"], doc.UndoCount,
             doc.RedoCount))
    slot("undo").click()
    wait(0.8)
    check("ui7_undo_slot_undoes",
          abs(float(pad.Length) - 10.0) < 1e-6
          and doc.RedoCount > 0,
          "length=%r redo=%d" % (pad.Length, doc.RedoCount))
    # Flick right through Redo.
    gl = gl_widget()
    start = QtCore.QPoint(int(gl.width() * 0.5),
                          int(gl.height() * 0.5))
    QTest.mousePress(gl, QtCore.Qt.RightButton,
                     QtCore.Qt.NoModifier, start)
    wait(0.5)
    QTest.mouseMove(gl, start + QtCore.QPoint(130, 0))
    QTest.mouseRelease(gl, QtCore.Qt.RightButton,
                       QtCore.Qt.NoModifier,
                       start + QtCore.QPoint(130, 0))
    wait(0.8)
    check("ui7_flick_redo",
          abs(float(pad.Length) - 14.0) < 1e-6
          and not Chrome.marking_menu_visible(),
          "length=%r" % (pad.Length,))

    # -- edge context live ------------------------------------------
    gl = gl_widget()
    edge_pos = None
    for fx_i in range(20, 85, 2):
        for fy_i in range(20, 85, 2):
            x = int(gl.width() * fx_i / 100.0)
            y = int(gl.height() * fy_i / 100.0)
            info = view.getObjectInfo((x, y))
            if info and (info.get("Component") or "") \
                    .startswith("Edge"):
                edge_pos = (fx_i / 100.0, fy_i / 100.0)
                break
        if edge_pos:
            break
    _rec.log("UI7_EDGE_POS %r" % (edge_pos,))
    right_click(edge_pos[0], edge_pos[1])
    check("ui7_edge_context_live",
          marking().context["kind"] == "edge"
          and slot("hole").text() == "Chamfer"
          and linear("fillet").isEnabled()
          and not slot("press_pull").isEnabled(),
          "kind=%r" % (marking().context["kind"],))
    esc()

    # -- sketch context live, edit, sketch-edit context, finish ----
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, sk.Name)
    wait(0.4)
    right_click(0.05, 0.05)
    check("ui7_sketch_context_live",
          marking().context["kind"] == "sketch"
          and slot("sketch").text() == "Edit Sketch",
          "kind=%r" % (marking().context["kind"],))
    slot("sketch").click()
    wait(1.2)
    check("ui7_edit_sketch_slot",
          Sketch.sketch_in_edit() is sk)
    right_click(0.05, 0.05)
    check("ui7_sketch_edit_context_live",
          Chrome.marking_menu_visible()
          and marking().context["kind"] == "sketch_edit"
          and slot("sketch").text() == "Finish Sketch"
          and not slot("press_pull").isEnabled(),
          "kind=%r" % (marking().context["kind"],))
    slot("sketch").click()
    wait(1.2)
    check("ui7_finish_sketch_slot",
          Sketch.sketch_in_edit() is None)

    # -- body context, Move/Copy submenu, orbit centre --------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, body.Name)
    wait(0.4)
    right_click(0.05, 0.05)
    check("ui7_body_context_live",
          marking().context["kind"] == "body"
          and slot("move_copy").isEnabled()
          and slot("delete").isEnabled()
          and not slot("hole").isEnabled()
          and linear("show_hide") is not None
          and linear("isolate") is not None,
          "kind=%r" % (marking().context["kind"],))
    slot("move_copy").click()
    wait(0.7)
    check("ui7_move_copy_submenu",
          any(t in ("Move", "Copy") for t in menu_texts())
          and Chrome.marking_menu_visible(),
          "%r" % (menu_texts(),))
    dismiss_menus()
    Chrome.hide_marking_menu()
    wait(0.4)
    right_click(0.5, 0.5)
    linear("set_orbit_centre").click()
    wait(0.5)
    check("ui7_set_orbit_centre",
          Chrome._ORBIT_CENTRE is not None
          and not Chrome.marking_menu_visible())
    right_click(0.5, 0.5)
    check("ui7_reset_orbit_centre_enabled",
          linear("reset_orbit_centre").isEnabled())
    linear("reset_orbit_centre").click()
    wait(0.5)
    check("ui7_reset_orbit_centre",
          Chrome._ORBIT_CENTRE is None)

    # -- delete slot really deletes ----------------------------------
    spare = doc.addObject("Sketcher::SketchObject", "Spare")
    body.addObject(spare)
    doc.recompute()
    wait(0.5)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, spare.Name)
    wait(0.4)
    right_click(0.05, 0.05)
    check("ui7_delete_context",
          marking().context["kind"] == "sketch"
          and slot("delete").isEnabled())
    slot("delete").click()
    wait(1.0)
    check("ui7_delete_slot_deletes",
          doc.getObject("Spare") is None)

    # -- browser tree + timeline right-click intact ------------------
    browser = Chrome.browser_widget()
    item = browser.item_for(doc.Name, body.Name)
    tree = browser.tree
    rect = tree.visualItemRect(item)
    # The browser menu runs modal (exec), so a timer
    # snapshots and hides it, as with the sketch menu.
    seen_browser = {}

    def _snapshot_browser_menu():
        seen_browser["texts"] = menu_texts()
        seen_browser["marking"] = \
            Chrome.marking_menu_visible()
        dismiss_menus()

    QtCore.QTimer.singleShot(1500, _snapshot_browser_menu)
    tree.customContextMenuRequested.emit(rect.center())
    wait(0.8)
    check("ui7_browser_right_click_intact",
          seen_browser.get("marking") is False
          and "Isolate" in seen_browser.get("texts", [])
          and "Delete" in seen_browser.get("texts", []),
          "%r" % (seen_browser.get("texts"),))
    timeline_dock = mw.findChild(QtWidgets.QDockWidget,
                                 "ModernTimeline")
    check("ui7_timeline_present",
          timeline_dock is not None
          and timeline_dock.isVisible())
    if timeline_dock is not None:
        QTest.mouseClick(timeline_dock.widget(),
                         QtCore.Qt.RightButton,
                         QtCore.Qt.NoModifier,
                         QtCore.QPoint(60, 20))
        wait(0.8)
    check("ui7_timeline_right_click_intact",
          not Chrome.marking_menu_visible())
    dismiss_menus()

    # -- switch OFF: UI-6 right-click exactly -------------------------
    Chrome.set_marking_menu_enabled(False)
    wait(0.6)
    check("ui7_off_filter_removed",
          Chrome.marking_menu_enabled() is False
          and Chrome.marking_filter_installed() is False)
    Gui.Selection.clearSelection()
    right_click(0.5, 0.5)
    check("ui7_off_stock_menu_back",
          any("Fit All" in t for t in menu_texts())
          and not Chrome.marking_menu_visible(),
          "%r" % (menu_texts(),))
    dismiss_menus()
    # Sketch edit stock menu (it blocks until dismissed, so a
    # timer snapshots and hides it -- measured in the probe).
    if Guided.guided_panel_open():
        Gui.Control.closeDialog()
        wait(1.0)
    Gui.ActiveDocument.setEdit(sk.Name, 0)
    wait(1.2)
    seen = {}

    def _snapshot_sketch_menu():
        seen["texts"] = menu_texts()
        dismiss_menus()

    QtCore.QTimer.singleShot(1500, _snapshot_sketch_menu)
    gl = gl_widget()
    QTest.mouseClick(gl, QtCore.Qt.RightButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(int(gl.width() * 0.05),
                                   int(gl.height() * 0.05)))
    wait(0.8)
    check("ui7_off_sketch_stock_menu",
          any("Leave Sketch" in t
              for t in seen.get("texts", []))
          and not Chrome.marking_menu_visible(),
          "%r" % (seen.get("texts"),))
    check("ui7_off_finish_without_marking",
          Sketch.finish_sketch() is True)
    wait(0.8)

    # -- re-on, then chrome OFF equivalence ---------------------------
    Chrome.set_marking_menu_enabled(True)
    wait(0.6)
    check("ui7_reon_filter",
          Chrome.marking_menu_enabled() is True
          and Chrome.marking_filter_installed())
    # Sketch edit left the profile face-on and covering
    # the solid; restore the solid view first.
    sk.ViewObject.Visibility = False
    if body.Tip is not None:
        body.Tip.ViewObject.Visibility = True
    doc.recompute()
    view.viewIsometric()
    view.fitAll()
    wait(0.6)
    Gui.Selection.clearSelection()
    # Scan for a face point: the hole made earlier is at
    # the centre, and the profile sketch shows through it.
    gl = gl_widget()
    face_pos = (0.5, 0.5)
    for fx_i in range(25, 80, 3):
        for fy_i in range(25, 80, 3):
            info = view.getObjectInfo(
                (int(gl.width() * fx_i / 100.0),
                 int(gl.height() * fy_i / 100.0)))
            if info and (info.get("Component") or "") \
                    .startswith("Face") \
                    and info.get("Object") != sk.Name:
                face_pos = (fx_i / 100.0, fy_i / 100.0)
                break
        if face_pos != (0.5, 0.5):
            break
    _rec.log("UI7_REON face_pos=%r info=%r sel=%r"
             % (face_pos,
                view.getObjectInfo(
                    (int(gl.width() * face_pos[0]),
                     int(gl.height() * face_pos[1]))),
                [(s.Object.Name, s.SubElementNames)
                 for s in Gui.Selection.getSelectionEx()]))
    right_click(face_pos[0], face_pos[1])
    _rec.log("UI7_REON target=%r component=%r"
             % (marking().target.Name
                if marking() and marking().target else None,
                marking().component if marking() else None))
    check("ui7_reon_menu_opens",
          Chrome.marking_menu_visible()
          and marking().context["kind"] == "face",
          "visible=%r kind=%r"
          % (Chrome.marking_menu_visible(),
             marking().context["kind"]
             if marking() and marking().context else None))
    esc()
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui7_chrome_off_filter_removed",
          Chrome.chrome_is_applied() is False
          and Chrome.marking_filter_installed() is False
          and not Chrome.marking_menu_visible())
    right_click(0.5, 0.5)
    check("ui7_chrome_off_stock_menu_again",
          any("Fit All" in t for t in menu_texts())
          and not Chrome.marking_menu_visible(),
          "%r" % (menu_texts(),))
    dismiss_menus()
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui7", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui7")
_rec.finish()
