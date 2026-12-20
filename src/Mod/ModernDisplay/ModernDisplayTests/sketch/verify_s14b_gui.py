# verify_s14b_gui.py — Modern Display sketch S14b Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s14b-home xvfb-run -a -s "-screen 0 1920x1600x24"
#     build/debug/bin/FreeCAD /tmp/verify_s14b_gui.py
# S14b DoD (plan §S14b): every Modern Display command button shows its
# label with its icon; no button is icon-only; labels match the
# command names in the menu.  Covers the task strip (P8 shell: task
# buttons, Clarify, guided-command buttons) and the sketch palette
# tool rows (constraint buttons, Look At, Finish Sketch, Parameters
# Add/Edit/Delete).  The S8b assumption-log cell buttons are out of
# scope (transient per-row table cells, 2-5 character labels) and
# the Curvature row is the documented exception (disabled, no G2
# icon exists in stock — C-SK1).  Modelled on verify_s14_gui.py
# (fresh HOME, 1920x1600, QTest clicks, poll-for-outcome, finish()
# -> QApplication.quit(), never sys.exit).
import time
import os

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

import ModernDisplayCmd as _C
import ModernDisplaySketch as _S

PASS = []
FAIL = []
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s14b_gui.results"), "w")
_finished = [False]
T0 = time.time()


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    line = "CHECK %s %s %s\n" % ("PASS" if cond else "FAIL", name, extra)
    App.Console.PrintMessage(line)
    _RESULTS.write(line)
    _RESULTS.flush()


def poll(fn, timeout=5.0, step=0.1):
    end = time.time() + timeout
    while time.time() < end:
        try:
            if fn():
                return True
        except Exception:
            pass
        Gui.updateGui()
        time.sleep(step)
    return False


def settle(s=0.5):
    Gui.updateGui()
    time.sleep(s)
    Gui.updateGui()


def finish():
    if _finished[0]:
        return
    _finished[0] = True
    App.Console.PrintMessage(
        "VERIFY_S14B_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S14B_GUI_RESULT PASS=%d FAIL=%d %s\n"
                   % (len(PASS), len(FAIL), FAIL))
    _RESULTS.close()
    try:
        if _S.sketch_in_edit() is not None:
            _S.finish_sketch()
    except Exception:
        pass
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    try:
        for name in list(App.listDocuments()):
            App.closeDocument(name)
    except Exception:
        pass
    QtWidgets.QApplication.quit()


def mw():
    return Gui.getMainWindow()


def find_button(parent, object_name):
    for btn in parent.findChildren(QtWidgets.QPushButton):
        if btn.objectName() == object_name:
            return btn
    return None


STRIP_COMMANDS = [
    "Modern_Extrude", "Modern_Revolve", "Modern_Pocket", "Modern_Hole",
    "Modern_Fillet", "Modern_Chamfer", "Modern_CreateSketch",
    "Modern_OffsetPlane", "Modern_SplitBody",
    # R-3: Pattern/Mirror/Loft/Sweep joined the strip (overflow).
    "Modern_Pattern", "Modern_Mirror", "Modern_Loft", "Modern_Sweep",
    # ASM-1: guided assembly entry joined the strip (overflow).
    "Modern_Assembly", "Modern_AssemblyInsert",
    "Modern_AssemblyNewComponent", "Modern_AssemblyJoint",
    "Modern_AssemblyJointTangent", "Modern_AssemblyJointRatio",
    # ASM-4: guided ground / rigid group / suppression entries.
    "Modern_AssemblyGround", "Modern_AssemblyRigidGroup",
    "Modern_AssemblySuppress",
    # ASM-6: diagnostics + interference entries.
    "Modern_AssemblyDiagnostics",
    "Modern_AssemblyInterference",
    # ASM-7: pattern + mirror entries.
    "Modern_AssemblyPattern", "Modern_AssemblyMirror",
    # ASM-8: exploded view + snapshot entries.
    "Modern_AssemblyExploded", "Modern_AssemblySnapshot",
    # ASM-9: bill of materials + isolate entries.
    "Modern_AssemblyBom", "Modern_AssemblyIsolate",
    # ASM-10: simulation entry.
    "Modern_AssemblySimulation",
]


def run():
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(1.0)
    Gui.updateGui()

    # --- task strip ---------------------------------------------------
    dock = mw().findChild(QtWidgets.QDockWidget, "ModernTaskStripDock")
    check("s14b_strip_dock", dock is not None)
    if dock is None:
        finish()
        return
    strip = dock.widget()

    # Every strip button: non-empty text AND a real icon.
    strip_btns = strip.findChildren(QtWidgets.QPushButton)
    # R-2: + More + Settings buttons (toggles moved into the
    # Settings popup, still strip children).  ASM-1: + Assembly
    # task, three assembly commands, Assembly tools toggle.
    # ASM-2: + Joint command, Guided joint panel toggle.
    # ASM-5: + Drive joint by number command.
    # ASM-6: + Diagnostics + Interference commands and the
    # status-banner / interference-on-solve toggles.
    # ASM-7: + Pattern + Mirror commands (no new toggle).
    # ASM-8: + Exploded view + Snapshot commands.
    # ASM-9: + Bill of materials + Isolate commands.
    # ASM-10: + Simulation command.
    # R-13: + selection-switching / sketch-health / readout /
    # D-check / first-run toggles in Settings, + Settings key
    # map button.  (The welcome banner floats over the canvas,
    # so its buttons are not strip children.)
    # R-14: + assumption-log toggle in Settings.
    # R-17: + shell thickness table check toggle in Settings.
    # UI-1: + modern chrome layout toggle in Settings.
    # UI-2: + ribbon tool sizing toggle in Settings.
    # UI-3: + application bar toggle in Settings.
    # UI-4: + browser tools toggle in Settings.
    # UI-5: + view cube and navigation bar toggle in Settings.
    # UI-6: + sketch tab toggle in Settings.
    # UI-7: + marking menu toggle in Settings.
    # UI-8: + panel placement toggle in Settings.
    # UI-9: + tool icons toggle in Settings.
    # UI-10: + remaining tabs' tools toggle in Settings.
    # UI-11: + assembly chrome toggle in Settings.
    # Configurations: +2 command buttons, +1 toggle.
    check("s14b_strip_button_count", len(strip_btns) == 81,
          "found=%d" % len(strip_btns))
    bad = [(b.objectName(), b.text())
           for b in strip_btns
           if not b.text() or b.icon().isNull()]
    # Known iconless at R-1: Form/Versions/Macros entries + the
    # D8 toggle buttons.  Pin the exact set so a new iconless
    # button (or a fixed one) is a loud gate change.
    _iconless = {
        "ModernStrip_Modern_Form", "ModernStrip_Modern_Versions",
        "ModernStrip_Modern_Macros", "ModernStrip_Instant3D",
        "ModernStrip_DeleteGuard", "ModernStrip_TreeDoubleClick",
        "ModernStrip_VersionsPanel", "ModernStrip_MacrosPanel",
        "ModernStrip_QuickBar", "ModernStrip_FormTools",
        "ModernStrip_AssemblyTools",
        "ModernStrip_GuidedJointPanel",
        "ModernStrip_AssemblyStatusBanner",
        "ModernStrip_AssemblyInterferenceOnSolve",
        "ModernStrip_SelectionSwitching",
        "ModernStrip_SketchHealth",
        "ModernStrip_StatusReadout", "ModernStrip_ConfirmKey",
        "ModernStrip_AssumptionLog",
        "ModernStrip_ShellTableValidation",
        "ModernStrip_FirstRunTeaching", "ModernStrip_KeyMap",
        "ModernStrip_ModernChrome",
        "ModernStrip_RibbonSizing", "ModernStrip_AppBar",
        "ModernStrip_BrowserTools",
        "ModernStrip_ViewCubeNav", "ModernStrip_SketchTab",
        "ModernStrip_MarkingMenu",
        "ModernStrip_PanelPlacement",
        "ModernStrip_ToolIcons",
        "ModernStrip_RemainingTabs",
        "ModernStrip_AssemblyChrome",
        "ModernStrip_TimelineChrome", "ModernStrip_ContactSets",
        "ModernStrip_Configurations",
        "ModernStrip_More", "ModernStrip_Settings"}
    check("s14b_strip_text_and_icon",
          {name for name, _text in bad} == _iconless
          and all(text for _name, text in bad), "%s" % (bad,))

    # Command buttons: short label (R-2: "Extrude", not the
    # menu name "Modern Extrude"), icon == the command's pixmap.
    _short_labels = {
        "Modern_Extrude": "Extrude", "Modern_Revolve": "Revolve",
        "Modern_Pocket": "Pocket", "Modern_Hole": "Hole",
        "Modern_Fillet": "Fillet", "Modern_Chamfer": "Chamfer",
        "Modern_CreateSketch": "New sketch",
        "Modern_Pattern": "Pattern", "Modern_Mirror": "Mirror",
        "Modern_Loft": "Loft", "Modern_Sweep": "Sweep",
        "Modern_OffsetPlane": "Offset plane",
        "Modern_SplitBody": "Split Body",
        "Modern_Assembly": "Assembly tools",
        "Modern_AssemblyInsert": "Insert component",
        "Modern_AssemblyNewComponent": "New component",
        "Modern_AssemblyJoint": "Joint",
        "Modern_AssemblyJointTangent": "Tangent joint",
        "Modern_AssemblyJointRatio": "Coupling ratio",
        "Modern_AssemblyGround": "Ground component",
        "Modern_AssemblyRigidGroup": "Rigid group",
        "Modern_AssemblySuppress": "Suppress joints",
        "Modern_AssemblyDiagnostics": "Assembly diagnostics",
        "Modern_AssemblyInterference": "Check interference",
        "Modern_AssemblyPattern": "Pattern component",
        "Modern_AssemblyMirror": "Mirror component",
        "Modern_AssemblyExploded": "Exploded view",
        "Modern_AssemblySnapshot": "Snapshot",
        "Modern_AssemblyBom": "Bill of materials",
        "Modern_AssemblyIsolate": "Isolate component",
        "Modern_AssemblySimulation": "Simulation"}
    for cmd in STRIP_COMMANDS:
        btn = find_button(strip, "ModernStrip_" + cmd)
        check("s14b_strip_btn_present_%s" % cmd, btn is not None)
        if btn is None:
            continue
        expected = _short_labels[cmd]
        check("s14b_strip_label_%s" % cmd,
              expected is not None and btn.text() == expected,
              "text=%r expected=%r" % (btn.text(), expected))
        check("s14b_strip_icon_%s" % cmd, not btn.icon().isNull())

    # Task buttons keep their labels; Clarify takes the menu name.
    task_texts = sorted(
        b.text() for b in strip_btns if b.isCheckable())
    # R-13: + D-key confirm check, First-run welcome,
    # Selection readout, Selection-driven ribbon switching,
    # Sketch health (Settings home completed).
    # R-14: + Assumption log in guided panels.
    # R-17: + Shell thickness table check.
    # UI-1: + Modern chrome layout.
    # UI-2: + Ribbon tool sizing.
    # UI-3: + Application bar.
    # UI-4: + Browser tools.
    # UI-5: + View cube and navigation bar.
    # UI-6: + Sketch tab.
    # UI-7: + Marking menu.
    # UI-8: + Panel placement.
    # UI-9: + Tool icons.
    # UI-10: + Remaining tabs' tools.
    # UI-11: + Assembly chrome.
    # UI-12: + Timeline chrome.
    # Configurations: + Configurations toggle.
    check("s14b_strip_task_labels",
          task_texts == ["Application bar", "Assembly",
                         "Assembly chrome",
                         "Assembly status banner",
                         "Assumption log in guided panels",
                         "Browser tools",
                         "Check interference on solve",
                         "Configurations", "Contact sets",
                         "D-key confirm check", "Delete guard",
                         "Double-click edit", "First-run welcome",
                         "Form tools", "Guided joint panel",
                         "Instant3D", "Marking menu", "Modern chrome layout",
                         "Panel placement", "Part",
                         "Remaining tabs' tools",
                         "Ribbon tool sizing",
                         "S-key quick bar",
                         "Selection readout",
                         "Selection-driven ribbon switching",
                         "Shell thickness table check",
                         "Show Assembly tools",
                         "Show Macros",
                         "Show Versions", "Sketch", "Sketch health",
                         "Sketch tab", "Solid", "Surface",
                         "Timeline chrome", "Tool icons",
                         "View cube and navigation bar"],
          "%s" % (task_texts,))
    clarify = find_button(strip, "ModernClarifyButton")
    check("s14b_strip_clarify",
          clarify is not None and clarify.text() == "Clarify Selection"
          and not clarify.icon().isNull(),
          "text=%r" % (clarify.text() if clarify else None,))

    # Menu actions (diagnostic, not a gate): a menu action that
    # exists must carry an icon; None means the menu has not built
    # its actions yet (lazy) — recorded, not failed.
    actions_built = 0
    actions_iconless = []
    for cmd in STRIP_COMMANDS:
        try:
            # getAction() returns a LIST of QActions (CommandPyImp),
            # not one QAction.
            actions = Gui.Command.get(cmd).getAction() or []
        except Exception:
            actions = []
        for action in actions:
            actions_built += 1
            try:
                if action.icon().isNull():
                    actions_iconless.append(cmd)
            except Exception:
                actions_iconless.append(cmd + ":no-icon")
    App.Console.PrintMessage(
        "S14B menu actions built=%d iconless=%s\n"
        % (actions_built, actions_iconless))
    _RESULTS.write("MENU actions built=%d iconless=%s\n"
                   % (actions_built, actions_iconless))
    _RESULTS.flush()

    # Wiring survived: task buttons switch workbenches by real click.
    solid = None
    sketch_btn = None
    for b in strip_btns:
        if b.text() == "Solid":
            solid = b
        if b.text() == "Sketch":
            sketch_btn = b
    check("s14b_strip_task_buttons_found",
          solid is not None and sketch_btn is not None)
    if solid is not None:
        QTest.mouseClick(solid, QtCore.Qt.MouseButton.LeftButton)
        check("s14b_strip_click_solid",
              poll(lambda: _C._active_workbench_name()
                   == "PartDesignWorkbench", timeout=5.0),
              "active=%s" % _C._active_workbench_name())
    if sketch_btn is not None:
        QTest.mouseClick(sketch_btn, QtCore.Qt.MouseButton.LeftButton)
        check("s14b_strip_click_sketch",
              poll(lambda: _C._active_workbench_name()
                   == "SketcherWorkbench", timeout=5.0),
              "active=%s" % _C._active_workbench_name())
    Gui.activateWorkbench("ModernDisplayWorkbench")
    settle(0.5)

    # Wiring survived: strip Extrude opens the guided panel.
    extrude = find_button(strip, "ModernStrip_Modern_Extrude")
    check("s14b_strip_extrude_found", extrude is not None)
    if extrude is not None:
        import ModernDisplayGuided as _G

        QTest.mouseClick(extrude, QtCore.Qt.MouseButton.LeftButton)
        check("s14b_strip_extrude_opens",
              poll(lambda: _G.guided_panel_open(), timeout=5.0))
        if _G.guided_panel_open():
            # P1-proven close path: the panel's own reject().  An
            # external closeDialog() does NOT call reject() (verified
            # live in P1, GuidedPanelBase comment at line 6126) — it
            # leaves the panel object "open", so it is not a valid
            # close here.
            _panel = getattr(_G, "_active_panel", None)
            check("s14b_strip_extrude_panel_object",
                  _panel is not None)
            if _panel is not None:
                _rej = _panel.reject()
                check("s14b_strip_extrude_cancel_rejects",
                      _rej is True)
            check("s14b_strip_extrude_closes",
                  poll(lambda: not _G.guided_panel_open(), timeout=5.0))

    # --- sketch palette ----------------------------------------------
    doc = App.newDocument("S14bGate")
    body = doc.addObject("PartDesign::Body", "Body")
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    for a, b in [((-100, 60), (-60, 60)), ((-60, 60), (-60, 80)),
                 ((-60, 80), (-100, 80)), ((-100, 80), (-100, 60))]:
        sk.addGeometry(
            Part.LineSegment(App.Vector(a[0], a[1], 0),
                             App.Vector(b[0], b[1], 0)), False)
    doc.recompute()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    pal_dock = mw().findChild(QtWidgets.QDockWidget,
                              "ModernSketchPaletteDock")
    check("s14b_palette_dock", pal_dock is not None
          and pal_dock.isVisible())
    if pal_dock is None:
        finish()
        return
    pal = pal_dock.widget()

    # Constraint buttons: 11 enabled carry text + icon; Curvature
    # is disabled and icon-less (documented exception).
    catalog = _S.modern_constraint_catalog()
    for entry in catalog:
        key = entry["key"]
        btn = find_button(pal, "ModernSketchConstraint_%s" % key)
        check("s14b_palette_constraint_present_%s" % key,
              btn is not None)
        if btn is None:
            continue
        # R-12: button text is the plain modern name only.
        expected_text = entry["modern"]
        check("s14b_palette_constraint_text_%s" % key,
              btn.text() == expected_text,
              "text=%r expected=%r" % (btn.text(), expected_text))
        if key == "curvature":
            check("s14b_palette_constraint_curvature_exception",
                  not btn.isEnabled() and btn.icon().isNull(),
                  "enabled=%s iconNull=%s" % (
                      btn.isEnabled(), btn.icon().isNull()))
        else:
            check("s14b_palette_constraint_icon_%s" % key,
                  btn.isEnabled() and not btn.icon().isNull(),
                  "enabled=%s iconNull=%s" % (
                      btn.isEnabled(), btn.icon().isNull()))

    # Look At, Finish Sketch, Parameters Add/Edit/Delete.  The
    # parameters row mounts when the sketch session starts — poll
    # for it first (the S9b mount follows the palette).
    check("s14b_palette_parameters_mounted",
          poll(lambda: find_button(
              pal, "ModernSketchParametersAdd") is not None,
              timeout=5.0))
    for obj, label in (("ModernSketchLookAtButton", "Look At"),
                       ("ModernSketchFinishButton", "Finish Sketch"),
                       ("ModernSketchParametersAdd", "Add…"),
                       ("ModernSketchParametersEdit", "Edit…"),
                       ("ModernSketchParametersDelete", "Delete")):
        btn = find_button(pal, obj)
        check("s14b_palette_btn_%s" % obj,
              btn is not None and btn.text() == label
              and not btn.icon().isNull(),
              "text=%r iconNull=%s" % (
                  btn.text() if btn is not None else None,
                  btn.icon().isNull() if btn is not None else None))

    # Screenshot for the record (strip + palette visible).
    try:
        pix = mw().grab()
        pix.save("/tmp/s14b_gui.png")
        App.Console.PrintMessage("S14B screenshot /tmp/s14b_gui.png\n")
    except Exception as exc:
        App.Console.PrintMessage("S14B screenshot failed: %s\n" % exc)

    App.Console.PrintMessage(
        "VERIFY_S14B_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    finish()


try:
    run()
except Exception as exc:
    import traceback
    traceback.print_exc()
    App.Console.PrintMessage("S14B_GUI_FATAL %s\n" % exc)
    try:
        check("s14b_gate_exception", False, repr(exc))
    except Exception:
        pass
    finish()
