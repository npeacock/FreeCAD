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
TANGENT/JOINTVOCAB -> ASM-3 (landed),
GROUND/ASBUILT/SUPPRESS/EDITDELETE -> ASM-4 (landed),
DRIVE -> ASM-5 (landed),
DIAG -> ASM-6 (landed),
PATTERN -> ASM-7 (landed), EXPLODE -> ASM-8 (landed),
BOM/ISOLATE/QUICK -> ASM-9 (landed),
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
    # Modern BOM availability with no assembly anywhere
    # (ASM-9: inactive -- the guided entry lists an assembly,
    # never a whole-document sheet by surprise).  Recorded
    # here, asserted in G-ASM-BOM.
    STATE["bom_active_no_assembly"] = bool(
        Gui.Command.get("Modern_AssemblyBom").isActive())
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()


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
    # a separate file by default (Q-ASM1) and in this document
    # when toggled back, D8 off restores the pre-ASM-1 mode.
    # Check names predate the Q-ASM1 default flip and stay, so
    # the manifest is unchanged.
    import ModernDisplayAssembly as Assembly
    import ModernDisplayCmd as Cmd
    import ModernDisplayPalette as Palette
    check("g_asm_entry_d8_default_on",
          Assembly.assembly_tools_enabled()
          and Assembly.new_component_in_new_file())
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
    # New component: separate file by default (Q-ASM1).  The
    # assembly document was saved above, so the new file can
    # link in; quantity and placements stay analytic.
    Gui.runCommand("Modern_AssemblyNewComponent")
    pump()
    panel = active_panel()
    default_separate = panel.new_file_check.isChecked()
    import tempfile
    tmp = tempfile.mkdtemp(prefix="asm1-gate-new-")
    widget_path = tmp + "/Widget.FCStd"
    panel.component_name.setText("Widget")
    panel.new_file_path.setText(widget_path)
    panel.new_quantity.setValue(2)
    pump()
    inserted = click_ok()
    wlinks = [o for o in doc.Objects
              if o.TypeId == "App::Link"
              and o.LinkedObject is not None
              and o.LinkedObject.Name == "Widget"
              and o.LinkedObject.Document is not doc]
    places = sorted(tuple(o.Placement.Base) for o in wlinks)
    check("g_asm_entry_new_component_in_document_default",
          default_separate and inserted
          and _os.path.exists(widget_path)
          and len(wlinks) == 2
          and places == [(0.0, 0.0, 0.0), (0.0, 10.0, 0.0)],
          "path=%r places=%r" % (widget_path, places))
    # Toggling back to this document in the panel creates the
    # component here and persists the explicit OFF choice.
    Gui.runCommand("Modern_AssemblyNewComponent")
    pump()
    panel = active_panel()
    pref_checked = panel.new_file_check.isChecked()
    panel.new_file_check.setChecked(False)
    pump()
    panel.component_name.setText("Gadget")
    pump()
    inserted = click_ok()
    gadget = doc.getObject("Gadget")
    glinks = [o for o in doc.Objects
              if o.TypeId == "App::Link"
              and o.LinkedObject is gadget]
    check("g_asm_entry_new_component_new_file_preference",
          pref_checked and inserted and gadget is not None
          and gadget.TypeId == "App::Part"
          and len(glinks) == 1
          and not Assembly.new_component_in_new_file(),
          "pref=%r gadget=%r links=%r"
          % (pref_checked, gadget, [o.Name for o in glinks]))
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


def _reject_stock_task():
    """Close the stock solver task dialog (it returns after a
    guided panel closes and blocks command activation); guided
    panels are never touched."""
    if active_panel() is not None:
        return
    try:
        task = Gui.Control.activeTaskDialog()
    except Exception:
        task = None
    if task is not None:
        try:
            task.reject()
        except Exception:
            pass
        pump()


def _run_modern(command):
    _reject_stock_task()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand(command)
    pump()
    return active_panel()


def _scratch_fixture(ground_base=True):
    """Own scratch doc: Base 20^3 at origin, Mover 10^3 at
    (40,5,0), Third 10^3 at (70,0,0); Base grounded by the
    stock recipe unless told otherwise.  Caller restores the
    shared fixture with _close_panel_fixture(doc)."""
    import JointObject
    import ModernDisplayAssembly as Assembly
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
    base.Length = base.Width = base.Height = 20
    mover = asm.newObject("Part::Box", "Mover")
    mover.Length = mover.Width = mover.Height = 10
    mover.Placement = App.Placement(App.Vector(40, 5, 0),
                                    App.Rotation())
    third = asm.newObject("Part::Box", "Third")
    third.Length = third.Width = third.Height = 10
    third.Placement = App.Placement(App.Vector(70, 0, 0),
                                    App.Rotation())
    doc.recompute()
    pump()
    group = UtilsAssembly.getJointGroup(asm)
    if ground_base:
        ground = group.newObject("App::FeaturePython", "Ground")
        JointObject.GroundedJoint(ground, base)
        JointObject.ViewProviderGroundedJoint(
            ground.ViewObject)
        doc.recompute()
        pump()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    return doc, asm, base, mover, third, group


def _near(vec, expected, tol=1e-6):
    return all(abs(a - e) <= tol
               for a, e in zip(vec, expected))


def _delete_dialog():
    import ModernDisplayCmd as Cmd
    dialog = getattr(Cmd, "_DELETE_DIALOG", None)
    if dialog is not None and dialog.isVisible():
        return dialog
    return None


def _wait_delete_dialog(timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        dialog = _delete_dialog()
        if dialog is not None:
            return dialog
        Gui.updateGui()
        time.sleep(0.2)
    return None


def _schedule_stock_dialog_yes():
    """Click Yes on a stock modal (Object Dependencies / Delete
    Group Contents) when it appears; the delete itself is the
    action under test, the stock modal is not."""
    from PySide import QtCore

    def _click():
        mw = Gui.getMainWindow()
        for dialog in mw.findChildren(QtWidgets.QDialog):
            if dialog.isVisible() and dialog.windowTitle() in (
                    "Object Dependencies",
                    "Delete Group Contents Recursively?"):
                for btn in dialog.findChildren(
                        QtWidgets.QPushButton):
                    if "Yes" in btn.text():
                        btn.click()
                        return
        QtCore.QTimer.singleShot(300, _click)

    QtCore.QTimer.singleShot(300, _click)


def _delete_component(obj):
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(obj)
    pump()
    # Selection switching may leave Modern mode; the guard is
    # Modern-mode only (Q-H5), so re-activate before deleting.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_Delete")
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

    # Type row: all 14 types (ASM-3), modern-only tagged.
    panel = open_panel("Revolute")
    items = [panel.type_combo.itemText(i)
             for i in range(panel.type_combo.count())]
    check("g_asm_jointpanel_types_all14_tagged",
          items == ["Fixed", "Revolute", "Slider",
                    "Cylindrical", "Ball",
                    "Distance \u2014 Modern only",
                    "Parallel \u2014 Modern only",
                    "Perpendicular \u2014 Modern only",
                    "Angle \u2014 Modern only",
                    "RackPinion", "Screw", "Gears", "Belt",
                    "Tangent \u2014 Modern only"],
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
    for joint_type in Assembly.JOINT_CORE_TYPES:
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


def g_joint_vocab():
    # ASM-3 acceptance: every remaining type created via the
    # panel on fixtures, analytic; tangent cylinder-plane axis
    # at plane + radius exactly; gear ratio 2:1 field ->
    # follower angle analytic; invalid ratio text (NaN / inf /
    # negative / zero / huge) refused inline, nothing written.
    import math

    import JointObject
    import ModernDisplayAssembly as Assembly
    import UtilsAssembly

    def near(vec, expected, tol=1e-6):
        return all(abs(a - e) <= tol
                   for a, e in zip(vec, expected))

    def face_by_normal(obj, normal):
        for i, face in enumerate(obj.Shape.Faces):
            u, v = face.Surface.parameter(face.CenterOfMass)
            n = face.normalAt(u, v)
            if (abs(n.x - normal[0]) < 0.01
                    and abs(n.y - normal[1]) < 0.01
                    and abs(n.z - normal[2]) < 0.01):
                return "Face%d" % (i + 1)
        return None

    def cyl_face(obj):
        for i, face in enumerate(obj.Shape.Faces):
            if face.Surface.TypeId == "Part::GeomCylinder":
                return "Face%d" % (i + 1)
        return None

    def yaw(obj):
        return obj.Placement.Rotation.getYawPitchRoll()[0]

    def set_yaw(obj, deg):
        b = obj.Placement.Base
        obj.Placement = App.Placement(
            App.Vector(b.x, b.y, b.z),
            App.Rotation(App.Vector(0, 0, 1), deg))

    def ground(group, obj, name="Ground"):
        g = group.newObject("App::FeaturePython", name)
        JointObject.GroundedJoint(g, obj)
        return g

    def stock_joint(group, name, type_index, ref1, ref2):
        j = group.newObject("App::FeaturePython", name)
        JointObject.Joint(j, type_index)
        j.Proxy.setJointConnectors(
            j, [[ref1[0], [ref1[1], ref1[1]]],
                [ref2[0], [ref2[1], ref2[1]]]])
        return j

    def open_typed(joint_type):
        Gui.runCommand("Modern_AssemblyJoint")
        pump()
        panel = active_panel()
        panel.type_combo.setCurrentIndex(
            Assembly.JOINT_TYPES.index(joint_type))
        pump()
        return panel

    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()

    # -- Distance / Parallel / Perpendicular / Angle ----------
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    base = asm.newObject("Part::Box", "Base")
    base.Length = base.Width = base.Height = 20
    mover = asm.newObject("Part::Box", "Mover")
    mover.Length = mover.Width = mover.Height = 10
    mover.Placement = App.Placement(App.Vector(40, 0, 0),
                                    App.Rotation())
    doc.recompute()
    group = UtilsAssembly.getJointGroup(asm)
    ground(group, base)
    doc.recompute()
    pump()

    def joints_of(group_):
        return [o for o in group_.Group
                if hasattr(o, "JointType")]

    def reset_vocab():
        if active_panel() is not None:
            click_cancel()
        for joint in joints_of(group):
            Assembly._PanelBase.scrub_rollback_or_warn(
                doc, joint)
            doc.removeObject(joint.Name)
        mover.Placement = App.Placement(App.Vector(40, 0, 0),
                                        App.Rotation())
        doc.recompute()
        pump()

    def pick_base_mover():
        Gui.Selection.addSelection(asm, "Base.Face2")
        pump()
        Gui.Selection.addSelection(asm, "Mover.Face1")
        pump()

    panel = open_typed("Distance")
    panel.distance_spin.setValue(5.0)
    pump()
    pick_base_mover()
    accepted = click_ok()
    created = joints_of(group)
    check("g_asm_vocab_distance_analytic",
          accepted and len(created) == 1
          and created[0].JointType == "Distance"
          and abs(created[0].Distance.Value - 5.0) < 1e-9
          and near(tuple(mover.Placement.Base),
                   (25.0, 0.0, 0.0), 1e-4),
          "mover=%r joints=%r"
          % (tuple(mover.Placement.Base),
             [(o.Name, o.JointType) for o in created]))
    reset_vocab()

    set_yaw(mover, 30.0)
    doc.recompute()
    panel = open_typed("Parallel")
    pick_base_mover()
    accepted = click_ok()
    created = joints_of(group)
    check("g_asm_vocab_parallel_analytic",
          accepted and len(created) == 1
          and created[0].JointType == "Parallel"
          and abs(yaw(mover)) < 1e-4,
          "yaw=%r" % (yaw(mover),))
    reset_vocab()

    panel = open_typed("Perpendicular")
    pick_base_mover()
    accepted = click_ok()
    created = joints_of(group)
    check("g_asm_vocab_perpendicular_analytic",
          accepted and len(created) == 1
          and created[0].JointType == "Perpendicular"
          and abs(abs(yaw(mover)) - 90.0) < 1e-4,
          "yaw=%r" % (yaw(mover),))
    reset_vocab()

    panel = open_typed("Angle")
    panel.angle_spin.setValue(30.0)
    pump()
    pick_base_mover()
    accepted = click_ok()
    created = joints_of(group)
    check("g_asm_vocab_angle_analytic",
          accepted and len(created) == 1
          and created[0].JointType == "Angle"
          and abs(created[0].Angle.Value - 30.0) < 1e-9
          and abs(yaw(mover) - 30.0) < 1e-4,
          "yaw=%r" % (yaw(mover),))
    reset_vocab()

    # Tangent invalid pair: plane-plane refused at pick time.
    panel = open_typed("Tangent")
    Gui.Selection.addSelection(
        asm, "Base." + face_by_normal(base, (0, 0, 1)))
    pump()
    Gui.Selection.addSelection(
        asm, "Mover." + face_by_normal(mover, (0, 0, 1)))
    pump()
    check("g_asm_vocab_tangent_invalid_pair_refused",
          panel._refs["ref2"] is None
          and "Tangent joint" in panel.status_label.text()
          and joints_of(group) == [panel._joint],
          "status=%r" % (panel.status_label.text(),))
    click_cancel()
    _close_panel_fixture(doc)

    # -- Tangent analytic: roller axis at plane + radius ------
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    block = asm.newObject("Part::Box", "Block")
    block.Length, block.Width, block.Height = 60, 40, 10
    roller = asm.newObject("PartDesign::Body", "Roller")
    shaft = roller.newObject("PartDesign::AdditiveCylinder",
                             "Shaft")
    shaft.Radius, shaft.Height = 6, 40
    roller.Placement = App.Placement(
        App.Vector(0, 20, 30),
        App.Rotation(App.Vector(0, 1, 0), 90))
    doc.recompute()
    group = UtilsAssembly.getJointGroup(asm)
    ground(group, block)
    doc.recompute()
    pump()
    Gui.runCommand("Modern_AssemblyJointTangent")
    pump()
    panel = active_panel()
    preselected = (panel is not None
                   and panel._joint_type() == "Tangent")
    Gui.Selection.addSelection(
        asm, "Block." + face_by_normal(block, (0, 0, 1)))
    pump()
    Gui.Selection.addSelection(
        asm, "Roller." + cyl_face(roller))
    pump()
    axis_z = roller.Placement.Base.z
    accepted = click_ok()
    created = joints_of(group)
    check("g_asm_vocab_tangent_analytic",
          preselected and accepted and len(created) == 1
          and created[0].JointType == "Tangent"
          and abs(axis_z - 16.0) < 1e-4
          and abs(roller.Placement.Base.z - 16.0) < 1e-4
          and abs(roller.Placement.Base.y - 20.0) < 1e-4,
          "axis_z=%r roller=%r"
          % (axis_z, tuple(roller.Placement.Base)))
    _close_panel_fixture(doc)

    # -- Coupling rigs -----------------------------------------
    def zcyl(asm_, name, x, y=20, z=10):
        body = asm_.newObject("PartDesign::Body", name)
        cyl = body.newObject("PartDesign::AdditiveCylinder",
                             "Shaft")
        cyl.Radius, cyl.Height = 6, 40
        body.Placement = App.Placement(
            App.Vector(x, y, z), App.Rotation())
        return body

    def gear_rig():
        Gui.activateWorkbench("ModernDisplayWorkbench")
        pump()
        Gui.runCommand("Std_New")
        pump()
        doc_ = App.ActiveDocument
        asm_ = Assembly.create_assembly(doc_, "Assembly")
        Assembly.activate_object(asm_)
        bb = asm_.newObject("Part::Box", "Base")
        bb.Length, bb.Width, bb.Height = 200, 40, 10
        posts = [zcyl(asm_, "Post1", 30), zcyl(asm_, "Post2", 54)]
        gears = [zcyl(asm_, "Gear1", 30), zcyl(asm_, "Gear2", 54)]
        doc_.recompute()
        group_ = UtilsAssembly.getJointGroup(asm_)
        ground(group_, bb)
        for post in posts:
            ground(group_, post, "GroundPost")
        for post, gear in zip(posts, gears):
            stock_joint(group_, "Rev", 1,
                        (post, cyl_face(post)),
                        (gear, cyl_face(gear)))
        doc_.recompute()
        pump()
        return doc_, asm_, group_, gears

    doc, asm, group, gears = gear_rig()
    g1, g2 = gears
    Gui.runCommand("Modern_AssemblyJointRatio")
    pump()
    panel = active_panel()
    preselected = (panel is not None
                   and panel._joint_type() == "Gears"
                   and panel.ratio_edit.isVisible())
    Gui.Selection.addSelection(asm, "Gear1." + cyl_face(g1))
    pump()
    Gui.Selection.addSelection(asm, "Gear2." + cyl_face(g2))
    pump()
    before = (panel._joint.Distance.Value,
              panel._joint.Distance2.Value)
    bad_results = {}
    for bad in ("nan", "inf", "-2", "0", "1e308", "2:0",
                "abc"):
        panel.ratio_edit.setText(bad)
        pump()
        ok = ok_button()
        bad_results[bad] = (
            ok is not None and not ok.isEnabled()
            and "nothing was written"
            in panel.status_label.text()
            and (panel._joint.Distance.Value,
                 panel._joint.Distance2.Value) == before)
    check("g_asm_vocab_ratio_invalid_refused",
          preselected and all(bad_results.values()),
          "before=%r bad=%r status=%r"
          % (before, bad_results,
             panel.status_label.text()))
    panel.ratio_edit.setText("2:1")
    pump()
    written = (panel._joint.Distance.Value,
               panel._joint.Distance2.Value)
    accepted = click_ok()
    created = [o for o in joints_of(group)
               if o.JointType == "Gears"]
    set_yaw(g1, 30.0)
    doc.recompute()
    rc = asm.solve()
    check("g_asm_vocab_gears_ratio_analytic",
          accepted and len(created) == 1
          and written == (12.0, 6.0)
          and rc == 0 and abs(yaw(g1) - 30.0) < 0.5
          and abs(yaw(g2) + 60.0) < 0.5,
          "written=%r rc=%r g1=%r g2=%r"
          % (written, rc, yaw(g1), yaw(g2)))
    # Belt on the same rig: same direction.
    set_yaw(g1, 0.0)
    doc.recompute()
    asm.solve()
    for joint in created:
        Assembly._PanelBase.scrub_rollback_or_warn(doc, joint)
        doc.removeObject(joint.Name)
    set_yaw(g2, 0.0)
    doc.recompute()
    pump()
    panel = open_typed("Belt")
    panel.ratio_edit.setText("2:1")
    pump()
    Gui.Selection.addSelection(asm, "Gear1." + cyl_face(g1))
    pump()
    Gui.Selection.addSelection(asm, "Gear2." + cyl_face(g2))
    pump()
    accepted = click_ok()
    created = [o for o in joints_of(group)
               if o.JointType == "Belt"]
    set_yaw(g1, 30.0)
    doc.recompute()
    rc = asm.solve()
    check("g_asm_vocab_belt_ratio_analytic",
          accepted and len(created) == 1 and rc == 0
          and abs(yaw(g2) - 60.0) < 0.5,
          "rc=%r g2=%r" % (rc, yaw(g2)))
    _close_panel_fixture(doc)

    # RackPinion: ratio mm/rev -> pitch radius.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    bb = asm.newObject("Part::Box", "Base")
    bb.Length, bb.Width, bb.Height = 120, 40, 10
    post = zcyl(asm, "Post", 30)
    pinion = zcyl(asm, "Pinion", 30)
    rail = asm.newObject("PartDesign::Body", "Rail")
    rcyl = rail.newObject("PartDesign::AdditiveCylinder",
                          "Shaft")
    rcyl.Radius, rcyl.Height = 6, 40
    rail.Placement = App.Placement(
        App.Vector(10, 26, 30),
        App.Rotation(App.Vector(0, 1, 0), 90))
    rack = asm.newObject("PartDesign::Body", "Rack")
    kcyl = rack.newObject("PartDesign::AdditiveCylinder",
                          "Shaft")
    kcyl.Radius, kcyl.Height = 6, 40
    rack.Placement = App.Placement(
        App.Vector(10, 26, 30),
        App.Rotation(App.Vector(0, 1, 0), 90))
    doc.recompute()
    group = UtilsAssembly.getJointGroup(asm)
    ground(group, bb)
    ground(group, post, "GroundPost")
    ground(group, rail, "GroundRail")
    stock_joint(group, "RevPinion", 1,
                (post, cyl_face(post)),
                (pinion, cyl_face(pinion)))
    slider = stock_joint(group, "SliderRack", 3,
                         (rail, cyl_face(rail)),
                         (rack, cyl_face(rack)))
    doc.recompute()
    pump()
    panel = open_typed("RackPinion")
    panel.ratio_edit.setText("37.699")
    pump()
    Gui.Selection.addSelection(asm, "Rack." + cyl_face(rack))
    pump()
    Gui.Selection.addSelection(
        asm, "Pinion." + cyl_face(pinion))
    pump()
    pitch_radius = panel._joint.Distance.Value
    accepted = click_ok()
    created = [o for o in joints_of(group)
               if o.JointType == "RackPinion"]
    set_yaw(pinion, 30.0)
    doc.recompute()
    rc = asm.solve()
    check("g_asm_vocab_rackpinion_ratio_analytic",
          accepted and len(created) == 1
          and abs(pitch_radius - 6.0) < 0.01 and rc == 0
          and abs(UtilsAssembly.getJointDistance(slider)
                  - 6 * math.radians(30)) < 0.05,
          "pitch_radius=%r rc=%r dist=%r"
          % (pitch_radius, rc,
             UtilsAssembly.getJointDistance(slider)))
    _close_panel_fixture(doc)

    # Screw: ratio mm/rev is the thread pitch.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    bb = asm.newObject("Part::Box", "Base")
    bb.Length, bb.Width, bb.Height = 120, 40, 10
    post = zcyl(asm, "Post", 30)
    screw = zcyl(asm, "Screw", 30)
    nut = zcyl(asm, "Nut", 30)
    doc.recompute()
    group = UtilsAssembly.getJointGroup(asm)
    ground(group, bb)
    ground(group, post, "GroundPost")
    stock_joint(group, "RevScrew", 1,
                (post, cyl_face(post)),
                (screw, cyl_face(screw)))
    slider = stock_joint(group, "SliderNut", 3,
                         (post, cyl_face(post)),
                         (nut, cyl_face(nut)))
    doc.recompute()
    pump()
    panel = open_typed("Screw")
    panel.ratio_edit.setText("6.283")
    pump()
    Gui.Selection.addSelection(asm, "Screw." + cyl_face(screw))
    pump()
    Gui.Selection.addSelection(asm, "Nut." + cyl_face(nut))
    pump()
    pitch = panel._joint.Distance.Value
    accepted = click_ok()
    created = [o for o in joints_of(group)
               if o.JointType == "Screw"]
    set_yaw(screw, 30.0)
    doc.recompute()
    rc = asm.solve()
    check("g_asm_vocab_screw_ratio_analytic",
          accepted and len(created) == 1
          and abs(pitch - 6.283) < 1e-9 and rc == 0
          and abs(UtilsAssembly.getJointDistance(slider)
                  + math.radians(30)) < 0.05,
          "pitch=%r rc=%r dist=%r"
          % (pitch, rc,
             UtilsAssembly.getJointDistance(slider)))
    _close_panel_fixture(doc)


def g_ground():
    # ASM-4: guided ground/rigid panels guide with no selection
    # (stock commands silently no-op); stock positive paths on
    # the shared fixture stay pinned exactly.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.Selection.clearSelection()
    pump()
    before = joint_names()
    panel = _run_modern("Modern_AssemblyGround")
    ok = ok_button()
    check("g_asm_ground_no_selection_guides",
          panel is not None
          and type(panel).__name__ == "GuidedGroundPanel"
          and "Select a component" in panel.status_label.text()
          and ok is not None and not ok.isEnabled()
          and joint_names() == before,
          "panel=%r status=%r"
          % (type(panel).__name__ if panel else None,
             panel.status_label.text() if panel else None))
    click_cancel()
    panel = _run_modern("Modern_AssemblyRigidGroup")
    ok = ok_button()
    check("g_asm_rigid_no_selection_guides",
          panel is not None
          and type(panel).__name__ == "GuidedRigidGroupPanel"
          and "at least two" in panel.status_label.text()
          and ok is not None and not ok.isEnabled()
          and joint_names() == before,
          "panel=%r status=%r"
          % (type(panel).__name__ if panel else None,
             panel.status_label.text() if panel else None))
    click_cancel()
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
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

    # Analytic ground/rigid on an own scratch doc.
    import ModernDisplayAssembly as Assembly

    doc, asm, base, mover, third, group = _scratch_fixture(
        ground_base=False)
    panel = _run_modern("Modern_AssemblyGround")
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    preview_grounded = asm.isPartGrounded(base)
    accepted = panel.accept() if panel is not None else False
    pump()
    grounds = [o for o in group.Group
               if hasattr(o, "ObjectToGround")]
    check("g_asm_ground_panel_analytic",
          preview_grounded and accepted
          and asm.isPartGrounded(base)
          and "ReadOnly" in base.getPropertyStatus("Placement")
          and len(grounds) == 1
          and grounds[0].ObjectToGround is base,
          "grounds=%r grounded=%r"
          % ([o.Name for o in grounds],
             asm.isPartGrounded(base)))
    # Cancel restores: pick the grounded base (preview
    # ungrounds), Cancel keeps the same ground object.
    ground_name = grounds[0].Name
    panel = _run_modern("Modern_AssemblyGround")
    Gui.Selection.addSelection(base)
    pump()
    preview_ungrounded = not asm.isPartGrounded(base)
    click_cancel()
    check("g_asm_ground_cancel_restores",
          preview_ungrounded and asm.isPartGrounded(base)
          and doc.getObject(ground_name) is not None
          and active_panel() is None,
          "grounded=%r ground=%r"
          % (asm.isPartGrounded(base),
             doc.getObject(ground_name)))
    # Double-click the ground: guided panel preselected, OK
    # ungrounds and clears ReadOnly.
    ground = doc.getObject(ground_name)
    routed = ground.ViewObject.Proxy.doubleClicked(
        ground.ViewObject)
    pump()
    panel = active_panel()
    unground_status = (panel.status_label.text()
                       if panel is not None else "")
    accepted = panel.accept() if panel is not None else False
    pump()
    check("g_asm_ground_doubleclick_ungrounds",
          routed and panel is not None
          and "ungrounds Base" in unground_status
          and accepted and not asm.isPartGrounded(base)
          and "ReadOnly" not in base.getPropertyStatus(
              "Placement")
          and doc.getObject(ground_name) is None,
          "routed=%r status=%r grounded=%r"
          % (routed, unground_status,
             asm.isPartGrounded(base)))
    # Re-ground for the rigid checks.
    panel = _run_modern("Modern_AssemblyGround")
    Gui.Selection.addSelection(base)
    pump()
    panel.accept()
    pump()

    # Rigid group via panel: mover+third, relative pose exact,
    # honesty note in the status.
    rel_before = mover.Placement.inverse() * third.Placement
    panel = _run_modern("Modern_AssemblyRigidGroup")
    Gui.Selection.addSelection(mover)
    pump()
    one_ok = ok_button()
    one_greyed = one_ok is not None and not one_ok.isEnabled()
    Gui.Selection.addSelection(third)
    pump()
    honesty = ("still needs a joint or ground"
               in panel.status_label.text())
    accepted = panel.accept() if panel is not None else False
    pump()
    rigids = [o for o in group.Group
              if hasattr(o, "ObjectsToRigidGroup")]
    rel_after = mover.Placement.inverse() * third.Placement
    check("g_asm_rigid_panel_analytic",
          one_greyed and honesty and accepted
          and len(rigids) == 1
          and [o.Name for o in rigids[0].ObjectsToRigidGroup]
          == [mover.Name, third.Name]
          and _near(tuple(rel_after.Base),
                    tuple(rel_before.Base))
          and _near(tuple(mover.Placement.Base), (40.0, 5.0, 0.0))
          and _near(tuple(third.Placement.Base), (70.0, 0.0, 0.0)),
          "rigids=%r rel=%r"
          % ([o.Name for o in rigids],
             tuple(rel_after.Base)))
    rigid = rigids[0]
    # Suppress via edit double-click; displaced member does not
    # sync; unsuppress via edit snaps the relative pose back.
    routed = rigid.ViewObject.Proxy.doubleClicked(
        rigid.ViewObject)
    pump()
    panel = active_panel()
    seeded = (panel is not None
              and panel._members == [mover.Name, third.Name])
    panel.suppressed_check.setChecked(True)
    pump()
    panel.accept()
    pump()
    third.Placement = App.Placement(App.Vector(120, 40, 0),
                                    App.Rotation())
    doc.recompute()
    rc_suppressed = asm.solve()
    no_sync = _near(tuple(third.Placement.Base),
                    (120.0, 40.0, 0.0))
    routed2 = rigid.ViewObject.Proxy.doubleClicked(
        rigid.ViewObject)
    pump()
    panel = active_panel()
    panel.suppressed_check.setChecked(False)
    pump()
    panel.accept()
    pump()
    rel_snapped = mover.Placement.inverse() * third.Placement
    check("g_asm_rigid_suppress_snapback",
          routed and seeded and routed2 and no_sync
          and not rigid.Suppressed
          and _near(tuple(rel_snapped.Base),
                    tuple(rel_before.Base)),
          "rc_suppressed=%r third=%r rel=%r"
          % (rc_suppressed, tuple(third.Placement.Base),
             tuple(rel_snapped.Base)))
    _close_panel_fixture(doc)

    # Rigid-only honesty: members with no joint/ground still
    # solve -5 (membership is not a grounded rigid body).
    doc, asm, base, mover, third, group = _scratch_fixture(
        ground_base=False)
    panel = _run_modern("Modern_AssemblyRigidGroup")
    Gui.Selection.addSelection(mover)
    pump()
    Gui.Selection.addSelection(third)
    pump()
    panel.accept()
    pump()
    doc.recompute()
    check("g_asm_rigid_honesty_solve_minus5",
          asm.solve() == -5,
          "solve=%r" % (asm.solve(),))
    _close_panel_fixture(doc)


def g_asbuilt():
    # ASM-4 as-built: constrain at the current pose, nothing
    # moves on creation (byte-identical placements).
    import ModernDisplayAssembly as Assembly

    doc, asm, base, mover, third, group = _scratch_fixture()
    before = App.Placement(mover.Placement)
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    panel.asbuilt_check.setChecked(True)
    pump()
    fields_off = (not panel.offset_spin.isEnabled()
                  and not panel.flip_btn.isEnabled())
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    identical_preview = mover.Placement == before
    status = panel.status_label.text()
    accepted = panel.accept()
    pump()
    joints = [o for o in group.Group if hasattr(o, "JointType")]
    joint = joints[-1] if joints else None
    identical_create = mover.Placement == before
    # Third is a free part: it would make the whole-assembly
    # solve -5 and mask the as-built restore.  Remove it for
    # the displacement check, recreate it below.
    Assembly._PanelBase.scrub_rollback_or_warn(doc, third)
    doc.removeObject(third.Name)
    doc.recompute()
    mover.Placement = App.Placement(
        App.Vector(90, 40, 0),
        App.Rotation(App.Vector(0, 0, 1), 30))
    doc.recompute()
    rc = asm.solve()
    check("g_asm_asbuilt_fixed_byte_identical",
          fields_off and identical_preview and accepted
          and identical_create and joint is not None
          and joint.Detach1 and joint.Detach2
          and "As-built" in status and rc == 0
          and _near(tuple(mover.Placement.Base), (40.0, 5.0, 0.0))
          and abs(mover.Placement.Rotation.getYawPitchRoll()[0])
          < 1e-6,
          "joint=%r mover=%r rc=%r"
          % (joint.Name if joint else None,
             tuple(mover.Placement.Base), rc))
    third = asm.newObject("Part::Box", "Third")
    third.Length = third.Width = third.Height = 10
    third.Placement = App.Placement(App.Vector(70, 0, 0),
                                    App.Rotation())
    doc.recompute()
    pump()
    # Toggling as-built off restores the normal path: the
    # preview matches the connectors up (mover moves) and
    # Detach clears on OK.
    mover.Placement = App.Placement(before)
    doc.recompute()
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    panel.asbuilt_check.setChecked(True)
    pump()
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Third.Face1")
    pump()
    third_before = App.Placement(third.Placement)
    identical_third = third.Placement == third_before
    panel.asbuilt_check.setChecked(False)
    pump()
    moved = not _near(tuple(third.Placement.Base),
                      tuple(third_before.Base), tol=1e-6)
    accepted = panel.accept()
    pump()
    joints = [o for o in group.Group if hasattr(o, "JointType")]
    check("g_asm_asbuilt_toggle_off_normal",
          identical_third and moved and accepted
          and not joints[-1].Detach1
          and not joints[-1].Detach2,
          "third=%r detach=%r/%r"
          % (tuple(third.Placement.Base),
             joints[-1].Detach1, joints[-1].Detach2))
    # Ineligible types: Tangent and coupling refuse as-built in
    # plain words; the checkbox is disabled.
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Tangent"))
    pump()
    tangent_off = (not panel.asbuilt_check.isEnabled()
                   and "not available for Tangent"
                   in panel.asbuilt_note.text())
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Gears"))
    pump()
    gears_off = (not panel.asbuilt_check.isEnabled()
                 and "not available for Gears"
                 in panel.asbuilt_note.text())
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    fixed_on = panel.asbuilt_check.isEnabled()
    click_cancel()
    check("g_asm_asbuilt_ineligible_types",
          tangent_off and gears_off and fixed_on,
          "tangent=%r gears=%r fixed=%r"
          % (tangent_off, gears_off, fixed_on))
    _close_panel_fixture(doc)


def g_suppress():
    # ASM-4 suppression: joint-panel checkbox, list panel,
    # analytic free/restore.
    import ModernDisplayAssembly as Assembly

    doc, asm, base, mover, third, group = _scratch_fixture()
    # No free Third: solve must report only the suppression.
    Assembly._PanelBase.scrub_rollback_or_warn(doc, third)
    doc.removeObject(third.Name)
    mover.Placement = App.Placement(App.Vector(40, 0, 0),
                                    App.Rotation())
    doc.recompute()
    pump()
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    panel.suppressed_check.setChecked(True)
    pump()
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    ok = ok_button()
    status = panel.status_label.text()
    accepted = panel.accept()
    pump()
    joints = [o for o in group.Group if hasattr(o, "JointType")]
    joint = joints[-1] if joints else None
    check("g_asm_suppress_joint_panel_checkbox",
          accepted and joint is not None and joint.Suppressed
          and ok is not None and ok.isEnabled()
          and status.startswith("Suppressed:")
          and _near(tuple(mover.Placement.Base), (40.0, 0.0, 0.0)),
          "joint=%r status=%r mover=%r"
          % (joint.Name if joint else None, status,
             tuple(mover.Placement.Base)))
    # Suppressed frees the part (solve -5, displaced pose
    # stays); unsuppressing restores the constrained pose.
    mover.Placement = App.Placement(App.Vector(80, 20, 0),
                                    App.Rotation())
    doc.recompute()
    rc_suppressed = asm.solve()
    stayed = _near(tuple(mover.Placement.Base), (80.0, 20.0, 0.0))
    joint.Suppressed = False
    doc.recompute()
    rc_live = asm.solve()
    check("g_asm_suppress_frees_and_restores",
          rc_suppressed == -5 and stayed and rc_live == 0
          and _near(tuple(mover.Placement.Base), (20.0, 0.0, 0.0)),
          "rc=%r/%r mover=%r"
          % (rc_suppressed, rc_live,
             tuple(mover.Placement.Base)))
    # List panel: joint listed, plain components not listed,
    # live toggle, Cancel restores, OK commits.
    panel = _run_modern("Modern_AssemblySuppress")
    listed = sorted(panel._suppress_checks) if panel else []
    note_ok = panel is not None and any(
        "Plain components cannot be suppressed" in label.text()
        for label in panel.form.findChildren(QtWidgets.QLabel))
    panel._suppress_checks[joint.Name].setChecked(True)
    pump()
    live = joint.Suppressed
    click_cancel()
    restored = not joint.Suppressed
    panel = _run_modern("Modern_AssemblySuppress")
    panel._suppress_checks[joint.Name].setChecked(True)
    pump()
    accepted = panel.accept()
    pump()
    check("g_asm_suppress_list_panel_toggle",
          listed == [joint.Name] and note_ok and live
          and restored and accepted and joint.Suppressed,
          "listed=%r note=%r live=%r restored=%r"
          % (listed, note_ok, live, restored))
    _close_panel_fixture(doc)


def g_editdelete():
    # ASM-4 joint edit routing + delete guard extension + D8.
    import ModernDisplayAssembly as Assembly
    import ModernDisplayCmd as Cmd

    doc, asm, base, mover, third, group = _scratch_fixture()
    mover.Placement = App.Placement(App.Vector(40, 0, 0),
                                    App.Rotation())
    doc.recompute()
    pump()
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Revolute"))
    pump()
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    panel.accept()
    pump()
    joints = [o for o in group.Group if hasattr(o, "JointType")]
    joint = joints[-1]
    joint.Label = "Hinge"
    doc.recompute()
    pump()
    # Cancel leaves the joint and pose unchanged.
    routed = joint.ViewObject.Proxy.doubleClicked(
        joint.ViewObject)
    pump()
    panel = active_panel()
    editing = (panel is not None
               and type(panel).__name__ == "GuidedJointPanel"
               and panel._edit_name == joint.Name)
    panel.offset_spin.setValue(9.0)
    pump()
    click_cancel()
    check("g_asm_joint_edit_cancel_unchanged",
          routed and editing
          and abs(float(joint.Offset2.Base.z)) < 1e-9
          and _near(tuple(mover.Placement.Base), (20.0, 0.0, 0.0))
          and joint.Label == "Hinge",
          "routed=%r editing=%r offset=%r mover=%r"
          % (routed, editing, joint.Offset2.Base.z,
             tuple(mover.Placement.Base)))
    # Change + OK updates the same object (offset 5 -> x=15).
    routed = joint.ViewObject.Proxy.doubleClicked(
        joint.ViewObject)
    pump()
    panel = active_panel()
    panel.offset_spin.setValue(5.0)
    pump()
    accepted = panel.accept()
    pump()
    joints_after = [o for o in group.Group
                    if hasattr(o, "JointType")]
    check("g_asm_joint_edit_doubleclick",
          routed and accepted
          and [o.Name for o in joints_after] == [joint.Name]
          and joint.Label == "Hinge"
          and abs(float(joint.Offset2.Base.z) - 5.0) < 1e-9
          and _near(tuple(mover.Placement.Base), (15.0, 0.0, 0.0)),
          "joints=%r mover=%r"
          % ([o.Name for o in joints_after],
             tuple(mover.Placement.Base)))
    # Guided toggle off: double-click falls back to the stock
    # panel (no guided panel opens).
    Cmd.set_guided_joint_panel(False)
    pump()
    routed = joint.ViewObject.Proxy.doubleClicked(
        joint.ViewObject)
    pump()
    stock_open = (active_panel() is None
                  and bool(Gui.Control.activeDialog()))
    click_cancel()
    Cmd.set_guided_joint_panel(True)
    pump()
    check("g_asm_joint_edit_toggle_off_stock",
          routed and stock_open and active_panel() is None,
          "routed=%r stock=%r" % (routed, stock_open))
    # D8: Assembly tools off closes the ground panel and drops
    # the new entries from the overflow; on restores them.
    import ModernDisplayTaskStrip as Strip

    def overflow():
        strip = Strip._TASK_STRIP
        return (strip.overflow_tool_commands()
                if strip is not None else [])

    panel = _run_modern("Modern_AssemblyGround")
    Cmd.set_assembly_tools(False)
    pump()
    pump()
    off_ok = (active_panel() is None
              and "Modern_AssemblyGround" not in overflow()
              and "Modern_AssemblyRigidGroup" not in overflow()
              and "Modern_AssemblySuppress" not in overflow())
    Cmd.set_assembly_tools(True)
    pump()
    check("g_asm_d8_assembly_off_closes_new_panels",
          panel is not None and off_ok
          and "Modern_AssemblyGround" in overflow()
          and "Modern_AssemblyRigidGroup" in overflow()
          and "Modern_AssemblySuppress" in overflow(),
          "off=%r overflow=%r" % (off_ok, overflow()))
    _close_panel_fixture(doc)

    # Delete guard: jointed component warns naming the joint;
    # Remove restores component + joint.
    doc, asm, base, mover, third, group = _scratch_fixture()
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    panel.accept()
    pump()
    joint = [o for o in group.Group
             if hasattr(o, "JointType")][-1]
    joint_name = joint.Name
    _delete_component(mover)
    dialog = _wait_delete_dialog()
    label = dialog._label.text() if dialog else ""
    removed = False
    if dialog is not None:
        dialog._btn_remove.click()
        pump()
        removed = (doc.getObject("Mover") is not None
                   and doc.getObject(joint_name) is not None)
    check("g_asm_delete_guard_warns_names_joint",
          dialog is not None and joint.Name in label
          and "deleted with it" in label and removed,
          "label=%r removed=%r" % (label, removed))
    # Delete Anyway: deletion stands.  (Fresh references: the
    # undo recreated the objects.)
    mover = doc.getObject("Mover")
    _delete_component(mover)
    dialog = _wait_delete_dialog()
    anyway = False
    if dialog is not None:
        dialog._btn_anyway.click()
        pump()
        anyway = (doc.getObject("Mover") is None
                  and doc.getObject(joint_name) is None)
    check("g_asm_delete_guard_delete_anyway",
          dialog is not None and anyway,
          "dialog=%r anyway=%r" % (dialog is not None, anyway))
    _close_panel_fixture(doc)

    # Surviving suppressed joint: left broken, named; Remove
    # restores the component and the reference.
    doc, asm, base, mover, third, group = _scratch_fixture()
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    panel.suppressed_check.setChecked(True)
    pump()
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    panel.accept()
    pump()
    joint = [o for o in group.Group
             if hasattr(o, "JointType")][-1]
    joint_name = joint.Name
    _delete_component(mover)
    dialog = _wait_delete_dialog()
    label = dialog._label.text() if dialog else ""
    removed = False
    if dialog is not None:
        dialog._btn_remove.click()
        pump()
        restored_joint = doc.getObject(joint_name)
        removed = (doc.getObject("Mover") is not None
                   and restored_joint is not None
                   and restored_joint.Reference2 is not None
                   and restored_joint.Reference2[0].Name
                   == "Mover")
    check("g_asm_delete_guard_suppressed_survivor",
          dialog is not None and joint_name in label
          and "left broken" in label and removed,
          "label=%r removed=%r" % (label, removed))
    _close_panel_fixture(doc)

    # Silent cases: joint alone, component without joints,
    # guard toggle off, whole-assembly cascade.
    doc, asm, base, mover, third, group = _scratch_fixture()
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    panel.accept()
    pump()
    joint = [o for o in group.Group
             if hasattr(o, "JointType")][-1]
    _delete_component(joint)
    joint_alone_silent = _wait_delete_dialog(timeout=1.5) is None
    _delete_component(third)
    no_joint_silent = _wait_delete_dialog(timeout=1.5) is None
    # Re-joint mover, then delete with the guard off.
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    panel.accept()
    pump()
    Cmd.set_delete_guard(False)
    pump()
    _delete_component(mover)
    guard_off_silent = _wait_delete_dialog(timeout=1.5) is None
    Cmd.set_delete_guard(True)
    pump()
    _schedule_stock_dialog_yes()
    _delete_component(asm)
    pump()
    pump()
    assembly_silent = _wait_delete_dialog(timeout=1.5) is None
    check("g_asm_delete_guard_silent_cases",
          joint_alone_silent and no_joint_silent
          and guard_off_silent and assembly_silent,
          "joint=%r no_joint=%r off=%r assembly=%r"
          % (joint_alone_silent, no_joint_silent,
             guard_off_silent, assembly_silent))
    _close_panel_fixture(doc)


def g_drive():
    # ASM-5: drive joints by number.  The two ASM-0 checks
    # keep their names, strengthened from substring probes
    # to real panel behaviour; the rest pin the acceptance
    # analytically (typed numbers land exactly, capture on
    # enable does not jump, outside-limits refused in plain
    # words with pose unchanged, bound parameter drives,
    # drag number follows live, save/reload persists).
    import math

    from PySide import QtCore
    from PySide6.QtTest import QTest

    import ModernDisplayAssembly as Assembly
    import ModernDisplayPalette as Palette
    import ModernDisplayRegistry as Registry
    import ModernDisplaySketch as Sketch
    import UtilsAssembly

    def measured(joint):
        return math.degrees(
            UtilsAssembly.getJointXYAngle(joint))

    # Guided command: registered, palette-findable, opens
    # the panel with drive enabled and guiding.
    doc, asm, base, mover, third, group = _scratch_fixture()
    hits = Palette.search_commands("drive", limit=20)
    panel = _run_modern("Modern_AssemblyDrive")
    check("g_asm_drive_guided_command",
          "Modern_AssemblyDrive"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblyDrive"
                  for h in hits)
          and panel is not None
          and panel.drive_check.isChecked(),
          "hits=%r panel=%r"
          % ([h["name"] for h in hits], panel))
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    joint = panel._joint
    check("g_asm_drive_position_field",
          panel.drive_angle_spin.isEnabled()
          and abs(panel.drive_angle_spin.value()
                  - measured(joint)) < 1e-6
          and abs(measured(joint)) < 1e-6
          and joint.EnablePosition,
          "spin=%r measured=%r enable=%r"
          % (panel.drive_angle_spin.value(),
             measured(joint), joint.EnablePosition))
    # Typed 90 lands exactly (Return commits the field, not
    # the panel).
    panel.drive_angle_spin.setFocus()
    panel.drive_angle_spin.selectAll()
    QTest.keyClicks(panel.drive_angle_spin, "90")
    QTest.keyClick(panel.drive_angle_spin,
                   QtCore.Qt.Key_Return)
    pump()
    check("g_asm_drive_revolute_90_typed",
          active_panel() is panel
          and abs(measured(joint) - 90.0) < 1e-6
          and abs(joint.PositionAngle.Value - 90.0) < 1e-9
          and _near(mover.Placement.Base, (20, 0, 0), 1e-6),
          "measured=%r pos=%r mover=%r"
          % (measured(joint), joint.PositionAngle,
             mover.Placement))
    # F7 offset binding on the revolute joint.
    Sketch.add_parameter(doc, "off", 2.0, "mm")
    pump()
    off_edit = panel._binding_fields["offset"]["edit"]
    off_edit.setFocus()
    off_edit.selectAll()
    QTest.keyClicks(off_edit, "=off")
    QTest.keyClick(off_edit, QtCore.Qt.Key_Return)
    pump()
    offset_bound = (
        dict(joint.ExpressionEngine or {}).get(
            ".Offset2.Base.z") == "Parameters.off"
        and abs(measured(joint) - 90.0) < 1e-6)
    # Outside limits: refused in plain words, pose and
    # stored value unchanged, OK greyed, never clamped.
    panel._limit_widgets["angle_min"][0].setChecked(True)
    pump()
    panel._limit_widgets["angle_min"][1].setValue(-45)
    pump()
    panel._limit_widgets["angle_max"][0].setChecked(True)
    pump()
    panel._limit_widgets["angle_max"][1].setValue(45)
    pump()
    ok = ok_button()
    check("g_asm_drive_outside_limits_refused",
          offset_bound
          and abs(measured(joint) - 90.0) < 1e-6
          and abs(joint.PositionAngle.Value - 90.0) < 1e-9
          and "above the angle limit 45"
          in panel.status_label.text()
          and "never clamped silently"
          in panel.status_label.text()
          and ok is not None and not ok.isEnabled(),
          "measured=%r status=%r"
          % (measured(joint), panel.status_label.text()))
    panel.drive_angle_spin.setValue(30)
    pump()
    panel._limit_widgets["angle_min"][0].setChecked(False)
    pump()
    panel._limit_widgets["angle_max"][0].setChecked(False)
    pump()
    panel.drive_angle_spin.setValue(90)
    pump()
    accepted = panel.accept()
    pump()
    # Save/reload persistence of the driven 90.
    doc.saveAs("/tmp/asm5-gate-drive.FCStd")
    App.closeDocument(doc.Name)
    pump()
    doc = App.openDocument("/tmp/asm5-gate-drive.FCStd")
    pump()
    joint = [o for o in doc.Objects
             if hasattr(o, "JointType")][0]
    mover = doc.getObject("Mover")
    check("g_asm_drive_persists_reload",
          accepted and joint.EnablePosition
          and abs(joint.PositionAngle.Value - 90.0) < 1e-9
          and abs(measured(joint) - 90.0) < 1e-6,
          "enable=%r pos=%r measured=%r"
          % (joint.EnablePosition, joint.PositionAngle,
             measured(joint)))
    # Capture-current-pose: Drive entry on the selected
    # joint opens editing it; enabling/seeding does not
    # jump the pose.  Cancel restores exactly.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(joint)
    pump()
    panel = _run_modern("Modern_AssemblyDrive")
    capture_ok = (
        panel is not None
        and abs(measured(joint) - 90.0) < 1e-6
        and abs(panel.drive_angle_spin.value() - 90.0) < 1e-6)
    if panel is not None:
        panel.drive_angle_spin.setValue(45)
        pump()
    moved45 = abs(measured(joint) - 45.0) < 1e-6
    click_cancel()
    check("g_asm_drive_capture_and_cancel",
          capture_ok and moved45
          and abs(measured(joint) - 90.0) < 1e-6
          and abs(joint.PositionAngle.Value - 90.0) < 1e-9,
          "capture=%r moved45=%r measured=%r"
          % (capture_ok, moved45, measured(joint)))
    _close_panel_fixture(doc)

    # Slider by number + bound parameter + in-canvas input.
    doc, asm, base, mover, third, group = _scratch_fixture()
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Slider"))
    pump()
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    joint = panel._joint
    panel.drive_check.setChecked(True)
    pump()
    capture = abs(panel.drive_length_spin.value()) < 1e-6
    panel.drive_length_spin.setValue(25)
    pump()
    check("g_asm_drive_slider_by_number",
          capture
          and abs(UtilsAssembly.getJointDistance(joint)
                  - 25.0) < 1e-6
          and _near(mover.Placement.Base, (45, 0, 0), 1e-6),
          "capture=%r dist=%r mover=%r"
          % (capture,
             UtilsAssembly.getJointDistance(joint),
             mover.Placement))
    Sketch.add_parameter(doc, "slide", 15.0, "mm")
    pump()
    edit = panel._binding_fields["drive_length"]["edit"]
    edit.setFocus()
    edit.selectAll()
    QTest.keyClicks(edit, "=slide")
    QTest.keyClick(edit, QtCore.Qt.Key_Return)
    pump()
    bound = (dict(joint.ExpressionEngine or {}).get(
                 "PositionLength") == "Parameters.slide"
             and abs(UtilsAssembly.getJointDistance(joint)
                     - 15.0) < 1e-6
             and panel.drive_length_spin.isReadOnly()
             and "bound to =slide"
             in panel.status_label.text())
    # F7 also binds limit and offset fields.
    Sketch.add_parameter(doc, "cap", 40.0, "mm")
    pump()
    panel._limit_widgets["length_max"][0].setChecked(True)
    pump()
    for key, text in (("length_max", "=cap"),):
        bound_edit = panel._binding_fields[key]["edit"]
        bound_edit.setFocus()
        bound_edit.selectAll()
        QTest.keyClicks(bound_edit, text)
        QTest.keyClick(bound_edit, QtCore.Qt.Key_Return)
        pump()
    engine = dict(joint.ExpressionEngine or {})
    bound = bound and \
        engine.get("LengthMax") == "Parameters.cap"
    Sketch.set_parameter_value(doc, "slide", 35.0)
    pump()
    doc.recompute()
    pump()
    check("g_asm_drive_bound_parameter",
          bound
          and abs(joint.PositionLength.Value - 35.0) < 1e-9
          and abs(UtilsAssembly.getJointDistance(joint)
                  - 35.0) < 1e-6
          and _near(mover.Placement.Base, (55, 0, 0), 1e-6),
          "bound=%r len=%r mover=%r"
          % (bound, joint.PositionLength, mover.Placement))
    # F6 overlay: bound expression shown; typed plain
    # number unbinds and lands exactly.
    shown = panel._show_drive_incanvas()
    pump()
    overlay_text = ""
    if shown and panel._incanvas_box is not None:
        _lab, field = panel._incanvas_box._fields[
            "drive_length"]
        overlay_text = field.text()
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, "20")
        QTest.keyClick(field, QtCore.Qt.Key_Return)
        pump()
    check("g_asm_drive_incanvas_input",
          shown and overlay_text == "=slide"
          and abs(UtilsAssembly.getJointDistance(joint)
                  - 20.0) < 1e-6
          and "PositionLength" not in dict(
              joint.ExpressionEngine or {}),
          "shown=%r overlay=%r dist=%r engine=%r"
          % (shown, overlay_text,
             UtilsAssembly.getJointDistance(joint),
             joint.ExpressionEngine))
    panel.accept()
    pump()
    _close_panel_fixture(doc)

    # Ineligible types: disabled with the reason stated.
    doc, asm, base, mover, third, group = _scratch_fixture()
    panel = _run_modern("Modern_AssemblyJoint")
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Fixed"))
    pump()
    fixed_note = panel.drive_note.text()
    fixed_disabled = not panel.drive_check.isEnabled()
    panel.type_combo.setCurrentIndex(
        Assembly.JOINT_TYPES.index("Gears"))
    pump()
    check("g_asm_drive_ineligible_plain_words",
          fixed_disabled
          and "no single angle or length" in fixed_note
          and not panel.drive_check.isEnabled()
          and "follow their ratio"
          in panel.drive_note.text(),
          "fixed=%r gears=%r"
          % (fixed_note, panel.drive_note.text()))
    click_cancel()
    _close_panel_fixture(doc)

    # Drag component: real canvas drag, number follows
    # live, release keeps the pose, OK commits it with
    # drive off (EnablePosition not left holding it).
    doc, asm, base, mover, third, group = _scratch_fixture()
    panel = _run_modern("Modern_AssemblyJoint")
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    joint = panel._joint
    view = Gui.getDocument(doc.Name).ActiveView
    view.fitAll()
    pump()
    panel.drag_btn.click()
    pump()
    mw = Gui.getMainWindow()
    gl = None
    for widget in mw.findChildren(QtWidgets.QWidget):
        if widget.metaObject().className() \
                == "QOpenGLWidget" and widget.width() > 500:
            gl = widget
    pt = view.getPointOnScreen(App.Vector(25, 5, 5))
    x, y = int(pt[0]), int(gl.height() - pt[1])
    QTest.mousePress(gl, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(x, y))
    pump()
    QTest.mouseMove(gl, QtCore.QPoint(x, y - 120))
    pump()
    live_angle = measured(joint)
    live_spin = panel.drive_angle_spin.value()
    QTest.mouseRelease(gl, QtCore.Qt.LeftButton,
                       QtCore.Qt.NoModifier,
                       QtCore.QPoint(x, y - 120))
    pump()
    panel.drag_btn.click()
    pump()
    accepted = panel.accept()
    pump()
    check("g_asm_drive_drag_live_number",
          abs(live_angle) > 5.0
          and abs(live_spin - live_angle) < 2e-3  # spin shows 3 decimals
          and accepted
          and abs(measured(joint) - live_angle) < 1e-6
          and not joint.EnablePosition,
          "live=%r spin=%r committed=%r enable=%r"
          % (live_angle, live_spin, measured(joint),
             joint.EnablePosition))
    _close_panel_fixture(doc)

    # D8: guided-joint off closes the drive panel and
    # inactivates the entry; Assembly tools off likewise.
    doc, asm, base, mover, third, group = _scratch_fixture()
    panel = _run_modern("Modern_AssemblyDrive")
    Assembly.set_guided_joint_panel(False)
    pump()
    pump()
    guided_off = (
        active_panel() is None
        and not Gui.Command.get(
            "Modern_AssemblyDrive").isActive())
    Assembly.set_guided_joint_panel(True)
    pump()
    panel = _run_modern("Modern_AssemblyDrive")
    Assembly.set_assembly_tools(False)
    pump()
    pump()
    tools_off = (
        active_panel() is None
        and not Gui.Command.get(
            "Modern_AssemblyDrive").isActive())
    Assembly.set_assembly_tools(True)
    pump()
    check("g_asm_drive_d8_off_restores",
          guided_off and tools_off,
          "guided_off=%r tools_off=%r"
          % (guided_off, tools_off))
    _close_panel_fixture(doc)


def g_diag():
    # ASM-6: plain-words diagnostics + interference.  The two
    # ASM-0 checks keep their names, strengthened from
    # substring probes to real panel behaviour; the rest pin
    # the acceptance analytically (free/island/redundant/
    # malformed/clamp/coupling named and selectable, the
    # D16-in-D12 pair at 879.646 mm3, clean reports none,
    # on-solve default off and on, banner toggle, Cancel
    # restores, D8 off closes).
    import math
    import re

    import JointObject
    import ModernDisplayAssembly as Assembly
    import ModernDisplayPalette as Palette
    import ModernDisplayRegistry as Registry
    import UtilsAssembly

    def list_texts(widget):
        return [widget.item(i).text()
                for i in range(widget.count())]

    def find_row(widget, needle):
        for i in range(widget.count()):
            if needle in widget.item(i).text():
                return widget.item(i)
        return None

    def click_row(widget, needle):
        item = find_row(widget, needle)
        if item is None:
            return None
        widget.itemClicked.emit(item)
        pump()
        return item

    def selection_names():
        return sorted(o.Name
                      for o in Gui.Selection.getSelection())

    def cyl_face(body):
        for i, face in enumerate(body.Shape.Faces):
            if face.Surface.TypeId == "Part::GeomCylinder":
                return "Face%d" % (i + 1)
        return None

    def ground(group, obj, name="Ground"):
        joint = group.newObject("App::FeaturePython", name)
        JointObject.GroundedJoint(joint, obj)
        JointObject.ViewProviderGroundedJoint(
            joint.ViewObject)
        return joint

    def stock_joint(group, name, type_index, ref1, ref2):
        joint = group.newObject("App::FeaturePython", name)
        joint.Label = name
        JointObject.Joint(joint, type_index)
        JointObject.ViewProviderJoint(joint.ViewObject)
        joint.Proxy.setJointConnectors(
            joint, [[ref1[0], [ref1[1], ref1[1]]],
                    [ref2[0], [ref2[1], ref2[1]]]])
        return joint

    Assembly.set_assembly_tools(True)
    Assembly.set_assembly_status_banner(True)
    Assembly.set_assembly_interference_on_solve(False)
    pump()

    # Entry: registry + palette + panel opens on the
    # diagnostics section, free components named in plain
    # words (not console-only), row click selects.
    doc, asm, base, mover, third, group = _scratch_fixture()
    hits = Palette.search_commands("diagnostics", limit=20)
    panel = _run_modern("Modern_AssemblyDiagnostics")
    diag_texts = list_texts(panel.diag_list) if panel else []
    check("g_asm_diag_modern_entry",
          "Modern_AssemblyDiagnostics"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblyDiagnostics"
                  for h in hits)
          and panel is not None
          and type(panel).__name__ == "GuidedDiagnosticsPanel"
          and panel._focus == "diagnostics",
          "hits=%r panel=%r"
          % ([h["name"] for h in hits], panel))
    click_row(panel.diag_list, "Free: Third")
    check("g_asm_diag_free_component_named_selects",
          any("Free: Mover" in t for t in diag_texts)
          and any("Free: Third" in t
                  and "not grounded" in t for t in diag_texts)
          and any("Grounded: Base" in t for t in diag_texts)
          and "cannot solve" in panel.banner_label.text()
          and selection_names() == ["Third"],
          "texts=%r banner=%r sel=%r"
          % (diag_texts, panel.banner_label.text(),
             selection_names()))
    # Banner toggle: off hides only the banner.
    Assembly.set_assembly_status_banner(False)
    pump()
    banner_off = (not panel.banner_label.isVisible()
                  and panel.diag_list.isVisible())
    Assembly.set_assembly_status_banner(True)
    pump()
    check("g_asm_diag_banner_toggle",
          banner_off and panel.banner_label.isVisible(),
          "off=%r on=%r"
          % (banner_off, panel.banner_label.isVisible()))
    panel.accept()
    pump()
    # Clean solved assembly: grounded + connected named,
    # banner says Solved.
    stock_joint(group, "FixedJoint1", 0,
                (base, "Face2"), (mover, "Face1"))
    ground(group, third, "GroundThird")
    doc.recompute()
    pump()
    panel = _run_modern("Modern_AssemblyDiagnostics")
    diag_texts = list_texts(panel.diag_list)
    check("g_asm_diag_grounded_and_clean_solved",
          panel._solve_rc == 0
          and panel.banner_label.text().startswith(
              "<b>Solved.")
          and any("Grounded: Base" in t for t in diag_texts)
          and any("Grounded: Third" in t for t in diag_texts)
          and any("Connected to ground: Mover" in t
                  for t in diag_texts)
          and any("Redundant joints: none" in t
                  for t in diag_texts),
          "rc=%r banner=%r texts=%r"
          % (panel._solve_rc, panel.banner_label.text(),
             diag_texts))
    panel.accept()
    pump()
    # Redundant: a second Fixed joint on the same pair.
    stock_joint(group, "FixedJoint2", 0,
                (base, "Face2"), (mover, "Face1"))
    doc.recompute()
    pump()
    panel = _run_modern("Modern_AssemblyDiagnostics")
    diag_texts = list_texts(panel.diag_list)
    panel._select_buttons["redundant"].click()
    pump()
    check("g_asm_diag_redundant_named_selects",
          any("Redundant joint: FixedJoint1" in t
              for t in diag_texts)
          and any("Redundant joint: FixedJoint2" in t
              for t in diag_texts)
          and any("does not report conflicts separately" in t
                  for t in diag_texts)
          and selection_names() == ["FixedJoint1",
                                    "FixedJoint2"],
          "texts=%r sel=%r" % (diag_texts, selection_names()))
    panel.accept()
    pump()
    _close_panel_fixture(doc)

    # Island: Mover+Third jointed, no path to ground.
    doc, asm, base, mover, third, group = _scratch_fixture()
    stock_joint(group, "IslandFixed", 0,
                (mover, "Face2"), (third, "Face1"))
    doc.recompute()
    pump()
    panel = _run_modern("Modern_AssemblyDiagnostics")
    click_row(panel.diag_list, "Not connected to ground")
    check("g_asm_diag_island_named_selects",
          panel._solve_rc == -5
          and any("Not connected to ground: Mover, Third" in t
                  for t in list_texts(panel.diag_list))
          and selection_names() == ["Mover", "Third"],
          "rc=%r texts=%r sel=%r"
          % (panel._solve_rc, list_texts(panel.diag_list),
             selection_names()))
    panel.accept()
    pump()
    _close_panel_fixture(doc)

    # Malformed: a lone Gears coupling joint.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    cyls = []
    for name, x in (("Cyl1", 0), ("Cyl2", 100)):
        body = asm.newObject("PartDesign::Body", name)
        shaft = body.newObject(
            "PartDesign::AdditiveCylinder", "Shaft")
        shaft.Radius, shaft.Height = 6, 40
        body.Placement = App.Placement(
            App.Vector(x, 0, 0), App.Rotation())
        cyls.append(body)
    doc.recompute()
    group = UtilsAssembly.getJointGroup(asm)
    ground(group, cyls[0])
    gears = stock_joint(group, "GearsJoint", 11,
                        (cyls[0], cyl_face(cyls[0])),
                        (cyls[1], cyl_face(cyls[1])))
    gears.Distance = 6
    gears.Distance2 = 6
    doc.recompute()
    pump()
    panel = _run_modern("Modern_AssemblyDiagnostics")
    panel._select_buttons["malformed"].click()
    pump()
    check("g_asm_diag_malformed_named_selects",
          panel._solve_rc == -5
          and any("Malformed joint: GearsJoint" in t
                  for t in list_texts(panel.diag_list))
          and selection_names() == ["GearsJoint"],
          "rc=%r texts=%r sel=%r"
          % (panel._solve_rc, list_texts(panel.diag_list),
             selection_names()))
    panel.accept()
    pump()
    _close_panel_fixture(doc)

    # Bracket/pin: limit clamp, Cancel restores, then the
    # D16-in-D12 interference fixture.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    bracket = asm.newObject("PartDesign::Body", "Bracket")
    plate = bracket.newObject(
        "PartDesign::AdditiveBox", "Plate")
    plate.Length, plate.Width, plate.Height = 60, 40, 10
    hole = bracket.newObject(
        "PartDesign::SubtractiveCylinder", "Hole")
    hole.Radius, hole.Height = 6, 12
    hole.Placement = App.Placement(
        App.Vector(30, 20, -1), App.Rotation())
    pin = asm.newObject("PartDesign::Body", "Pin")
    shaft = pin.newObject(
        "PartDesign::AdditiveCylinder", "PinShaft")
    shaft.Radius, shaft.Height = 6, 40
    lug = pin.newObject("PartDesign::AdditiveBox", "Lug")
    lug.Length, lug.Width, lug.Height = 12, 12, 6
    lug.Placement = App.Placement(
        App.Vector(-6, -6, 40), App.Rotation())
    pin.Placement = App.Placement(
        App.Vector(100, 0, 0), App.Rotation())
    doc.recompute()
    group = UtilsAssembly.getJointGroup(asm)
    ground(group, bracket)
    rev = stock_joint(group, "RevoluteJoint", 1,
                      (bracket, cyl_face(bracket)),
                      (pin, cyl_face(pin)))
    doc.recompute()
    pump()
    asm.solve()
    rev.EnableAngleMin = True
    rev.AngleMin = -45
    rev.EnableAngleMax = True
    rev.AngleMax = 45
    doc.recompute()
    pin.Placement = App.Placement(
        App.Vector(30, 20, -15),
        App.Rotation(App.Vector(0, 0, 1), 90))
    pump()
    panel = _run_modern("Modern_AssemblyDiagnostics")
    yaw = pin.Placement.Rotation.getYawPitchRoll()[0]
    check("g_asm_diag_limit_clamp_named",
          abs(yaw - 45.0) < 0.5
          and any(("Clamped to its limit" in t
                   or "At its limit" in t)
                  and "RevoluteJoint" in t
                  for t in list_texts(panel.diag_list)),
          "yaw=%r texts=%r"
          % (yaw, list_texts(panel.diag_list)))
    # Cancel restores placements and the property exactly,
    # even after toggling on-solve inside the panel.
    panel.on_solve_check.setChecked(True)
    pump()
    property_on = bool(asm.CheckInterference)
    click_cancel()
    yaw = pin.Placement.Rotation.getYawPitchRoll()[0]
    check("g_asm_diag_cancel_restores",
          property_on and abs(yaw - 90.0) < 0.5
          and _near(pin.Placement.Base, (30, 20, -15), 1e-6)
          and not asm.CheckInterference,
          "property_on=%r yaw=%r pin=%r check=%r"
          % (property_on, yaw, pin.Placement,
             asm.CheckInterference))
    Assembly.set_assembly_interference_on_solve(False)
    pump()
    panel = _run_modern("Modern_AssemblyDiagnostics")
    panel.accept()
    pump()

    # Interference: oversize pin, on-demand while the
    # on-solve switch is off (default), plain solve empty.
    shaft.Radius = 8
    doc.recompute()
    pump()
    asm.solve()
    plain_empty = list(asm.getLastInterferences()) == []
    hits = Palette.search_commands("interference", limit=20)
    panel = _run_modern("Modern_AssemblyInterference")
    not_checked = list_texts(panel.interference_list)
    default_off = (
        not Assembly.assembly_interference_on_solve_enabled()
        and not panel.on_solve_check.isChecked()
        and not asm.CheckInterference)
    panel.run_check_btn.click()
    pump()
    rows = list_texts(panel.interference_list)
    volume = None
    for text in rows:
        match = re.search(r"by ([0-9.]+) mm", text)
        if match:
            volume = float(match.group(1))
    click_row(panel.interference_list, "overlaps")
    check("g_asm_interference_panel",
          "Modern_AssemblyInterference"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblyInterference"
                  for h in hits)
          and panel is not None
          and panel._focus == "interference",
          "hits=%r panel=%r"
          % ([h["name"] for h in hits], panel))
    check("g_asm_interference_pair_volume_selects",
          plain_empty and default_off
          and any("Not checked yet" in t
                  for t in not_checked)
          and len(rows) == 1
          and "Bracket" in rows[0] and "Pin" in rows[0]
          and volume is not None
          and abs(volume - 879.646) <= 1.0
          and selection_names() == ["Bracket", "Pin"],
          "plain_empty=%r default_off=%r rows=%r sel=%r"
          % (plain_empty, default_off, rows,
             selection_names()))
    # On-solve: Solve while off clears to not-checked;
    # toggle on, Solve reports; OK commits the property so
    # a plain solve reports; switch off, plain solve empty.
    panel.solve_btn.click()
    pump()
    off_clears = any(
        "Not checked yet" in t
        for t in list_texts(panel.interference_list)) \
        and list(asm.getLastInterferences()) == []
    panel.on_solve_check.setChecked(True)
    pump()
    panel.solve_btn.click()
    pump()
    on_reports = (
        len(list(asm.getLastInterferences())) == 1
        and any("879.646" in t for t in
                list_texts(panel.interference_list)))
    panel.accept()
    pump()
    asm.solve()
    plain_on = len(list(asm.getLastInterferences())) == 1
    Assembly.set_assembly_interference_on_solve(False)
    pump()
    asm.solve()
    plain_off = (not asm.CheckInterference
                 and list(asm.getLastInterferences()) == [])
    check("g_asm_interference_on_solve_off_and_on",
          off_clears and on_reports and plain_on
          and plain_off,
          "off_clears=%r on=%r plain_on=%r plain_off=%r"
          % (off_clears, on_reports, plain_on, plain_off))
    # Clean: fitting pin reports none after running.
    shaft.Radius = 6
    doc.recompute()
    pump()
    panel = _run_modern("Modern_AssemblyInterference")
    panel.run_check_btn.click()
    pump()
    check("g_asm_interference_clean_none",
          list_texts(panel.interference_list) == [
              "No interference found -- no components "
              "overlap at the current pose."],
          "rows=%r" % (list_texts(panel.interference_list),))
    panel.accept()
    pump()
    _close_panel_fixture(doc)

    # Coupling move: gear rig posed off-ratio, panel solve
    # names the coupling joint that moved the follower.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    bb = asm.newObject("Part::Box", "Base")
    bb.Length, bb.Width, bb.Height = 200, 40, 10

    def zcyl(name, x):
        body = asm.newObject("PartDesign::Body", name)
        cyl = body.newObject(
            "PartDesign::AdditiveCylinder", "Shaft")
        cyl.Radius, cyl.Height = 6, 40
        body.Placement = App.Placement(
            App.Vector(x, 20, 10), App.Rotation())
        return body

    posts = [zcyl("Post1", 30), zcyl("Post2", 54)]
    gears = [zcyl("Gear1", 30), zcyl("Gear2", 54)]
    doc.recompute()
    group = UtilsAssembly.getJointGroup(asm)
    ground(group, bb)
    for post in posts:
        ground(group, post, "GroundPost")
    for post, gear in zip(posts, gears):
        stock_joint(group, "Rev", 1,
                    (post, cyl_face(post)),
                    (gear, cyl_face(gear)))
    gears_joint = stock_joint(
        group, "GearsJoint", 11,
        (gears[0], cyl_face(gears[0])),
        (gears[1], cyl_face(gears[1])))
    gears_joint.Distance = 12
    gears_joint.Distance2 = 6
    doc.recompute()
    pump()
    asm.solve()
    placement = gears[0].Placement
    gears[0].Placement = App.Placement(
        placement.Base,
        App.Rotation(App.Vector(0, 0, 1), 30))
    # Pose-then-solve, corpus style: launch without a pump
    # in between, so the panel's own solve is the one that
    # moves the follower and reports it (a GUI recompute
    # first would settle and clear the report).
    _reject_stock_task()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    panel = Assembly.launch_diagnostics_panel()
    pump()
    click_row(panel.diag_list, "Coupling moved")
    check("g_asm_diag_coupling_move_named",
          any("Coupling moved a part" in t
              and "GearsJoint" in t
              for t in list_texts(panel.diag_list))
          and selection_names() == ["GearsJoint"],
          "texts=%r sel=%r"
          % (list_texts(panel.diag_list), selection_names()))
    panel.accept()
    pump()
    _close_panel_fixture(doc)

    # D8: Assembly tools off closes the panel and
    # inactivates both entries.
    doc, asm, base, mover, third, group = _scratch_fixture()
    panel = _run_modern("Modern_AssemblyDiagnostics")
    Assembly.set_assembly_tools(False)
    pump()
    pump()
    tools_off = (
        active_panel() is None
        and not Gui.Command.get(
            "Modern_AssemblyDiagnostics").isActive()
        and not Gui.Command.get(
            "Modern_AssemblyInterference").isActive())
    Assembly.set_assembly_tools(True)
    pump()
    check("g_asm_diag_d8_assembly_off_closes",
          tools_off, "tools_off=%r" % (tools_off,))
    _close_panel_fixture(doc)

    # Stock pin: the four hidden select-commands stay out of
    # the stock toolbars/menus (the panel surfaces them).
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
    # ASM-7: guided pattern + mirror panels, analytic.  Own
    # fixture: Widget 10^3 at (30,0,0), grounded, so polar
    # copies keep radius 30 around the Z axis and the mirror
    # across YZ lands at x -40..-30 exactly.
    import ModernDisplayAssembly as Assembly
    import ModernDisplayPalette as Palette
    import ModernDisplayRegistry as Registry
    from PySide import QtCore

    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    widget = asm.newObject("Part::Box", "Widget")
    widget.Length = widget.Width = widget.Height = 10
    widget.Placement = App.Placement(App.Vector(30, 0, 0),
                                     App.Rotation())
    doc.recompute()
    pump()
    Assembly.create_grounded_joint(asm, widget)
    doc.recompute()
    pump()

    hits = Palette.search_commands("pattern component",
                                   limit=20)
    panel = _run_modern("Modern_AssemblyPattern")
    ok = ok_button()
    check("g_asm_pattern_guided_command",
          "Modern_AssemblyPattern"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblyPattern"
                  for h in hits)
          and panel is not None
          and type(panel).__name__ == "GuidedPatternPanel"
          and "Select a component" in panel.status_label.text()
          and ok is not None and not ok.isEnabled(),
          "hits=%r panel=%r status=%r"
          % ([h["name"] for h in hits],
             type(panel).__name__ if panel else None,
             panel.status_label.text() if panel else None))
    # Pick the component inside the panel: live polar preview,
    # 6 elements / 6000 mm3, element 1 on the component.
    Gui.Selection.addSelection(asm, "Widget.Face2")
    pump()
    array = doc.getObject(panel._preview_names.get("array", ""))
    ok = ok_button()
    preview_ok = (
        array is not None and array.ElementCount == 6
        and abs(array.Shape.Volume - 6000.0) < 0.01
        and _near((array.ElementList[0].Shape.BoundBox.XMin,
                   array.ElementList[0].Shape.BoundBox.XMax),
                  (30.0, 40.0), 1e-6)
        and ok is not None and ok.isEnabled()
        and "6-element polar pattern" in panel.status_label.text()
        and "counted in the bill of materials"
        in panel.status_label.text())
    # Suppress element 2: excluded from shape/volume, stated.
    panel.suppress_list.item(1).setCheckState(
        QtCore.Qt.CheckState.Checked)
    pump()
    suppressed_ok = (
        array is not None
        and array.ElementList[1].Suppressed
        and abs(array.Shape.Volume - 5000.0) < 0.01
        and "Element 2 suppressed" in panel.status_label.text())
    accepted = panel.accept()
    pump()
    check("g_asm_pattern_polar_analytic",
          preview_ok and accepted
          and doc.getObject(array.Name) is array
          and asm.solve() == 0
          and _near(widget.Placement.Base, (30, 0, 0), 1e-6),
          "preview=%r accepted=%r vol=%r solve=%r"
          % (preview_ok, accepted,
             array.Shape.Volume if array else None, asm.solve()))
    check("g_asm_pattern_suppressed_excluded",
          suppressed_ok
          and abs(array.Shape.Volume - 5000.0) < 0.01
          and array.ElementCount == 6,
          "suppressed=%r vol=%r"
          % (suppressed_ok, array.Shape.Volume))

    # Linear: 3 elements, 40 mm extent along X from the
    # component: x 30..80, 3000 mm3.
    panel = _run_modern("Modern_AssemblyPattern")
    Gui.Selection.addSelection(asm, "Widget.Face2")
    pump()
    panel.kind_combo.setCurrentIndex(1)
    panel.count_spin.setValue(3)
    pump()
    linear = doc.getObject(panel._preview_names.get("array", ""))
    linear_ok = (
        linear is not None
        and linear.TypeId == "Part::LinkArrayLinear"
        and abs(linear.Shape.Volume - 3000.0) < 0.01
        and _near((linear.Shape.BoundBox.XMin,
                   linear.Shape.BoundBox.XMax),
                  (30.0, 80.0), 1e-6))
    accepted = panel.accept()
    pump()
    check("g_asm_pattern_linear_analytic",
          linear_ok and accepted and asm.solve() == 0,
          "linear=%r accepted=%r bb=%r"
          % (linear_ok, accepted,
             linear.Shape.BoundBox if linear else None))

    # Cancel reaps the preview exactly (no leaked objects).
    before = [o.Name for o in doc.Objects]
    panel = _run_modern("Modern_AssemblyPattern")
    Gui.Selection.addSelection(asm, "Widget.Face2")
    pump()
    preview_names = dict(panel._preview_names)
    click_cancel()
    check("g_asm_pattern_cancel_clean",
          bool(preview_names)
          and [o.Name for o in doc.Objects] == before
          and active_panel() is None
          and not Gui.Control.activeDialog()
          and widget in asm.Group
          and _near(widget.Placement.Base, (30, 0, 0), 1e-6),
          "preview=%r objects=%r"
          % (preview_names, [o.Name for o in doc.Objects]))

    # Mirror: opens empty/greyed, YZ preview is a true mirror
    # at x -40..-30, plane switch re-aims it, OK commits and
    # the assembly still solves.
    hits = Palette.search_commands("mirror component",
                                   limit=20)
    panel = _run_modern("Modern_AssemblyMirror")
    ok = ok_button()
    check("g_asm_mirror_guided_command",
          "Modern_AssemblyMirror"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblyMirror"
                  for h in hits)
          and panel is not None
          and type(panel).__name__ == "GuidedMirrorPanel"
          and "Select a component" in panel.status_label.text()
          and ok is not None and not ok.isEnabled(),
          "hits=%r panel=%r status=%r"
          % ([h["name"] for h in hits],
             type(panel).__name__ if panel else None,
             panel.status_label.text() if panel else None))
    Gui.Selection.addSelection(asm, "Widget.Face2")
    pump()
    mirror = doc.getObject(panel._preview_names.get("mirror", ""))
    yz_ok = (
        mirror is not None
        and mirror.TypeId == "Part::Mirroring"
        and abs(mirror.Shape.Volume - 1000.0) < 0.01
        and mirror.Shape.isValid()
        and _near((mirror.Shape.BoundBox.XMin,
                   mirror.Shape.BoundBox.XMax),
                  (-40.0, -30.0), 1e-6)
        and "true mirror image" in panel.status_label.text())
    panel.plane_combo.setCurrentIndex(1)  # XZ plane
    pump()
    xz_ok = (mirror is not None
             and _near((mirror.Shape.BoundBox.YMin,
                        mirror.Shape.BoundBox.YMax),
                       (-10.0, 0.0), 1e-6))
    panel.plane_combo.setCurrentIndex(2)  # back to YZ
    pump()
    accepted = panel.accept()
    pump()
    check("g_asm_mirror_analytic",
          yz_ok and xz_ok and accepted
          and doc.getObject(mirror.Name) is mirror
          and _near((mirror.Shape.BoundBox.XMin,
                     mirror.Shape.BoundBox.XMax),
                    (-40.0, -30.0), 1e-6)
          and asm.solve() == 0,
          "yz=%r xz=%r accepted=%r bb=%r"
          % (yz_ok, xz_ok, accepted,
             mirror.Shape.BoundBox if mirror else None))

    before = [o.Name for o in doc.Objects]
    panel = _run_modern("Modern_AssemblyMirror")
    Gui.Selection.addSelection(asm, "Widget.Face2")
    pump()
    preview_names = dict(panel._preview_names)
    click_cancel()
    check("g_asm_mirror_cancel_clean",
          bool(preview_names)
          and [o.Name for o in doc.Objects] == before
          and widget in asm.Group
          and active_panel() is None
          and not Gui.Control.activeDialog(),
          "preview=%r objects=%r"
          % (preview_names, [o.Name for o in doc.Objects]))

    # D8: Assembly tools off closes the panel and inactivates
    # both entries; back on restores them.
    panel = _run_modern("Modern_AssemblyPattern")
    Assembly.set_assembly_tools(False)
    pump()
    pump()
    tools_off = (
        active_panel() is None
        and not Gui.Command.get(
            "Modern_AssemblyPattern").isActive()
        and not Gui.Command.get(
            "Modern_AssemblyMirror").isActive())
    Assembly.set_assembly_tools(True)
    pump()
    check("g_asm_pattern_mirror_d8_assembly_off_closes",
          tools_off
          and Gui.Command.get(
              "Modern_AssemblyPattern").isActive(),
          "tools_off=%r" % (tools_off,))
    _close_panel_fixture(doc)


def g_explode():
    # ASM-8: guided exploded view + named snapshots, analytic.
    # Own fixture: Base/Mover/Third 10^3 at x 0/40/70, Base
    # grounded.  Exploded steps move by the stated distance
    # along the stated axis in preview; accept saves the
    # recipe and restores placements byte-identical; a named
    # snapshot restores the pose verified, and a restore the
    # joints pull away from is reported honestly, never as
    # success.
    import JointObject
    import ModernDisplayAssembly as Assembly
    import ModernDisplayPalette as Palette
    import ModernDisplayRegistry as Registry
    import UtilsAssembly
    from PySide import QtCore
    from PySide6.QtTest import QTest

    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    parts = {}
    for name, x in (("Base", 0), ("Mover", 40), ("Third", 70)):
        box = asm.newObject("Part::Box", name)
        box.Length = box.Width = box.Height = 10
        box.Placement = App.Placement(App.Vector(x, 0, 0),
                                      App.Rotation())
        parts[name] = box
    doc.recompute()
    pump()
    Assembly.create_grounded_joint(asm, parts["Base"])
    doc.recompute()
    pump()
    home = dict((name, (tuple(box.Placement.Base),
                        tuple(box.Placement.Rotation.Q)))
                for name, box in parts.items())

    def at_home():
        return all(
            tuple(box.Placement.Base) == home[name][0]
            and tuple(box.Placement.Rotation.Q) == home[name][1]
            for name, box in parts.items())

    # Entry: registry + palette + panel opens empty, OK
    # greyed, status guides, recipe stated up front.
    hits = Palette.search_commands("exploded view", limit=20)
    panel = _run_modern("Modern_AssemblyExploded")
    ok = ok_button()
    check("g_asm_exploded_guided_entry",
          "Modern_AssemblyExploded"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblyExploded"
                  for h in hits)
          and panel is not None
          and type(panel).__name__ == "GuidedExplodedPanel"
          and "Select components" in panel.status_label.text()
          and "recipe" in panel.form.findChildren(
              QtWidgets.QLabel)[1].text()
          and ok is not None and not ok.isEnabled(),
          "hits=%r panel=%r status=%r"
          % ([h["name"] for h in hits],
             type(panel).__name__ if panel else None,
             panel.status_label.text() if panel else None))

    # Step 1: Mover + Third, +Z 25 mm (the defaults).  Step 2:
    # Third again, +X 10 mm -- cumulative in preview.
    Gui.Selection.addSelection(asm, "Mover.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Third.Face2")
    pump()
    step1_ok = (
        _near(parts["Mover"].Placement.Base, (40, 0, 25), 1e-9)
        and _near(parts["Third"].Placement.Base, (70, 0, 25),
                  1e-9)
        and _near(parts["Base"].Placement.Base, (0, 0, 0),
                  1e-9))
    panel.add_step_btn.click()
    pump()
    Gui.Selection.addSelection(asm, "Third.Face2")
    pump()
    panel.direction_combo.setCurrentIndex(0)  # +X
    panel.distance_spin.setValue(10.0)
    pump()
    ok = ok_button()
    check("g_asm_exploded_three_part_analytic",
          step1_ok
          and _near(parts["Third"].Placement.Base, (80, 0, 25),
                    1e-9)
          and _near(parts["Mover"].Placement.Base, (40, 0, 25),
                    1e-9)
          and panel.step_list.count() == 2
          and "Step 1: Mover, Third +Z 25 mm"
          in panel.step_list.item(0).text()
          and "Step 2: Third +X 10 mm"
          in panel.step_list.item(1).text()
          and ok is not None and ok.isEnabled()
          and "recipe" in panel.status_label.text()
          and "exact" in panel.status_label.text(),
          "step1=%r mover=%r third=%r status=%r"
          % (step1_ok, parts["Mover"].Placement.Base,
             parts["Third"].Placement.Base,
             panel.status_label.text()))

    # Accept: recipe saved (stock view + 2 steps with exact
    # transforms/references), placements byte-identical, and
    # the stock step arithmetic reproduces the preview move.
    accepted = panel.accept()
    pump()
    views = Assembly.exploded_views(asm)
    view = views[0] if views else None
    steps = list(view.Group) if view is not None else []
    recipe_ok = (
        len(views) == 1 and len(steps) == 2
        and steps[0].References[1] == ["Mover.", "Third."]
        and _near(steps[0].MovementTransform.Base, (0, 0, 25),
                  1e-9)
        and steps[1].References[1] == ["Third."]
        and _near(steps[1].MovementTransform.Base, (10, 0, 0),
                  1e-9))
    if steps:
        steps[0].Proxy.applyStep(steps[0])
    stock_pose = (tuple(parts["Mover"].Placement.Base),
                  tuple(parts["Third"].Placement.Base))
    stock_ok = (
        _near(parts["Mover"].Placement.Base, (40, 0, 25), 1e-9)
        and _near(parts["Third"].Placement.Base, (70, 0, 25),
                  1e-9))
    Assembly.restore_placements(
        doc, dict((box.Name, App.Placement(
            App.Vector(*home[name][0]),
            App.Rotation(App.Vector(0, 0, 1), 0)))
            for name, box in parts.items()))
    check("g_asm_exploded_accept_restores_exact",
          accepted and recipe_ok and stock_ok and at_home()
          and active_panel() is None,
          "accepted=%r recipe=%r stock=%r pose=%r home=%r"
          % (accepted, recipe_ok, stock_ok, stock_pose,
             at_home()))

    # Invalid distance: zero and negative grey OK, plain
    # words, accept refused, placements untouched.
    before = [o.Name for o in doc.Objects]
    panel = _run_modern("Modern_AssemblyExploded")
    Gui.Selection.addSelection(asm, "Mover.Face2")
    pump()
    panel.distance_spin.setValue(0.0)
    pump()
    ok = ok_button()
    zero_ok = (ok is not None and not ok.isEnabled()
               and "greater than zero"
               in panel.status_label.text()
               and at_home())
    panel.distance_spin.setValue(-5.0)
    pump()
    ok = ok_button()
    negative_ok = (ok is not None and not ok.isEnabled()
                   and "greater than zero"
                   in panel.status_label.text()
                   and at_home())
    refused = panel.accept()
    pump()
    check("g_asm_exploded_invalid_distance_greyed",
          zero_ok and negative_ok and refused is False
          and active_panel() is panel and at_home(),
          "zero=%r negative=%r refused=%r status=%r"
          % (zero_ok, negative_ok, refused,
             panel.status_label.text()))

    # F6 in-canvas distance: typed 30 lands exactly.
    shown = panel._show_distance_incanvas()
    pump()
    if shown and panel._incanvas_box is not None:
        _lab, field = panel._incanvas_box._fields["distance"]
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, "30")
        QTest.keyClick(field, QtCore.Qt.Key_Return)
        pump()
    check("g_asm_exploded_incanvas_distance",
          shown and panel.distance_spin.value() == 30.0
          and _near(parts["Mover"].Placement.Base, (40, 0, 30),
                    1e-9),
          "shown=%r distance=%r mover=%r"
          % (shown, panel.distance_spin.value(),
             parts["Mover"].Placement.Base))

    # Cancel reaps the preview exactly.
    click_cancel()
    check("g_asm_exploded_cancel_clean",
          [o.Name for o in doc.Objects] == before
          and at_home()
          and active_panel() is None
          and not Gui.Control.activeDialog(),
          "objects=%r home=%r"
          % ([o.Name for o in doc.Objects], at_home()))

    # Snapshot entry: opens empty, OK greyed until named.
    hits = Palette.search_commands("snapshot", limit=20)
    panel = _run_modern("Modern_AssemblySnapshot")
    ok = ok_button()
    check("g_asm_snapshot_guided_entry",
          "Modern_AssemblySnapshot"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblySnapshot"
                  for h in hits)
          and panel is not None
          and type(panel).__name__ == "GuidedSnapshotPanel"
          and "Type a name" in panel.status_label.text()
          and ok is not None and not ok.isEnabled(),
          "hits=%r panel=%r status=%r"
          % ([h["name"] for h in hits],
             type(panel).__name__ if panel else None,
             panel.status_label.text() if panel else None))

    # Create named snapshot of the home pose.
    panel.name_edit.setText("Home pose")
    pump()
    ok = ok_button()
    create_ok = (ok is not None and ok.isEnabled()
                 and "Home pose" in panel.status_label.text())
    accepted = panel.accept()
    pump()
    snapshots = Assembly.assembly_snapshots(asm)
    snap = snapshots[0] if snapshots else None
    check("g_asm_snapshot_create_named",
          create_ok and accepted and len(snapshots) == 1
          and snap is not None and snap.Label == "Home pose"
          and [c.Name for c in snap.Components]
          == ["Base", "Mover", "Third"]
          and at_home(),
          "create=%r accepted=%r snapshots=%r"
          % (create_ok, accepted,
             [s.Label for s in snapshots]))

    # Duplicate name refused in plain words, OK greyed.
    panel = _run_modern("Modern_AssemblySnapshot")
    panel.name_edit.setText("Home pose")
    pump()
    ok = ok_button()
    duplicate_ok = (ok is not None and not ok.isEnabled()
                    and "already exists"
                    in panel.status_label.text())
    click_cancel()
    check("g_asm_snapshot_duplicate_name_refused",
          duplicate_ok
          and len(Assembly.assembly_snapshots(asm)) == 1
          and active_panel() is None,
          "duplicate=%r" % (duplicate_ok,))

    # Restore: displace + hide, preview restores verified,
    # OK keeps the byte-identical home pose.
    parts["Mover"].Placement = App.Placement(
        App.Vector(99, 99, 99), App.Rotation())
    parts["Third"].Visibility = False
    doc.recompute()
    pump()
    panel = _run_modern("Modern_AssemblySnapshot")
    panel.mode_combo.setCurrentIndex(1)  # Restore
    pump()
    listed = [panel.snapshot_list.item(i).text()
              for i in range(panel.snapshot_list.count())]
    panel.snapshot_list.setCurrentRow(0)
    pump()
    ok = ok_button()
    preview_ok = (listed == ["Home pose"] and at_home()
                  and parts["Third"].Visibility
                  and "verified" in panel.status_label.text()
                  and ok is not None and ok.isEnabled())
    accepted = panel.accept()
    pump()
    check("g_asm_snapshot_restore_verified",
          preview_ok and accepted and at_home()
          and parts["Third"].Visibility
          and active_panel() is None,
          "preview=%r accepted=%r home=%r"
          % (preview_ok, accepted, at_home()))

    # Honesty: delete a captured component, so the snapshot
    # can no longer restore.  The panel must say so, keep OK
    # greyed, refuse accept, and Cancel must leave the pose
    # and objects exactly as they were.  (A joint pulling a
    # part away after restore is the same verified-mismatch
    # path in restore_snapshot_verified; in the Gui the
    # joint recaptures its connector pose on recompute, so
    # the deleted-component failure is the deterministic
    # panel-level force.)
    doc.removeObject("Third")
    doc.recompute()
    pump()
    before = [o.Name for o in doc.Objects]
    panel = _run_modern("Modern_AssemblySnapshot")
    panel.mode_combo.setCurrentIndex(1)
    pump()
    panel.snapshot_list.setCurrentRow(0)
    pump()
    ok = ok_button()
    mismatch_ok = (
        "is incomplete" in panel.status_label.text()
        and "nothing was restored"
        in panel.status_label.text()
        and ok is not None and not ok.isEnabled())
    refused = panel.accept()
    pump()
    mismatch_status = panel.status_label.text()
    click_cancel()
    check("g_asm_snapshot_restore_mismatch_honest",
          mismatch_ok and refused is False
          and _near(parts["Mover"].Placement.Base, (40, 0, 0),
                    1e-9)
          and [o.Name for o in doc.Objects] == before
          and active_panel() is None,
          "mismatch=%r refused=%r mover=%r status=%r"
          % (mismatch_ok, refused,
             parts["Mover"].Placement.Base,
             mismatch_status))

    # D8: Assembly tools off closes either panel and
    # inactivates both entries; back on restores them.
    panel = _run_modern("Modern_AssemblyExploded")
    Assembly.set_assembly_tools(False)
    pump()
    pump()
    exploded_off = (
        active_panel() is None
        and not Gui.Command.get(
            "Modern_AssemblyExploded").isActive()
        and not Gui.Command.get(
            "Modern_AssemblySnapshot").isActive())
    Assembly.set_assembly_tools(True)
    pump()
    panel = _run_modern("Modern_AssemblySnapshot")
    Assembly.set_assembly_tools(False)
    pump()
    pump()
    snapshot_off = active_panel() is None
    Assembly.set_assembly_tools(True)
    pump()
    check("g_asm_exploded_snapshot_d8_assembly_off_closes",
          exploded_off and snapshot_off
          and Gui.Command.get(
              "Modern_AssemblyExploded").isActive()
          and Gui.Command.get(
              "Modern_AssemblySnapshot").isActive(),
          "exploded_off=%r snapshot_off=%r"
          % (exploded_off, snapshot_off))
    _close_panel_fixture(doc)

    # No assembly: both panels open and guide, OK greyed.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    empty_doc = App.ActiveDocument
    panel = _run_modern("Modern_AssemblyExploded")
    ok = ok_button()
    exploded_guide = (
        panel is not None
        and "No assembly" in panel.status_label.text()
        and ok is not None and not ok.isEnabled())
    click_cancel()
    panel = _run_modern("Modern_AssemblySnapshot")
    ok = ok_button()
    snapshot_guide = (
        panel is not None
        and "No assembly" in panel.status_label.text()
        and ok is not None and not ok.isEnabled())
    click_cancel()
    check("g_asm_exploded_snapshot_no_assembly_guides",
          exploded_guide and snapshot_guide
          and active_panel() is None,
          "exploded=%r snapshot=%r"
          % (exploded_guide, snapshot_guide))
    _close_panel_fixture(empty_doc)

    # Stock pin: the stock snapshot command still creates.
    before = [o.Name for o in STATE["doc"].Objects]
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    Gui.runCommand("Assembly_CreateSnapshot")
    pump()
    check("g_asm_snapshot_stock_creates",
          len(STATE["doc"].Objects) > len(before))


def g_bom():
    # ASM-9: guided bill of materials.  Own fixture: Widget
    # patterned 6 (element 2 suppressed) + mirrored + one
    # extra link instance, Gadget + one link instance.
    # Analytic quantities: Widget 5 pattern + 1 link = 6
    # (seed not double-counted), Widget mirrored 1, Gadget 2.
    import ModernDisplayAssembly as Assembly
    import ModernDisplayPalette as Palette
    import ModernDisplayRegistry as Registry

    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    widget = asm.newObject("Part::Box", "Widget")
    widget.Length = widget.Width = widget.Height = 10
    widget.Placement = App.Placement(App.Vector(30, 0, 0),
                                     App.Rotation())
    gadget = asm.newObject("Part::Box", "Gadget")
    gadget.Length = gadget.Width = gadget.Height = 5
    gadget.Placement = App.Placement(App.Vector(0, 40, 0),
                                     App.Rotation())
    doc.recompute()
    pump()
    Assembly.create_grounded_joint(asm, widget)
    Assembly.create_component_pattern(
        asm, widget, kind="polar", count=6, suppressed=(1,))
    Assembly.create_component_mirror(asm, widget, plane="YZ")
    widget_link = asm.newObject("App::Link", "WidgetLink")
    widget_link.LinkedObject = widget
    widget_link.Placement = App.Placement(
        App.Vector(0, 30, 0), App.Rotation())
    gadget_link = asm.newObject("App::Link", "GadgetLink")
    gadget_link.LinkedObject = gadget
    gadget_link.Placement = App.Placement(
        App.Vector(20, 40, 0), App.Rotation())
    doc.recompute()
    pump()

    def table_rows(panel):
        table = panel.preview_table
        header = [table.horizontalHeaderItem(c).text()
                  for c in range(table.columnCount())]
        body = [[table.item(r, c).text()
                 if table.item(r, c) is not None else ""
                 for c in range(table.columnCount())]
                for r in range(table.rowCount())]
        return header, body

    hits = Palette.search_commands("bill of materials",
                                   limit=20)
    panel = _run_modern("Modern_AssemblyBom")
    ok = ok_button()
    header, body = table_rows(panel) if panel else ([], [])
    quantities = dict((row[1], row[4]) for row in body)
    check("g_asm_bom_preview_entry",
          "Modern_AssemblyBom"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblyBom"
                  for h in hits)
          and panel is not None
          and type(panel).__name__ == "GuidedBomPanel"
          and header == ["Index", "Name", "Description",
                         "File Name", "Quantity"]
          and quantities == {"Gadget": "2", "Widget": "6",
                             "Widget mirrored": "1"}
          and "1 suppressed pattern element is excluded"
          in panel.status_label.text()
          and ok is not None and ok.isEnabled(),
          "hits=%r header=%r quantities=%r status=%r"
          % ([h["name"] for h in hits], header, quantities,
             panel.status_label.text() if panel else None))
    check("g_asm_bom_inactive_without_assembly",
          STATE.get("bom_active_no_assembly") is False,
          "active=%r" % (STATE.get("bom_active_no_assembly"),))

    # Preview matches committed exactly, even after recompute.
    preview_rows = list(panel._preview_rows)
    accepted = panel.accept()
    pump()
    boms = [o for o in doc.Objects
            if o.TypeId == "Assembly::BomObject"]
    committed_rows = (Assembly.bom_sheet_rows(boms[0])
                      if len(boms) == 1 else [])
    if boms:
        doc.recompute()
        pump()
        committed_rows = Assembly.bom_sheet_rows(boms[0])
    check("g_asm_bom_preview_matches_committed",
          accepted and len(boms) == 1
          and committed_rows == preview_rows
          and active_panel() is None,
          "accepted=%r boms=%r preview=%r committed=%r"
          % (accepted, [b.Name for b in boms], preview_rows,
             committed_rows))

    # Column chooser: drop Description/File Name, add a custom
    # column, preview re-runs; Quantity off greys OK in plain
    # words.  Cancel then creates nothing.
    before = [o.Name for o in doc.Objects]
    panel = _run_modern("Modern_AssemblyBom")
    panel.column_checks["Description"].setChecked(False)
    panel.column_checks["File Name"].setChecked(False)
    panel.custom_columns_edit.setText("Material")
    pump()
    header, body = table_rows(panel)
    chooser_ok = (
        header == ["Index", "Name", "Quantity", "Material"]
        and dict((row[1], row[2]) for row in body)
        == {"Gadget": "2", "Widget": "6",
            "Widget mirrored": "1"})
    panel.column_checks["Quantity"].setChecked(False)
    pump()
    ok = ok_button()
    greyed_ok = (
        ok is not None and not ok.isEnabled()
        and "Quantity column is needed"
        in panel.status_label.text()
        and panel.accept() is False)
    panel.column_checks["Quantity"].setChecked(True)
    pump()
    check("g_asm_bom_column_chooser",
          chooser_ok and greyed_ok
          and ok_button() is not None
          and ok_button().isEnabled(),
          "header=%r body=%r greyed=%r status=%r"
          % (header, body, greyed_ok,
             panel.status_label.text()))
    click_cancel()
    check("g_asm_bom_cancel_clean",
          [o.Name for o in doc.Objects] == before
          and len([o for o in doc.Objects
                   if o.TypeId == "Assembly::BomObject"]) == 1
          and active_panel() is None
          and not Gui.Control.activeDialog(),
          "objects=%r" % ([o.Name for o in doc.Objects],))

    # D8: Assembly tools off closes the panel and inactivates
    # both ASM-9 entries; back on restores them.
    panel = _run_modern("Modern_AssemblyBom")
    Assembly.set_assembly_tools(False)
    pump()
    pump()
    bom_off = (
        active_panel() is None
        and not Gui.Command.get(
            "Modern_AssemblyBom").isActive()
        and not Gui.Command.get(
            "Modern_AssemblyIsolate").isActive())
    Assembly.set_assembly_tools(True)
    pump()
    check("g_asm_bom_d8_assembly_off_closes",
          bom_off
          and Gui.Command.get(
              "Modern_AssemblyBom").isActive()
          and Gui.Command.get(
              "Modern_AssemblyIsolate").isActive(),
          "bom_off=%r" % (bom_off,))
    _close_panel_fixture(doc)

    # No assembly: the entry is inactive, and the panel
    # itself guides with OK greyed if reached.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    empty_doc = App.ActiveDocument
    inactive = not Gui.Command.get(
        "Modern_AssemblyBom").isActive()
    panel = Assembly.launch_bom_panel()
    pump()
    ok = ok_button()
    guide_ok = (
        panel is not None
        and "No assembly" in panel.status_label.text()
        and ok is not None and not ok.isEnabled())
    click_cancel()
    check("g_asm_bom_no_assembly_guides",
          inactive and guide_ok and active_panel() is None,
          "inactive=%r guide=%r" % (inactive, guide_ok))
    _close_panel_fixture(empty_doc)


def g_isolate():
    # ASM-9: component isolate with an obvious way back.
    import ModernDisplayAssembly as Assembly
    import ModernDisplayPalette as Palette
    import ModernDisplayRegistry as Registry

    doc, asm, base, mover, third, _group = _scratch_fixture()
    parts = {"Base": base, "Mover": mover, "Third": third}

    def visibility():
        return dict((name, bool(box.ViewObject.Visibility))
                    for name, box in parts.items())

    hits = Palette.search_commands("isolate component",
                                   limit=20)
    panel = _run_modern("Modern_AssemblyIsolate")
    ok = ok_button()
    check("g_asm_isolate_guided_entry",
          "Modern_AssemblyIsolate"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblyIsolate"
                  for h in hits)
          and panel is not None
          and type(panel).__name__ == "GuidedIsolatePanel"
          and "Select a component" in panel.status_label.text()
          and ok is not None and not ok.isEnabled()
          and not panel.show_all_btn.isEnabled(),
          "hits=%r panel=%r status=%r"
          % ([h["name"] for h in hits],
             type(panel).__name__ if panel else None,
             panel.status_label.text() if panel else None))

    # Pick inside the panel: only Mover stays visible.
    Gui.Selection.addSelection(asm, "Mover.Face2")
    pump()
    ok = ok_button()
    check("g_asm_isolate_preview_only_chosen",
          visibility() == {"Base": False, "Mover": True,
                           "Third": False}
          and "only Mover visible" in panel.status_label.text()
          and "Show all components"
          in panel.status_label.text()
          and panel.show_all_btn.isEnabled()
          and ok is not None and ok.isEnabled(),
          "visibility=%r status=%r"
          % (visibility(), panel.status_label.text()))
    click_cancel()
    cancel_exact = visibility() == {
        "Base": True, "Mover": True, "Third": True}
    # Exact restore includes a component hidden before the
    # panel opened: Cancel brings back that state, not
    # everything.
    third.ViewObject.Visibility = False
    pump()
    panel = _run_modern("Modern_AssemblyIsolate")
    Gui.Selection.addSelection(asm, "Mover.Face2")
    pump()
    isolated = visibility() == {"Base": False, "Mover": True,
                                "Third": False}
    click_cancel()
    check("g_asm_isolate_cancel_restores_exact",
          cancel_exact and isolated
          and visibility() == {"Base": True, "Mover": True,
                               "Third": False}
          and active_panel() is None,
          "cancel=%r isolated=%r visibility=%r"
          % (cancel_exact, isolated, visibility()))
    third.ViewObject.Visibility = True
    pump()

    # OK keeps the isolation; reopening the same panel offers
    # Show all, and OK after it restores everything exactly.
    panel = _run_modern("Modern_AssemblyIsolate")
    Gui.Selection.addSelection(asm, "Mover.Face2")
    pump()
    accepted = panel.accept()
    pump()
    kept = visibility() == {"Base": False, "Mover": True,
                            "Third": False}
    panel = _run_modern("Modern_AssemblyIsolate")
    ok = ok_button()
    offered = (
        panel is not None
        and "hidden" in panel.status_label.text()
        and "Show all components"
        in panel.status_label.text()
        and panel.show_all_btn.isEnabled()
        and ok is not None and not ok.isEnabled())
    panel.show_all_btn.click()
    pump()
    shown_preview = visibility() == {
        "Base": True, "Mover": True, "Third": True}
    accepted_all = panel.accept()
    pump()
    check("g_asm_isolate_ok_and_show_all_restores",
          accepted and kept and offered and shown_preview
          and accepted_all
          and visibility() == {"Base": True, "Mover": True,
                               "Third": True}
          and active_panel() is None,
          "accepted=%r kept=%r offered=%r shown=%r "
          "accepted_all=%r visibility=%r"
          % (accepted, kept, offered, shown_preview,
             accepted_all, visibility()))

    # D8: Assembly tools off closes the isolate panel.
    panel = _run_modern("Modern_AssemblyIsolate")
    Assembly.set_assembly_tools(False)
    pump()
    pump()
    isolate_off = (
        active_panel() is None
        and not Gui.Command.get(
            "Modern_AssemblyIsolate").isActive())
    Assembly.set_assembly_tools(True)
    pump()
    check("g_asm_isolate_d8_assembly_off_closes",
          isolate_off
          and Gui.Command.get(
              "Modern_AssemblyIsolate").isActive(),
          "isolate_off=%r" % (isolate_off,))
    _close_panel_fixture(doc)

    # No assembly: panel opens and guides, OK greyed.
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    empty_doc = App.ActiveDocument
    panel = _run_modern("Modern_AssemblyIsolate")
    ok = ok_button()
    guide_ok = (
        panel is not None
        and "No assembly" in panel.status_label.text()
        and ok is not None and not ok.isEnabled())
    click_cancel()
    check("g_asm_isolate_no_assembly_guides",
          guide_ok and active_panel() is None,
          "guide=%r" % (guide_ok,))
    _close_panel_fixture(empty_doc)


def g_quick():
    # ASM-9: S-key quick bar assembly set, registry-derived.
    import ModernDisplayAssembly as Assembly
    import ModernDisplayQuickBar as QuickBar
    import ModernDisplayRegistry as Registry

    defaults = Registry.quickbar_defaults("assembly")
    check("g_asm_quickbar_assembly_mode",
          defaults == ("Modern_AssemblyInsert",
                       "Modern_AssemblyJoint",
                       "Modern_AssemblyGround",
                       "Modern_AssemblyDiagnostics",
                       "Modern_AssemblyPattern",
                       "Modern_AssemblyExploded",
                       "Modern_AssemblyBom",
                       "Modern_AssemblyIsolate",
                       "Modern_AssemblySimulation")
          and QuickBar.DEFAULT_ASSEMBLY_COMMANDS == defaults
          and QuickBar.commands_for_mode("assembly")
          == list(defaults),
          "defaults=%r" % (defaults,))
    groups = Registry.quickbar_picker_groups("assembly")
    picker = [name for _group, entries in groups
              for _label, name in entries]
    assembly_group = dict(groups).get("Assembly", ())
    check("g_asm_quickbar_picker_assembly_group",
          bool(groups) and groups[0][0] == "Assembly"
          and ("Bill of materials", "Modern_AssemblyBom")
          in assembly_group
          and ("Isolate component", "Modern_AssemblyIsolate")
          in assembly_group
          and sorted(picker)
          == sorted(Registry.command_names()),
          "groups=%r" % ([g for g, _e in groups],))

    # In assembly context S shows the assembly set; Assembly
    # tools off restores the feature set (D8).
    Assembly.activate_object(STATE["asm"])
    pump()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    mode = QuickBar.current_mode()
    mw = Gui.getMainWindow()
    from PySide import QtCore
    bar = QuickBar.show_quick_bar(
        mw.mapToGlobal(QtCore.QPoint(500, 300)))
    pump()
    shown = bar.commands_shown() if bar is not None else []
    bar_mode = QuickBar.quick_bar_mode()
    QuickBar.hide_quick_bar()
    Assembly.set_assembly_tools(False)
    pump()
    off_mode = QuickBar.current_mode()
    Assembly.set_assembly_tools(True)
    pump()
    check("g_asm_quickbar_assembly_context_shows_set",
          mode == "assembly" and bar_mode == "assembly"
          and shown == list(defaults)
          and off_mode == "feature"
          and QuickBar.current_mode() == "assembly",
          "mode=%r bar_mode=%r shown=%r off_mode=%r"
          % (mode, bar_mode, shown, off_mode))



def g_sim():
    # ASM-10: guided simulation, analytic.  Own hinge
    # fixture: Base 20^3 grounded, Mover 10^3 on a Revolute
    # joint (Base.Face2 / Mover.Face1, measured 0 deg, mover
    # origin on the hinge axis at (20, 0, 0)).  The default
    # formula initialValue + (pi/4)*time over 0..2 s in
    # 0.5 s steps must give 6 frames at 0/0/22.5/45/67.5/90
    # degrees (frame 0 is the starting pose, frame 1 is
    # t = start), rotating about the hinge X axis.  An
    # enabled 45 deg angle limit is named in the panel and
    # ignored by the simulation, exactly as labelled.
    # Accept saves the simulation and restores the initial
    # placements exactly; Cancel creates nothing.
    import math
    import os
    import ModernDisplayAssembly as Assembly
    import ModernDisplayPalette as Palette
    import ModernDisplayRegistry as Registry
    import UtilsAssembly

    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    doc = App.ActiveDocument
    asm = Assembly.create_assembly(doc, "Assembly")
    Assembly.activate_object(asm)
    base = asm.newObject("Part::Box", "Base")
    base.Length = base.Width = base.Height = 20
    mover = asm.newObject("Part::Box", "Mover")
    mover.Length = mover.Width = mover.Height = 10
    mover.Placement = App.Placement(App.Vector(40, 5, 0),
                                    App.Rotation())
    doc.recompute()
    pump()
    Assembly.create_grounded_joint(asm, base)
    doc.recompute()
    pump()

    # Gating both ways, modern and stock: no motion joint,
    # no simulation entry.
    _reject_stock_task()
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    stock_inactive = not Gui.Command.get(
        "Assembly_CreateSimulation").isActive()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    check("g_asm_sim_inactive_without_motion_joint",
          stock_inactive
          and not Gui.Command.get(
              "Modern_AssemblySimulation").isActive(),
          "stock_inactive=%r" % (stock_inactive,))

    # Hinge joint through the guided joint panel.
    panel = _run_modern("Modern_AssemblyJoint")
    Gui.Selection.addSelection(asm, "Base.Face2")
    pump()
    Gui.Selection.addSelection(asm, "Mover.Face1")
    pump()
    joint = panel._joint
    joint_accepted = panel.accept()
    pump()
    home = (tuple(mover.Placement.Base),
            tuple(mover.Placement.Rotation.Q))
    home_ok = (_near(mover.Placement.Base, (20, 0, 0), 1e-6)
               and abs(math.degrees(
                   UtilsAssembly.getJointXYAngle(joint)))
               < 1e-6)
    # An enabled limit the simulation must label and ignore.
    joint.EnableAngleMax = True
    joint.AngleMax = 45.0
    doc.recompute()
    pump()
    _reject_stock_task()
    Gui.activateWorkbench("AssemblyWorkbench")
    pump()
    stock_active = bool(Gui.Command.get(
        "Assembly_CreateSimulation").isActive())
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    check("g_asm_sim_active_with_revolute",
          joint_accepted and home_ok and stock_active
          and Gui.Command.get(
              "Modern_AssemblySimulation").isActive(),
          "accepted=%r home=%r stock=%r mover=%r"
          % (joint_accepted, home_ok, stock_active,
             mover.Placement))

    # Entry: registry + palette + panel opens empty, OK
    # greyed, status guides, honesty + formula help stated.
    hits = Palette.search_commands("simulation", limit=20)
    panel = _run_modern("Modern_AssemblySimulation")
    ok = ok_button()
    check("g_asm_sim_guided_entry",
          "Modern_AssemblySimulation"
          in list(Registry.command_names())
          and any(h["name"] == "Modern_AssemblySimulation"
                  for h in hits)
          and panel is not None
          and type(panel).__name__ == "GuidedSimulationPanel"
          and panel.motion_list.count() == 0
          and "Add a motion" in panel.status_label.text()
          and "not applied while simulating"
          in panel.honesty_label.text()
          and "Revolute (angle max 45 deg)"
          in panel.honesty_label.text()
          and "ignore that limit"
          in panel.honesty_label.text()
          and "radians" in panel.formula_help.text()
          and "90 degrees in 2 s"
          in panel.formula_help.text()
          and ok is not None and not ok.isEnabled()
          and not panel.play_backward_btn.isEnabled()
          and not panel.export_btn.isEnabled(),
          "hits=%r panel=%r status=%r honesty=%r"
          % ([h["name"] for h in hits],
             type(panel).__name__ if panel else None,
             panel.status_label.text() if panel else None,
             panel.honesty_label.text() if panel else None))

    # Invalid formulas are refused inline, nothing written:
    # an unknown name, then a non-finite/huge value.
    panel.add_motion_btn.click()
    pump()
    before = [o.Name for o in doc.Objects]
    panel.formula_edit.setText("initialValue + bogus*time")
    pump()
    ok = ok_button()
    unknown_ok = (
        "bogus" in panel.status_label.text()
        and "nothing was written"
        in panel.status_label.text()
        and ok is not None and not ok.isEnabled())
    generated = panel._generate()
    pump()
    panel.formula_edit.setText(
        "initialValue + 1e308*time")
    pump()
    huge_ok = ("nothing was written"
               in panel.status_label.text())
    check("g_asm_sim_invalid_formula_refused",
          unknown_ok and generated is False and huge_ok
          and [o.Name for o in doc.Objects] == before
          and (tuple(mover.Placement.Base),
               tuple(mover.Placement.Rotation.Q)) == home
          and active_panel() is panel,
          "unknown=%r generated=%r huge=%r status=%r"
          % (unknown_ok, generated, huge_ok,
             panel.status_label.text()))

    # Valid formula: generate and check every frame pose
    # against the math.  The 45 deg limit is passed
    # through, exactly as the honesty label states.
    panel.formula_edit.setText(
        "initialValue + (pi/4)*time")
    pump()
    panel.generate_btn.click()
    pump()
    expected = [0.0, 0.0, 22.5, 45.0, 67.5, 90.0]
    frames_ok = panel._frames == 6
    poses = []
    for index, degrees in enumerate(expected):
        panel._set_frame(index)
        pump()
        angle = math.degrees(
            UtilsAssembly.getJointXYAngle(joint))
        quat = mover.Placement.Rotation.Q
        poses.append((index, angle, quat))
        frames_ok = frames_ok and (
            abs(angle - degrees) < 1e-6
            and _near(mover.Placement.Base, (20, 0, 0),
                      1e-6)
            and abs(quat[0] - math.sin(
                math.radians(degrees) / 2.0)) < 1e-6
            and abs(quat[3] - math.cos(
                math.radians(degrees) / 2.0)) < 1e-6)
    ok = ok_button()
    check("g_asm_sim_hinge_analytic",
          frames_ok
          and panel.frame_label.text()
          == "Frame 5 / 5, t = 2 s"
          and "Generated 6 frames"
          in panel.status_label.text()
          and ok is not None and ok.isEnabled(),
          "frames=%r poses=%r label=%r status=%r"
          % (panel._frames, poses,
             panel.frame_label.text(),
             panel.status_label.text()))

    # Player: step both ways deterministically, play
    # backward and forward actually move, Stop stops.
    panel._set_frame(3)
    pump()
    panel.step_backward_btn.click()
    pump()
    stepped_back = panel._frame == 2
    panel.step_forward_btn.click()
    pump()
    stepped_forward = panel._frame == 3
    panel.fps_spin.setValue(10)
    pump()
    # Changing fps invalidates the frames until regenerated.
    invalidated = panel._frames == 0
    panel.generate_btn.click()
    pump()
    panel._set_frame(3)
    pump()
    panel.play_backward_btn.click()
    pump()
    pump()
    played_back = (panel._frame < 3
                   and panel._player_running())
    panel.stop_btn.click()
    pump()
    stopped = not panel._player_running()
    frame_at_stop = panel._frame
    panel.play_forward_btn.click()
    pump()
    pump()
    played_forward = panel._frame != frame_at_stop
    panel.stop_btn.click()
    pump()
    check("g_asm_sim_player_backward_forward",
          stepped_back and stepped_forward and invalidated
          and played_back and stopped and played_forward
          and not panel._player_running(),
          "back=%r forward=%r invalidated=%r played_back=%r "
          "stopped=%r played_forward=%r frame=%r"
          % (stepped_back, stepped_forward, invalidated,
             played_back, stopped, played_forward,
             panel._frame))

    # Export: a real GIF of the generated frames (the
    # duplicate starting pose merges, so 5 unique frames),
    # showing frame restored afterwards.
    panel._set_frame(3)
    pump()
    gif_path = "/tmp/asm10-gate-simulation.gif"
    if os.path.exists(gif_path):
        os.remove(gif_path)
    exported = panel.export_animation(gif_path)
    pump()
    gif_frames = 0
    gif_size = 0
    if os.path.exists(gif_path):
        gif_size = os.path.getsize(gif_path)
        from PIL import Image
        gif_frames = getattr(Image.open(gif_path),
                             "n_frames", 1)
    check("g_asm_sim_export_gif",
          exported and gif_size > 0 and gif_frames == 5
          and panel._frame == 3
          and "Exported to" in panel.status_label.text(),
          "exported=%r size=%r frames=%r frame=%r"
          % (exported, gif_size, gif_frames, panel._frame))

    # Accept: simulation + motion saved exactly, initial
    # placements restored byte-identical.
    accepted = panel.accept()
    pump()
    sims = [o for o in doc.Objects
            if hasattr(o, "aTimeStart")]
    sim = sims[0] if sims else None
    motions = list(sim.Group) if sim is not None else []
    check("g_asm_sim_accept_restores_exact",
          accepted and len(sims) == 1
          and len(motions) == 1
          and motions[0].Joint[0] is joint
          and motions[0].MotionType == "Angular"
          and motions[0].Formula
          == "initialValue + (pi/4)*time"
          and float(sim.bTimeEnd.Value) == 2.0
          and float(sim.cTimeStepOutput.Value) == 0.5
          and int(sim.jFramesPerSecond) == 10
          and (tuple(mover.Placement.Base),
               tuple(mover.Placement.Rotation.Q)) == home
          and active_panel() is None,
          "accepted=%r sims=%r motions=%r mover=%r"
          % (accepted, [s.Label for s in sims],
             [m.Label for m in motions], mover.Placement))

    # Cancel: reopen, add + generate, Cancel creates
    # nothing and restores the pose exactly.
    before = [o.Name for o in doc.Objects]
    panel = _run_modern("Modern_AssemblySimulation")
    panel.add_motion_btn.click()
    pump()
    panel.generate_btn.click()
    pump()
    generated = panel._frames == 6
    click_cancel()
    check("g_asm_sim_cancel_clean",
          generated
          and [o.Name for o in doc.Objects] == before
          and (tuple(mover.Placement.Base),
               tuple(mover.Placement.Rotation.Q)) == home
          and active_panel() is None
          and not Gui.Control.activeDialog(),
          "generated=%r objects=%r mover=%r"
          % (generated, [o.Name for o in doc.Objects],
             mover.Placement))

    # Coupling honesty: a coupling joint in the assembly is
    # named in the panel as not driving its follower.
    coupling = Assembly.create_preview_joint(asm, "Gears")
    pump()
    panel = _run_modern("Modern_AssemblySimulation")
    coupling_ok = (
        panel is not None
        and "Gears is a coupling joint"
        in panel.honesty_label.text()
        and "will not be driven by the ratio"
        in panel.honesty_label.text())
    click_cancel()
    doc.removeObject(coupling.Name)
    doc.recompute()
    pump()
    check("g_asm_sim_coupling_honesty_labelled",
          coupling_ok and active_panel() is None,
          "coupling=%r" % (coupling_ok,))

    # D8: Assembly tools off closes the panel and
    # inactivates the entry; back on restores it.
    panel = _run_modern("Modern_AssemblySimulation")
    Assembly.set_assembly_tools(False)
    pump()
    pump()
    sim_off = (active_panel() is None
               and not Gui.Command.get(
                   "Modern_AssemblySimulation").isActive())
    Assembly.set_assembly_tools(True)
    pump()
    check("g_asm_sim_d8_assembly_off_closes",
          sim_off
          and Gui.Command.get(
              "Modern_AssemblySimulation").isActive(),
          "off=%r" % (sim_off,))
    _close_panel_fixture(doc)

    # No assembly: the panel still guides if reached
    # directly, OK greyed (the entry itself is inactive).
    Gui.activateWorkbench("ModernDisplayWorkbench")
    pump()
    Gui.runCommand("Std_New")
    pump()
    empty_doc = App.ActiveDocument
    inactive = not Gui.Command.get(
        "Modern_AssemblySimulation").isActive()
    panel = Assembly.launch_simulation_panel()
    pump()
    ok = ok_button()
    guide_ok = (panel is not None
                and "No assembly"
                in panel.status_label.text()
                and ok is not None and not ok.isEnabled())
    click_cancel()
    check("g_asm_sim_no_assembly_guides",
          inactive and guide_ok
          and active_panel() is None,
          "inactive=%r guide=%r" % (inactive, guide_ok))
    _close_panel_fixture(empty_doc)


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
    gate("G-ASM-JOINTVOCAB", g_joint_vocab)
    gate("G-ASM-GROUND", g_ground)
    gate("G-ASM-ASBUILT", g_asbuilt)
    gate("G-ASM-SUPPRESS", g_suppress)
    gate("G-ASM-EDITDELETE", g_editdelete)
    gate("G-ASM-DRIVE", g_drive)
    gate("G-ASM-DIAG", g_diag)
    gate("G-ASM-PATTERN", g_pattern)
    gate("G-ASM-EXPLODE", g_explode)
    gate("G-ASM-BOM", g_bom)
    gate("G-ASM-ISOLATE", g_isolate)
    gate("G-ASM-QUICK", g_quick)
    gate("G-ASM-SIM", g_sim)
    gate("G-ASM-STOCK", g_stock)
    gate("G-ASM-ENTRY", g_entry)
    _rec.finish()


from PySide import QtCore as _QtCore
_QtCore.QTimer.singleShot(500, run)
