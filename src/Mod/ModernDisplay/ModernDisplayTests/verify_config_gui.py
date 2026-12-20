# verify_config_gui.py -- configurations.
# Named variants of a design: one table whose columns are
# configurations and whose rows are the document's
# parameters (the one parameter engine: values with units
# and expressions) plus solid-feature Included/Suppressed
# cells.  Corpus: a plate with width/length parameters
# and a hole feature across three configurations, volumes
# measured in each, switch back exact, a bad expression
# refused with the cell unchanged, gone rows kept and
# reported, a patterned original's suppression refused,
# save/reload persistence, the active configuration
# marked in the browser Document Settings node, and the
# D8 Configurations switch off restoring the earlier
# honest-disabled Configure tools exactly.
import math
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "config_gui", "VERIFY_CONFIG_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_config_gui.%d.results"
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


def click_button(text):
    mw = Gui.getMainWindow()
    for btn in mw.findChildren(QtWidgets.QPushButton):
        if (btn.text().replace("&", "").strip() == text
                and btn.isVisible() and btn.isEnabled()):
            btn.click()
            pump()
            return True
    return False


def active_panel():
    import ModernDisplayPanelBase as PanelBase
    return PanelBase.get_active_panel()


def cell_item(panel, kind, row_name, config_name):
    widget = panel.table_widget
    for row in range(widget.rowCount()):
        for column in range(widget.columnCount()):
            item = widget.item(row, column)
            if item is not None and item.data(
                    QtCore.Qt.UserRole) == (
                    kind, row_name, config_name):
                return item
    return None


def select_config(panel, config_name):
    table = panel._table()
    names = [entry["name"]
             for entry in table["configurations"]]
    panel.table_widget.setCurrentCell(
        0, names.index(config_name))
    pump()


try:
    QtCore.QTimer.singleShot(300000, _rec.finish)
except Exception:
    pass

Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_config")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayConfigurations as Config
    import ModernDisplayParameters as Parameters
    import ModernDisplayRegistry as R

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    # -- defaults + registry + panel dataset -------------------
    check("config_feature_default_on",
          Chrome.configurations_enabled() is True
          and Config.configurations_feature_enabled()
          is True
          and Chrome.chrome_enabled() is False)
    toggle = R.toggle("modern_chrome_configurations")
    check("config_toggle_registered",
          toggle is not None
          and toggle["default"] is True
          and toggle["label"] == "Configurations"
          and toggle["object_name"]
          == "ModernStrip_Configurations"
          and toggle["strip_setting"] is True)
    check("config_commands_registered",
          "Modern_ConfigureComponent" in Gui.listCommands()
          and "Modern_ConfigurationTable"
          in Gui.listCommands()
          and R.command("Modern_ConfigureComponent")
          is not None
          and R.command("Modern_ConfigurationTable")
          is not None)
    real = Chrome._CONFIGURE_PANEL_REAL[1]
    check("config_configure_panel_real",
          dict(Chrome.ribbon_panels("Solid"))["Configure"]
          == real
          and dict(Chrome.ribbon_panels(
              "Surface"))["Configure"] == real
          and dict(Chrome.ribbon_panels(
              "Sketch"))["Configure"] == real
          and real == (
              ("Configure Component",
               "Modern_ConfigureComponent", None),
              ("Configuration Table",
               "Modern_ConfigurationTable", None)))

    # -- fixture: plate, width/length parameters, hole -------
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("ConfigDoc")
    Gui.setActiveDocument(doc.Name)
    body = doc.addObject("PartDesign::Body", "Body")
    Parameters.add_parameter(doc, "width", 80, "mm")
    Parameters.add_parameter(doc, "length", 50, "mm")
    sketch = doc.addObject("Sketcher::SketchObject",
                           "Sketch")
    body.addObject(sketch)
    points = [(0, 0), (80, 0), (80, 50), (0, 50)]
    for index in range(4):
        a = points[index]
        b = points[(index + 1) % 4]
        sketch.addGeometry(Part.LineSegment(
            App.Vector(a[0], a[1], 0),
            App.Vector(b[0], b[1], 0)), False)
    for index in range(4):
        sketch.addConstraint(Sketcher.Constraint(
            "Coincident", index, 2, (index + 1) % 4, 1))
    sketch.addConstraint(
        Sketcher.Constraint("Horizontal", 0))
    sketch.addConstraint(Sketcher.Constraint("Vertical", 1))
    sketch.addConstraint(
        Sketcher.Constraint("Horizontal", 2))
    sketch.addConstraint(Sketcher.Constraint("Vertical", 3))
    sketch.addConstraint(
        Sketcher.Constraint("Coincident", 0, 1, -1, 1))
    width_c = sketch.addConstraint(Sketcher.Constraint(
        "DistanceX", 0, 1, 0, 2, 80))
    length_c = sketch.addConstraint(Sketcher.Constraint(
        "DistanceY", 1, 1, 1, 2, 50))
    sketch.setExpression(
        "Constraints[%d]" % width_c, "Parameters.width")
    sketch.setExpression(
        "Constraints[%d]" % length_c, "Parameters.length")
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sketch
    pad.Length = 10
    hole_sketch = doc.addObject(
        "Sketcher::SketchObject", "HoleSketch")
    body.addObject(hole_sketch)
    hole_sketch.addGeometry(Part.Circle(
        App.Vector(40, 25, 0), App.Vector(0, 0, 1), 5),
        False)
    hole = doc.addObject("PartDesign::Pocket", "Hole")
    body.addObject(hole)
    hole.Profile = hole_sketch
    hole.Length = 10
    hole.Reversed = True
    body.Tip = hole
    doc.recompute()
    hole_volume = math.pi * 25 * 10
    default_volume = 80 * 50 * 10 - hole_volume
    wide_volume = 100 * 50 * 10 - hole_volume
    nohole_volume = 80 * 40 * 10

    def volume():
        return float(body.Shape.Volume)

    vs = Parameters.get_parameters_object(doc)
    check("config_no_configs_unchanged",
          not Config.has_configurations(doc)
          and Config.active_configuration_name(doc) == ""
          and Config.CONFIGURATIONS_PROP
          not in vs.PropertiesList
          and abs(volume() - default_volume) < 1e-6
          and not Parameters.invalid_object_names(doc),
          "vol=%r" % volume())

    # -- create the first configuration in the panel ----------
    Gui.runCommand("Modern_ConfigurationTable")
    wait(1.0)
    panel = active_panel()
    check("config_panel_opens_empty",
          panel is not None
          and isinstance(
              panel, Config.GuidedConfigurationsPanel)
          and bool(Gui.Control.activeDialog())
          and "No configurations yet"
          in panel.status_label.text(),
          "status=%r" % (
              panel.status_label.text()
              if panel is not None else None,))
    panel.new_btn.click()
    pump()
    table = Config.configuration_table(doc)
    check("config_create_first",
          table["active"] == "Default"
          and [entry["name"]
               for entry in table["configurations"]]
          == ["Default"]
          and table["configurations"][0]["parameters"]
          == {"length": "50 mm", "width": "80 mm"}
          and table["configurations"][0]["features"]
          == {"Pad": False, "Hole": False}
          and panel.table_widget.columnCount() == 1
          and panel.table_widget.rowCount() == 4,
          "table=%r" % (table,))
    limits = panel.form.findChild(
        QtWidgets.QLabel, "ModernConfigurationsLimits")
    check("config_panel_limits_labelled",
          limits is not None
          and "pattern or mirror cannot be suppressed"
          in limits.text()
          and "Sketches, datums and assembly joints "
              "are not rows" in limits.text())
    check("config_panel_accept_commits",
          click_button("OK")
          and not Gui.Control.activeDialog()
          and Config.active_configuration_name(doc)
          == "Default")

    # -- duplicate, rename, edit cells -------------------------
    Gui.runCommand("Modern_ConfigureComponent")
    wait(1.0)
    panel = active_panel()
    panel.duplicate_btn.click()
    pump()
    panel.name_edit.setText("Wide")
    panel.name_edit.editingFinished.emit()
    pump()
    select_config(panel, "Default")
    panel.duplicate_btn.click()
    pump()
    panel.name_edit.setText("No hole")
    panel.name_edit.editingFinished.emit()
    pump()
    table = Config.configuration_table(doc)
    check("config_duplicate_rename",
          [entry["name"]
           for entry in table["configurations"]]
          == ["Default", "Wide", "No hole"]
          and table["active"] == "Default",
          "table=%r" % (table,))
    cell_item(panel, "parameter", "width", "Wide") \
        .setText("100 mm")
    pump()
    cell_item(panel, "parameter", "length", "No hole") \
        .setText("=width / 2")
    pump()
    cell_item(panel, "feature", "Hole", "No hole") \
        .setCheckState(QtCore.Qt.Unchecked)
    pump()
    table = Config.configuration_table(doc)
    by_name = dict((entry["name"], entry)
                   for entry in table["configurations"])
    check("config_edit_cells_stored",
          by_name["Wide"]["parameters"]["width"]
          == "100 mm"
          and by_name["No hole"]["parameters"]["length"]
          == "=width / 2"
          and by_name["No hole"]["features"]["Hole"]
          is True
          and abs(volume() - default_volume) < 1e-6,
          "table=%r vol=%r" % (table, volume()))

    # -- switch across the three configurations ----------------
    select_config(panel, "Wide")
    panel.switch_btn.click()
    pump()
    check("config_switch_wide_volume",
          Config.active_configuration_name(doc) == "Wide"
          and abs(volume() - wide_volume) < 1e-6
          and "Now showing Wide" in panel._report
          and "width: 80 mm -> 100 mm" in panel._report,
          "vol=%r report=%r" % (volume(), panel._report))
    select_config(panel, "No hole")
    panel.switch_btn.click()
    pump()
    check("config_switch_nohole_volume",
          Config.active_configuration_name(doc)
          == "No hole"
          and abs(volume() - nohole_volume) < 1e-6
          and hole.Suppressed is True
          and "Hole: suppressed" in panel._report,
          "vol=%r report=%r" % (volume(), panel._report))
    select_config(panel, "Default")
    panel.switch_btn.click()
    pump()
    check("config_switch_back_exact",
          Config.active_configuration_name(doc)
          == "Default"
          and abs(volume() - default_volume) < 1e-6
          and hole.Suppressed is False
          and "Hole: included again" in panel._report,
          "vol=%r report=%r" % (volume(), panel._report))

    # -- bad expression: refused, cell unchanged ---------------
    cell_item(panel, "parameter", "width", "Wide") \
        .setText("=nosuch * 2")
    pump()
    table = Config.configuration_table(doc)
    wide = [entry for entry in table["configurations"]
            if entry["name"] == "Wide"][0]
    check("config_bad_expression_refused",
          wide["parameters"]["width"] == "100 mm"
          and cell_item(panel, "parameter", "width",
                        "Wide").text() == "100 mm"
          and "nosuch" in (panel._refusal or "")
          and abs(volume() - default_volume) < 1e-6,
          "cell=%r refusal=%r"
          % (wide["parameters"]["width"], panel._refusal))
    click_button("OK")
    pump()

    # -- save / reload ------------------------------------------
    path = "/tmp/config_gate_%d.FCStd" % _os.getpid()
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc = App.openDocument(path)
    Gui.setActiveDocument(doc.Name)
    body = doc.getObject("Body")
    hole = doc.getObject("Hole")
    table = Config.configuration_table(doc)
    check("config_save_reload",
          [entry["name"]
           for entry in table["configurations"]]
          == ["Default", "Wide", "No hole"]
          and table["active"] == "Default"
          and abs(volume() - default_volume) < 1e-6,
          "table=%r vol=%r" % (table, volume()))
    doc.openTransaction("Config gate switch")
    report = Config.switch_configuration(doc, "No hole")
    doc.commitTransaction()
    check("config_reloaded_switch",
          report["ok"]
          and abs(volume() - nohole_volume) < 1e-6
          and hole.Suppressed is True,
          "report=%r vol=%r" % (report, volume()))
    doc.openTransaction("Config gate switch back")
    report = Config.switch_configuration(doc, "Default")
    doc.commitTransaction()

    # -- panel Cancel restores exactly ---------------------------
    Gui.runCommand("Modern_ConfigurationTable")
    wait(1.0)
    panel = active_panel()
    select_config(panel, "Wide")
    panel.switch_btn.click()
    pump()
    switched = abs(volume() - wide_volume) < 1e-6
    click_button("Cancel")
    pump()
    check("config_panel_cancel_restores",
          switched
          and Config.active_configuration_name(doc)
          == "Default"
          and abs(volume() - default_volume) < 1e-6
          and not Gui.Control.activeDialog(),
          "active=%r vol=%r"
          % (Config.active_configuration_name(doc),
             volume()))

    # -- new row joins; gone row kept and reported ---------------
    doc.openTransaction("Config gate extra")
    Parameters.add_parameter(doc, "extra", 5, "mm")
    report = Config.switch_configuration(doc, "Wide")
    doc.commitTransaction()
    table = Config.configuration_table(doc)
    check("config_new_row_joins",
          report["ok"]
          and "extra" in report["message"]
          and all(entry["parameters"].get("extra")
                  == "5 mm"
                  for entry in table["configurations"]),
          "report=%r" % (report,))
    doc.openTransaction("Config gate delete extra")
    Parameters.delete_parameter(doc, "extra")
    report = Config.switch_configuration(doc, "Default")
    doc.commitTransaction()
    rows = Config.table_rows(
        doc, Config.configuration_table(doc))
    check("config_gone_row_kept_reported",
          report["ok"]
          and any("extra is gone" in failure
                  for failure in report["failed"])
          and any(row["name"] == "extra" and row["gone"]
                  for row in rows)
          and abs(volume() - default_volume) < 1e-6,
          "report=%r rows=%r" % (report, rows))
    doc.openTransaction("Config gate remove row")
    Config.remove_gone_row(doc, "parameter", "extra")
    doc.commitTransaction()
    rows = Config.table_rows(
        doc, Config.configuration_table(doc))
    check("config_gone_row_removed",
          not any(row["name"] == "extra" for row in rows))

    # -- delete guards --------------------------------------------
    refused = ""
    try:
        Config.delete_configuration(doc, "Default")
    except ValueError as exc:
        refused = str(exc)
    check("config_delete_active_refused",
          "active configuration" in refused
          and Config.active_configuration_name(doc)
          == "Default",
          "refused=%r" % refused)
    doc.openTransaction("Config gate duplicate delete")
    Config.duplicate_configuration(doc, "Wide", "Temp")
    Config.delete_configuration(doc, "Temp")
    doc.commitTransaction()
    check("config_delete_configuration",
          [entry["name"] for entry in
           Config.configuration_table(doc)
           ["configurations"]]
          == ["Default", "Wide", "No hole"])

    # -- patterned original: suppression refused ------------------
    pdoc = App.newDocument("ConfigPatternDoc")
    Gui.setActiveDocument(pdoc.Name)
    pbody = pdoc.addObject("PartDesign::Body", "Body")
    psketch = pdoc.addObject(
        "Sketcher::SketchObject", "Sketch")
    pbody.addObject(psketch)
    for a, b in (((0, 0), (10, 0)), ((10, 0), (10, 10)),
                 ((10, 10), (0, 10)), ((0, 10), (0, 0))):
        psketch.addGeometry(Part.LineSegment(
            App.Vector(a[0], a[1], 0),
            App.Vector(b[0], b[1], 0)), False)
    ppad = pdoc.addObject("PartDesign::Pad", "Pad")
    pbody.addObject(ppad)
    ppad.Profile = psketch
    ppad.Length = 10
    pattern = pdoc.addObject(
        "PartDesign::LinearPattern", "Pattern")
    pbody.addObject(pattern)
    pattern.Originals = [ppad]
    pattern.Direction = (psketch, ["V_Axis"])
    pattern.Length = 20
    pattern.Occurrences = 2
    pbody.Tip = pattern
    pdoc.recompute()
    pdoc.openTransaction("Config gate pattern")
    Config.create_configuration(pdoc, "Default")
    refused = ""
    try:
        Config.set_feature_cell(
            pdoc, "Default", "Pad", True)
    except ValueError as exc:
        refused = str(exc)
    pdoc.commitTransaction()
    ptable = Config.configuration_table(pdoc)
    check("config_patterned_original_refused",
          "pattern or mirror" in refused
          and ptable["configurations"][0]["features"]
          .get("Pad") is False
          and ppad.Suppressed is False,
          "refused=%r table=%r" % (refused, ptable))
    App.closeDocument(pdoc.Name)
    Gui.setActiveDocument(doc.Name)
    body = doc.getObject("Body")
    hole = doc.getObject("Hole")

    # -- Settings switch reachable ---------------------------------
    strip_dock = mw.findChild(QtWidgets.QDockWidget,
                              "ModernTaskStripDock")
    buttons = []
    if strip_dock is not None:
        buttons = [b for b in strip_dock.findChildren(
            QtWidgets.QPushButton)
            if b.objectName()
            == "ModernStrip_Configurations"]
    check("config_settings_switch_reachable",
          len(buttons) == 1
          and buttons[0].text() == "Configurations"
          and buttons[0].isCheckable(),
          "buttons=%r" % ([b.text() for b in buttons],))

    # -- chrome: browser marker + real dropdown tools --------------
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    for button in mw.findChildren(QtWidgets.QPushButton):
        if button.text() == "Got it" \
                and button.isVisible():
            button.click()
            wait(0.5)
            break
    ribbon = Chrome.ribbon_widget()
    ribbon.show_tab("Solid", force=True)
    wait(0.8)
    browser = Chrome.browser_widget()
    browser.refresh(force=True)
    wait(0.5)

    def browser_texts():
        texts = []

        def walk(item):
            texts.append(item.text(0))
            for index in range(item.childCount()):
                walk(item.child(index))

        tree = browser.tree
        for index in range(tree.topLevelItemCount()):
            walk(tree.topLevelItem(index))
        return texts

    texts = browser_texts()
    check("config_browser_marker",
          "Document Settings" in texts
          and "Configuration: Default" in texts,
          "texts=%r" % (texts[:12],))

    def dropdown_action(label):
        for info in ribbon._panel_info:
            if info["name"] != "Configure":
                continue
            for (lab, _cmd, _reason), action in zip(
                    info["all_tools"],
                    info["dropdown_actions"]):
                if lab == label:
                    return action
        return None

    component_action = dropdown_action(
        "Configure Component")
    table_action = dropdown_action("Configuration Table")
    check("config_chrome_dropdown_real",
          Chrome.chrome_is_applied()
          and component_action is not None
          and component_action.isEnabled()
          and table_action is not None
          and table_action.isEnabled())
    table_action.trigger()
    wait(1.0)
    panel = active_panel()
    opened = panel is not None and isinstance(
        panel, Config.GuidedConfigurationsPanel) \
        and bool(Gui.Control.activeDialog())
    click_button("Cancel")
    pump()
    check("config_chrome_tool_opens_panel", opened)

    # -- D8 off: disabled Configure exactly, no switch, no marker --
    Chrome.set_configurations_enabled(False)
    wait(0.8)
    browser.refresh(force=True)
    wait(0.5)
    check("config_d8_off_panels_exact",
          Chrome.configurations_enabled() is False
          and dict(Chrome.ribbon_panels(
              "Solid"))["Configure"]
          == Chrome._CONFIGURE_PANEL[1]
          and dict(Chrome.ribbon_panels(
              "Surface"))["Configure"]
          == Chrome._CONFIGURE_PANEL_UI10[1]
          and dict(Chrome.ribbon_panels(
              "Sketch"))["Configure"]
          == Chrome._CONFIGURE_PANEL[1]
          and not Gui.Command.get(
              "Modern_ConfigureComponent").isActive()
          and not Gui.Command.get(
              "Modern_ConfigurationTable").isActive())
    report = Config.switch_configuration(doc, "Wide")
    check("config_d8_off_no_switch",
          report["ok"] is False
          and "turned off in Settings"
          in report["message"]
          and Config.active_configuration_name(doc)
          == "Default"
          and abs(volume() - default_volume) < 1e-6,
          "report=%r" % (report,))
    check("config_d8_off_marker_gone",
          "Configuration: Default"
          not in browser_texts())
    Chrome.set_configurations_enabled(True)
    wait(0.8)
    browser.refresh(force=True)
    wait(0.5)
    check("config_d8_reon_panel",
          Chrome.configurations_enabled() is True
          and dict(Chrome.ribbon_panels(
              "Solid"))["Configure"] == real
          and "Configuration: Default" in browser_texts())
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("config_final_chrome_off",
          not Chrome.chrome_is_applied())
except Exception as exc:
    import traceback
    _rec.gate_error("gate_config", exc)
    traceback.print_exc()

_rec.end_gate("gate_config")
_rec.finish()
