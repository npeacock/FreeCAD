# verify_contact_gui.py -- contact sets.
# Groups of components that stop against each other on the
# guided motion paths: drive-by-number and drag-component
# in the joint panel stop at contact (sampled path, no
# tunnelling, exact solid overlap behind a bounding-box
# broadphase), pass through when Enable is off / in
# different sets / suppressed, refuse an already-
# overlapping start in plain words, persist in the
# document across save/reload, and vanish exactly (the
# earlier Assemble panel, no enforcement) when the D8
# Contact sets switch is off.  Enable defaults OFF.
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
    "contact_gui", "VERIFY_CONTACT_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_contact_gui.%d.results"
                    % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


def pump():
    Gui.updateGui()
    time.sleep(0.2)
    Gui.updateGui()


def wait(seconds=0.8):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


def click_cancel():
    mw = Gui.getMainWindow()
    for btn in mw.findChildren(QtWidgets.QPushButton):
        if (btn.text().replace("&", "").strip() == "Cancel"
                and btn.isVisible()):
            btn.click()
            pump()
            return True
    return False


def ok_button():
    mw = Gui.getMainWindow()
    for btn in mw.findChildren(QtWidgets.QPushButton):
        if (btn.text().replace("&", "").strip() == "OK"
                and btn.isVisible()):
            return btn
    return None


def click_ok():
    btn = ok_button()
    if btn is None or not btn.isEnabled():
        return False
    btn.click()
    pump()
    return True


def active_panel():
    import ModernDisplayPanelBase as PanelBase
    return PanelBase.get_active_panel()


try:
    QtCore.QTimer.singleShot(300000, _rec.finish)
except Exception:
    pass

Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_contact")

try:
    import ModernDisplayAssembly as Assembly
    import ModernDisplayChrome as Chrome
    import ModernDisplayRegistry as R

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    # -- defaults + registry + panel dataset -------------------
    check("contact_feature_default_on",
          Chrome.contact_sets_enabled() is True
          and Assembly.contact_sets_feature_enabled()
          is True
          and Chrome.chrome_enabled() is False)
    toggle = R.toggle("modern_chrome_contact_sets")
    check("contact_toggle_registered",
          toggle is not None
          and toggle["default"] is True
          and toggle["label"] == "Contact sets"
          and toggle["object_name"]
          == "ModernStrip_ContactSets"
          and toggle["strip_setting"] is True)
    check("contact_commands_registered",
          "Modern_AssemblyContactSets"
          in Gui.listCommands()
          and "Modern_AssemblyEnableContactSets"
          in Gui.listCommands()
          and R.command("Modern_AssemblyContactSets")
          is not None
          and R.command("Modern_AssemblyEnableContactSets")
          is not None)
    assemble = dict(Chrome.ribbon_panels("Solid"))["Assemble"]
    by_label = dict((label, (command, reason))
                    for label, command, reason in assemble)
    counts = (len(assemble),
              sum(1 for _l, c, _r in assemble if c),
              sum(1 for _l, c, _r in assemble if not c))
    check("contact_assemble_panel_real",
          counts == (23, 22, 1)
          and by_label["Contact Sets"]
          == ("Modern_AssemblyContactSets", None)
          and by_label["Enable Contact Sets"]
          == ("Modern_AssemblyEnableContactSets", None),
          "counts=%r contact=%r enable=%r"
          % (counts, by_label.get("Contact Sets"),
             by_label.get("Enable Contact Sets")))

    # -- fixture: Base grounded, Mover slider, Third obstacle --
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("ContactDoc")
    Gui.setActiveDocument(doc.Name)
    asm = Assembly.create_assembly(doc, "Assembly")
    base = asm.newObject("Part::Box", "Base")
    base.Length = base.Width = base.Height = 20
    mover = asm.newObject("Part::Box", "Mover")
    mover.Length = mover.Width = mover.Height = 10
    mover.Placement = App.Placement(
        App.Vector(40, 5, 0), App.Rotation())
    third = asm.newObject("Part::Box", "Third")
    third.Length = third.Width = third.Height = 10
    third.Placement = App.Placement(
        App.Vector(50, 0, 0), App.Rotation())
    doc.recompute()
    Assembly.create_grounded_joint(asm, base)
    doc.recompute()
    Assembly.activate_object(asm)
    wait(0.8)
    check("contact_enable_default_off",
          Assembly.contact_sets(asm) == []
          and not bool(getattr(
              asm, Assembly.CONTACT_ENABLED_PROP, False))
          and Assembly.contact_sets_enabled(asm) is False)

    # -- define a set in the guided panel -----------------------
    Gui.runCommand("Modern_AssemblyContactSets")
    wait(1.0)
    panel = active_panel()
    check("contact_panel_opens",
          panel is not None
          and isinstance(
              panel, Assembly.GuidedContactSetsPanel)
          and bool(Gui.Control.activeDialog()))
    for member in ("Mover", "Third"):
        index = panel.component_combo.findData(member)
        panel.component_combo.setCurrentIndex(index)
        panel.add_btn.click()
        pump()
    panel.enable_check.setChecked(True)
    pump()
    check("contact_panel_members_picked",
          panel.set_list.count() == 1
          and panel.member_list.count() == 2
          and panel.enable_check.isChecked(),
          "sets=%d members=%d"
          % (panel.set_list.count(),
             panel.member_list.count()))
    status = panel.status_label.text()
    check("contact_panel_status_limits",
          "bound parameter" in status
          and "not clamped" in status
          and "Enable ON" in status,
          "status=%r" % status)
    accepted = click_ok()
    pump()
    stored = Assembly.contact_sets(asm)
    check("contact_panel_accept_stores",
          accepted
          and len(stored) == 1
          and stored[0]["members"] == ["Mover", "Third"]
          and stored[0]["suppressed"] is False
          and Assembly.contact_sets_enabled(asm) is True,
          "stored=%r" % (stored,))

    # -- drive by number stops at contact ------------------------
    def open_slider_drive():
        Gui.activateWorkbench("ModernDisplayWorkbench")
        pump()
        Gui.runCommand("Modern_AssemblyJoint")
        wait(1.0)
        joint_panel = active_panel()
        joint_panel.type_combo.setCurrentIndex(
            Assembly.JOINT_TYPES.index("Slider"))
        pump()
        Gui.Selection.addSelection(asm, "Base.Face2")
        pump()
        Gui.Selection.addSelection(asm, "Mover.Face1")
        pump()
        joint_panel.drive_check.setChecked(True)
        pump()
        return joint_panel

    def open_drive_edit():
        Gui.activateWorkbench("ModernDisplayWorkbench")
        pump()
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(joint)
        pump()
        Gui.runCommand("Modern_AssemblyDrive")
        wait(1.0)
        return active_panel()

    panel = open_slider_drive()
    joint = panel._joint
    check("contact_drive_capture",
          abs(panel.drive_length_spin.value()) < 1e-6
          and abs(mover.Placement.Base.x - 20.0) < 1e-6,
          "spin=%r mover=%r"
          % (panel.drive_length_spin.value(),
             mover.Placement.Base))
    panel.drive_length_spin.setValue(25)
    pump()
    gap = mover.Shape.distToShape(third.Shape)[0]
    common = mover.Shape.common(third.Shape).Volume
    check("contact_drive_clamp_stops",
          abs(panel.drive_length_spin.value() - 20.0) < 0.01
          and abs(mover.Placement.Base.x - 40.0) < 0.01
          and gap < 0.01
          and common <= Assembly.CONTACT_OVERLAP_TOLERANCE,
          "spin=%r mover=%r gap=%r common=%r"
          % (panel.drive_length_spin.value(),
             mover.Placement.Base, gap, common))
    note = panel.drive_note.text() + panel.status_label.text()
    check("contact_drive_stop_note",
          "Stopped at contact" in note
          and "Mover" in note and "Third" in note,
          "note=%r" % note)
    panel.drive_length_spin.setValue(10)
    pump()
    panel.drive_length_spin.setValue(60)
    pump()
    check("contact_drive_no_tunnel",
          abs(panel.drive_length_spin.value() - 20.0) < 0.01
          and abs(mover.Placement.Base.x - 40.0) < 0.01,
          "spin=%r mover=%r"
          % (panel.drive_length_spin.value(),
             mover.Placement.Base))
    accepted = click_ok()
    pump()
    check("contact_drive_accept_commits",
          accepted and joint.EnablePosition
          and abs(joint.PositionLength.Value - 20.0) < 0.01
          and abs(mover.Placement.Base.x - 40.0) < 0.01,
          "accepted=%r length=%r mover=%r"
          % (accepted, joint.PositionLength,
             mover.Placement.Base))

    # -- save / reload -------------------------------------------
    doc.saveAs("/tmp/contact-gate.FCStd")
    App.closeDocument(doc.Name)
    pump()
    doc = App.openDocument("/tmp/contact-gate.FCStd")
    Gui.setActiveDocument(doc.Name)
    pump()
    asm = Assembly.assemblies(doc)[0]
    mover = doc.getObject("Mover")
    third = doc.getObject("Third")
    joint = [obj for obj in doc.Objects
             if hasattr(obj, "JointType")
             and obj.JointType == "Slider"][0]
    Assembly.activate_object(asm)
    wait(0.8)
    stored = Assembly.contact_sets(asm)
    check("contact_save_reload",
          len(stored) == 1
          and stored[0]["members"] == ["Mover", "Third"]
          and Assembly.contact_sets_enabled(asm) is True
          and abs(mover.Placement.Base.x - 40.0) < 0.01,
          "stored=%r mover=%r"
          % (stored, mover.Placement.Base))

    # -- drag component stops at contact --------------------------
    panel = open_drive_edit()
    view = Gui.getDocument(doc.Name).ActiveView
    view.viewIsometric()
    view.fitAll()
    pump()
    panel.drag_btn.click()
    pump()
    gl = None
    for widget in mw.findChildren(QtWidgets.QWidget):
        if widget.metaObject().className() \
                == "QOpenGLWidget" and widget.width() > 500:
            gl = widget

    def screen_point(vector):
        pt = view.getPointOnScreen(vector)
        return QtCore.QPoint(int(pt[0]),
                             int(gl.height() - pt[1]))

    class _FakeEvent(object):
        def __init__(self, pos):
            self._pos = pos

        def pos(self):
            return self._pos

        def button(self):
            return QtCore.Qt.LeftButton

    pivot, axis = panel._drag_axis()
    press_pos = screen_point(App.Vector(45, 5, 5))
    panel._drag_state = {
        "pivot": pivot, "axis": axis,
        "angle0": 0.0,
        "length0": panel.drive_length_spin.value(),
        "plane0": None,
        "param0": panel._drag_axis_param(
            press_pos, pivot, axis),
        "basis": None,
        "contact": {
            "length": panel.drive_length_spin.value()}}
    panel._drag_move(_FakeEvent(
        screen_point(App.Vector(140, 5, 5))))
    pump()
    check("contact_drag_clamp",
          abs(mover.Placement.Base.x - 40.0) < 0.01
          and abs(panel.drive_length_spin.value()
                  - 20.0) < 0.01
          and "stopped at contact"
          in panel.drive_note.text(),
          "mover=%r spin=%r note=%r"
          % (mover.Placement.Base,
             panel.drive_length_spin.value(),
             panel.drive_note.text()))
    panel._drag_state = None
    panel.drag_btn.click()
    pump()
    check("contact_drag_release_keeps",
          abs(mover.Placement.Base.x - 40.0) < 0.01,
          "mover=%r" % (mover.Placement.Base,))
    click_cancel()
    pump()

    # -- already overlapping: drive + drag refused ----------------
    Gui.runCommand("Modern_AssemblyEnableContactSets")
    pump()
    check("contact_enable_command_off",
          Assembly.contact_sets_enabled(asm) is False
          and not bool(getattr(
              asm, Assembly.CONTACT_ENABLED_PROP, False)))
    panel = open_drive_edit()
    panel.drive_length_spin.setValue(25)
    pump()
    accepted = click_ok()
    pump()
    overlap_made = (
        accepted
        and abs(mover.Placement.Base.x - 45.0) < 0.01
        and mover.Shape.common(third.Shape).Volume > 100)
    Gui.runCommand("Modern_AssemblyEnableContactSets")
    pump()
    panel = open_drive_edit()
    panel.drive_length_spin.setValue(30)
    pump()
    ok = ok_button()
    check("contact_overlap_start_refused",
          overlap_made
          and Assembly.contact_sets_enabled(asm) is True
          and abs(panel.drive_length_spin.value()
                  - 25.0) < 0.01
          and abs(mover.Placement.Base.x - 45.0) < 0.01
          and "already overlaps"
          in panel.status_label.text()
          and ok is not None and not ok.isEnabled(),
          "spin=%r mover=%r status=%r"
          % (panel.drive_length_spin.value(),
             mover.Placement.Base,
             panel.status_label.text()))
    view.viewIsometric()
    view.fitAll()
    pump()
    panel.drag_btn.click()
    pump()
    pressed = panel._drag_press(_FakeEvent(
        screen_point(App.Vector(50, 5, 5))))
    check("contact_overlap_drag_refused",
          pressed is True
          and panel._drag_state is None
          and "already overlaps" in (panel._refusal or "")
          and abs(mover.Placement.Base.x - 45.0) < 0.01,
          "pressed=%r refusal=%r mover=%r"
          % (pressed, panel._refusal,
             mover.Placement.Base))
    panel.drag_btn.click()
    pump()
    click_cancel()
    pump()

    # -- disabled: pass through ------------------------------------
    Gui.runCommand("Modern_AssemblyEnableContactSets")
    pump()
    panel = open_drive_edit()
    panel.drive_length_spin.setValue(30)
    pump()
    accepted = click_ok()
    pump()
    check("contact_disabled_pass_through",
          accepted
          and abs(mover.Placement.Base.x - 50.0) < 0.01
          and mover.Shape.common(third.Shape).Volume > 100,
          "mover=%r" % (mover.Placement.Base,))

    # -- different sets / suppressed set: pass through -------------
    Assembly.set_contact_sets(asm, [
        {"name": "Set A", "members": ["Mover", "Base"],
         "suppressed": False},
        {"name": "Set B", "members": ["Third", "Base"],
         "suppressed": False}], enabled=True)
    panel = open_drive_edit()
    panel.drive_length_spin.setValue(0)
    pump()
    panel.drive_length_spin.setValue(25)
    pump()
    check("contact_different_sets_pass",
          abs(panel.drive_length_spin.value() - 25.0) < 0.01
          and abs(mover.Placement.Base.x - 45.0) < 0.01
          and mover.Shape.common(third.Shape).Volume > 100,
          "spin=%r mover=%r"
          % (panel.drive_length_spin.value(),
             mover.Placement.Base))
    click_cancel()
    pump()
    Assembly.set_contact_sets(asm, [
        {"name": "Contact set 1",
         "members": ["Mover", "Third"],
         "suppressed": True}], enabled=True)
    panel = open_drive_edit()
    panel.drive_length_spin.setValue(0)
    pump()
    panel.drive_length_spin.setValue(25)
    pump()
    check("contact_suppressed_set_pass",
          abs(panel.drive_length_spin.value() - 25.0) < 0.01
          and abs(mover.Placement.Base.x - 45.0) < 0.01,
          "spin=%r mover=%r"
          % (panel.drive_length_spin.value(),
             mover.Placement.Base))
    click_cancel()
    pump()

    # -- grounded member blocks --------------------------------------
    # Park the mover clear first (set still suppressed):
    # driving out of the overlap pose with enforcement on
    # is refused by design, as pinned above.
    panel = open_drive_edit()
    panel.drive_length_spin.setValue(0)
    pump()
    click_ok()
    pump()
    Assembly.create_grounded_joint(asm, third)
    doc.recompute()
    Assembly.set_contact_sets(asm, [
        {"name": "Contact set 1",
         "members": ["Mover", "Third"],
         "suppressed": False}], enabled=True)
    panel = open_drive_edit()
    panel.drive_length_spin.setValue(25)
    pump()
    check("contact_grounded_member_blocks",
          Assembly.component_is_grounded(asm, third)
          and abs(panel.drive_length_spin.value()
                  - 20.0) < 0.01
          and abs(mover.Placement.Base.x - 40.0) < 0.01,
          "spin=%r mover=%r"
          % (panel.drive_length_spin.value(),
             mover.Placement.Base))
    click_cancel()
    pump()

    # -- broadphase + bounded work (core, measured) ------------------
    # Free the mover from the joint so the core pose
    # function owns its placement outright.
    joint.EnablePosition = False
    joint.Suppressed = True
    doc.recompute()
    mover.Placement = App.Placement(
        App.Vector(20, 0, 0), App.Rotation())
    doc.recompute()
    stats = {}
    overlaps = Assembly.contact_overlaps(asm, stats=stats)
    check("contact_broadphase_no_boolean_disjoint",
          overlaps == [] and stats.get("pairs") == 1
          and stats.get("booleans", 0) == 0,
          "stats=%r overlaps=%r" % (stats, overlaps))

    def slide_pose(values):
        mover.Placement = App.Placement(
            App.Vector(20 + values["length"], 0, 0),
            App.Rotation())
        doc.recompute()
        return 0

    result = Assembly.contact_clamp(
        asm, slide_pose, {"length": 0.0},
        {"length": 60.0})
    check("contact_clamp_work_bounded",
          result["stopped"] is True
          and abs(result["values"]["length"] - 20.0) < 0.01
          and result["samples"]
          <= Assembly.CONTACT_MAX_SAMPLES_DRIVE
          and result["booleans"]
          <= result["samples"]
          + Assembly.CONTACT_BISECT_STEPS + 2,
          "result=%r" % (result,))

    # -- panel Cancel restores stored sets ----------------------------
    before = Assembly.contact_sets(asm)
    Gui.runCommand("Modern_AssemblyContactSets")
    wait(1.0)
    panel = active_panel()
    panel.enable_check.setChecked(False)
    pump()
    panel.delete_set_btn.click()
    pump()
    click_cancel()
    pump()
    check("contact_panel_cancel_restores",
          Assembly.contact_sets(asm) == before
          and Assembly.contact_sets_enabled(asm) is True
          and not Gui.Control.activeDialog(),
          "stored=%r" % (Assembly.contact_sets(asm),))

    # -- D8 off: UI-11 exactly, no enforcement -------------------------
    Chrome.set_contact_sets_enabled(False)
    wait(0.5)
    off_assemble = dict(
        Chrome.ribbon_panels("Solid"))["Assemble"]
    check("contact_d8_off_panel_ui11",
          Chrome.contact_sets_enabled() is False
          and off_assemble == Chrome._ASSEMBLE_PANEL_UI11[1]
          and not Gui.Command.get(
              "Modern_AssemblyContactSets").isActive()
          and not Gui.Command.get(
              "Modern_AssemblyEnableContactSets").isActive())
    slide_pose({"length": 0.0})
    result = Assembly.contact_clamp(
        asm, slide_pose, {"length": 0.0},
        {"length": 25.0})
    check("contact_d8_off_no_enforcement",
          Assembly.contact_sets_enabled(asm) is False
          and result["stopped"] is False
          and result["booleans"] == 0
          and abs(mover.Placement.Base.x - 45.0) < 0.01,
          "result=%r mover=%r"
          % (result, mover.Placement.Base))
    Chrome.set_contact_sets_enabled(True)
    wait(0.5)
    check("contact_d8_reon_panel",
          Chrome.contact_sets_enabled() is True
          and dict(Chrome.ribbon_panels("Solid"))["Assemble"]
          == assemble
          and Assembly.contact_sets_enabled(asm) is True)

    # -- Settings switch reachable --------------------------------------
    strip_dock = mw.findChild(QtWidgets.QDockWidget,
                              "ModernTaskStripDock")
    buttons = []
    if strip_dock is not None:
        buttons = [b for b in strip_dock.findChildren(
            QtWidgets.QPushButton)
            if b.objectName() == "ModernStrip_ContactSets"]
    check("contact_settings_switch_reachable",
          len(buttons) == 1
          and buttons[0].text() == "Contact sets"
          and buttons[0].isCheckable(),
          "buttons=%r" % ([b.text() for b in buttons],))

    # -- chrome dropdown: real tools, Enable toggles ---------------------
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    for button in mw.findChildren(QtWidgets.QPushButton):
        if button.text() == "Got it" and button.isVisible():
            button.click()
            wait(0.5)
            break
    ribbon = Chrome.ribbon_widget()
    ribbon.show_tab("Solid", force=True)
    wait(0.8)

    def dropdown_action(label):
        for info in ribbon._panel_info:
            if info["name"] != "Assemble":
                continue
            for (lab, _cmd, _reason), action in zip(
                    info["all_tools"],
                    info["dropdown_actions"]):
                if lab == label:
                    return action
        return None

    contact_action = dropdown_action("Contact Sets")
    enable_action = dropdown_action("Enable Contact Sets")
    check("contact_chrome_dropdown_real",
          Chrome.chrome_is_applied()
          and contact_action is not None
          and contact_action.isEnabled()
          and enable_action is not None
          and enable_action.isEnabled())
    enable_action.trigger()
    wait(0.5)
    turned_off = Assembly.contact_sets_enabled(asm) is False
    enable_action = dropdown_action("Enable Contact Sets")
    enable_action.trigger()
    wait(0.5)
    check("contact_chrome_enable_toggles",
          turned_off
          and Assembly.contact_sets_enabled(asm) is True)
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("contact_final_chrome_off",
          not Chrome.chrome_is_applied())
except Exception as exc:
    import traceback
    _rec.gate_error("gate_contact", exc)
    traceback.print_exc()

_rec.end_gate("gate_contact")
_rec.finish()
