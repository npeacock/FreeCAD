# verify_ui12_gui.py -- UI-12 timeline chrome parity.
# Timeline-chrome switch default ON (chrome switch still
# default OFF).  While chrome is on, every body step
# carries a drawn picture for its kind, each sketch is
# grouped with the feature that uses it, a draggable
# end-of-design flag sits after the current feature,
# step/play buttons walk the history through the same
# set_tip the slider used, suppressed/error/later states
# read plainly, and the right-click menu gains rename
# and delete (rollback set scrubbed first).  Assembly
# steps gain pictures and a suppress entry; there is
# still no assembly rollback, so the flag and step/play
# stay off there with the reason said.  Switch OFF
# restores the UI-11 timeline exactly; back ON restores
# UI-12.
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
    "ui12_gui", "VERIFY_UI12_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui12_gui.%d.results"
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
_rec.begin_gate("gate_ui12")

try:
    import ModernDisplayAssembly as Assembly
    import ModernDisplayChrome as Chrome
    import ModernDisplayIcons as Icons
    import ModernDisplayRegistry as R
    import ModernDisplayTimeline as Timeline

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    NEW_ICONS = ["Pocket", "Groove", "Rename",
                 "Timeline start", "Timeline back",
                 "Timeline play", "Timeline pause",
                 "Timeline forward", "Timeline end",
                 "End marker"]

    # -- defaults: timeline chrome ON, chrome OFF -------
    check("ui12_timeline_default_on",
          Chrome.timeline_chrome_enabled() is True)
    toggle = R.toggle("modern_chrome_timeline")
    check("ui12_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Timeline chrome"
          and toggle["object_name"]
          == "ModernStrip_TimelineChrome"
          and toggle["strip_setting"] is True)
    check("ui12_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)
    check("ui12_icons_covered",
          all(Icons.has_icon(name) for name in NEW_ICONS)
          and len(Icons.icon_names()) == 237
          and all(Icons.rendered_pixel_count(name) >= 25
                  for name in NEW_ICONS),
          "icons=%d" % len(Icons.icon_names()))

    # -- body fixture -------------------------------------
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI12Doc")
    Gui.setActiveDocument(doc.Name)
    body = doc.addObject("PartDesign::Body", "Body")
    import Part

    def rect_sketch(name, z, w=40, h=30):
        sk = doc.addObject("Sketcher::SketchObject", name)
        body.addObject(sk)
        sk.Placement = App.Placement(
            App.Vector(0, 0, z), App.Rotation())
        for a, b in (((-w / 2, -h / 2), (w / 2, -h / 2)),
                     ((w / 2, -h / 2), (w / 2, h / 2)),
                     ((w / 2, h / 2), (-w / 2, h / 2)),
                     ((-w / 2, h / 2), (-w / 2, -h / 2))):
            sk.addGeometry(Part.LineSegment(
                App.Vector(a[0], a[1], 0),
                App.Vector(b[0], b[1], 0)), False)
        return sk

    sk = rect_sketch("Sketch", 0)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10
    body.Tip = pad
    doc.recompute()
    sk2 = rect_sketch("SketchPocket", 10, 16, 12)
    pocket = doc.addObject("PartDesign::Pocket", "Pocket")
    body.addObject(pocket)
    pocket.Profile = sk2
    pocket.Length = 4
    body.Tip = pocket
    doc.recompute()
    fillet = doc.addObject("PartDesign::Fillet", "Fillet")
    body.addObject(fillet)
    fillet.Base = (pocket, ["Edge1"])
    fillet.Radius = 2
    body.Tip = fillet
    doc.recompute()
    spare = rect_sketch("SpareSketch", 0, 10, 10)
    doc.recompute()

    check("ui12_feature_kind_mapping",
          Timeline.feature_icon_name(pad) == "Extrude"
          and Timeline.feature_icon_name(pocket) == "Pocket"
          and Timeline.feature_icon_name(fillet) == "Fillet"
          and Timeline.feature_kind_label(pad) == "Extrude"
          and "::" not in Timeline.feature_kind_label(pocket))
    check("ui12_timeline_steps_grouping",
          [(kind, obj.Name, group)
           for kind, obj, group
           in Timeline.timeline_steps(body)]
          == [("sketch", "Sketch", "Pad"),
              ("feature", "Pad", "Pad"),
              ("sketch", "SketchPocket", "Pocket"),
              ("feature", "Pocket", "Pocket"),
              ("feature", "Fillet", "Fillet"),
              ("sketch", "SpareSketch", None)])

    Chrome.set_chrome_enabled(True)
    wait(1.0)
    for button in mw.findChildren(QtWidgets.QPushButton):
        if button.text() == "Got it" \
                and button.isVisible():
            button.click()
            wait(0.5)
            break
    strip = Timeline.timeline_strip()
    strip.refresh()
    wait(0.5)

    def items():
        return [strip.list.item(i)
                for i in range(strip.list.count())]

    def item_data(item):
        return item.data(QtCore.Qt.UserRole)

    def find_step(kind, name):
        for item in items():
            if item_data(item) == (kind, name):
                return item
        return None

    def menu_actions(item):
        menu = strip.menu_for_item(item)
        return dict((a.text(), a) for a in menu.actions()
                    if a.text())

    check("ui12_chrome_on_applied",
          Chrome.chrome_is_applied()
          and strip._ui12 is True)
    check("ui12_grouped_steps_with_icons",
          [item_data(i) for i in items()]
          == [("sketch", "Sketch"), ("feature", "Pad"),
              ("sketch", "SketchPocket"),
              ("feature", "Pocket"),
              ("feature", "Fillet"), ("marker", None),
              ("sketch", "SpareSketch")]
          and all(not i.icon().isNull() for i in items()),
          "items=%r" % ([(i.text(), item_data(i))
                          for i in items()],))
    check("ui12_marker_after_current",
          find_step("marker", None) is not None
          and "current" in find_step("feature", "Fillet")
          .text()
          and "Drag the flag" in find_step("marker", None)
          .toolTip())
    check("ui12_slider_hidden_transport_shown",
          not strip.slider.isVisible()
          and all(b.isVisible()
                  for b in strip.transport.values())
          and all(not b.icon().isNull()
                  for b in strip.transport.values()))
    check("ui12_transport_states_at_end",
          strip.transport["start"].isEnabled()
          and strip.transport["back"].isEnabled()
          and not strip.transport["play"].isEnabled()
          and "last feature" in
          strip.transport["play"].toolTip()
          and not strip.transport["forward"].isEnabled()
          and not strip.transport["end"].isEnabled())

    # -- sketch step selection ----------------------------
    sketch_item = find_step("sketch", "SketchPocket")
    strip.list.setCurrentItem(sketch_item)
    strip._on_row_clicked(sketch_item)
    wait(0.3)
    selected = [o.Name for o in Gui.Selection
                .getSelection()]
    check("ui12_sketch_click_selects",
          "SketchPocket" in selected,
          "selected=%r" % (selected,))
    check("ui12_sketch_action_states",
          not strip.btn_tip.isEnabled()
          and "sketch" in strip.btn_tip.toolTip().lower()
          and strip.btn_edit.isEnabled()
          and not strip.btn_suppress.isEnabled())

    # -- transport: back, forward, start, play ------------
    strip.transport["back"].click()
    wait(0.8)
    check("ui12_transport_back_rolls_back",
          body.Tip.Name == "Pocket"
          and "Rolled back" in strip.tip_label.text()
          and "later" in find_step("feature", "Fillet")
          .text()
          and [item_data(i) for i in items()].index(
              ("marker", None))
          == [item_data(i) for i in items()].index(
              ("feature", "Pocket")) + 1,
          "tip=%s banner=%r" % (body.Tip.Name,
                                 strip.tip_label.text()))
    strip.transport["forward"].click()
    wait(0.8)
    check("ui12_transport_forward",
          body.Tip.Name == "Fillet")
    strip.transport["start"].click()
    wait(0.8)
    check("ui12_transport_start",
          body.Tip.Name == "Pad"
          and not strip.transport["back"].isEnabled()
          and "first feature" in
          strip.transport["back"].toolTip())
    strip.transport["play"].click()
    deadline = time.time() + 6
    while time.time() < deadline \
            and body.Tip.Name != "Fillet":
        wait(0.3)
    wait(0.5)
    check("ui12_transport_play_to_end",
          body.Tip.Name == "Fillet"
          and strip._playing is False,
          "tip=%s playing=%r" % (body.Tip.Name,
                                  strip._playing))

    # -- flag drag -----------------------------------------
    strip.transport["back"].click()
    wait(0.8)
    marker = find_step("marker", None)
    pad_item = find_step("feature", "Pad")
    viewport = strip.list.viewport()
    marker_pos = strip.list.visualItemRect(marker).center()
    pad_pos = strip.list.visualItemRect(pad_item).center()
    QTest.mousePress(viewport, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier, marker_pos)
    wait(0.3)
    QTest.mouseMove(viewport, pad_pos)
    wait(0.3)
    drag_label = strip.tip_label.text()
    QTest.mouseRelease(viewport, QtCore.Qt.LeftButton,
                       QtCore.Qt.NoModifier, pad_pos)
    wait(0.8)
    check("ui12_marker_drag_rolls_back",
          body.Tip.Name == "Pad"
          and "Release to make Pad current" in drag_label,
          "tip=%s label=%r" % (body.Tip.Name, drag_label))
    marker_menu = menu_actions(find_step("marker", None))
    check("ui12_marker_menu",
          set(marker_menu) == {"Roll to the first feature",
                               "Roll to the last feature"}
          and all(a.isEnabled()
                  for a in marker_menu.values()))
    marker_menu["Roll to the last feature"].trigger()
    wait(0.8)
    check("ui12_marker_menu_roll_to_last",
          body.Tip.Name == "Fillet")

    # -- feature menu ---------------------------------------
    pocket_actions = menu_actions(
        find_step("feature", "Pocket"))
    check("ui12_feature_menu_entries",
          [a.text() for a in strip.menu_for_item(
              find_step("feature", "Pocket")).actions()
           if a.text()]
          == ["Edit\u2026", "Make current", "Suppress",
              "Rename\u2026", "Delete"]
          and all(not a.icon().isNull()
                  for a in pocket_actions.values()))
    fillet_actions = menu_actions(
        find_step("feature", "Fillet"))
    check("ui12_menu_make_current_disabled_reason",
          not fillet_actions["Make current"].isEnabled()
          and "already current" in
          fillet_actions["Make current"].toolTip())
    fillet_actions["Suppress"].trigger()
    wait(0.8)
    fillet_item = find_step("feature", "Fillet")
    check("ui12_menu_suppress_real",
          fillet.Suppressed is True
          and "suppressed" in fillet_item.text()
          and fillet_item.font().italic(),
          "text=%r" % (fillet_item.text(),))
    menu_actions(find_step("feature", "Fillet"))[
        "Unsuppress"].trigger()
    wait(0.8)
    check("ui12_menu_unsuppress_real",
          fillet.Suppressed is False)

    # -- rename + delete a spare sketch ---------------------
    check("ui12_rename_real",
          strip.rename_object(spare, "Spare sketch")
          and spare.Label == "Spare sketch"
          and find_step("sketch", "SpareSketch").text()
          == "Spare sketch")

    def answer_dependencies():
        for candidate in mw.findChildren(QtWidgets.QDialog):
            if candidate.isVisible() and \
                    candidate.windowTitle() \
                    == "Object Dependencies":
                for btn in candidate.findChildren(
                        QtWidgets.QPushButton):
                    if "Yes" in btn.text():
                        btn.click()
                        return

    QtCore.QTimer.singleShot(700, answer_dependencies)
    menu_actions(find_step("sketch", "SpareSketch"))[
        "Delete"].trigger()
    wait(1.0)
    check("ui12_delete_spare_sketch_real",
          doc.getObject("SpareSketch") is None
          and find_step("sketch", "SpareSketch") is None)

    # -- error state -----------------------------------------
    bad = doc.addObject("PartDesign::Fillet", "BadFillet")
    body.addObject(bad)
    bad.Base = (fillet, ["Edge2"])
    bad.Radius = 60
    body.Tip = bad
    doc.recompute()
    strip.refresh()
    wait(0.5)
    bad_item = find_step("feature", "BadFillet")
    check("ui12_error_state_plain",
          bad_item is not None
          and "error" in bad_item.text()
          and "has an error" in bad_item.toolTip()
          and bad_item.foreground().color().name()
          == "#b3261e",
          "text=%r tip=%r" % (
              bad_item.text() if bad_item else None,
              bad_item.toolTip() if bad_item else None))
    QtCore.QTimer.singleShot(700, answer_dependencies)
    menu_actions(bad_item)["Delete"].trigger()
    wait(1.0)
    check("ui12_delete_error_feature_real",
          doc.getObject("BadFillet") is None)
    strip.transport["end"].click()
    wait(0.8)
    check("ui12_back_to_last_after_delete",
          body.Tip is not None
          and body.Tip.Name == "Fillet",
          "tip=%r" % (body.Tip.Name if body.Tip else None,))

    # -- patterned original: suppress disabled with reason --
    pdoc = App.newDocument("UI12PatternDoc")
    Gui.setActiveDocument(pdoc.Name)
    pbody = pdoc.addObject("PartDesign::Body", "Body")
    psk = pdoc.addObject("Sketcher::SketchObject", "Sketch")
    pbody.addObject(psk)
    for a, b in (((0, 0), (10, 0)), ((10, 0), (10, 10)),
                 ((10, 10), (0, 10)), ((0, 10), (0, 0))):
        psk.addGeometry(Part.LineSegment(
            App.Vector(a[0], a[1], 0),
            App.Vector(b[0], b[1], 0)), False)
    ppad = pdoc.addObject("PartDesign::Pad", "Pad")
    pbody.addObject(ppad)
    ppad.Profile = psk
    ppad.Length = 10
    pbody.Tip = ppad
    pdoc.recompute()
    pat = pdoc.addObject("PartDesign::LinearPattern",
                         "Pattern")
    pbody.addObject(pat)
    pat.Originals = [ppad]
    pat.Direction = (psk, ["V_Axis"])
    pat.Length = 20
    pat.Occurrences = 2
    pbody.Tip = pat
    pdoc.recompute()
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(pat)
    strip.refresh()
    wait(0.5)
    pad_actions = menu_actions(find_step("feature", "Pad"))
    check("ui12_pattern_suppress_disabled_reason",
          not pad_actions["Suppress"].isEnabled()
          and "pattern or mirror" in
          pad_actions["Suppress"].toolTip(),
          "tip=%r" % (pad_actions["Suppress"].toolTip(),))
    App.closeDocument(pdoc.Name)
    Gui.setActiveDocument(doc.Name)
    Gui.Selection.clearSelection()
    strip.refresh()
    wait(0.5)

    # -- switch OFF: UI-11 timeline exactly ------------------
    Chrome.set_timeline_chrome_enabled(False)
    wait(0.8)
    strip.refresh()
    wait(0.3)
    check("ui12_switch_off_param",
          Chrome.timeline_chrome_enabled() is False)
    check("ui12_off_items_ui11",
          [i.text() for i in items()]
          == ["1 \u00b7 Pad", "2 \u00b7 Pocket",
              "3 \u00b7 Fillet  \u25cf current"]
          and [item_data(i) for i in items()]
          == ["Pad", "Pocket", "Fillet"]
          and all(i.icon().isNull() for i in items()),
          "items=%r" % ([(i.text(), item_data(i))
                          for i in items()],))
    check("ui12_off_slider_back_transport_gone",
          strip.slider.isVisible()
          and not any(b.isVisible()
                      for b in strip.transport.values()))
    off_menu = strip.menu_for_item(items()[1])
    check("ui12_off_menu_ui11",
          [a.text() for a in off_menu.actions()]
          == ["Make current", "Suppress", "Edit\u2026"])
    Chrome.set_timeline_chrome_enabled(True)
    wait(0.8)
    strip.refresh()
    wait(0.3)
    check("ui12_reon_grouped_back",
          Chrome.timeline_chrome_enabled() is True
          and find_step("marker", None) is not None
          and find_step("sketch", "Sketch") is not None
          and not strip.slider.isVisible())

    # -- assembly steps: pictures, no rollback claimed -------
    adoc = App.newDocument("UI12AsmDoc")
    Gui.setActiveDocument(adoc.Name)
    asm = Assembly.create_assembly(adoc, "Assembly")
    base = adoc.addObject("Part::Box", "Base")
    base.Length, base.Width, base.Height = 40, 30, 10
    arm = adoc.addObject("Part::Box", "Arm")
    arm.Length, arm.Width, arm.Height = 50, 12, 8
    arm.Placement = App.Placement(
        App.Vector(45, 9, 1), App.Rotation())
    adoc.recompute()
    base_link = Assembly.insert_components(asm, base, 1)[0]
    arm_links = Assembly.insert_components(asm, arm, 2)
    Assembly.create_grounded_joint(asm, base_link)
    joint = Assembly.create_preview_joint(asm, "Revolute")
    joint.Reference1 = (base_link, ["Face2"])
    joint.Reference2 = (arm_links[0], ["Face1"])
    adoc.recompute()
    Assembly.activate_object(asm)
    wait(0.8)
    strip.refresh()
    wait(0.5)
    step_items = [i for i in items()
                  if isinstance(item_data(i), tuple)
                  and item_data(i)[0] == "assembly-step"]
    check("ui12_assembly_steps_have_icons",
          strip._assembly_mode is True
          and len(step_items) >= 4
          and all(not i.icon().isNull()
                  for i in step_items)
          and find_step("marker", None) is None,
          "steps=%r" % ([i.text() for i in step_items],))
    check("ui12_assembly_transport_disabled_reason",
          all(b.isVisible() and not b.isEnabled()
              and "no assembly rollback" in b.toolTip()
              for b in strip.transport.values())
          and not strip.slider.isVisible())
    joint_item = None
    for item in step_items:
        if "Revolute" in item.text():
            joint_item = item
    joint_actions = menu_actions(joint_item) \
        if joint_item is not None else {}
    check("ui12_assembly_joint_menu_suppress",
          "Suppress joint" in joint_actions
          and joint_actions["Suppress joint"].isEnabled(),
          "menu=%r" % (sorted(joint_actions),))
    if "Suppress joint" in joint_actions:
        joint_actions["Suppress joint"].trigger()
        wait(0.8)
    check("ui12_assembly_suppress_joint_real",
          bool(getattr(joint, "Suppressed", False)) is True)
    joint_item = None
    for item in items():
        if "Revolute" in item.text():
            joint_item = item
    if joint_item is not None:
        actions = menu_actions(joint_item)
        if "Unsuppress joint" in actions:
            actions["Unsuppress joint"].trigger()
            wait(0.8)
    check("ui12_assembly_unsuppress_joint_real",
          bool(getattr(joint, "Suppressed", False))
          is False)

    # -- Settings switch reachable ---------------------------
    strip_dock = mw.findChild(QtWidgets.QDockWidget,
                              "ModernTaskStripDock")
    buttons = []
    if strip_dock is not None:
        buttons = [b for b in strip_dock.findChildren(
            QtWidgets.QPushButton)
            if b.objectName()
            == "ModernStrip_TimelineChrome"]
    check("ui12_settings_switch_reachable",
          len(buttons) == 1
          and buttons[0].text() == "Timeline chrome"
          and buttons[0].isCheckable(),
          "buttons=%r" % ([b.text() for b in buttons],))

    # -- chrome off / on keeps the switch ---------------------
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    strip.refresh()
    wait(0.3)
    check("ui12_chrome_off_clean",
          not Chrome.chrome_is_applied()
          and Chrome.timeline_chrome_enabled() is True
          and strip.slider.isVisible()
          and not any(b.isVisible()
                      for b in strip.transport.values()))
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    strip.refresh()
    wait(0.5)
    check("ui12_chrome_reon_timeline",
          Chrome.chrome_is_applied()
          and strip._assembly_mode is True
          and all(not i.icon().isNull() for i in items()
                  if isinstance(item_data(i), tuple)
                  and item_data(i)[0] == "assembly-step"))
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui12_final_chrome_off",
          not Chrome.chrome_is_applied())
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui12", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui12")
_rec.finish()
