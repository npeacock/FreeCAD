# verify_ui9_gui.py -- UI-9 drawn-by-us tool icons.
# Icons switch default ON (chrome switch still default OFF).
# Chrome on: every ribbon tool on every tab (large, compact
# and panel dropdown, including tools not available yet),
# the application bar and the marking menu carry a drawn
# icon; compact tools are picture-only (no name wrapped
# mid-word); icons render at 16/28/32 px and stay readable
# at 16.  Switch OFF restores the UI-8 icons exactly
# (earlier command pictures, name-only compact tools with
# no picture, text-only bar and marking menu); switch back
# ON brings the drawn icons back.  Ribbon tools still run.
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
    "ui9_gui", "VERIFY_UI9_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui9_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_ui9")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayGuided as Guided
    import ModernDisplayIcons as Icons
    import ModernDisplayRegistry as R
    import ModernDisplaySketch as Sketch

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    def ribbon():
        return Chrome.ribbon_widget()

    def panel(name):
        for info in ribbon()._panel_info:
            if info["name"] == name:
                return info
        return None

    def tool_button(panel_name, label):
        info = panel(panel_name)
        if info is None:
            return None
        for (lab, _cmd, _reason), button in zip(
                info["visible_tools"], info["buttons"]):
            if lab == label:
                return button
        return None

    def dropdown_action(panel_name, label):
        info = panel(panel_name)
        if info is None:
            return None
        for (lab, _cmd, _reason), action in zip(
                info["all_tools"], info["dropdown_actions"]):
            if lab == label:
                return action
        return None

    def gl_widget():
        cands = [w for w in mw.findChildren(QtWidgets.QWidget)
                 if w.metaObject().className()
                 == "Gui::View3DInventorViewer"]
        return cands[0] if cands else None

    def right_click(fx=0.5, fy=0.5):
        gl = gl_widget()
        pos = QtCore.QPoint(int(gl.width() * fx),
                            int(gl.height() * fy))
        QTest.mouseClick(gl, QtCore.Qt.RightButton,
                         QtCore.Qt.NoModifier, pos)
        wait(0.7)

    def esc():
        QTest.keyClick(mw, QtCore.Qt.Key_Escape)
        wait(0.5)

    # -- defaults: icons ON, chrome OFF -------------------------
    check("ui9_icons_default_on",
          Chrome.icons_enabled() is True)
    toggle = R.toggle("modern_chrome_icons")
    check("ui9_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Tool icons"
          and toggle["object_name"] == "ModernStrip_ToolIcons"
          and toggle["strip_setting"] is True)
    check("ui9_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)

    # -- coverage: every tool name has a drawn icon -------------
    ribbon_labels = set()
    for _tab, panels in Chrome.RIBBON_TABS:
        for _name, tools in panels:
            for label, _cmd, _reason in tools:
                ribbon_labels.add(label)
    for _name, tools in Chrome.SKETCH_TAB_PANELS:
        for label, _cmd, _reason in tools:
            ribbon_labels.add(label)
    check("ui9_ribbon_labels_covered",
          len(ribbon_labels) == 171
          and all(Icons.has_icon(label)
                  for label in ribbon_labels),
          "labels=%d missing=%r"
          % (len(ribbon_labels),
             sorted(label for label in ribbon_labels
                    if not Icons.has_icon(label))))
    extra_names = (
        "Data panel", "File", "New", "Open", "Save", "Save As",
        "Export", "Undo", "Redo", "Home", "Workspace", "Help",
        "Settings", "Document", "New document", "Repeat",
        "Sketch", "Edit Sketch", "OK", "Cancel", "Pan", "Zoom",
        "Constrained Orbit", "Show All", "Show", "Hide",
        "Isolate", "Remove", "Unisolate")
    # UI-10 drew 7 more icons for its new tool names and
    # the tab correction 9 more; the UI-9 coverage pin
    # moves with the set size.
    check("ui9_appbar_marking_covered",
          all(Icons.has_icon(name) for name in extra_names)
          and len(Icons.icon_names()) == 237,
          "icons=%d" % len(Icons.icon_names()))
    svgs = [Icons.icon_svg(name) for name in Icons.icon_names()]
    # Two deliberate aliases share artwork: the Settings
    # button and its Manage-tab entry, and the marking-menu
    # Sketch slot and Create Sketch.  Everything else is a
    # distinct drawing.
    check("ui9_icons_distinct",
          len(set(svgs)) == len(svgs) - 2,
          "unique=%d of %d" % (len(set(svgs)), len(svgs)))
    counts = [Icons.rendered_pixel_count(name, 16)
              for name in Icons.icon_names()]
    check("ui9_icons_readable_16",
          min(counts) >= 25,
          "min16=%d" % min(counts))
    sizes = [(s.width(), s.height()) for s in
             Icons.drawn_icon("Extrude").availableSizes()]
    check("ui9_icons_rendered_sizes",
          (16, 16) in sizes and (28, 28) in sizes
          and (32, 32) in sizes,
          "sizes=%r" % (sizes,))

    # -- document: a block ---------------------------------------
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI9Doc")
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
    pad.Length = 10
    body.Tip = pad
    doc.recompute()
    wait(0.8)
    view = Gui.ActiveDocument.ActiveView
    view.viewIsometric()
    view.fitAll()
    wait(0.5)

    Chrome.set_chrome_enabled(True)
    wait(1.0)
    for button in mw.findChildren(QtWidgets.QPushButton):
        if button.text() == "Got it" and button.isVisible():
            button.click()
            wait(0.5)
            break
    check("ui9_chrome_on_applied",
          Chrome.chrome_is_applied()
          and ribbon().current_tab == "Solid")

    # -- Solid ribbon: every visible tool has a picture ---------
    visible = [button for info in ribbon()._panel_info
               for button in info["buttons"]]
    check("ui9_solid_visible_all_icons",
          len(visible) >= 20
          and all(not button.icon().isNull()
                  for button in visible),
          "visible=%d iconless=%r"
          % (len(visible),
             [b.objectName() for b in visible
              if b.icon().isNull()]))
    compact = [button for info in ribbon()._panel_info
               for button in info["buttons"][1:]]
    check("ui9_compact_picture_only",
          bool(compact)
          and all(
              button.toolButtonStyle()
              == QtCore.Qt.ToolButtonIconOnly
              and button.iconSize().width() == 28
              and button.text() == ""
              for button in compact),
          "compact=%d" % len(compact))
    large = [info["buttons"][0]
             for info in ribbon()._panel_info if info["buttons"]]
    check("ui9_large_icon_and_label",
          bool(large)
          and all(
              button.toolButtonStyle()
              == QtCore.Qt.ToolButtonTextUnderIcon
              and button.iconSize().width() == 32
              and button.text() != ""
              and not button.icon().isNull()
              for button in large))
    press_pull = tool_button("Modify", "Press Pull")
    derive = tool_button("Create", "Derive")
    # Press Pull is built (ribbon tool runs the guided
    # panel); Derive is still unbuilt.  Both carry icons.
    check("ui9_unbuilt_tools_have_icons",
          press_pull is not None and derive is not None
          and press_pull.isEnabled()
          and not derive.isEnabled()
          and not press_pull.icon().isNull()
          and not derive.icon().isNull()
          and "Not available yet" not in press_pull.toolTip()
          and "Not available yet" in derive.toolTip())
    create_actions = panel("Create")["dropdown_actions"]
    check("ui9_dropdown_all_icons",
          len(create_actions) == 25
          and all(not action.icon().isNull()
                  for action in create_actions))
    derive_action = dropdown_action("Create", "Derive")
    check("ui9_dropdown_unbuilt_icon_reason",
          derive_action is not None
          and not derive_action.isEnabled()
          and not derive_action.icon().isNull()
          and "Not available yet" in derive_action.toolTip())

    # -- every other tab, visible and dropdown ------------------
    tabs_ok = True
    tabs_detail = []
    for tab in ("Surface", "Mesh", "Sheet Metal", "Plastic",
                "Manage", "Utilities", "Automation"):
        ribbon().show_tab(tab, force=True)
        wait(0.3)
        for info in ribbon()._panel_info:
            for button in info["buttons"]:
                if button.icon().isNull():
                    tabs_ok = False
                    tabs_detail.append(tab + ":" + button.objectName())
            for action in info["dropdown_actions"]:
                if action.icon().isNull():
                    tabs_ok = False
                    tabs_detail.append(tab + ":" + action.text())
    check("ui9_other_tabs_all_icons", tabs_ok,
          "iconless=%r" % (tabs_detail[:8],))
    ribbon().show_tab("Solid", force=True)
    wait(0.3)
    check("ui9_back_to_solid",
          ribbon().current_tab == "Solid"
          and not tool_button("Create", "Extrude").icon().isNull())

    # -- application bar ------------------------------------------
    appbar = ribbon()._appbar_icon_buttons()
    check("ui9_appbar_icons",
          all(not widget.icon().isNull()
              for _name, widget in appbar)
          and all(
              widget.toolButtonStyle()
              == QtCore.Qt.ToolButtonTextBesideIcon
              and widget.iconSize().width() == 16
              for _name, widget in appbar
              if isinstance(widget, QtWidgets.QToolButton)),
          "iconless=%r"
          % ([name for name, widget in appbar
              if widget.icon().isNull()],))
    check("ui9_appbar_file_menu_icons",
          all(not action.icon().isNull()
              for action in ribbon()._file_actions.values()))
    doc_tabs = list(ribbon()._doc_tab_buttons.values())
    check("ui9_doc_tab_icon",
          len(doc_tabs) == 1
          and not doc_tabs[0].icon().isNull()
          and ribbon()._new_button is not None
          and not ribbon()._new_button.icon().isNull())

    # -- marking menu ---------------------------------------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, pad.Name, "Face6")
    wait(0.3)
    right_click()
    menu = Chrome.marking_menu()
    check("ui9_marking_open",
          menu is not None and menu.is_visible())
    slots = list(menu.slot_buttons.values()) if menu else []
    check("ui9_marking_slot_icons",
          len(slots) == 8
          and all(not button.icon().isNull()
                  and button.iconSize().width() == 20
                  for button in slots),
          "slots=%r"
          % ([b.text() for b in slots if b.icon().isNull()],))
    linear = list(menu.linear_buttons.values()) if menu else []
    check("ui9_marking_linear_icons",
          bool(linear)
          and all(not button.icon().isNull()
                  for button in linear),
          "iconless=%r"
          % ([b.text() for b in linear
              if b.icon().isNull()],))
    esc()
    check("ui9_marking_dismissed",
          not Chrome.marking_menu_visible())

    # -- Sketch tab -------------------------------------------------
    Gui.ActiveDocument.setEdit(sk.Name, 0)
    wait(1.2)
    check("ui9_sketch_tab_current",
          ribbon().current_tab == "Sketch"
          and Sketch.sketch_in_edit() is sk)
    sketch_visible = [button for info in ribbon()._panel_info
                      for button in info["buttons"]]
    check("ui9_sketch_visible_all_icons",
          bool(sketch_visible)
          and all(not button.icon().isNull()
                  for button in sketch_visible),
          "iconless=%r"
          % ([b.objectName() for b in sketch_visible
              if b.icon().isNull()],))
    constraint_info = panel("Constraints")
    constraint_keys = [
        action.icon().cacheKey()
        for action in constraint_info["dropdown_actions"]
        if not action.icon().isNull()]
    check("ui9_constraint_icons_distinct",
          len(constraint_keys) == 12
          and len(set(constraint_keys)) == 12,
          "constraints=%d unique=%d"
          % (len(constraint_keys), len(set(constraint_keys))))
    finish = tool_button("Finish Sketch", "Finish Sketch")
    check("ui9_finish_sketch_icon",
          finish is not None and not finish.icon().isNull())
    finish.click()
    wait(1.0)
    check("ui9_sketch_finish_restores",
          Sketch.sketch_in_edit() is None
          and ribbon().current_tab == "Solid")

    # -- ribbon still runs a real command ---------------------------
    extrude = tool_button("Create", "Extrude")
    extrude.click()
    wait(1.2)
    check("ui9_ribbon_runs_command",
          Guided.guided_panel_open())
    Gui.Control.closeDialog()
    wait(1.0)
    check("ui9_panel_closed",
          not Guided.guided_panel_open())

    # -- switch OFF: UI-8 icons exactly ------------------------------
    Chrome.set_icons_enabled(False)
    wait(0.8)
    check("ui9_switch_off_param",
          Chrome.icons_enabled() is False)
    press_pull = tool_button("Modify", "Press Pull")
    derive = tool_button("Create", "Derive")
    extrude = tool_button("Create", "Extrude")
    legacy = Chrome._tool_icon("Modern_Extrude")
    # Icons off: Press Pull keeps the guided panel's
    # earlier picture (it is a real tool now); Derive,
    # still unbuilt, has none.
    check("ui9_off_unbuilt_no_icon",
          press_pull is not None and derive is not None
          and not press_pull.icon().isNull()
          and derive.icon().isNull()
          and derive.toolButtonStyle()
          == QtCore.Qt.ToolButtonTextOnly
          and derive.text() != ""
          and derive.iconSize().width() == 22)
    def icon_bytes(icon):
        image = icon.pixmap(32, 32).toImage()
        return bytes(image.bits())

    check("ui9_off_built_legacy_icon",
          extrude is not None and legacy is not None
          and not extrude.icon().isNull()
          and icon_bytes(extrude.icon()) == icon_bytes(legacy)
          and extrude.toolButtonStyle()
          == QtCore.Qt.ToolButtonIconOnly)
    derive_action = dropdown_action("Create", "Derive")
    extrude_action = dropdown_action("Create", "Extrude")
    check("ui9_off_dropdown_ui8",
          derive_action is not None
          and derive_action.icon().isNull()
          and extrude_action is not None
          and not extrude_action.icon().isNull())
    appbar = ribbon()._appbar_icon_buttons()
    check("ui9_off_appbar_text_only",
          all(widget.icon().isNull()
              for _name, widget in appbar)
          and all(
              widget.toolButtonStyle()
              == QtCore.Qt.ToolButtonTextOnly
              for _name, widget in appbar
              if isinstance(widget, QtWidgets.QToolButton))
          and all(action.icon().isNull()
                  for action in ribbon()._file_actions.values())
          and all(button.icon().isNull()
                  for button in
                  ribbon()._doc_tab_buttons.values()))
    right_click()
    menu = Chrome.marking_menu()
    slots = list(menu.slot_buttons.values()) if menu else []
    linear = list(menu.linear_buttons.values()) if menu else []
    check("ui9_off_marking_text_only",
          menu is not None and menu.is_visible()
          and bool(slots)
          and all(button.icon().isNull() for button in slots)
          and all(button.icon().isNull() for button in linear))
    esc()

    # -- switch back ON ----------------------------------------------
    Chrome.set_icons_enabled(True)
    wait(0.8)
    derive = tool_button("Create", "Derive")
    check("ui9_switch_reon_icons_back",
          Chrome.icons_enabled() is True
          and derive is not None
          and not derive.icon().isNull()
          and derive.toolButtonStyle()
          == QtCore.Qt.ToolButtonIconOnly
          and derive.text() == ""
          and all(not widget.icon().isNull()
                  for _name, widget
                  in ribbon()._appbar_icon_buttons()))

    # -- Settings switch reachable -------------------------------------
    strip_dock = mw.findChild(QtWidgets.QDockWidget,
                              "ModernTaskStripDock")
    buttons = []
    if strip_dock is not None:
        buttons = [b for b in strip_dock.findChildren(
            QtWidgets.QPushButton)
            if b.objectName() == "ModernStrip_ToolIcons"]
    check("ui9_settings_switch_reachable",
          len(buttons) == 1
          and buttons[0].text() == "Tool icons"
          and buttons[0].isCheckable(),
          "buttons=%r" % ([b.text() for b in buttons],))

    # -- chrome off / on keeps the switch -------------------------------
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui9_chrome_off_clean",
          not Chrome.chrome_is_applied()
          and Chrome.icons_enabled() is True)
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    derive = tool_button("Create", "Derive")
    check("ui9_chrome_reon_icons",
          Chrome.chrome_is_applied()
          and derive is not None
          and not derive.icon().isNull())
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui9_final_chrome_off",
          not Chrome.chrome_is_applied())
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui9", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui9")
_rec.finish()
