# verify_ui11_gui.py -- UI-11 assembly environment chrome.
# Assembly-chrome switch default ON (chrome switch still
# default OFF).  The Assemble panel is complete in
# reference order mapped to the guided assembly commands
# (As-built Joint opens the joint panel with As-built
# ticked, Show Joint Origins shows/hides joint origins,
# contact sets disabled with a plain-words reason --
# since made real behind their own switch, so the counts
# below read 22 mapped / 1 disabled; the contact gate
# pins the UI-11 panel exactly with that switch off).  The
# browser shows the assembly as a component tree: linked
# instances with instance numbers, a Relationships folder
# whose eyes are joint-origin visibility, grounded and
# active markers, Make active / Edit joint / Drive joint
# entry points, and the shared definition under a linked
# instance.  The timeline groups components then
# relationships while the assembly is active.  Switch OFF
# restores the UI-10 window exactly; back ON restores
# UI-11.  The component file model is unchanged.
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
    "ui11_gui", "VERIFY_UI11_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui11_gui.%d.results"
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
_rec.begin_gate("gate_ui11")

try:
    import ModernDisplayAssembly as Assembly
    import ModernDisplayChrome as Chrome
    import ModernDisplayIcons as Icons
    import ModernDisplayRegistry as R
    import ModernDisplayTimeline as Timeline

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

    def dropdown_action(panel_name, label):
        info = panel(panel_name)
        if info is None:
            return None
        for (lab, _cmd, _reason), action in zip(
                info["all_tools"],
                info["dropdown_actions"]):
            if lab == label:
                return action
        return None

    def tree_labels(browser):
        labels = []

        def collect(item):
            labels.append(item.text(0))
            for index in range(item.childCount()):
                collect(item.child(index))

        for index in range(browser.tree.topLevelItemCount()):
            collect(browser.tree.topLevelItem(index))
        return labels

    def find_item(browser, label):
        found = []

        def collect(item):
            if item.text(0) == label:
                found.append(item)
            for index in range(item.childCount()):
                collect(item.child(index))

        for index in range(browser.tree.topLevelItemCount()):
            collect(browser.tree.topLevelItem(index))
        return found[0] if found else None

    def menu_actions(browser, item):
        menu = browser.menu_for_item(item)
        return dict((a.text(), a) for a in menu.actions()
                    if a.text())

    ASSEMBLE_LABELS = [
        "New Component", "Insert Component", "Joint",
        "As-built Joint", "Joint Origin",
        "Show Joint Origins", "Rigid Group", "Ground",
        "Drive Joints", "Motion Link",
        "Tangent Relationship", "Suppress Joints",
        "Pattern Component", "Mirror Component",
        "Exploded View", "Snapshot", "Isolate Component",
        "Bill of Materials", "Assembly Diagnostics",
        "Interference", "Simulation", "Contact Sets",
        "Enable Contact Sets"]

    # -- defaults: assembly chrome ON, chrome OFF -------------
    check("ui11_assembly_default_on",
          Chrome.assembly_chrome_enabled() is True)
    toggle = R.toggle("modern_chrome_assembly")
    check("ui11_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Assembly chrome"
          and toggle["object_name"]
          == "ModernStrip_AssemblyChrome"
          and toggle["strip_setting"] is True)
    check("ui11_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)

    # -- Assemble panel dataset --------------------------------
    assemble = dict(Chrome.ribbon_panels("Solid"))["Assemble"]
    check("ui11_assemble_panel_order",
          [label for label, _c, _r in assemble]
          == ASSEMBLE_LABELS,
          "labels=%r" % ([l for l, _c, _r in assemble],))
    counts = (len(assemble),
              sum(1 for _l, c, _r in assemble if c),
              sum(1 for _l, c, _r in assemble if not c))
    check("ui11_assemble_counts", counts == (23, 22, 1),
          "counts=%r" % (counts,))
    tabs_with = ("Solid", "Surface", "Mesh", "Sheet Metal",
                 "Plastic")
    check("ui11_assemble_on_all_tabs",
          all(dict(Chrome.ribbon_panels(tab))["Assemble"]
              == assemble for tab in tabs_with)
          and "Assemble" not in dict(
              Chrome.ribbon_panels("Manage")))
    old_labels = {label for label, _c, _r
                  in Chrome._ASSEMBLE_PANEL_UI10[1]}
    check("ui11_no_silent_drops",
          old_labels <= {label for label, _c, _r in assemble},
          "dropped=%r" % (sorted(
              old_labels
              - {l for l, _c, _r in assemble}),))
    banned = ("stock", "::", "Modern_", "ModernChrome",
              "TypeId", "_NOT_YET")
    bad = ["%s:%r" % (label, reason)
           for label, command, reason in assemble
           if command is None
           and (not reason or len(reason) < 30
                or any(w in reason for w in banned))]
    check("ui11_disabled_plain_reasons", not bad,
          "bad=%r" % (bad,))
    missing = []
    for label, command, _reason in assemble:
        if not command or command in (
                Chrome._AS_BUILT_JOINT_COMMAND,
                Chrome._JOINT_ORIGINS_COMMAND):
            continue
        if command not in Gui.listCommands():
            missing.append("%s:%s" % (label, command))
    check("ui11_mapped_commands_exist", not missing,
          "missing=%r" % (missing,))
    check("ui11_icons_covered",
          all(Icons.has_icon(label)
              for label in ASSEMBLE_LABELS)
          and len(Icons.icon_names()) == 237,
          "icons=%d missing=%r"
          % (len(Icons.icon_names()),
             [l for l in ASSEMBLE_LABELS
              if not Icons.has_icon(l)]))

    # -- assembly fixture ---------------------------------------
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI11Doc")
    Gui.setActiveDocument(doc.Name)
    asm = Assembly.create_assembly(doc, "Assembly")
    base = doc.addObject("Part::Box", "Base")
    base.Length, base.Width, base.Height = 40, 30, 10
    arm = doc.addObject("Part::Box", "Arm")
    arm.Length, arm.Width, arm.Height = 50, 12, 8
    arm.Placement = App.Placement(
        App.Vector(45, 9, 1), App.Rotation())
    doc.recompute()
    base_link = Assembly.insert_components(asm, base, 1)[0]
    arm_links = Assembly.insert_components(asm, arm, 2)
    ground = Assembly.create_grounded_joint(asm, base_link)
    joint = Assembly.create_preview_joint(asm, "Revolute")
    joint.Reference1 = (base_link, ["Face2"])
    joint.Reference2 = (arm_links[0], ["Face1"])
    doc.recompute()
    Assembly.activate_object(asm)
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
    ribbon().show_tab("Solid", force=True)
    wait(0.8)
    check("ui11_chrome_on_applied",
          Chrome.chrome_is_applied()
          and ribbon().current_tab == "Solid")
    info = panel("Assemble")
    check("ui11_ribbon_assemble_dropdown",
          info is not None
          and info["dropdown_labels"] == ASSEMBLE_LABELS
          and all(a.icon() is not None
                  and not a.icon().isNull()
                  for a in info["dropdown_actions"])
          and [a.isEnabled()
               for a in info["dropdown_actions"]]
          == [command is not None
              for _l, command, _r in assemble])

    # -- browser assembly structure ----------------------------
    browser = Chrome.browser_widget()
    browser.refresh(force=True)
    wait(0.5)
    labels = tree_labels(browser)
    structure = [label for label in labels
                 if label in (
                     "Components", "Assembly", "Relationships",
                     "Ground: Base001", "Revolute joint",
                     "Base :1 (linked)", "Arm :1 (linked)",
                     "Arm :2 (linked)")]
    check("ui11_browser_structure",
          structure == ["Components", "Assembly",
                        "Relationships", "Ground: Base001",
                        "Revolute joint", "Base :1 (linked)",
                        "Arm :1 (linked)", "Arm :2 (linked)"],
          "labels=%r" % (labels,))
    check("ui11_browser_no_duplicates",
          "Other objects" not in labels
          and "Bodies" not in labels
          and "Base" not in labels and "Arm" not in labels
          and "Joints" not in labels,
          "labels=%r" % (labels,))
    asm_item = browser.item_for(doc.Name, asm.Name)
    check("ui11_browser_active_assembly",
          asm_item is not None
          and asm_item.text(2) == "●"
          and asm_item.data(0, 0x0100).get("active") is True)
    base_item = browser.item_for(doc.Name, base_link.Name)
    check("ui11_browser_grounded_marker",
          base_item is not None
          and base_item.text(2) == "⚓"
          and base_item.data(0, 0x0100).get("grounded")
          is True)
    rel_item = find_item(browser, "Relationships")
    check("ui11_relationships_labels",
          rel_item is not None
          and [rel_item.child(i).text(0)
               for i in range(rel_item.childCount())]
          == ["Ground: Base001", "Revolute joint"])

    # -- joint-origin visibility --------------------------------
    joint_item = browser.item_for(doc.Name, joint.Name)
    browser.toggle_visibility(joint_item)
    wait(0.3)
    hidden = not joint.ViewObject.Visibility
    browser.refresh(force=True)
    joint_item = browser.item_for(doc.Name, joint.Name)
    browser.toggle_visibility(joint_item)
    wait(0.3)
    check("ui11_joint_origin_eye",
          hidden and joint.ViewObject.Visibility)
    browser.refresh(force=True)
    rel_item = find_item(browser, "Relationships")
    browser.toggle_visibility(rel_item)
    wait(0.3)
    all_hidden = (not joint.ViewObject.Visibility
                  and not ground.ViewObject.Visibility)
    browser.refresh(force=True)
    rel_item = find_item(browser, "Relationships")
    browser.toggle_visibility(rel_item)
    wait(0.3)
    check("ui11_relationships_eye",
          all_hidden and joint.ViewObject.Visibility
          and ground.ViewObject.Visibility)
    origins = dropdown_action("Assemble",
                              "Show Joint Origins")
    origins.trigger()
    wait(0.5)
    tool_hidden = not joint.ViewObject.Visibility
    origins = dropdown_action("Assemble",
                              "Show Joint Origins")
    origins.trigger()
    wait(0.5)
    check("ui11_show_joint_origins_tool",
          tool_hidden and joint.ViewObject.Visibility)

    # -- timeline grouping ---------------------------------------
    strip = Timeline.timeline_strip()
    strip.refresh()
    wait(0.5)
    items = [strip.list.item(i).text()
             for i in range(strip.list.count())]
    check("ui11_timeline_grouped",
          strip._assembly_mode is True
          and items == [
              "COMPONENTS",
              "1 · Base :1 (linked) ⚓ grounded",
              "2 · Arm :1 (linked)",
              "3 · Arm :2 (linked)",
              "RELATIONSHIPS",
              "1 · Ground: Base001",
              "2 · Revolute joint"]
          and "3 components, 2 relationships"
          in strip.tip_label.text(),
          "items=%r label=%r" % (items,
                                 strip.tip_label.text()))
    strip.list.setCurrentRow(2)
    strip._on_row_clicked(strip.list.currentItem())
    wait(0.3)
    selected = [o.Name for o in Gui.Selection.getSelection()]
    check("ui11_timeline_click_selects",
          selected == [arm_links[0].Name],
          "selected=%r" % (selected,))
    check("ui11_timeline_slider_disabled_reason",
          not strip.slider.isEnabled()
          and not strip.slider.isVisible()
          and "no assembly rollback" in strip.slider.toolTip()
          and "double-click a joint" in
          strip.reason_label.text())

    # -- component activation + menus ----------------------------
    browser.refresh(force=True)
    arm_item = browser.item_for(doc.Name, arm_links[1].Name)
    actions = menu_actions(browser, arm_item)
    check("ui11_instance_menu",
          all(name in actions for name in (
              "Make active", "Insert Component...",
              "New Component...", "Joint...",
              "Show Joint Origins", "Rename", "Delete"))
          and not actions["Move up"].isEnabled()
          and "order they were added"
          in actions["Move up"].toolTip(),
          "actions=%r" % (sorted(actions),))
    browser.make_active(doc, arm_links[1])
    wait(0.8)
    browser.refresh(force=True)
    arm_item = browser.item_for(doc.Name, arm_links[1].Name)
    strip.refresh()
    wait(0.3)
    check("ui11_make_active_instance",
          arm_item is not None and arm_item.text(2) == "●"
          and browser._active_instance
          == (doc.Name, arm_links[1].Name)
          and Assembly.active_assembly() is asm
          and strip._assembly_mode is True)
    joint_item = browser.item_for(doc.Name, joint.Name)
    actions = menu_actions(browser, joint_item)
    check("ui11_joint_menu_drive",
          actions["Edit joint..."].isEnabled()
          and actions["Drive joint..."].isEnabled()
          and not actions["Move up"].isEnabled()
          and "order they were added"
          in actions["Move up"].toolTip(),
          "actions=%r" % (sorted(actions),))

    # -- joint / drive / as-built entry points -------------------
    joints_before = {o.Name for o in doc.Objects}
    asbuilt = dropdown_action("Assemble", "As-built Joint")
    asbuilt.trigger()
    wait(1.0)
    checkbox = None
    for widget in mw.findChildren(QtWidgets.QCheckBox):
        if widget.objectName() == "ModernJointAsBuilt":
            checkbox = widget
    asbuilt_ok = (bool(Gui.Control.activeDialog())
                  and checkbox is not None
                  and checkbox.isChecked())
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
        wait(0.8)
    check("ui11_asbuilt_panel",
          asbuilt_ok and not Gui.Control.activeDialog()
          and {o.Name for o in doc.Objects} == joints_before)
    browser.refresh(force=True)
    joint_item = browser.item_for(doc.Name, joint.Name)
    actions = menu_actions(browser, joint_item)
    actions["Drive joint..."].trigger()
    wait(1.0)
    drive_check = None
    for widget in mw.findChildren(QtWidgets.QCheckBox):
        if widget.objectName() == "ModernJointDriveCheck":
            drive_check = widget
    drive_ok = (bool(Gui.Control.activeDialog())
                and drive_check is not None
                and drive_check.isChecked())
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
        wait(0.8)
    check("ui11_drive_entry",
          drive_ok and not Gui.Control.activeDialog())
    browser.refresh(force=True)
    joint_item = browser.item_for(doc.Name, joint.Name)
    browser._on_item_double_clicked(joint_item, 0)
    wait(1.0)
    edit_ok = bool(Gui.Control.activeDialog())
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
        wait(0.8)
    check("ui11_edit_joint_entry",
          edit_ok and not Gui.Control.activeDialog()
          and joint.Name in {o.Name for o in doc.Objects})

    # -- linked definition subtree --------------------------------
    result = Assembly.new_component(asm, "Bracket", 1)
    doc.recompute()
    wait(0.5)
    browser.refresh(force=True)
    wait(0.5)
    labels = tree_labels(browser)
    bracket_item = find_item(browser, "Bracket :1 (linked)")
    shared_body = None
    if bracket_item is not None:
        for index in range(bracket_item.childCount()):
            child = bracket_item.child(index)
            if child.text(0) == "Body":
                shared_body = child
    shared_actions = (menu_actions(browser, shared_body)
                      if shared_body is not None else {})
    check("ui11_linked_definition_tree",
          bracket_item is not None
          and shared_body is not None
          and shared_body.data(0, 0x0100).get("shared")
          is True
          and "Sketch" in labels
          and not shared_actions["Rename"].isEnabled()
          and "shared definition"
          in shared_actions["Rename"].toolTip()
          and not shared_actions["Delete"].isEnabled()
          and "shared definition"
          in shared_actions["Delete"].toolTip(),
          "labels=%r" % (labels,))

    # -- switch OFF: UI-10 exactly --------------------------------
    # UI-12: the body timeline the assembly switch falls
    # back to is the UI-11 one only with timeline chrome
    # off too (on, it hides the slider for the flag), so
    # turn that switch off first to pin UI-11 behaviour.
    Chrome.set_timeline_chrome_enabled(False)
    Chrome.set_assembly_chrome_enabled(False)
    wait(0.8)
    check("ui11_switch_off_param",
          Chrome.assembly_chrome_enabled() is False)
    off_assemble = dict(
        Chrome.ribbon_panels("Solid"))["Assemble"]
    check("ui11_off_assemble_ui10",
          off_assemble == Chrome._ASSEMBLE_PANEL[1]
          and [l for l, _c, _r in off_assemble] == [
              "New Component", "Joint", "As-built Joint",
              "Joint Origin", "Rigid Group", "Ground",
              "Drive Joints", "Motion Link",
              "Tangent Relationship", "Contact Sets",
              "Enable Contact Sets"])
    browser.refresh(force=True)
    wait(0.5)
    labels = tree_labels(browser)
    check("ui11_off_browser_ui10",
          "Relationships" not in labels
          and "Joints" in labels
          and "Other objects" in labels
          and "Base :1 (linked)" not in labels,
          "labels=%r" % (labels,))
    strip.refresh()
    wait(0.5)
    check("ui11_off_timeline_body",
          strip._assembly_mode is False
          and strip.slider.isVisible(),
          "label=%r" % (strip.tip_label.text(),))

    # -- switch back ON ---------------------------------------------
    Chrome.set_assembly_chrome_enabled(True)
    wait(0.8)
    check("ui11_reon_assemble_back",
          Chrome.assembly_chrome_enabled() is True
          and dict(Chrome.ribbon_panels("Solid"))["Assemble"]
          == assemble)
    browser.refresh(force=True)
    wait(0.5)
    check("ui11_reon_browser_back",
          "Relationships" in tree_labels(browser)
          and "Bracket :1 (linked)"
          in tree_labels(browser))
    strip.refresh()
    wait(0.5)
    check("ui11_reon_timeline_back",
          strip._assembly_mode is True
          and "components" in strip.tip_label.text(),
          "label=%r" % (strip.tip_label.text(),))
    Chrome.set_timeline_chrome_enabled(True)

    # -- Settings switch reachable ----------------------------------
    strip_dock = mw.findChild(QtWidgets.QDockWidget,
                              "ModernTaskStripDock")
    buttons = []
    if strip_dock is not None:
        buttons = [b for b in strip_dock.findChildren(
            QtWidgets.QPushButton)
            if b.objectName()
            == "ModernStrip_AssemblyChrome"]
    check("ui11_settings_switch_reachable",
          len(buttons) == 1
          and buttons[0].text() == "Assembly chrome"
          and buttons[0].isCheckable(),
          "buttons=%r" % ([b.text() for b in buttons],))

    # -- chrome off / on keeps the switch ----------------------------
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui11_chrome_off_clean",
          not Chrome.chrome_is_applied()
          and Chrome.assembly_chrome_enabled() is True)
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    ribbon().show_tab("Solid", force=True)
    wait(0.5)
    check("ui11_chrome_reon_assembly",
          Chrome.chrome_is_applied()
          and dropdown_action("Assemble",
                              "Show Joint Origins")
          is not None
          and "Relationships"
          in tree_labels(Chrome.browser_widget()))
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui11_final_chrome_off",
          not Chrome.chrome_is_applied())
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui11", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui11")
_rec.finish()
