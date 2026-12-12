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
JOINT -> ASM-2,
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
    strip_btn = mw.findChild(QtWidgets.QPushButton,
                             "ModernStrip_Modern_Assembly")
    task_btns = [b for b in mw.findChildren(QtWidgets.QPushButton)
                 if b.text() == "Assembly" and b.isCheckable()]
    hits = [h["name"] for h in
            Palette.search_commands("assembly", limit=20)]
    off_ok = ((strip_btn is None or not strip_btn.isVisible())
              and task_btns
              and not any(b.isVisible() for b in task_btns)
              and "Modern_Assembly" not in hits
              and Cmd.classify_object(asm) is None)
    Cmd.set_assembly_tools(True)
    pump()
    check("g_asm_entry_d8_off_restores_prior_mode",
          off_ok and Cmd.classify_object(asm) == "AssemblyWorkbench",
          "off=%r hits=%r" % (off_ok, hits))


def g_joint():
    check("g_asm_joint_guided_command", has_modern("joint"))
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    Gui.Selection.clearSelection()
    pump()
    before = joint_names()
    Gui.runCommand("Assembly_CreateJointFixed")
    pump()
    ok = ok_button()
    check("g_asm_joint_ok_greyed_under_two_refs",
          ok is not None and not ok.isEnabled(),
          "ok=%r" % (ok.isEnabled() if ok else None,))
    import JointObject
    task = JointObject.activeTask
    accepted = task.accept() if task is not None else None
    pump()
    check("g_asm_joint_invalid_accept_refused_visibly",
          accepted is False and ok is not None
          and not ok.isEnabled(),
          "accepted=%r" % (accepted,))
    click_cancel()
    check("g_asm_joint_cancel_removes_preview",
          joint_names() == before
          and JointObject.activeTask is None
          and not Gui.Control.activeDialog())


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
