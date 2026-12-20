# verify_ui10_gui.py -- UI-10 remaining tabs' tools, with
# the Manage / Utilities / Automation panels corrected
# from the owner's own screenshots (2026-12-19).
# Remaining-tabs switch default ON (chrome switch still
# default OFF).  Surface / Mesh / Sheet Metal / Plastic
# carry their reference panels and tools in order;
# Manage is Assign / Release / BOM / Process Management
# / Task Management, Utilities is Make / Nest / Add-Ins
# / Utility / (unlabelled icon row) / Inspect / Create
# PMI / Select / Save to FBX File, Automation is Add-Ins
# / System Modeler.  Tools map to a real command wherever
# one exists in this build and are disabled with a
# plain-words reason wherever none does -- no fakes, no
# silent drops (every UI-10 tool on the three corrected
# tabs is still present).  Mapped tools really run and
# return to the modern workbench.  Switch OFF restores
# the UI-9 Surface / Mesh / Sheet Metal / Plastic tabs
# and the UI-10 Manage / Utilities / Automation panels
# exactly, tool for tool; switch back ON restores the
# corrected panels.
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
    "ui10_gui", "VERIFY_UI10_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui10_gui.%d.results"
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
_rec.begin_gate("gate_ui10")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayIcons as Icons
    import ModernDisplayRegistry as R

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

    TABS = ("Surface", "Mesh", "Sheet Metal", "Plastic",
            "Manage", "Utilities", "Automation")

    # -- defaults: remaining tabs ON, chrome OFF --------------
    check("ui10_remaining_default_on",
          Chrome.remaining_tabs_enabled() is True)
    toggle = R.toggle("modern_chrome_remaining_tabs")
    check("ui10_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Remaining tabs' tools"
          and toggle["object_name"]
          == "ModernStrip_RemainingTabs"
          and toggle["strip_setting"] is True)
    check("ui10_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)

    # -- dataset: panel order, counts, no silent drops --------
    expected_panels = {
        "Surface": ["Create", "Modify", "Assemble",
                    "Configure", "Construct", "Inspect",
                    "Insert", "Select"],
        "Mesh": ["Create", "Prepare", "Modify",
                 "Assemble", "Configure", "Construct",
                 "Inspect", "Insert", "Select",
                 "Export"],
        "Sheet Metal": ["Create", "Modify", "Assemble",
                        "Configure", "Construct",
                        "Inspect", "Insert", "Select"],
        "Plastic": ["Setup", "Create", "Modify",
                    "Assemble", "Construct", "Inspect",
                    "Insert", "Select"],
        "Manage": ["Assign", "Release", "BOM",
                   "Process Management",
                   "Task Management"],
        "Utilities": ["Make", "Nest", "Add-Ins",
                      "Utility", "", "Inspect",
                      "Create PMI", "Select",
                      "Save to FBX File"],
        "Automation": ["Add-Ins", "System Modeler"],
    }
    # (tools, mapped to a real command, disabled w/ reason)
    # UI-11: the Assemble panel on these tabs is complete
    # (+12 tools, +13 mapped, -1 disabled per tab).
    # Contact sets: its two Assemble tools are real
    # (+2 mapped, -2 disabled per tab).
    # Configurations: its two Configure tools are real
    # on Surface/Mesh/Sheet Metal (+2 mapped, -2
    # disabled; Plastic carries no Configure panel).
    expected_counts = {
        "Surface": (78, 50, 28),
        "Mesh": (75, 46, 29),
        "Sheet Metal": (71, 36, 35),
        "Plastic": (76, 42, 34),
        "Manage": (15, 13, 2),
        "Utilities": (23, 15, 8),
        "Automation": (7, 6, 1),
    }
    ui9 = dict(Chrome.RIBBON_TABS)
    for tab in TABS:
        panels = Chrome.ribbon_panels(tab)
        tools = [tool for _name, panel_tools in panels
                 for tool in panel_tools]
        counts = (len(tools),
                  sum(1 for _l, c, _r in tools if c),
                  sum(1 for _l, c, _r in tools if not c))
        check("ui10_%s_panels_counts"
              % tab.lower().replace(" ", "_"),
              [name for name, _t in panels]
              == expected_panels[tab]
              and counts == expected_counts[tab],
              "panels=%r counts=%r"
              % ([name for name, _t in panels], counts))
    # No silent drops: every UI-10 tool on the three
    # corrected tabs (and every UI-9 tool on the other
    # remaining tabs) is still present.
    ui10 = dict(Chrome.REMAINING_TABS_UI10)
    dropped = []
    for tab in TABS:
        source = ui10[tab] if tab in (
            "Manage", "Utilities", "Automation") \
            else ui9[tab]
        before = {label for _n, tools in source
                  for label, _c, _r in tools}
        after = {label
                 for _n, tools in Chrome.ribbon_panels(tab)
                 for label, _c, _r in tools}
        dropped.extend("%s:%s" % (tab, label)
                       for label in sorted(before - after))
    check("ui10_no_silent_drops", not dropped,
          "dropped=%r" % (dropped,))
    # Solid and Sketch are not UI-10 scope: unchanged,
    # except the Assemble panel UI-11 completes and the
    # Configure panel configurations complete.
    solid_now = Chrome.ribbon_panels("Solid")
    check("ui10_solid_unchanged",
          [(n, t) for n, t in solid_now
           if n not in ("Assemble", "Configure")]
          == [(n, t) for n, t in ui9["Solid"]
              if n not in ("Assemble", "Configure")]
          and dict(solid_now)["Assemble"]
          == Chrome._ASSEMBLE_PANEL_CONTACT[1]
          and dict(solid_now)["Configure"]
          == Chrome._CONFIGURE_PANEL_REAL[1]
          and [(n, t) for n, t in
               Chrome.ribbon_panels("Sketch")
               if n != "Configure"]
          == [(n, t) for n, t in Chrome.SKETCH_TAB_PANELS
              if n != "Configure"]
          and dict(Chrome.ribbon_panels(
              "Sketch"))["Configure"]
          == Chrome._CONFIGURE_PANEL_REAL[1])

    # -- every disabled tool: plain-words reason ---------------
    banned = ("stock", "::", "Modern_", "ModernChrome",
              "TypeId", "_NOT_YET")
    bad_reasons = []
    for tab in TABS:
        for _name, tools in Chrome.ribbon_panels(tab):
            for label, command, reason in tools:
                if command is None:
                    if not reason or len(reason) < 30 \
                            or any(word in reason
                                   for word in banned):
                        bad_reasons.append(
                            "%s:%s:%r" % (tab, label,
                                          reason))
                elif reason:
                    bad_reasons.append(
                        "%s:%s mapped with reason"
                        % (tab, label))
    check("ui10_disabled_plain_reasons", not bad_reasons,
          "bad=%r" % (bad_reasons[:6],))

    # -- every mapped tool: a real registered command ----------
    missing = []
    for tab in TABS:
        for _name, tools in Chrome.ribbon_panels(tab):
            for label, command, _reason in tools:
                if not command:
                    continue
                if command in (
                        Chrome._AS_BUILT_JOINT_COMMAND,
                        Chrome._JOINT_ORIGINS_COMMAND):
                    # UI-11 entry points handled by the
                    # chrome itself, verified in the UI-11
                    # gate.
                    continue
                if command.startswith(
                        Chrome._EXISTING_COMMAND_PREFIX):
                    module, real = Chrome._existing_parts(
                        command)
                    if module:
                        __import__(module)
                else:
                    real = command
                if real not in Gui.listCommands():
                    missing.append("%s:%s:%s"
                                   % (tab, label, real))
    check("ui10_mapped_commands_exist", not missing,
          "missing=%r" % (missing,))

    # -- icons cover every UI-10 tool name ----------------------
    labels = {label for tab in TABS
              for _n, tools in Chrome.ribbon_panels(tab)
              for label, _c, _r in tools}
    check("ui10_icons_covered",
          all(Icons.has_icon(label) for label in labels)
          and len(Icons.icon_names()) == 237,
          "labels=%d icons=%d missing=%r"
          % (len(labels), len(Icons.icon_names()),
             sorted(label for label in labels
                    if not Icons.has_icon(label))))

    # -- document: a block and a mesh of it ---------------------
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI10Doc")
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
    import Mesh

    mesh_obj = doc.addObject("Mesh::Feature", "MeshObj")
    mesh_obj.Mesh = Mesh.Mesh(pad.Shape.tessellate(1.0))
    doc.recompute()
    wait(0.8)
    view = Gui.ActiveDocument.ActiveView
    view.viewIsometric()
    view.fitAll()
    wait(0.5)

    Chrome.set_chrome_enabled(True)
    wait(1.0)
    for button in mw.findChildren(QtWidgets.QPushButton):
        if button.text() == "Got it" \
                and button.isVisible():
            button.click()
            wait(0.5)
            break
    check("ui10_chrome_on_applied",
          Chrome.chrome_is_applied()
          and ribbon().current_tab == "Solid")

    # -- every remaining tab: panels fit, icons, reasons -------
    tabs_ok = True
    tabs_detail = []
    for tab in TABS:
        ribbon().show_tab(tab, force=True)
        wait(0.3)
        if ribbon().current_tab != tab:
            tabs_ok = False
            tabs_detail.append(tab + ":not-current")
        if [info["name"]
                for info in ribbon()._panel_info] \
                != expected_panels[tab]:
            tabs_ok = False
            tabs_detail.append(tab + ":panels")
        metrics = ribbon().layout_metrics()
        if metrics["row_width"] > metrics["available_width"] \
                and not metrics["panels_collapsed"]:
            tabs_ok = False
            tabs_detail.append(
                "%s:row %d > %d"
                % (tab, metrics["row_width"],
                   metrics["available_width"]))
        for info in ribbon()._panel_info:
            for button in info["buttons"]:
                if button.icon().isNull():
                    tabs_ok = False
                    tabs_detail.append(
                        tab + ":" + button.objectName())
            for (label, command, _r), action in zip(
                    info["all_tools"],
                    info["dropdown_actions"]):
                if action.icon().isNull():
                    tabs_ok = False
                    tabs_detail.append(
                        tab + ":dropdown:" + label)
                if command is None and action.isEnabled():
                    tabs_ok = False
                    tabs_detail.append(
                        tab + ":disabled-enabled:" + label)
                if command is not None \
                        and not action.isEnabled():
                    tabs_ok = False
                    tabs_detail.append(
                        tab + ":mapped-disabled:" + label)
    check("ui10_tabs_fit_icons_states", tabs_ok,
          "detail=%r" % (tabs_detail[:8],))

    ribbon().show_tab("Mesh", force=True)
    wait(0.3)
    create_large = panel("Create")["buttons"][0]
    export_large = panel("Export")["buttons"][0]
    check("ui10_large_labels_not_clipped",
          create_large.text()
          == "Create Mesh\nSection\nSketch"
          and create_large.font().pointSizeF() <= 8
          and create_large.iconSize().width() == 24
          and export_large.text() == "Export Mesh"
          and export_large.font().pointSizeF() <= 7.5,
          "create=%r %.1f export=%r %.1f"
          % (create_large.text(),
             create_large.font().pointSizeF(),
             export_large.text(),
             export_large.font().pointSizeF()))

    ribbon().show_tab("Sheet Metal", force=True)
    wait(0.3)
    flange = dropdown_action("Create", "Flange")
    check("ui10_flange_disabled_reason",
          flange is not None and not flange.isEnabled()
          and "Sheet metal tools are not in this build"
          in flange.toolTip(),
          "tip=%r" % (flange.toolTip() if flange else None,))
    fold = dropdown_action("Modify", "Fold")
    check("ui10_fold_present_disabled",
          fold is not None and not fold.isEnabled()
          and not fold.icon().isNull())

    # -- mapped tools really run, chrome stays home -------------
    ribbon().show_tab("Surface", force=True)
    wait(0.3)
    measure = dropdown_action("Inspect", "Measure")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, pad.Name)
    measure.trigger()
    wait(1.0)
    check("ui10_measure_runs_dialog",
          bool(Gui.Control.activeDialog())
          and Gui.activeWorkbench().name()
          == "ModernDisplayWorkbench"
          and Chrome.chrome_is_applied()
          and mw.findChild(
              QtWidgets.QDockWidget,
              Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible())
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
        wait(0.8)
    check("ui10_measure_dialog_closed",
          not Gui.Control.activeDialog()
          and Gui.activeWorkbench().name()
          == "ModernDisplayWorkbench")

    ribbon().show_tab("Mesh", force=True)
    wait(0.3)
    smooth = dropdown_action("Modify", "Smooth")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, mesh_obj.Name)
    smooth.trigger()
    wait(1.0)
    check("ui10_mesh_smooth_runs_dialog",
          bool(Gui.Control.activeDialog())
          and Gui.activeWorkbench().name()
          == "ModernDisplayWorkbench"
          and Chrome.chrome_is_applied())
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
        wait(0.8)

    ribbon().show_tab("Manage", force=True)
    wait(0.3)
    sheet = dropdown_action("BOM", "Spreadsheet")
    before = {obj.Name for obj in doc.Objects}
    sheet.trigger()
    wait(1.0)
    made = [obj for obj in doc.Objects
            if obj.Name not in before]
    check("ui10_spreadsheet_runs_real",
          len(made) == 1
          and made[0].TypeId == "Spreadsheet::Sheet"
          and Gui.activeWorkbench().name()
          == "ModernDisplayWorkbench"
          and Chrome.chrome_is_applied(),
          "made=%r" % ([obj.Name for obj in made],))

    # -- switch OFF: earlier tabs exactly ----------------------
    # UI-9 for Surface / Mesh / Sheet Metal / Plastic,
    # UI-10 for Manage / Utilities / Automation.
    # With UI-11 assembly chrome also off: its Assemble
    # panel is a separate switch layered over these tabs.
    # Configurations likewise: its Configure panel is a
    # separate switch layered over these tabs.
    Chrome.set_assembly_chrome_enabled(False)
    Chrome.set_configurations_enabled(False)
    Chrome.set_remaining_tabs_enabled(False)
    wait(0.8)
    check("ui10_switch_off_param",
          Chrome.remaining_tabs_enabled() is False)
    exact = all(
        Chrome.ribbon_panels(tab) == (
            ui10[tab] if tab in (
                "Manage", "Utilities", "Automation")
            else ui9[tab])
        for tab in TABS)
    check("ui10_off_ui9_exact", exact)
    ribbon().show_tab("Manage", force=True)
    wait(0.3)
    manage_labels = [label
                     for info in ribbon()._panel_info
                     for label in info["dropdown_labels"]]
    check("ui10_off_manage_ui9_tools",
          "Spreadsheet" in manage_labels
          and "Versions" in manage_labels
          and [info["name"]
               for info in ribbon()._panel_info]
          == ["Settings", "Parameters", "History",
              "Inspect"],
          "labels=%r" % (manage_labels,))
    ribbon().show_tab("Surface", force=True)
    wait(0.3)
    measure_off = dropdown_action("Inspect", "Measure")
    check("ui10_off_measure_disabled_again",
          measure_off is not None
          and not measure_off.isEnabled()
          and "Not available yet"
          in measure_off.toolTip())

    # -- switch back ON -------------------------------------------
    Chrome.set_remaining_tabs_enabled(True)
    wait(0.8)
    ribbon().show_tab("Surface", force=True)
    wait(0.3)
    measure_on = dropdown_action("Inspect", "Measure")
    check("ui10_reon_tools_back",
          Chrome.remaining_tabs_enabled() is True
          and measure_on is not None
          and measure_on.isEnabled()
          and Chrome.ribbon_panels("Manage")
          == Chrome.corrected_tab_panels("Manage")
          and Chrome.ribbon_panels("Utilities")
          == Chrome.corrected_tab_panels("Utilities")
          and Chrome.ribbon_panels("Automation")
          == Chrome.corrected_tab_panels("Automation"))
    Chrome.set_assembly_chrome_enabled(True)
    Chrome.set_configurations_enabled(True)
    wait(0.5)

    # -- Settings switch reachable --------------------------------
    strip_dock = mw.findChild(QtWidgets.QDockWidget,
                              "ModernTaskStripDock")
    buttons = []
    if strip_dock is not None:
        buttons = [b for b in strip_dock.findChildren(
            QtWidgets.QPushButton)
            if b.objectName()
            == "ModernStrip_RemainingTabs"]
    check("ui10_settings_switch_reachable",
          len(buttons) == 1
          and buttons[0].text() == "Remaining tabs' tools"
          and buttons[0].isCheckable(),
          "buttons=%r" % ([b.text() for b in buttons],))

    # -- chrome off / on keeps the switch --------------------------
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui10_chrome_off_clean",
          not Chrome.chrome_is_applied()
          and Chrome.remaining_tabs_enabled() is True)
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    ribbon().show_tab("Automation", force=True)
    wait(0.3)
    macros = dropdown_action("Add-Ins", "Macros")
    check("ui10_chrome_reon_tools",
          Chrome.chrome_is_applied()
          and macros is not None and macros.isEnabled()
          and dropdown_action("Add-Ins",
                              "Record Macro") is not None)
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui10_final_chrome_off",
          not Chrome.chrome_is_applied())
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui10", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui10")
_rec.finish()
