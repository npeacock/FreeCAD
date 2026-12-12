"""ASM-0 GUI baseline gate: desired assembly behaviour, pinned today.

Follows the F0 pattern: every check asserts the DESIRED modern-mode
behaviour, so at ASM-0 the gap checks FAIL -- that exact failure set
is the baseline, recorded as known_failing in check_manifest.json.
Later ASM pieces flip their checks green and update the manifest in
the same commit; any other change, better or worse, is a loud
failure in the runner.  Pin-pass checks record stock behaviour that
must not regress (stock workbench activation, panel Cancel hygiene,
simulation gating).

Gate-to-piece map: G-ASM-MODERN/INSERT/ENTRY -> ASM-1 (landed),
JOINT/JOINTPANEL -> ASM-2 (landed),
TANGENT -> ASM-3, GROUND -> ASM-4, DRIVE -> ASM-5, DIAG -> ASM-6,
PATTERN -> ASM-7, EXPLODE -> ASM-8, BOM/QUICK -> ASM-9,
SIM -> ASM-10, STOCK -> regression pin.

Traps honoured (ASM-0 probe): stock panels are closed by clicking
the visible Cancel button, never Gui.Control.closeDialog (leaks the
preview object and selection observers); insert-new-part is never
run on an unsaved document (modal save prompt); selecting a
component can flip the active workbench, so stock phases
re-activate explicitly.
"""
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtWidgets

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "asm0_gui", "VERIFY_ASM0_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_asm0_gui.results"))
check = _rec.check

STOCK_COMMANDS = [
    "Assembly_CreateAssembly", "Assembly_ActivateAssembly",
    "Assembly_Insert", "Assembly_InsertLink",
    "Assembly_InsertNewPart", "Assembly_SolveAssembly",
    "Assembly_ToggleGrounded", "Assembly_CreateJointRigidGroup",
    "Assembly_CreateJointFixed", "Assembly_CreateJointRevolute",
    "Assembly_CreateJointCylindrical", "Assembly_CreateJointSlider",
    "Assembly_CreateJointBall", "Assembly_CreateJointDistance",
    "Assembly_CreateJointParallel",
    "Assembly_CreateJointPerpendicular", "Assembly_CreateJointAngle",
    "Assembly_CreateJointRackPinion", "Assembly_CreateJointScrew",
    "Assembly_CreateJointGears", "Assembly_CreateJointBelt",
    "Assembly_CreateJointGearBelt",
    "Assembly_CreateView", "Assembly_CreateSnapshot",
    "Assembly_CreateSimulation", "Assembly_CreateBom",
    "Assembly_ExportASMT", "Assembly_LinkSelectLinked",
    "Assembly_SelectConflictingConstraints",
    "Assembly_SelectRedundantConstraints",
    "Assembly_SelectMalformedConstraints",
    "Assembly_SelectComponentsWithDoFs",
    "Assembly_SelectJointsOfComponent",
]
DIAGNOSTICS = [
    "Assembly_SelectConflictingConstraints",
    "Assembly_SelectRedundantConstraints",
    "Assembly_SelectMalformedConstraints",
    "Assembly_SelectComponentsWithDoFs",
]


def pump():
    Gui.updateGui()
    time.sleep(0.2)
    Gui.updateGui()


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


def find_widget(cls, object_name):
    mw = Gui.getMainWindow()
    for widget in mw.findChildren(cls):
        if widget.objectName() == object_name:
            return widget
    return None


def active_panel():
    import ModernDisplayPanelBase as PanelBase
    return PanelBase.get_active_panel()


def visible_texts():
    mw = Gui.getMainWindow()
    texts = []
    for bar in mw.findChildren(QtWidgets.QToolBar):
        if bar.isVisible():
            texts += [a.text().replace("&", "") for a in bar.actions()
                      if a.text()]
    menubar = mw.menuBar()
    if menubar is not None:
        for act in menubar.actions():
            menu = act.menu()
            if menu is not None:
                texts += [a.text().replace("&", "")
                          for a in menu.actions() if a.text()]
    return set(texts)


def modern_names():
    import ModernDisplayRegistry as Registry
    return Registry, list(Registry.command_names())


def has_modern(*words):
    _reg, names = modern_names()
    return any(all(w in n.lower() for w in words) for n in names)


def gate(name, fn):
    _rec.begin_gate(name)
    try:
        fn()
    except Exception as exc:
        _rec.gate_error(name, exc)
    _rec.end_gate(name)


STATE = {}


def g_modern():
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    import ModernDisplayRegistry as Registry
    import ModernDisplayTaskStrip as Strip
    import ModernDisplayPalette as Palette
    names = list(Registry.command_names())
    check("g_asm_modern_registry_assembly_section",
          "Assembly" in Registry.STRIP_SECTIONS,
          "sections=%r" % (Registry.STRIP_SECTIONS,))
    check("g_asm_modern_registry_commands",
          any("assembly" in n.lower() for n in names),
          "registry=%d commands" % len(names))
    check("g_asm_modern_strip_assembly_task",
          any("ssembly" in label for label, _wb in Strip.TASKS),
          "tasks=%r" % (Strip.TASKS,))
    hits = Palette.search_commands("assembly", limit=20)
    check("g_asm_modern_palette_without_stock",
          any("assembly" in h["name"].lower() for h in hits),
          "hits=%r" % ([h["name"] for h in hits],))
    registered = set(Gui.Command.listAll())
    check("g_asm_modern_stock_not_needed_for_entry",
          any(n.startswith("Modern_") and "assembly" in n.lower()
              for n in registered),
          "stock registered=%r"
          % ([n for n in STOCK_COMMANDS if n in registered],))
    # BOM availability with no assembly anywhere (ASM-9 desired:
    # inactive).  Recorded here, asserted in G-ASM-BOM.
    # Stock BOM availability with no assembly anywhere: activate
    # the stock workbench (entry checks above already ran) and
    # record isActive for G-ASM-BOM.
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    STATE["bom_active_no_assembly"] = bool(
        Gui.Command.get("Assembly_CreateBom").isActive())


def build_fixture():
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    Gui.runCommand("Assembly_CreateAssembly")
    pump()
    doc = App.ActiveDocument
    import UtilsAssembly
    asm = UtilsAssembly.activeAssembly()
    boxes = []
    for idx in (1, 2):
        box = asm.newObject("Part::Box", "Box%d" % idx)
        box.Length = 10
        box.Width = 10
        box.Height = 10
        box.Placement = App.Placement(
            App.Vector(20 * (idx - 1), 0, 0), App.Rotation())
        boxes.append(box)
    doc.recompute()
    pump()
    STATE.update(doc=doc, asm=asm, boxes=boxes)
    return doc, asm, boxes


def joint_names():
    import UtilsAssembly
    group = UtilsAssembly.getJointGroup(STATE["asm"])
    return [o.Name for o in group.Group]


def g_insert():
    # ASM-1: the guided insert panel (retargeted from the stock
    # panel proxy ASM-0 pinned; same check names/meanings).
    check("g_asm_insert_guided_command", has_modern("insert"))
    before = [o.Name for o in STATE["doc"].Objects]
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Modern_AssemblyInsert")
    pump()
    quantity = find_widget(QtWidgets.QSpinBox,
                           "ModernAssemblyInsertQuantity")
    check("g_asm_insert_quantity_field",
          quantity is not None and quantity.isVisible()
          and quantity.minimum() == 1,
          "quantity=%r" % (quantity,))
    ok = ok_button()
    check("g_asm_insert_ok_greyed_until_valid",
          ok is not None and not ok.isEnabled(),
          "ok=%r" % (ok.isEnabled() if ok else None,))
    click_cancel()
    check("g_asm_insert_cancel_clean",
          [o.Name for o in STATE["doc"].Objects] == before
          and not Gui.Control.activeDialog())


def g_entry():
    # ASM-1 acceptance, analytic: create an assembly from modern
    # mode, insert 2 instances of a part + 1 external link
    # (quantity honoured, placements analytic), new component in
    # this document by default and in a new file behind the
    # persisted preference, D8 off restores the pre-ASM-1 mode.
    import ModernDisplayAssembly as Assembly
    import ModernDisplayCmd as Cmd
    import ModernDisplayPalette as Palette
    check("g_asm_entry_d8_default_on",
          Assembly.assembly_tools_enabled()
          and not Assembly.new_component_in_new_file())
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    Gui.runCommand("Modern_Assembly")
    pump()
    panel = active_panel()
    created = click_ok()
    asm = doc.getObject("Assembly")
    check("g_asm_entry_create_assembly_guided",
          created and panel is not None and asm is not None
          and asm.TypeId == "Assembly::AssemblyObject"
          and doc.getObject("Joints") is not None
          and Assembly.active_assembly(doc) is asm
          and not Gui.Control.activeDialog(),
          "asm=%r" % (asm,))
    box = doc.addObject("Part::Box", "Box")
    box.Length = 10
    box.Width = 10
    box.Height = 10
    box.Placement = App.Placement(App.Vector(20, 0, 0),
                                  App.Rotation())
    doc.recompute()
    pump()
    Gui.runCommand("Modern_AssemblyInsert")
    pump()
    panel = active_panel()
    panel.source_list.setCurrentRow(0)
    panel.insert_quantity.setValue(2)
    pump()
    inserted = click_ok()
    links = [o for o in doc.Objects if o.TypeId == "App::Link"]
    places = sorted(tuple(o.Placement.Base) for o in links)
    check("g_asm_entry_insert_quantity_two_analytic",
          inserted and len(links) == 2
          and places == [(20.0, 0.0, 0.0), (20.0, 20.0, 0.0)]
          and all(o.LinkedObject is box for o in links),
          "places=%r" % (places,))
    # External insert: save friction in-panel, never silent.
    ext = App.newDocument("AsmGateExt")
    ebox = ext.addObject("Part::Box", "ExtBox")
    ebox.Length = 10
    ebox.Width = 10
    ebox.Height = 10
    ext.recompute()
    Gui.setActiveDocument(doc.Name)
    pump()
    Gui.runCommand("Modern_AssemblyInsert")
    pump()
    panel = active_panel()
    row = -1
    for idx in range(panel.source_list.count()):
        if "ExtBox" in panel.source_list.item(idx).text():
            row = idx
    panel.source_list.setCurrentRow(row)
    pump()
    ok = ok_button()
    save_btns = [find_widget(QtWidgets.QPushButton, name)
                 for name in ("ModernAssemblySaveOwner",
                              "ModernAssemblySaveSource")]
    friction = (ok is not None and not ok.isEnabled()
                and "Save" in panel.status_label.text()
                and all(b is not None and b.isEnabled()
                        for b in save_btns))
    # The in-panel Save buttons open a save-as dialog for these
    # unsaved gate documents (modal -- never click them here);
    # save programmatically to the same effect and re-check
    # that the friction clears.
    import tempfile
    tmp = tempfile.mkdtemp(prefix="asm1-gate-")
    ext.saveAs(tmp + "/ext.FCStd")
    doc.saveAs(tmp + "/main.FCStd")
    panel._refresh_all()
    pump()
    saved = bool(doc.FileName and ext.FileName)
    ok = ok_button()
    external_ok = ok is not None and ok.isEnabled()
    inserted = click_ok() if external_ok else False
    elinks = [o for o in doc.Objects
              if o.TypeId == "App::Link"
              and o.LinkedObject is ebox]
    check("g_asm_entry_external_save_friction_in_panel",
          friction and saved and external_ok and inserted
          and len(elinks) == 1
          and tuple(elinks[0].Placement.Base) == (0.0, 0.0, 0.0),
          "friction=%r saved=%r ok=%r links=%r"
          % (friction, saved, external_ok,
             [o.Name for o in elinks]))
    # New component: in this document by default (Q-ASM1).
    Gui.runCommand("Modern_AssemblyNewComponent")
    pump()
    panel = active_panel()
    default_in_doc = not panel.new_file_check.isChecked()
    panel.component_name.setText("Widget")
    panel.new_quantity.setValue(2)
    pump()
    inserted = click_ok()
    widget = doc.getObject("Widget")
    wlinks = [o for o in doc.Objects
              if o.TypeId == "App::Link"
              and o.LinkedObject is widget]
    places = sorted(tuple(o.Placement.Base) for o in wlinks)
    check("g_asm_entry_new_component_in_document_default",
          default_in_doc and inserted and widget is not None
          and widget.TypeId == "App::Part"
          and len(wlinks) == 2
          and places == [(0.0, 0.0, 0.0), (0.0, 10.0, 0.0)],
          "widget=%r places=%r" % (widget, places))
    # Persisted preference flips the default; external creation
    # then works end to end.
    Assembly.set_new_component_in_new_file(True)
    Gui.runCommand("Modern_AssemblyNewComponent")
    pump()
    panel = active_panel()
    pref_checked = panel.new_file_check.isChecked()
    import tempfile
    tmp = tempfile.mkdtemp(prefix="asm1-gate-new-")
    path = tmp + "/Gadget.FCStd"
    panel.component_name.setText("Gadget")
    panel.new_file_path.setText(path)
    pump()
    inserted = click_ok()
    glinks = [o for o in doc.Objects
              if o.TypeId == "App::Link"
              and o.LinkedObject is not None
              and o.LinkedObject.Name == "Gadget"
              and o.LinkedObject.Document is not doc]
    Assembly.set_new_component_in_new_file(False)
    check("g_asm_entry_new_component_new_file_preference",
          pref_checked and inserted and _os.path.exists(path)
          and len(glinks) == 1
          and not Assembly.new_component_in_new_file(),
          "pref=%r path=%r links=%r"
          % (pref_checked, path, [o.Name for o in glinks]))
    # D8 off: strip section/task/palette/classify all restore
    # the pre-ASM-1 zero-assembly-surface modern mode.
    Cmd.set_assembly_tools(False)
    pump()
    mw = Gui.getMainWindow()
    # Strip visibility follows on its poll tick; wait for it
    # rather than measuring mid-refresh.
    for _ in range(10):
        strip_btn = mw.findChild(
            QtWidgets.QPushButton, "ModernStrip_Modern_Assembly")
        task_btns = [b for b in mw.findChildren(
            QtWidgets.QPushButton)
            if b.text() == "Assembly" and b.isCheckable()]
        if ((strip_btn is None or not strip_btn.isVisible())
                and task_btns
                and not any(b.isVisible() for b in task_btns)):
            break
        pump()
    strip_btn = mw.findChild(QtWidgets.QPushButton,
                             "ModernStrip_Modern_Assembly")
    task_btns = [b for b in mw.findChildren(QtWidgets.QPushButton)
                 if b.text() == "Assembly" and b.isCheckable()]
    hits = [h["name"] for h in
            Palette.search_commands("assembly", limit=20)]
    off_parts = {
        "strip_hidden": (strip_btn is None
                         or not strip_btn.isVisible()),
        "task_hidden": bool(task_btns) and not any(
            b.isVisible() for b in task_btns),
        "palette_off": "Modern_Assembly" not in hits,
        "classify_off": Cmd.classify_object(asm) is None,
        "task_visible": [b.isVisible() for b in task_btns],
    }
    off_ok = all(off_parts[k] for k in
                 ("strip_hidden", "task_hidden", "palette_off",
                  "classify_off"))
    Cmd.set_assembly_tools(True)
    pump()
    check("g_asm_entry_d8_off_restores_prior_mode",
          off_ok and Cmd.classify_object(asm) == "AssemblyWorkbench",
          "off=%r parts=%r" % (off_ok, off_parts))


def g_joint():
    # ASM-2: the guided joint panel (retargeted from the stock
    # panel proxy ASM-0 pinned; same check names/meanings).
    check("g_asm_joint_guided_command", has_modern("joint"))
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.Selection.clearSelection()
    pump()
    before = joint_names()
    Gui.runCommand("Modern_AssemblyJoint")
    pump()
    panel = active_panel()
    ok = ok_button()
    check("g_asm_joint_ok_greyed_under_two_refs",
          panel is not None and ok is not None
          and not ok.isEnabled(),
          "panel=%r ok=%r" % (panel,
                               ok.isEnabled() if ok else None))
    accepted = panel.accept() if panel is not None else None
    pump()
    ok = ok_button()
    check("g_asm_joint_invalid_accept_refused_visibly",
          accepted is False and ok is not None
          and not ok.isEnabled()
          and "Select the first reference"
          in panel.status_label.text(),
          "accepted=%r status=%r"
          % (accepted,
             panel.status_label.text() if panel else None))
    click_cancel()
    check("g_asm_joint_cancel_removes_preview",
          joint_names() == before
          and active_panel() is None
          and not Gui.Control.activeDialog())


def _close_panel_fixture(doc):
    """Restore the shared fixture as the active assembly."""
    if active_panel() is not None:
        click_cancel()
    try:
        App.closeDocument(doc.Name)
    except Exception:
        pass
    Gui.setActiveDocument(STATE["doc"].Name)
    pump()
    import ModernDisplayAssembly as Assembly
    try:
        Assembly.activate_object(STATE["asm"])
    except Exception:
        pass
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()


def g_joint_panel():
    # ASM-2 acceptance: core types created by picks inside the
    # panel on a grounded hinge fixture, placements/angles
    # analytic (Base 20^3 grounded, Mover 10^3 at x=40; picks
    # Base.Face2 / Mover.Face1 at the origin-side vertices, so
    # the matched mover lands at (20,0,0) with angle 0).
    import math

    import JointObject
    import ModernDisplayAssembly as Assembly
    import ModernDisplayCmd as Cmd
    import ModernDisplayPalette as Palette
    import UtilsAssembly

    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    pump()
    base = asm.newObject("Part::Box", "Base")
    base.Length = 20
    base.Width = 20
    base.Height = 20
    mover = asm.newObject("Part::Box", "Mover")
    mover.Length = 10
    mover.Width = 10
    mover.Height = 10
    mover.Placement = App.Placement(App.Vector(40, 0, 0),
                                    App.Rotation())
    outside = doc.addObject("Part::Box", "Outside")
    doc.recompute()
    pump()
    group = UtilsAssembly.getJointGroup(asm)
    ground = group.newObject("App::FeaturePython", "Ground")
    JointObject.GroundedJoint(ground, base)
    doc.recompute()
    pump()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()

    def joints():
        return [o for o in group.Group
                if hasattr(o, "JointType")]

    def reset_mover():
        if active_panel() is not None:
            click_cancel()
        for joint in joints():
            Assembly._PanelBase.scrub_rollback_or_warn(doc, joint)
            doc.removeObject(joint.Name)
        mover.Placement = App.Placement(App.Vector(40, 0, 0),
                                        App.Rotation())
        doc.recompute()
        pump()

    def open_panel(joint_type):
        Gui.runCommand("Modern_AssemblyJoint")
        pump()
        panel = active_panel()
        panel.type_combo.setCurrentIndex(
            Assembly.JOINT_TYPES.index(joint_type))
        pump()
        return panel

    def pick_refs():
        Gui.Selection.addSelection(asm, "Base.Face2")
        pump()
        Gui.Selection.addSelection(asm, "Mover.Face1")
        pump()

    def near(vec, expected, tol=1e-6):
        return all(abs(a - e) <= tol
                   for a, e in zip(vec, expected))

    # Type row: core types only, nothing from the wider
    # vocabulary as a guided option.
    panel = open_panel("Revolute")
    items = [panel.type_combo.itemText(i)
             for i in range(panel.type_combo.count())]
    check("g_asm_jointpanel_types_core_only",
          items == ["Fixed", "Revolute", "Slider",
                    "Cylindrical", "Ball"],
          "items=%r" % (items,))
    # Hover JCS preview through the stock view provider.
    panel._presel = (doc.Name, asm.Name, "Base.Face2")
    panel._on_mouse_move({})
    pump()
    preview = panel._joint.ViewObject.Proxy.switch_JCS_preview
    check("g_asm_jointpanel_hover_jcs_preview",
          preview.whichChild.getValue() != -1,
          "whichChild=%r" % (preview.whichChild.getValue(),))
    # F2 filter: Faces refuses an edge pick inline.
    panel._filter_buttons["face"].click()
    pump()
    Gui.Selection.addSelection(asm, "Base.Edge1")
    pump()
    filter_refused = (
        panel._refs["ref1"] is None
        and "Pick filter is set to faces"
        in panel.status_label.text())
    panel._filter_buttons["all"].click()
    pump()
    check("g_asm_jointpanel_filter_refuses_inline",
          filter_refused,
          "status=%r" % (panel.status_label.text(),))
    # Invalid picks: outside the assembly, then same component.
    Gui.Selection.addSelection(outside, "Face1")
    pump()
    outside_refused = (
        panel._refs["ref1"] is None
        and "not inside" in panel.status_label.text())
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Base.Face1")
    pump()
    same_refused = (
        panel._refs["ref2"] is None
        and "two different components"
        in panel.status_label.text())
    check("g_asm_jointpanel_invalid_picks_refused_inline",
          outside_refused and same_refused,
          "outside=%r same=%r" % (outside_refused, same_refused))
    click_cancel()
    reset_mover()

    # Each core type by picks inside the panel, analytic.
    for joint_type in Assembly.JOINT_TYPES:
        panel = open_panel(joint_type)
        pick_refs()
        if joint_type == "Revolute":
            angle = math.degrees(
                UtilsAssembly.getJointXYAngle(panel._joint))
            hinge_ok = (near(tuple(mover.Placement.Base),
                             (20.0, 0.0, 0.0))
                        and abs(angle) < 1e-6
                        and panel._solve_rc == 0)
            panel.flip_btn.click()
            pump()
            yaw = mover.Placement.Rotation.getYawPitchRoll()[0]
            flipped = abs(abs(yaw) - 180.0) < 1e-6
            panel.flip_btn.click()
            pump()
            yaw = mover.Placement.Rotation.getYawPitchRoll()[0]
            check("g_asm_jointpanel_flip_reverse",
                  flipped and abs(yaw) < 1e-6,
                  "yaw=%r" % (yaw,))
            panel.offset_spin.setValue(5.0)
            pump()
            check("g_asm_jointpanel_offset_analytic",
                  near(tuple(mover.Placement.Base),
                       (15.0, 0.0, 0.0)),
                  "mover=%r" % (tuple(mover.Placement.Base),))
            panel.offset_spin.setValue(0.0)
            pump()
            for key in ("angle_min", "angle_max"):
                limit_check, limit_spin = \
                    panel._limit_widgets[key]
                limit_check.setChecked(True)
                limit_spin.setValue(30.0)
                pump()
            angle = math.degrees(
                UtilsAssembly.getJointXYAngle(panel._joint))
            check("g_asm_jointpanel_limits_angle_analytic",
                  abs(angle - 30.0) < 1e-4
                  and panel._joint.EnableAngleMin
                  and panel._joint.EnableAngleMax,
                  "angle=%r" % (angle,))
        if joint_type == "Fixed":
            panel.rotation_spin.setValue(90.0)
            pump()
            roll = mover.Placement.Rotation.getYawPitchRoll()[2]
            check("g_asm_jointpanel_rotation_field",
                  panel.rotation_spin.isEnabled()
                  and abs(abs(roll) - 90.0) < 1e-6,
                  "roll=%r" % (roll,))
            panel.rotation_spin.setValue(0.0)
            pump()
        if joint_type == "Slider":
            for key in ("length_min", "length_max"):
                limit_check, limit_spin = \
                    panel._limit_widgets[key]
                limit_check.setChecked(True)
                limit_spin.setValue(5.0)
                pump()
            check("g_asm_jointpanel_limits_length_analytic",
                  near(tuple(mover.Placement.Base),
                       (25.0, 0.0, 0.0))
                  and abs(UtilsAssembly.getJointDistance(
                      panel._joint) - 5.0) < 1e-6,
                  "mover=%r" % (tuple(mover.Placement.Base),))
        accepted = click_ok()
        created = joints()
        analytic = (
            accepted and len(created) == 1
            and created[0].JointType == joint_type
            and created[0].Reference1[0] is base
            and created[0].Reference2[0] is mover)
        if joint_type == "Revolute":
            analytic = analytic and hinge_ok
        elif joint_type == "Slider":
            analytic = analytic and near(
                tuple(mover.Placement.Base), (25.0, 0.0, 0.0))
        else:
            analytic = analytic and near(
                tuple(mover.Placement.Base), (20.0, 0.0, 0.0))
        check("g_asm_jointpanel_%s_analytic"
              % ("revolute_hinge" if joint_type == "Revolute"
                 else joint_type.lower()), analytic,
              "joints=%r mover=%r"
              % ([(o.Name, o.JointType) for o in created],
                 tuple(mover.Placement.Base)))
        reset_mover()

    # Cancel hygiene: no leaked joint/transaction, pose restored.
    panel = open_panel("Revolute")
    pick_refs()
    moved = near(tuple(mover.Placement.Base), (20.0, 0.0, 0.0))
    click_cancel()
    check("g_asm_jointpanel_cancel_hygiene",
          moved and not joints()
          and near(tuple(mover.Placement.Base), (40.0, 0.0, 0.0))
          and active_panel() is None
          and not Gui.Control.activeDialog(),
          "joints=%r mover=%r"
          % ([o.Name for o in joints()],
             tuple(mover.Placement.Base)))
    # X / external close hygiene (closeDialog never rejects).
    panel = open_panel("Revolute")
    pick_refs()
    Gui.Control.closeDialog()
    pump()
    time.sleep(0.5)
    pump()
    check("g_asm_jointpanel_close_hygiene",
          not joints()
          and near(tuple(mover.Placement.Base), (40.0, 0.0, 0.0))
          and active_panel() is None
          and not Gui.Control.activeDialog(),
          "joints=%r mover=%r"
          % ([o.Name for o in joints()],
             tuple(mover.Placement.Base)))

    # D8: guided joint panel off hides only the guided entry;
    # stock joint commands stay.  On restores it.
    import ModernDisplayTaskStrip as Strip

    def overflow():
        strip = Strip._TASK_STRIP
        return (strip.overflow_tool_commands()
                if strip is not None else [])

    # The panel's own "Guided joint panel" checkbox closes the
    # panel and reaps the preview when unchecked.
    panel = open_panel("Revolute")
    pick_refs()
    panel.guided_check.setChecked(False)
    pump()
    checkbox_parts = {
        "panel_gone": active_panel() is None,
        "joints_gone": not joints(),
        "mover_restored": near(
            tuple(mover.Placement.Base), (40.0, 0.0, 0.0)),
        "dialog_gone": not Gui.Control.activeDialog(),
        "mover": tuple(mover.Placement.Base),
        "joint_names": [o.Name for o in joints()],
    }
    checkbox_closed = all(
        checkbox_parts[k] for k in
        ("panel_gone", "joints_gone", "mover_restored",
         "dialog_gone"))
    Cmd.set_guided_joint_panel(False)
    pump()
    hits = [h["name"] for h in
            Palette.search_commands("joint", limit=50)]
    off_parts = {
        "checkbox_closed": checkbox_closed,
        "enabled_off": not Assembly.guided_joint_panel_enabled(),
        "palette_off": "Modern_AssemblyJoint" not in hits,
        "overflow_off": "Modern_AssemblyJoint" not in overflow(),
        "command_inactive": not Gui.Command.get(
            "Modern_AssemblyJoint").isActive(),
        "stock_active": Gui.Command.get(
            "Assembly_CreateJointFixed").isActive(),
    }
    guided_off = all(off_parts.values())
    Cmd.set_guided_joint_panel(True)
    pump()
    hits = [h["name"] for h in
            Palette.search_commands("joint", limit=50)]
    check("g_asm_jointpanel_d8_guided_off_on",
          guided_off
          and "Modern_AssemblyJoint" in hits
          and "Modern_AssemblyJoint" in overflow(),
          "off=%r parts=%r checkbox=%r"
          % (guided_off, off_parts, checkbox_parts))
    # D8: Assembly tools off removes the joint entry too, even
    # with the guided toggle on; on restores both.
    Cmd.set_assembly_tools(False)
    pump()
    hits = [h["name"] for h in
            Palette.search_commands("joint", limit=50)]
    assembly_off = (
        Assembly.guided_joint_panel_enabled()
        and "Modern_AssemblyJoint" not in hits
        and "Modern_AssemblyJoint" not in overflow()
        and "Modern_Assembly" not in overflow())
    Cmd.set_assembly_tools(True)
    pump()
    check("g_asm_jointpanel_d8_assembly_off_hides_joint",
          assembly_off
          and "Modern_AssemblyJoint" in overflow(),
          "off=%r" % (assembly_off,))
    _close_panel_fixture(doc)


def g_tangent():
    registered = set(Gui.Command.listAll())
    check("g_asm_tangent_command_registered",
          "Assembly_CreateJointTangent" in registered
          or has_modern("tangent"))
    import ModernDisplayPalette as Palette
    hits = Palette.search_commands("tangent", limit=20)
    check("g_asm_tangent_in_palette",
          any("tangent" in h["name"].lower()
              and ("assembly" in h["name"].lower()
                   or h["name"].startswith("Modern_"))
              for h in hits),
          "hits=%r" % ([h["name"] for h in hits],))
    check("g_asm_coupling_ratio_field", has_modern("ratio"))


def g_ground():
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    Gui.Selection.clearSelection()
    pump()
    before = joint_names()
    Gui.runCommand("Assembly_ToggleGrounded")
    pump()
    check("g_asm_ground_no_selection_guides",
          Gui.Control.activeDialog() or joint_names() != before,
          "silent no-op today")
    if Gui.Control.activeDialog():
        click_cancel()
    Gui.runCommand("Assembly_CreateJointRigidGroup")
    pump()
    check("g_asm_rigid_no_selection_guides",
          Gui.Control.activeDialog() or joint_names() != before,
          "silent no-op today")
    if Gui.Control.activeDialog():
        click_cancel()
    boxes = STATE["boxes"]
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(boxes[0])
    pump()
    Gui.runCommand("Assembly_ToggleGrounded")
    pump()
    check("g_asm_ground_positive_path",
          len(joint_names()) == len(before) + 1,
          "joints=%r" % (joint_names(),))
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(boxes[0])
    Gui.Selection.addSelection(boxes[1])
    pump()
    Gui.runCommand("Assembly_CreateJointRigidGroup")
    pump()
    check("g_asm_rigid_positive_path",
          len(joint_names()) == len(before) + 2,
          "joints=%r" % (joint_names(),))
    Gui.Selection.clearSelection()
    pump()


def g_drive():
    check("g_asm_drive_guided_command", has_modern("drive"))
    check("g_asm_drive_position_field", has_modern("position"))


def g_diag():
    check("g_asm_diag_modern_entry", has_modern("diagnos"))
    check("g_asm_interference_panel", has_modern("interference"))
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    texts = visible_texts()
    diag_texts = []
    for name in DIAGNOSTICS:
        info = Gui.Command.get(name).getInfo()
        diag_texts.append((info.get("menuText") or "").replace("&", ""))
    check("g_asm_diag_hidden_stock_pin",
          not any(t and t in texts for t in diag_texts),
          "diag=%r" % (diag_texts,))


def g_pattern():
    check("g_asm_pattern_guided_command",
          has_modern("assembly", "pattern"))
    check("g_asm_mirror_guided_command",
          has_modern("assembly", "mirror"))


def g_explode():
    check("g_asm_exploded_guided_entry", has_modern("exploded"))
    check("g_asm_snapshot_guided_entry", has_modern("snapshot"))
    before = [o.Name for o in STATE["doc"].Objects]
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    Gui.runCommand("Assembly_CreateSnapshot")
    pump()
    check("g_asm_snapshot_stock_creates",
          len(STATE["doc"].Objects) > len(before))


def g_bom():
    check("g_asm_bom_preview_entry", has_modern("bom"))
    check("g_asm_bom_inactive_without_assembly",
          STATE.get("bom_active_no_assembly") is False,
          "active=%r" % (STATE.get("bom_active_no_assembly"),))


def g_quick():
    import ModernDisplayRegistry as Registry
    try:
        defaults = Registry.quickbar_defaults("assembly")
    except Exception:
        defaults = None
    check("g_asm_quickbar_assembly_mode", bool(defaults),
          "defaults=%r" % (defaults,))
    try:
        groups = [g for g, _e in
                  Registry.quickbar_picker_groups("assembly")]
    except Exception:
        groups = []
    check("g_asm_quickbar_picker_assembly_group",
          any("ssembly" in g for g in groups),
          "groups=%r" % (groups,))


def g_sim():
    check("g_asm_sim_guided_entry", has_modern("simulation"))
    active = bool(Gui.Command.get(
        "Assembly_CreateSimulation").isActive())
    check("g_asm_sim_inactive_without_motion_joint", not active)
    import JointObject
    import UtilsAssembly
    group = UtilsAssembly.getJointGroup(STATE["asm"])
    joint = group.newObject("App::FeaturePython", "GateRevolute")
    JointObject.Joint(joint, 1)
    JointObject.ViewProviderJoint(joint.ViewObject)
    joint.Suppressed = False
    boxes = STATE["boxes"]
    joint.Reference1 = (boxes[0], ["Face1"])
    joint.Reference2 = (boxes[1], ["Face1"])
    pump()
    active = bool(Gui.Command.get(
        "Assembly_CreateSimulation").isActive())
    check("g_asm_sim_active_with_revolute", active)


def g_stock():
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    wb = Gui.activeWorkbench()
    check("g_asm_stock_wb_activates",
          wb is not None and wb.name() == "AssemblyWorkbench")
    toolbars = wb.listToolbars() if hasattr(wb, "listToolbars") else []
    check("g_asm_stock_toolbars",
          "Assembly" in toolbars and "Assembly Joints" in toolbars,
          "toolbars=%r" % (toolbars,))
    registered = set(Gui.Command.listAll())
    missing = [n for n in STOCK_COMMANDS if n not in registered]
    check("g_asm_stock_commands_registered", not missing,
          "missing=%r" % (missing,))
    import ModernDisplayCmd
    check("g_asm_stock_classify_assembly",
          ModernDisplayCmd.classify_object(STATE["asm"]) is not None,
          "classify=None today; ASM-1 flips this")
    # Tangent lives only in the joint-type combo today.
    Gui.Selection.clearSelection()
    pump()
    Gui.runCommand("Assembly_CreateJointFixed")
    pump()
    combo_items = []
    mw = Gui.getMainWindow()
    for combo in mw.findChildren(QtWidgets.QComboBox):
        items = [combo.itemText(i) for i in range(combo.count())]
        if "Tangent" in items:
            combo_items = items
    check("g_asm_stock_tangent_combo_only_pin",
          "Tangent" in combo_items
          and "Assembly_CreateJointTangent" not in registered,
          "combo=%r" % (combo_items,))
    click_cancel()


def run():
    gate("G-ASM-MODERN", g_modern)
    build_fixture()
    gate("G-ASM-INSERT", g_insert)
    gate("G-ASM-JOINT", g_joint)
    gate("G-ASM-JOINTPANEL", g_joint_panel)
    gate("G-ASM-TANGENT", g_tangent)
    gate("G-ASM-GROUND", g_ground)
    gate("G-ASM-DRIVE", g_drive)
    gate("G-ASM-DIAG", g_diag)
    gate("G-ASM-PATTERN", g_pattern)
    gate("G-ASM-EXPLODE", g_explode)
    gate("G-ASM-BOM", g_bom)
    gate("G-ASM-QUICK", g_quick)
    gate("G-ASM-SIM", g_sim)
    gate("G-ASM-STOCK", g_stock)
    gate("G-ASM-ENTRY", g_entry)
    _rec.finish()


from PySide import QtCore as _QtCore
_QtCore.QTimer.singleShot(500, run)
