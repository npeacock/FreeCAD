# verify_r14_gui.py -- R-14 assumption log for guided panels.
# Scripted panel flows: automatic operation, tangent-chain
# expansion, whole-sketch profile, linked-sketch offer/link, and
# symmetric copies each produce a plain-words Assumptions row with
# per-entry Undo and No+ decline; No+ suppresses within the panel
# and lifts when it closes; the D8 switch off is silent inference
# with identical geometry.  Real Undo/No+/Allow-again buttons are
# clicked; picks go through the panels' own pick handlers.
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
    "r14_gui", "VERIFY_R14_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r14_gui.%d.results" % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


poll = _harness.poll


def wait(seconds=0.8):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


QtCore.QTimer.singleShot(300000, _rec.finish)
Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_r14")

# Report-view silence (HX-1 standard), reset after activation.
_REPORT_SNAP = [""]


def _report_widget():
    mw = Gui.getMainWindow()
    for w in mw.findChildren(QtWidgets.QTextEdit):
        if w.objectName() == "Report view":
            return w
    return None


def report_reset():
    w = _report_widget()
    _REPORT_SNAP[0] = w.toPlainText() if w is not None else ""


def report_bad_lines():
    w = _report_widget()
    if w is None:
        return ["<no report view>"]
    text = w.toPlainText()
    delta = text[len(_REPORT_SNAP[0]):] \
        if text.startswith(_REPORT_SNAP[0]) else text
    bad = []
    for line in delta.splitlines():
        if "CHECK PASS" in line or "CHECK FAIL" in line \
                or "GATE-" in line:
            continue
        low = line.lower()
        if any(m in low for m in ("error", "warning", "failed",
                                  "null shape", "deprecated")):
            bad.append(line.strip())
    return bad


try:
    import ModernDisplayAssumptions as A
    import ModernDisplayGuided as G
    import ModernDisplayPanelBase as PB
    import ModernDisplayRegistry as R
    import ModernDisplaySketch as S

    mw = Gui.getMainWindow()

    def rect(sk, x0, y0, x1, y1):
        ids = []
        for a, b in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)),
                     ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            ids.append(sk.addGeometry(
                Part.LineSegment(App.Vector(a[0], a[1], 0),
                                 App.Vector(b[0], b[1], 0)), False))
        for i in range(4):
            sk.addConstraint(Sketcher.Constraint(
                "Coincident", ids[i], 2, ids[(i + 1) % 4], 1))
        return ids

    def fresh_doc(name):
        for doc_name in list(App.listDocuments()):
            App.closeDocument(doc_name)
        Gui.updateGui()
        doc = App.newDocument(name)
        Gui.setActiveDocument(doc.Name)
        return doc

    def make_sketch(doc, body, name="Sketch"):
        sk = doc.addObject("Sketcher::SketchObject", name)
        body.addObject(sk)
        return sk

    def make_block(doc, body, w=20, h=20, z=10):
        sk = make_sketch(doc, body, "BlockSketch")
        rect(sk, 0, 0, w, h)
        pad = doc.addObject("PartDesign::Pad", "Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Length = float(z)
        body.Tip = pad
        doc.recompute()
        wait(0.4)
        return pad

    def entries(panel, rule=None, status=None):
        out = panel.assumption_entries() if panel else []
        if rule is not None:
            out = [e for e in out if e.get("rule") == rule]
        if status is not None:
            out = [e for e in out if e.get("status") == status]
        return out

    def click_button(panel, object_name):
        btn = panel.form.findChild(QtWidgets.QPushButton,
                                   object_name) if panel else None
        if btn is None:
            return False
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
        wait(0.6)
        return True

    def row_button(panel, entry, kind):
        # kind: "Undo" / "Decline"
        return click_button(
            panel, "ModernAssumption%s%s" % (kind, entry["id"]))

    def allow_again(panel, rule):
        safe = "".join(c if c.isalnum() else "_" for c in rule)
        return click_button(panel,
                            "ModernAssumptionAllow_%s" % safe)

    def pick_profile(panel, target, sub):
        ok = panel._try_profile_pick(target, sub)
        if ok:
            panel._restore_hidden_for_pick()
            panel._sync_feature()
            panel._sync_region_selection()
            panel._update_profile_button()
            panel._update_ok_button()
            panel._refresh_status()
            wait(0.5)
        return ok

    def close_panel():
        Gui.Control.closeDialog()
        wait(0.8)


    def click_check(box):
        # Scroll the panel so the box is in the dock viewport
        # first (the Assumptions section lengthens the form).
        widget = box
        while widget is not None:
            if isinstance(widget, QtWidgets.QScrollArea):
                widget.ensureWidgetVisible(box)
                break
            widget = widget.parentWidget()
        wait(0.3)
        QTest.mouseClick(box, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier,
                         QtCore.QPoint(10, box.height() // 2))
        wait(0.8)

    def set_combo(combo, text):
        idx = combo.findText(text)
        if idx >= 0:
            combo.setCurrentIndex(idx)
            wait(0.6)
        return idx >= 0

    def combo_item_enabled(combo, text):
        idx = combo.findText(text)
        item = combo.model().item(idx)
        return bool(item is not None and item.isEnabled())

    report_reset()

    # -- leaf engine + registry + sketch delegation ------------------
    with open(A.__file__, encoding="utf-8") as fh:
        leaf_src = fh.read()
    check("r14_leaf_imports_nothing",
          "\nimport " not in leaf_src
          and "\nfrom " not in leaf_src)
    toggle = R.toggle("assumption_log")
    check("r14_registry_toggle_default_on",
          toggle is not None and toggle["default"] is True
          and toggle["group"] == "Automatic behaviour"
          and R.coverage_errors() == []
          and PB.assumption_log_enabled())
    check("r14_sketch_delegates_to_leaf",
          S.S8B_LEVELS == A.LEVELS
          and S.S8B_LEVEL_LABELS == A.LEVEL_LABELS
          and S.S8B_DOC_PROP == A.DOC_PROP)
    import lint_modern_display as L
    src_root = _os.path.dirname(_here)
    sources = {}
    for fn in _os.listdir(src_root):
        if fn.endswith(".py"):
            with open(_os.path.join(src_root, fn),
                      encoding="utf-8") as fh:
                sources[fn] = fh.read()
    check("r14_lint_user_strings_clean",
          L.user_string_issues(sources) == [],
          "%r" % (L.user_string_issues(sources)[:3],))

    # -- Settings home carries the switch, flips behaviour state -----
    settings_btn = mw.findChild(QtWidgets.QPushButton,
                                "ModernStrip_Settings")
    QTest.mouseClick(settings_btn, QtCore.Qt.LeftButton)
    wait(0.6)
    toggle_btn = mw.findChild(QtWidgets.QPushButton,
                              "ModernStrip_AssumptionLog")
    check("r14_settings_home_has_toggle",
          toggle_btn is not None and toggle_btn.isChecked())
    scroll = mw.findChild(QtWidgets.QScrollArea,
                          "ModernStrip_SettingsScroll")
    if scroll is not None and toggle_btn is not None:
        scroll.ensureWidgetVisible(toggle_btn)
        wait(0.3)
    QTest.mouseClick(toggle_btn, QtCore.Qt.LeftButton)
    wait(0.5)
    check("r14_settings_toggle_off",
          not PB.assumption_log_enabled())
    QTest.mouseClick(toggle_btn, QtCore.Qt.LeftButton)
    wait(0.5)
    check("r14_settings_toggle_back_on",
          PB.assumption_log_enabled())
    menu = mw.findChild(QtWidgets.QMenu,
                        "ModernStrip_SettingsMenu")
    if menu is not None:
        menu.hide()
    wait(0.3)

    # -- automatic operation: row, Undo pins, No+ suppresses ---------
    doc = fresh_doc("R14Auto")
    body = doc.addObject("PartDesign::Body", "Body")
    make_block(doc, body)
    sk_far = make_sketch(doc, body, "FarSketch")
    rect(sk_far, 30, 30, 40, 40)
    sk_in = make_sketch(doc, body, "InnerSketch")
    rect(sk_in, 5, 5, 15, 15)
    doc.recompute()
    wait(0.4)
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    panel = G._active_panel
    check("r14_extrude_panel_open", panel is not None)
    pick_profile(panel, sk_far, "")
    auto_rows = entries(panel, "auto-operation", "active")
    check("r14_auto_operation_row_plain",
          len(auto_rows) == 1
          and "Operation set to New Body automatically"
          in auto_rows[0]["note"]
          and "touches nothing" in auto_rows[0]["note"],
          "rows=%r" % (auto_rows,))
    section = panel.form.findChild(
        QtWidgets.QGroupBox, "ModernAssumptionLogSection")
    note_label = panel.form.findChild(
        QtWidgets.QLabel,
        "ModernAssumptionNote%s" % auto_rows[0]["id"]) \
        if auto_rows else None
    check("r14_section_visible_wraps",
          section is not None and section.isVisible()
          and note_label is not None and note_label.wordWrap()
          and "New Body" in note_label.text())
    vol_on = panel.feature.Shape.Volume
    check("r14_auto_new_body_geometry",
          panel._resolved_operation() == ("NewBody", True)
          and vol_on > 0,
          "op=%r vol=%r" % (panel._resolved_operation(), vol_on))
    # Undo: pins the same operation manually, geometry identical.
    row_button(panel, auto_rows[0], "Undo")
    check("r14_auto_undo_pins_manual",
          panel.operation_combo.currentText() == "New Body"
          and panel._resolved_operation() == ("NewBody", False)
          and entries(panel, "auto-operation", "undone"))
    check("r14_auto_undo_geometry_identical",
          abs(panel.feature.Shape.Volume - vol_on) < 1e-6,
          "vol=%r want=%r" % (panel.feature.Shape.Volume, vol_on))
    # Back to Automatic: a fresh row records the assumption again.
    set_combo(panel.operation_combo, "Automatic")
    auto_rows = entries(panel, "auto-operation", "active")
    check("r14_auto_row_again_after_undo", len(auto_rows) == 1)
    # No+: pins, disables Automatic, suppresses for this panel.
    row_button(panel, auto_rows[0], "Decline")
    check("r14_auto_decline_pins_and_disables",
          panel.operation_combo.currentText() == "New Body"
          and not combo_item_enabled(panel.operation_combo,
                                     "Automatic")
          and panel.assumption_suppressed("auto-operation")
          and entries(panel, "auto-operation",
                      "declined-feature"))
    # A profile that would auto-Cut stays pinned while declined.
    pick_profile(panel, sk_in, "")
    check("r14_auto_suppressed_within_panel",
          panel._resolved_operation() == ("NewBody", False)
          and not entries(panel, "auto-operation", "active"),
          "op=%r" % (panel._resolved_operation(),))
    # Allow again: Automatic returns and the assumption re-records.
    allow_again(panel, "auto-operation")
    check("r14_auto_allow_again_restores",
          panel.operation_combo.currentText() == "Automatic"
          and combo_item_enabled(panel.operation_combo,
                                 "Automatic")
          and poll(lambda: bool(entries(
              panel, "auto-operation", "active")), timeout=5.0)
          and entries(panel, "auto-operation",
                      "active")[0]["key"] == "Cut",
          "rows=%r" % (entries(panel, "auto-operation"),))
    old_panel = panel
    close_panel()
    check("r14_suppression_lifts_on_close",
          not old_panel.assumption_suppressed("auto-operation"))
    # Next operation infers (and logs) again.
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    panel = G._active_panel
    pick_profile(panel, sk_far, "")
    check("r14_next_panel_logs_again",
          bool(entries(panel, "auto-operation", "active")))
    close_panel()

    # -- D8 off: silent inference, identical geometry -----------------
    PB.set_assumption_log(False)
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    panel = G._active_panel
    pick_profile(panel, sk_far, "")
    section = panel.form.findChild(
        QtWidgets.QGroupBox, "ModernAssumptionLogSection")
    check("r14_d8_off_no_rows",
          panel.assumption_entries() == []
          and (section is None or not section.isVisible()))
    check("r14_d8_off_silent_inference_identical",
          panel.operation_combo.currentText() == "Automatic"
          and panel._resolved_operation() == ("NewBody", True)
          and abs(panel.feature.Shape.Volume - vol_on) < 1e-6,
          "op=%r vol=%r want=%r"
          % (panel._resolved_operation(),
             panel.feature.Shape.Volume, vol_on))
    close_panel()
    PB.set_assumption_log(True)

    # -- tangent-chain expansion --------------------------------------
    doc = fresh_doc("R14Chain")
    body = doc.addObject("PartDesign::Body", "Body")
    sk = make_sketch(doc, body, "SlotSketch")
    sk.addGeometry(Part.LineSegment(App.Vector(5, 0, 0),
                                    App.Vector(15, 0, 0)), False)
    sk.addGeometry(Part.ArcOfCircle(
        Part.Circle(App.Vector(15, 5, 0), App.Vector(0, 0, 1), 5),
        -math.pi / 2, math.pi / 2), False)
    sk.addGeometry(Part.LineSegment(App.Vector(15, 10, 0),
                                    App.Vector(5, 10, 0)), False)
    sk.addGeometry(Part.ArcOfCircle(
        Part.Circle(App.Vector(5, 5, 0), App.Vector(0, 0, 1), 5),
        math.pi / 2, 3 * math.pi / 2), False)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    body.Tip = pad
    doc.recompute()
    wait(0.4)
    bottom = None
    for i, edge in enumerate(pad.Shape.Edges):
        a = edge.valueAt(edge.FirstParameter)
        b = edge.valueAt(edge.LastParameter)
        pts = {(round(a.x, 6), round(a.y, 6), round(a.z, 6)),
               (round(b.x, 6), round(b.y, 6), round(b.z, 6))}
        if pts == {(5.0, 0.0, 10.0), (15.0, 0.0, 10.0)}:
            bottom = "Edge%d" % (i + 1)
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Fillet")
    wait(1.2)
    panel = G._active_panel
    check("r14_fillet_panel_open", panel is not None
          and bottom is not None)
    panel._add_edge(bottom)
    panel._after_pick_change()
    wait(0.6)
    chain_rows = entries(panel, "tangent-chain", "active")
    check("r14_chain_expansion_row",
          len(panel._edges) == 4 and len(chain_rows) == 1
          and "Tangent chain" in chain_rows[0]["note"]
          and "3 more edges" in chain_rows[0]["note"],
          "edges=%r rows=%r" % (panel._edges, chain_rows))
    row_button(panel, chain_rows[0], "Undo")
    check("r14_chain_undo_keeps_seed_only",
          panel._edges == [bottom],
          "edges=%r" % (panel._edges,))
    panel._on_clear_selection()
    panel._add_edge(bottom)
    panel._after_pick_change()
    wait(0.6)
    chain_rows = entries(panel, "tangent-chain", "active")
    row_button(panel, chain_rows[0], "Decline")
    check("r14_chain_decline_removes_extras",
          panel._edges == [bottom]
          and panel.assumption_suppressed("tangent-chain"),
          "edges=%r" % (panel._edges,))
    panel._on_clear_selection()
    panel._add_edge(bottom)
    panel._after_pick_change()
    wait(0.6)
    check("r14_chain_suppressed_within_panel",
          panel._edges == [bottom],
          "edges=%r" % (panel._edges,))
    allow_again(panel, "tangent-chain")
    panel._on_clear_selection()
    panel._add_edge(bottom)
    panel._after_pick_change()
    wait(0.6)
    check("r14_chain_allow_again_expands",
          len(panel._edges) == 4,
          "edges=%r" % (panel._edges,))
    close_panel()

    # -- whole-sketch profile ------------------------------------------
    doc = fresh_doc("R14Whole")
    body = doc.addObject("PartDesign::Body", "Body")
    make_block(doc, body)
    sk_two = make_sketch(doc, body, "TwoRegions")
    rect(sk_two, 30, 0, 40, 10)
    rect(sk_two, 30, 15, 40, 25)
    doc.recompute()
    wait(0.4)
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    panel = G._active_panel
    pick_profile(panel, sk_two, "")
    whole_rows = entries(panel, "whole-sketch-profile", "active")
    check("r14_whole_sketch_row",
          len(whole_rows) == 1
          and "all 2 regions" in whole_rows[0]["note"],
          "rows=%r" % (whole_rows,))
    row_button(panel, whole_rows[0], "Decline")
    check("r14_whole_sketch_decline_clears",
          panel.sketch is None
          and panel.assumption_suppressed(
              "whole-sketch-profile"))
    refused = not panel._try_profile_pick(sk_two, "")
    check("r14_whole_sketch_suppressed_refuses",
          refused and panel.sketch is None
          and "whole sketch is off" in panel.status_label.text(),
          "status=%r" % panel.status_label.text())
    region = G.sketch_regions(sk_two)[0][0]
    check("r14_region_pick_still_works",
          pick_profile(panel, sk_two, region)
          and panel._subs == [region])
    allow_again(panel, "whole-sketch-profile")
    check("r14_whole_sketch_allow_again",
          pick_profile(panel, sk_two, "")
          and panel.sketch is sk_two and panel._subs == [])
    close_panel()

    # -- linked-sketch offer + link ------------------------------------
    doc = fresh_doc("R14Binder")
    body = doc.addObject("PartDesign::Body", "Body")
    make_block(doc, body)
    body2 = doc.addObject("PartDesign::Body", "Body2")
    sk_other = make_sketch(doc, body2, "OtherSketch")
    rect(sk_other, 30, 30, 40, 40)
    doc.recompute()
    wait(0.4)
    Gui.ActiveDocument.ActiveView.setActiveObject("Body", body)
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    panel = G._active_panel
    check("r14_binder_panel_in_first_body",
          panel is not None and panel.body is body)
    panel._try_profile_pick(sk_other, "")
    wait(0.6)
    offer_rows = entries(panel, "binder-offer", "active")
    check("r14_binder_offer_row",
          len(offer_rows) == 1
          and "belongs to another Body" in offer_rows[0]["note"]
          and panel.binder_section.isVisible(),
          "rows=%r" % (offer_rows,))
    row_button(panel, offer_rows[0], "Decline")
    check("r14_binder_offer_decline_dismisses",
          panel._cross_body is None
          and not panel.binder_section.isVisible()
          and panel.assumption_suppressed("binder-offer"))
    panel._try_profile_pick(sk_other, "")
    wait(0.6)
    check("r14_binder_offer_suppressed_within_panel",
          panel._cross_body is None
          and not panel.binder_section.isVisible()
          and "offers are off" in panel.status_label.text(),
          "status=%r" % panel.status_label.text())
    allow_again(panel, "binder-offer")
    panel._try_profile_pick(sk_other, "")
    wait(0.6)
    check("r14_binder_offer_allow_again",
          panel._cross_body is not None
          and panel.binder_section.isVisible())
    QTest.mouseClick(panel.binder_use_btn, QtCore.Qt.LeftButton)
    wait(0.8)
    link_rows = entries(panel, "binder-link", "active")
    check("r14_binder_link_row",
          len(link_rows) == 1
          and "Linked sketch" in link_rows[0]["note"]
          and panel._binder is not None
          and panel.sketch is sk_other,
          "rows=%r" % (link_rows,))
    row_button(panel, link_rows[0], "Undo")
    check("r14_binder_link_undo_clears",
          panel.sketch is None and panel._binder is None)
    close_panel()

    # -- symmetric copies (Pattern) -------------------------------------
    doc = fresh_doc("R14Symmetric")
    body = doc.addObject("PartDesign::Body", "Body")
    pad = make_block(doc, body, 40, 100, 10)
    sk_pocket = make_sketch(doc, body, "PocketSketch")
    rect(sk_pocket, 21, 49, 23, 51)
    pocket = doc.addObject("PartDesign::Pocket", "Pocket")
    body.addObject(pocket)
    pocket.Profile = sk_pocket
    pocket.Length = 10.0
    body.Tip = pocket
    doc.recompute()
    wait(0.4)
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Pattern")
    wait(1.2)
    panel = G._active_panel
    check("r14_pattern_panel_open", panel is not None)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(pocket)
    poll(lambda: getattr(panel, "_original", None) is pocket,
         timeout=5.0)
    set_combo(panel.direction_combo, "Sketch V axis")
    panel.occurrences_spin.setValue(3)
    panel.size_spin.setValue(10.0)
    wait(0.6)
    click_check(panel.symmetric_check)
    sym_rows = entries(panel, "symmetric-pattern", "active")
    check("r14_symmetric_row",
          panel._symmetric and len(sym_rows) == 1
          and "mirrored about the original" in sym_rows[0]["note"],
          "rows=%r" % (sym_rows,))
    row_button(panel, sym_rows[0], "Decline")
    check("r14_symmetric_decline_turns_off",
          not panel._symmetric
          and not panel.symmetric_check.isChecked()
          and panel.assumption_suppressed("symmetric-pattern"))
    click_check(panel.symmetric_check)
    check("r14_symmetric_suppressed_within_panel",
          not panel._symmetric
          and not panel.symmetric_check.isChecked())
    allow_again(panel, "symmetric-pattern")
    click_check(panel.symmetric_check)
    poll(lambda: panel._symmetric, timeout=5.0)
    check("r14_symmetric_allow_again",
          panel._symmetric and panel.symmetric_check.isChecked(),
          "sym=%r checked=%r suppressed=%r enabled=%r "
          "visible=%r status=%r note=%r"
          % (panel._symmetric, panel.symmetric_check.isChecked(),
             panel.assumption_suppressed("symmetric-pattern"),
             panel.symmetric_check.isEnabled(),
             panel.symmetric_check.isVisible(),
             panel.status_label.text()[:120],
             getattr(panel, "_f11_note", None)))
    close_panel()

    # -- happy-path report-view silence ---------------------------------
    bad = report_bad_lines()
    check("r14_report_view_clean", not bad, "bad=%r" % (bad[:4],))
except Exception as exc:
    import traceback
    traceback.print_exc()
    check("r14_gate_exception", False, repr(exc))
_rec.end_gate("gate_r14")
_rec.finish()
