# verify_r19_gui.py -- R-19 panel option parity.
# Pick filter on every guided pick panel (All = off), Pocket
# Direction row (One side / Symmetric / Two sides analytic
# volumes), Along-path pattern mode, several originals for
# Pattern/Mirror, and Mirror suppression.  Picks go through the
# panels' own pick handlers; geometry is checked against the
# analytic volume, not widget existence.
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
    "r19_gui", "VERIFY_R19_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r19_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_r19")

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
    import ModernDisplayGuided as G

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

    def make_sketch(doc, body, name, box=None, z=0.0):
        sk = doc.addObject("Sketcher::SketchObject", name)
        body.addObject(sk)
        if box is not None:
            rect(sk, *box)
        if z:
            sk.Placement = App.Placement(
                App.Vector(0, 0, z), App.Rotation())
        return sk

    def make_block(doc, body, w=20, h=20, z=10):
        sk = make_sketch(doc, body, "BlockSketch", (0, 0, w, h))
        pad = doc.addObject("PartDesign::Pad", "Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Length = float(z)
        body.Tip = pad
        doc.recompute()
        wait(0.4)
        return pad

    def open_panel(command):
        Gui.Selection.clearSelection()
        Gui.runCommand(command)
        wait(1.0)
        return G._active_panel

    def close_panel():
        Gui.Control.closeDialog()
        wait(0.8)
        poll(lambda: G._active_panel is None, timeout=5.0)

    def set_combo(combo, text):
        idx = combo.findText(text)
        if idx >= 0:
            combo.setCurrentIndex(idx)
            wait(0.6)
        return idx >= 0

    def vol(obj):
        # Under full-gate load a recompute can still be settling;
        # force one and poll for a valid shape before reading.
        for _attempt in range(20):
            try:
                obj.Document.recompute()
                shape = obj.Shape
                if shape is not None and shape.isValid():
                    return float(shape.Volume)
            except Exception:
                pass
            wait(0.5)
        return float(obj.Shape.Volume)

    def near(a, b):
        return abs(a - b) < 1e-6 * max(1.0, abs(b))

    report_reset()

    # -- pick filter audit: every guided pick panel -----------------
    doc = fresh_doc("R19Filter")
    body = doc.addObject("PartDesign::Body", "Body")
    pad = make_block(doc, body)
    expected = {
        "Modern_Extrude": {"all", "sketch", "face", "edge",
                           "vertex"},
        "Modern_Revolve": {"all", "sketch", "face", "edge",
                           "vertex"},
        "Modern_Pocket": {"all", "sketch", "face", "edge",
                          "vertex"},
        "Modern_Hole": {"all", "sketch", "face", "edge",
                        "vertex"},
        "Modern_Fillet": {"all", "face", "edge"},
        "Modern_Chamfer": {"all", "face", "edge"},
        "Modern_Shell": {"all", "face"},
        "Modern_Pattern": {"all", "feature", "face", "edge",
                           "axis"},
        "Modern_Mirror": {"all", "feature", "face", "plane"},
        "Modern_Loft": {"all", "sketch"},
        "Modern_Sweep": {"all", "sketch", "edge"},
        "Modern_OffsetPlane": {"all", "face", "edge", "sketch"},
        "Modern_SplitBody": {"all", "feature", "face", "plane",
                             "sketch"},
    }
    for command in sorted(expected):
        panel = open_panel(command)
        keys = set(getattr(panel, "_filter_buttons", {}) or {})
        check("r19_filter_row_%s" % command[7:].lower(),
              panel is not None and keys == expected[command]
              and panel._pick_filter is None
              and panel._filter_buttons["all"].isChecked(),
              "keys=%r" % (sorted(keys),))
        close_panel()

    # Filter enforcement: Fillet Faces refuses an edge, All allows.
    panel = open_panel("Modern_Fillet")
    edge = "Edge1"
    panel._filter_buttons["face"].click()
    wait(0.5)
    panel._on_canvas_pick(pad, edge)
    check("r19_filter_fillet_faces_refuses_edge",
          not panel._edges
          and "Pick filter is set to Faces"
          in panel.status_label.text(),
          "edges=%r status=%r" % (panel._edges,
                                  panel.status_label.text()))
    panel._filter_buttons["all"].click()
    wait(0.5)
    panel._on_canvas_pick(pad, edge)
    check("r19_filter_all_restores_prior",
          panel._pick_filter is None and len(panel._edges) >= 1,
          "edges=%r" % (panel._edges,))
    close_panel()

    # Shell Faces refuses an edge pick in plain words.
    panel = open_panel("Modern_Shell")
    panel._filter_buttons["face"].click()
    wait(0.5)
    panel._on_canvas_pick(pad, edge)
    check("r19_filter_shell_faces_refuses_edge",
          "Pick filter is set to Faces"
          in panel.status_label.text(),
          "status=%r" % panel.status_label.text())
    close_panel()

    # -- Pocket Direction -------------------------------------------
    # Block 20x20x10 = 4000; profile 10x10 at z=5.
    doc = fresh_doc("R19Pocket")
    body = doc.addObject("PartDesign::Body", "Body")
    pad = make_block(doc, body)
    sk = make_sketch(doc, body, "PocketSketch", (5, 5, 15, 15),
                     z=5.0)
    doc.recompute()
    wait(0.4)
    panel = open_panel("Modern_Pocket")
    panel._on_canvas_pick(sk, "")
    wait(0.6)
    panel.depth_spin.setValue(3.0)
    panel.depth2_spin.setValue(2.0)
    wait(0.4)
    check("r19_pocket_one_side_volume",
          panel.direction_combo.currentText() == "One side"
          and near(vol(panel.feature), 3700.0),
          "vol=%r" % vol(panel.feature))
    set_combo(panel.direction_combo, "Two sides")
    check("r19_pocket_two_sides_volume",
          near(vol(panel.feature), 3500.0)
          and str(panel.feature.SideType) == "Two sides"
          and near(float(panel.feature.Length2), 2.0)
          and panel.depth2_spin.isEnabled(),
          "vol=%r side=%r" % (vol(panel.feature),
                              panel.feature.SideType))
    check("r19_pocket_two_sides_status",
          "cuts 3.0 mm above and 2.0 mm below"
          in panel.direction_label.text(),
          "label=%r" % panel.direction_label.text())
    panel.depth_spin.setValue(4.0)
    set_combo(panel.direction_combo, "Symmetric")
    check("r19_pocket_symmetric_volume",
          near(vol(panel.feature), 3600.0)
          and panel.midplane_check.isChecked()
          and "2.0 mm each side" in panel.direction_label.text(),
          "vol=%r label=%r" % (vol(panel.feature),
                               panel.direction_label.text()))
    set_combo(panel.direction_combo, "Two sides")
    set_combo(panel.type_combo, "Through all")
    check("r19_pocket_through_all_two_sides_volume",
          near(vol(panel.feature), 3300.0),
          "vol=%r" % vol(panel.feature))
    set_combo(panel.type_combo, "Dimension")
    panel.depth_spin.setValue(3.0)
    wait(0.5)
    pocket = panel.feature
    check("r19_pocket_accept", bool(panel.accept()))
    wait(0.8)
    close_panel()
    check("r19_pocket_edit_reopens",
          G.open_guided_edit(doc.getObject(pocket.Name)),
          "fallback=%r snapshot=%r active=%r" % (
              G.LAST_GUIDED_EDIT_FALLBACK,
              G.edit_snapshot_for_feature(pocket),
              G._active_panel))
    wait(1.0)
    panel = G._active_panel
    check("r19_pocket_edit_values",
          panel is not None
          and panel.direction_combo.currentText() == "Two sides"
          and near(panel.depth_spin.value(), 3.0)
          and near(panel.depth2_spin.value(), 2.0)
          and near(vol(panel.feature), 3500.0),
          "dir=%r d=%r d2=%r vol=%r" % (
              panel.direction_combo.currentText(),
              panel.depth_spin.value(), panel.depth2_spin.value(),
              vol(panel.feature)))
    panel.depth2_spin.setValue(4.0)
    wait(0.5)
    close_panel()  # cancel: exact restore
    doc.recompute()
    wait(0.4)
    check("r19_pocket_cancel_exact",
          near(float(pocket.Length2), 2.0)
          and near(vol(pocket), 3500.0),
          "l2=%r vol=%r" % (float(pocket.Length2), vol(pocket)))

    # -- several originals + path + mirror suppression --------------
    # Base 40x20x10=8000, pocket 4x4x5 (-80), boss 4x4x2.5 (+40).
    def make_features(name):
        doc = fresh_doc(name)
        body = doc.addObject("PartDesign::Body", "Body")
        pad = make_block(doc, body, w=40, h=20, z=10)
        psk = make_sketch(doc, body, "PocketSketch", (2, 2, 6, 6),
                          z=10.0)
        pk = doc.addObject("PartDesign::Pocket", "Pocket")
        body.addObject(pk)
        pk.Profile = psk
        pk.Length = 5.0
        pk.Reversed = False
        bsk = make_sketch(doc, body, "BossSketch",
                          (10, 2, 14, 6), z=10.0)
        boss = doc.addObject("PartDesign::Pad", "Boss")
        body.addObject(boss)
        boss.Profile = bsk
        boss.Length = 2.5
        body.Tip = boss
        doc.recompute()
        wait(0.4)
        return doc, body, pad, pk, boss

    doc, body, pad, pk, boss = make_features("R19Pattern")
    check("r19_pattern_setup_volume", near(vol(boss), 7960.0),
          "vol=%r" % vol(boss))
    panel = open_panel("Modern_Pattern")
    panel.multi_check.setChecked(True)
    wait(0.4)
    panel._on_canvas_pick(pk, "")
    wait(0.4)
    panel._on_canvas_pick(boss, "")
    wait(0.4)
    check("r19_pattern_multi_picked",
          [o.Name for o in panel._originals_list()]
          == [pk.Name, boss.Name]
          and "2 features" in panel.feature_btn.text(),
          "originals=%r btn=%r" % (
              [o.Name for o in panel._originals_list()],
              panel.feature_btn.text()))
    # Direction: X axis from the standard list.
    x_axis = [f for f in body.Origin.OriginFeatures
              if f.Label.startswith("X-")][0]
    panel._set_pick_row("direction")
    panel._on_canvas_pick(x_axis, "")
    wait(0.4)
    panel.occurrences_spin.setValue(2)
    panel.size_spin.setValue(20.0)
    wait(0.6)
    # Copy at +20: pocket -80, boss +40 -> 7960-40 = 7920.
    check("r19_pattern_multi_volume",
          near(vol(panel.feature), 7920.0)
          and [o.Name for o in panel.feature.Originals]
          == [pk.Name, boss.Name],
          "vol=%r originals=%r" % (
              vol(panel.feature),
              [o.Name for o in panel.feature.Originals]))
    pattern = panel.feature
    check("r19_pattern_multi_accept", bool(panel.accept()))
    wait(0.8)
    close_panel()
    check("r19_pattern_multi_edit_reopens",
          G.open_guided_edit(doc.getObject(pattern.Name)))
    wait(1.0)
    panel = G._active_panel
    check("r19_pattern_multi_edit_values",
          panel is not None and panel.multi_check.isChecked()
          and [o.Name for o in panel._originals_list()]
          == [pk.Name, boss.Name]
          and near(vol(panel.feature), 7920.0),
          "originals=%r vol=%r" % (
              [o.Name for o in panel._originals_list()],
              vol(panel.feature)))
    close_panel()

    # Along path: boss only, path x=12..32 at y=4, count 3 fixed.
    doc, body, pad, pk, boss = make_features("R19Path")
    path_sk = make_sketch(doc, body, "PathSketch", z=10.0)
    path_sk.addGeometry(Part.LineSegment(
        App.Vector(12, 4, 0), App.Vector(32, 4, 0)), False)
    doc.recompute()
    wait(0.4)
    panel = open_panel("Modern_Pattern")
    check("r19_path_opens_empty_waits",
          panel._original is None
          and panel.mode_combo.findText("Along path") >= 0)
    panel._on_canvas_pick(boss, "")
    wait(0.4)
    set_combo(panel.mode_combo, "Along path")
    check("r19_path_mode_feature",
          panel.feature.TypeId == "PartDesign::PathPattern"
          and panel._mode == "path"
          and panel.direction_label_widget.text() == "Path:",
          "type=%r" % panel.feature.TypeId)
    panel._set_pick_row("direction")
    panel._on_canvas_pick(path_sk, "Edge1")
    wait(0.4)
    panel.occurrences_spin.setValue(3)
    wait(0.6)
    # Copies shift 0/+10/+20: two extra bosses (+40 each).
    check("r19_path_fixed_count_volume",
          near(vol(panel.feature), 8040.0)
          and panel.feature.Count == 3
          and bool(panel.feature.RelativeToFirst),
          "vol=%r count=%r" % (vol(panel.feature),
                               panel.feature.Count))
    set_combo(panel.type_combo, "Fixed spacing")
    panel.size_spin.setValue(10.0)
    wait(0.6)
    check("r19_path_fixed_spacing_volume",
          near(vol(panel.feature), 8040.0)
          and str(panel.feature.SpacingMode) == "Fixed spacing",
          "vol=%r mode=%r" % (vol(panel.feature),
                              panel.feature.SpacingMode))
    path_feature = panel.feature
    check("r19_path_accept", bool(panel.accept()))
    wait(0.8)
    close_panel()
    check("r19_path_edit_reopens",
          G.open_guided_edit(doc.getObject(path_feature.Name)))
    wait(1.0)
    panel = G._active_panel
    check("r19_path_edit_values",
          panel is not None and panel._mode == "path"
          and panel.mode_combo.currentText() == "Along path"
          and panel.type_combo.currentText() == "Fixed spacing"
          and near(vol(panel.feature), 8040.0),
          "mode=%r type=%r vol=%r" % (
              panel._mode, panel.type_combo.currentText(),
              vol(panel.feature)))
    close_panel()

    # Mirror several + suppression.
    doc, body, pad, pk, boss = make_features("R19Mirror")
    panel = open_panel("Modern_Mirror")
    panel.multi_check.setChecked(True)
    wait(0.4)
    panel._on_canvas_pick(pk, "")
    wait(0.4)
    panel._on_canvas_pick(boss, "")
    wait(0.4)
    yz = [f for f in body.Origin.OriginFeatures
          if f.Label.startswith("YZ")][0]
    panel._set_pick_row("plane")
    panel._on_canvas_pick(yz, "")
    wait(0.6)
    # Mirrored pocket copy lands outside (-x), boss copy +40.
    check("r19_mirror_multi_volume",
          near(vol(panel.feature), 8000.0)
          and [o.Name for o in panel.feature.Originals]
          == [pk.Name, boss.Name],
          "vol=%r" % vol(panel.feature))
    panel.suppression_check.setChecked(True)
    wait(0.4)
    panel._suppression_boxes[1].setChecked(False)
    wait(0.6)
    check("r19_mirror_suppress_copy_volume",
          near(vol(panel.feature), 7960.0)
          and list(panel.feature.SuppressedIndices) == [1],
          "vol=%r supp=%r" % (
              vol(panel.feature),
              list(panel.feature.SuppressedIndices)))
    panel._suppression_boxes[1].setChecked(True)
    panel._suppression_boxes[0].setChecked(False)
    wait(0.6)
    # Originals suppressed: pocket back (+80), boss gone (-40),
    # copies remain (+40) -> 7960+80 = 8040.
    check("r19_mirror_suppress_original_volume",
          near(vol(panel.feature), 8040.0)
          and list(panel.feature.SuppressedIndices) == [0],
          "vol=%r supp=%r" % (
              vol(panel.feature),
              list(panel.feature.SuppressedIndices)))
    panel._suppression_boxes[1].setChecked(False)
    wait(0.6)
    check("r19_mirror_suppress_both_greyed",
          panel._all_suppressed()
          and not panel._is_valid()
          and "Both instances are suppressed"
          in panel.status_label.text(),
          "status=%r" % panel.status_label.text())
    panel._suppression_boxes[0].setChecked(True)
    panel._suppression_boxes[1].setChecked(True)
    wait(0.6)
    mirror = panel.feature
    check("r19_mirror_accept", bool(panel.accept()))
    wait(0.8)
    close_panel()
    check("r19_mirror_edit_reopens",
          G.open_guided_edit(doc.getObject(mirror.Name)))
    wait(1.0)
    panel = G._active_panel
    check("r19_mirror_edit_values",
          panel is not None and panel.multi_check.isChecked()
          and [o.Name for o in panel._originals_list()]
          == [pk.Name, boss.Name]
          and near(vol(panel.feature), 8000.0),
          "originals=%r vol=%r" % (
              [o.Name for o in panel._originals_list()],
              vol(panel.feature)))
    close_panel()

    check("r19_report_view_silent", report_bad_lines() == [],
          "%r" % (report_bad_lines()[:5],))
except Exception as exc:  # noqa: BLE001 - gate must report
    import traceback
    traceback.print_exc()
    check("r19_gate_exception", False, repr(exc))

_rec.finish()
