# verify_presspull_gui.py -- Press Pull ribbon tool.
# The Solid Modify ribbon tool (and the marking-menu slot,
# same shared path) opens the guided Extrude panel titled
# Press Pull at the right-edge placement, honouring a face
# or sketch-region preselection as the profile at once.
# Pull (join) and push (Reversed, auto cut) change the
# volume by the measured amount and undo restores it.  The
# ribbon tool greys only when genuinely unavailable (no
# solid or sketch yet, another panel open), with a
# plain-words reason; with a solid present and nothing
# selected it stays live and the panel waits for a pick.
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
    "presspull_gui", "VERIFY_PRESSPULL_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_presspull_gui.%d.results"
                    % _os.getpid()))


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
_rec.begin_gate("gate_presspull")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayGuided as Guided
    import ModernDisplayPanelBase as PanelBase

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    def ribbon():
        return Chrome.ribbon_widget()

    def panel_info(name):
        for info in ribbon()._panel_info:
            if info["name"] == name:
                return info
        return None

    def tool_button(panel_name, label):
        info = panel_info(panel_name)
        if info is None:
            return None
        for (lab, _cmd, _reason), button in zip(
                info["visible_tools"], info["buttons"]):
            if lab == label:
                return button
        return None

    def dropdown_action(panel_name, label):
        info = panel_info(panel_name)
        if info is None:
            return None
        for (lab, _cmd, _reason), action in zip(
                info["all_tools"], info["dropdown_actions"]):
            if lab == label:
                return action
        return None

    def ok_cancel():
        box = None
        for cand in mw.findChildren(
                QtWidgets.QDialogButtonBox):
            if cand.isVisible():
                box = cand
                break
            box = cand
        if box is None:
            return None, None
        return (box.button(QtWidgets.QDialogButtonBox.Ok),
                box.button(QtWidgets.QDialogButtonBox.Cancel))

    def plain(text):
        return bool(text) and "Modern_" not in text \
            and "::" not in text \
            and "stock" not in text.lower() \
            and "Not available yet" not in text

    # -- ribbon data: one Press Pull, Solid Modify, real --
    occurrences = []
    for tab in Chrome.ribbon_tab_names():
        for panel_name, tools in Chrome.ribbon_panels(tab):
            for label, command, reason in tools:
                if label == "Press Pull":
                    occurrences.append(
                        (tab, panel_name, command, reason))
    check("presspull_ribbon_entry_real",
          occurrences == [("Solid", "Modify",
                           Chrome._PRESS_PULL_COMMAND, None)],
          "occurrences=%r" % (occurrences,))

    # -- empty document: greyed with a plain reason -------
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("PressPullDoc")
    Gui.setActiveDocument(doc.Name)
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    for button in mw.findChildren(QtWidgets.QPushButton):
        if button.text() == "Got it" and button.isVisible():
            button.click()
            wait(0.5)
            break
    ribbon().show_tab("Solid", force=True)
    wait(0.8)
    button = tool_button("Modify", "Press Pull")
    action = dropdown_action("Modify", "Press Pull")
    enabled, reason = Chrome.press_pull_availability()
    check("presspull_no_solid_disabled_reason",
          button is not None and not button.isEnabled()
          and action is not None and not action.isEnabled()
          and not enabled and plain(reason)
          and reason in button.toolTip()
          and "solid or a sketch" in reason,
          "tooltip=%r" % (button.toolTip() if button else None,))

    # -- block fixture: 40 x 30 x 10, volume 12000 --------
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
    wait(0.5)
    view = Gui.ActiveDocument.ActiveView
    view.viewIsometric()
    view.fitAll()
    wait(0.5)

    def top_face(obj):
        faces = obj.Shape.Faces
        index = max(range(len(faces)),
                    key=lambda i: faces[i].CenterOfMass.z)
        return "Face%d" % (index + 1)

    def volume():
        doc.recompute()
        return body.Shape.Volume

    check("presspull_fixture_volume",
          abs(volume() - 12000.0) < 1e-6,
          "vol=%r" % volume())

    # -- solid present, nothing selected: live ------------
    Gui.Selection.clearSelection()
    wait(0.8)
    button = tool_button("Modify", "Press Pull")
    action = dropdown_action("Modify", "Press Pull")
    check("presspull_enabled_with_solid_no_selection",
          button is not None and button.isEnabled()
          and action is not None and action.isEnabled()
          and plain(button.toolTip())
          and "push or pull" in button.toolTip()
          and button.toolTip() == action.toolTip(),
          "tooltip=%r" % (button.toolTip() if button else None,))

    # -- face preselection: pull 5 mm, volume +6000 -------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(
        doc.Name, pad.Name, top_face(pad))
    wait(0.3)
    button.click()
    wait(1.2)
    panel = PanelBase.get_active_panel()
    ok, _cancel = ok_cancel()
    check("presspull_face_preselection_opens_panel",
          Guided.guided_panel_open() and panel is not None
          and panel._has_profile()
          and panel._face_profile is not None
          and panel._face_profile[1] == top_face(pad)
          and panel.profile_btn.text() == "1 selected"
          and ok is not None and ok.isEnabled(),
          "profile=%r btn=%r" % (
              getattr(panel, "_face_profile", None),
              panel.profile_btn.text() if panel else None))
    overlay = mw.findChild(QtWidgets.QWidget, "OverlayRight")
    central = mw.centralWidget()
    bar = Chrome.panel_title_bar()
    bar_label = (bar.findChild(QtWidgets.QLabel)
                 if bar is not None else None)
    tasks = mw.findChild(QtWidgets.QDockWidget, "Tasks")
    check("presspull_panel_titled_placed_right",
          overlay is not None and bar is not None
          and bar.isVisible() and bar_label is not None
          and bar_label.text() == "Press Pull"
          and tasks is not None
          and tasks.windowTitle() == "Press Pull"
          and overlay.width() == Chrome.PANEL_PLACEMENT_WIDTH
          and abs((overlay.x() + overlay.width())
                  - (central.x() + central.width())) <= 2,
          "title=%r overlay=%r central=%r" % (
              bar_label.text() if bar_label else None,
              overlay.geometry() if overlay else None,
              central.geometry()))
    panel.length_spin.setValue(5.0)
    wait(0.8)
    ok, _cancel = ok_cancel()
    ok.click()
    wait(1.0)
    check("presspull_pull_volume",
          not Guided.guided_panel_open()
          and abs(volume() - 18000.0) < 1e-6,
          "vol=%r tip=%r" % (volume(), body.Tip.Name))
    doc.undo()
    wait(0.5)
    check("presspull_pull_undo_restores",
          abs(volume() - 12000.0) < 1e-6,
          "vol=%r" % volume())

    # -- push: Reversed into the solid, 4 mm, -4800 -------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(
        doc.Name, pad.Name, top_face(pad))
    wait(0.3)
    tool_button("Modify", "Press Pull").click()
    wait(1.2)
    panel = PanelBase.get_active_panel()
    panel.reversed_check.setChecked(True)
    panel.length_spin.setValue(4.0)
    wait(0.8)
    push_preview = panel.feature.Shape.Volume
    ok, _cancel = ok_cancel()
    ok.click()
    wait(1.0)
    check("presspull_push_volume",
          abs(push_preview - 7200.0) < 1e-6
          and not Guided.guided_panel_open()
          and abs(volume() - 7200.0) < 1e-6
          and body.Tip.TypeId == "PartDesign::Pocket",
          "preview=%r vol=%r tip=%r" % (
              push_preview, volume(), body.Tip.Name))
    doc.undo()
    wait(0.5)
    check("presspull_push_undo_restores",
          abs(volume() - 12000.0) < 1e-6,
          "vol=%r" % volume())

    # -- nothing selected: panel waits for a pick ---------
    Gui.Selection.clearSelection()
    wait(0.3)
    tool_button("Modify", "Press Pull").click()
    wait(1.2)
    panel = PanelBase.get_active_panel()
    ok, cancel = ok_cancel()
    waits = (Guided.guided_panel_open() and panel is not None
             and not panel._has_profile()
             and ok is not None and not ok.isEnabled())
    # While the panel is open the ribbon tool greys with
    # the reason; cancelling brings it back.
    wait(0.8)
    button = tool_button("Modify", "Press Pull")
    greyed = (button is not None and not button.isEnabled()
              and "panel" in button.toolTip()
              and plain(button.toolTip()))
    cancel.click()
    wait(1.0)
    wait(0.8)
    button = tool_button("Modify", "Press Pull")
    check("presspull_no_selection_waits_and_ribbon_greys",
          waits and greyed
          and not Guided.guided_panel_open()
          and button is not None and button.isEnabled()
          and abs(volume() - 12000.0) < 1e-6,
          "waits=%r greyed=%r vol=%r" % (
              waits, greyed, volume()))

    # -- sketch-region preselection -----------------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(
        doc.Name, sk.Name, "InternalFace1")
    wait(0.3)
    tool_button("Modify", "Press Pull").click()
    wait(1.2)
    panel = PanelBase.get_active_panel()
    region_ok = (Guided.guided_panel_open()
                 and panel is not None
                 and panel.sketch is sk
                 and panel._subs == ["InternalFace1"])
    _ok, cancel = ok_cancel()
    cancel.click()
    wait(1.0)
    check("presspull_sketch_region_preselection",
          region_ok and not Guided.guided_panel_open()
          and abs(volume() - 12000.0) < 1e-6,
          "region_ok=%r vol=%r" % (region_ok, volume()))

    # -- marking menu: same shared path -------------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(
        doc.Name, pad.Name, top_face(pad))
    wait(0.3)
    gl = [w for w in mw.findChildren(QtWidgets.QWidget)
          if w.metaObject().className()
          == "Gui::View3DInventorViewer"][0]
    QTest.mouseClick(
        gl, QtCore.Qt.RightButton, QtCore.Qt.NoModifier,
        QtCore.QPoint(int(gl.width() * 0.5),
                      int(gl.height() * 0.5)))
    wait(0.8)
    menu = Chrome.marking_menu()
    slot = (menu.slot_buttons.get("press_pull")
            if menu is not None else None)
    slot_live = slot is not None and slot.isEnabled()
    if slot_live:
        slot.click()
        wait(1.2)
    panel = PanelBase.get_active_panel()
    marking_ok = (slot_live and Guided.guided_panel_open()
                  and panel is not None
                  and panel._has_profile()
                  and panel._command_name == "Press Pull")
    if Guided.guided_panel_open():
        _ok, cancel = ok_cancel()
        cancel.click()
        wait(1.0)
    check("presspull_marking_menu_same_path",
          marking_ok and not Guided.guided_panel_open()
          and abs(volume() - 12000.0) < 1e-6,
          "slot_live=%r marking_ok=%r vol=%r" % (
              slot_live, marking_ok, volume()))
    check("presspull_repeat_records_press_pull",
          Chrome.last_command()
          == (Chrome._PRESS_PULL_COMMAND, "Press Pull"),
          "last=%r" % (Chrome.last_command(),))

    # -- chrome off/on: existing switches govern ----------
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    off_clean = not Chrome.chrome_is_applied()
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    ribbon().show_tab("Solid", force=True)
    wait(0.8)
    button = tool_button("Modify", "Press Pull")
    check("presspull_chrome_off_on",
          off_clean and Chrome.chrome_is_applied()
          and button is not None and button.isEnabled())
    Chrome.set_chrome_enabled(False)
    wait(0.5)
except Exception as exc:
    import traceback
    _rec.gate_error("gate_presspull", exc)
    traceback.print_exc()

_rec.end_gate("gate_presspull")
_rec.finish()
