# verify_r16_gui.py -- R-16 one parameter engine.
# Equivalence across the three surfaces (sketch dimensions,
# feature-panel fields, assembly drive/limit binding): same
# expressions, same refusals, same rename/delete semantics;
# newly-invalid diff (pre-existing Invalid does not block),
# restore-on-refuse (old binding/value back, restore failure
# stated), VarSet fallback under its actual name, and panel
# snapshot-restore failures surfaced in the status line.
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
    "r16_gui", "VERIFY_R16_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r16_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_r16")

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
    import ModernDisplayAssembly as Asm
    import ModernDisplayGuided as G
    import ModernDisplayParameters as P
    import ModernDisplaySketch as S

    def fresh_doc(name):
        for doc_name in list(App.listDocuments()):
            App.closeDocument(doc_name)
        Gui.updateGui()
        doc = App.newDocument(name)
        Gui.setActiveDocument(doc.Name)
        return doc

    def dim_sketch(doc, name="Sketch"):
        sk = doc.addObject("Sketcher::SketchObject", name)
        sk.addGeometry(Part.LineSegment(
            App.Vector(0, 0, 0), App.Vector(50, 0, 0)), False)
        idx = sk.addConstraint(
            Sketcher.Constraint("Distance", 0, 50.0))
        doc.recompute()
        return sk, idx

    def raises(fn, needle=None):
        try:
            fn()
        except Exception as exc:
            return needle is None or needle in str(exc)
        return False

    # -- A: one engine, no diverged copies -------------------------
    check("r16_one_engine_identity",
          S.add_parameter is P.add_parameter
          and S.normalize_expression is P.normalize_expression
          and S.bind_dimension_to_expression.__module__
          == "ModernDisplaySketchCore"
          and G._feature_path_value is P.property_path_value
          and Asm._Parameters is P
          and G._Parameters is P
          and S._Parameters is P)
    check("r16_no_diverged_copies",
          not hasattr(S, "_expression_float_value")
          and not hasattr(S, "_check_expression_result_unit")
          and not hasattr(G, "_feature_expression_value")
          and not hasattr(G, "_sketch_parameter_functions"))
    with open(P.__file__, encoding="utf-8") as fh:
        leaf_src = fh.read()
    check("r16_leaf_layering",
          "import FreeCADGui" not in leaf_src
          and "ModernDisplay" not in leaf_src.split('"""', 2)[-1]
          .replace("ModernDisplay:", ""))

    # -- B: sketch dimension vs feature field equivalence ----------
    doc = fresh_doc("R16Equiv")
    P.add_parameter(doc, "width", 50, "mm")
    P.add_parameter(doc, "ang", 30, "deg")
    P.add_parameter(doc, "num", 3, "")
    sk, idx = dim_sketch(doc)
    box = doc.addObject("Part::Box", "Box")
    doc.recompute()
    check("r16_bind_both_surfaces",
          S.bind_dimension_to_expression(sk, idx, "=width * 2")
          == 100.0
          and G.bind_feature_to_expression(
              box, "Length", "=width * 2", "mm") == 100.0
          and sk.Constraints[idx].Value == 100.0
          and float(box.Length) == 100.0)
    P.set_parameter_value(doc, "width", 60)
    check("r16_rebuild_both_surfaces",
          sk.Constraints[idx].Value == 120.0
          and float(box.Length) == 120.0)
    check("r16_bad_expression_both_refuse",
          raises(lambda: S.bind_dimension_to_expression(
              sk, idx, "=nosuch * 2"), "nosuch")
          and raises(lambda: G.bind_feature_to_expression(
              box, "Length", "=nosuch * 2", "mm"), "nosuch")
          and S.dimension_expression(sk, idx)
          == "Parameters.width * 2"
          and G.feature_expression(box, "Length")
          == "Parameters.width * 2")
    check("r16_unit_mismatch_all_refuse",
          raises(lambda: S.bind_dimension_to_expression(
              sk, idx, "=ang"))
          and raises(lambda: G.bind_feature_to_expression(
              box, "Length", "=ang", "mm"))
          and raises(lambda: G.bind_feature_to_expression(
              box, "Length", "=width", "count"))
          and raises(lambda: P.set_parameter_expression(
              doc, "num", "=width"))
          and raises(lambda: P.add_parameter(
              doc, "badunit", 0, "mm", expression="=ang")))
    check("r16_bool_nan_count_refuse",
          raises(lambda: G.bind_feature_to_expression(
              box, "Length", "=width > 10 mm", "mm"), "yes/no")
          and raises(lambda: G.bind_feature_to_expression(
              box, "Length", "=width / 0", "mm"))
          and raises(lambda: G.bind_feature_to_expression(
              box, "Length", "=num / 2", "count"), "whole")
          and raises(lambda: P.set_parameter_value(
              doc, "width", float("inf"))))
    check("r16_restore_on_refuse_both",
          raises(lambda: S.bind_dimension_to_expression(
              sk, idx, "=width - 1000 mm"), "restored")
          and S.dimension_expression(sk, idx)
          == "Parameters.width * 2"
          and sk.Constraints[idx].Value == 120.0
          and "Invalid" not in sk.State
          and raises(lambda: G.bind_feature_to_expression(
              box, "Length", "=width - 1000 mm", "mm"), "restored")
          and G.feature_expression(box, "Length")
          == "Parameters.width * 2"
          and float(box.Length) == 120.0)

    # Pre-existing Invalid blocks nothing unrelated; newly
    # invalid still refuses and restores.
    bad = doc.addObject("Part::Box", "Bad")
    bad.Length = -5
    doc.recompute()
    check("r16_preexisting_invalid_no_block",
          "Bad" in P.invalid_object_names(doc)
          and P.set_parameter_value(doc, "width", 55) == 55.0
          and S.bind_dimension_to_expression(sk, idx, "=width")
          == 55.0
          and G.bind_feature_to_expression(
              box, "Length", "=width", "mm") == 55.0
          and P.add_parameter(doc, "extra", 5, "mm")["value"]
          == 5.0)
    S.bind_dimension_to_expression(sk, idx, "=100 mm - width")
    check("r16_newly_invalid_refuses_restores",
          raises(lambda: P.set_parameter_value(doc, "width", 120),
                 "Sketch")
          and [p for p in P.list_parameters(doc)
               if p["name"] == "width"][0]["value"] == 55.0
          and sk.Constraints[idx].Value == 45.0)
    check("r16_unbind_both_keeps_value",
          S.unbind_dimension(sk, idx) == 45.0
          and S.dimension_expression(sk, idx) is None
          and G.unbind_feature(box, "Length") == 55.0
          and G.feature_expression(box, "Length") is None
          and float(box.Length) == 55.0)

    # -- C: rename / delete semantics, every reference form -------
    P.add_parameter(doc, "double", 0, "mm",
                    expression="=width * 2")
    S.bind_dimension_to_expression(sk, idx, "=width")
    G.bind_feature_to_expression(box, "Length", "=width", "mm")
    labelbox = doc.addObject("Part::Box", "LabelBox")
    labelbox.setExpression("Length", "<<Parameters>>.width")
    doc.recompute()
    refs = P.find_parameter_references(doc, "width")
    check("r16_references_all_forms",
          ("Sketch", "Constraints[0]") in refs
          and ("Box", "Length") in refs
          and ("LabelBox", "Length") in refs
          and ("Parameters", "double") in refs,
          "refs=%r" % (refs,))
    check("r16_delete_referenced_refused",
          raises(lambda: P.delete_parameter(doc, "width"),
                 "used by"))
    P.rename_parameter(doc, "width", "w2")
    doc.recompute()
    check("r16_rename_rewrites_all",
          S.dimension_expression(sk, idx) == "Parameters.w2"
          and G.feature_expression(box, "Length")
          == "Parameters.w2"
          and labelbox.ExpressionEngine[0][1]
          == "<<Parameters>>.w2"
          and [p for p in P.list_parameters(doc)
               if p["name"] == "double"][0]["value"] == 110.0
          and P.display_expression("Parameters.w2 * 2", doc)
          == "w2 * 2")
    doc2 = fresh_doc("R16Sibling")
    P.add_parameter(doc2, "width", 50, "mm")
    P.add_parameter(doc2, "double", 0, "mm",
                    expression="=width * 2")
    check("r16_delete_sibling_only_refused",
          raises(lambda: P.delete_parameter(doc2, "width"),
                 "double")
          and P.delete_parameter(doc2, "double") is True
          and P.delete_parameter(doc2, "width") is True)

    # -- D: VarSet fallback under its actual name ------------------
    doc3 = fresh_doc("R16Fallback")
    vs = doc3.addObject("App::VarSet", "MyParams")
    vs.Label = "My Params"
    vs.addProperty("App::PropertyLength", "width",
                   "Parameters", "")
    vs.width = 42
    doc3.recompute()
    sk3, idx3 = dim_sketch(doc3)
    box3 = doc3.addObject("Part::Box", "Box")
    doc3.recompute()
    check("r16_fallback_normalize_bind",
          P.normalize_expression("=width * 2", doc3)
          == "MyParams.width * 2"
          and S.bind_dimension_to_expression(sk3, idx3, "=width")
          == 42.0
          and G.bind_feature_to_expression(
              box3, "Length", "=width * 2", "mm") == 84.0
          and P.add_parameter(
              doc3, "double", 0, "mm",
              expression="=width * 2")["value"] == 84.0
          and P.display_expression("MyParams.width * 2", doc3)
          == "width * 2")
    P.set_parameter_value(doc3, "width", 10)
    doc3.recompute()
    check("r16_fallback_rebuild_delete_refused",
          sk3.Constraints[idx3].Value == 10.0
          and float(box3.Length) == 20.0
          and raises(lambda: P.delete_parameter(doc3, "width")))

    # -- E: assembly dotted offset path + restore reporting -------
    doc4 = fresh_doc("R16Offset")
    P.add_parameter(doc4, "off", 7, "mm")
    box4 = doc4.addObject("Part::Box", "Box")
    box4.addProperty("App::PropertyPlacement", "Offset2",
                     "Test", "")
    box4.Offset2 = App.Placement(
        App.Vector(1, 2, 3), App.Rotation(App.Vector(0, 0, 1), 30))
    doc4.recompute()
    bound = P.bind_to_expression(
        box4, "Offset2.Base.z", "=off", "mm",
        read_value=lambda: P.property_path_value(
            box4, "Offset2.Base.z"),
        write_value=lambda v: P.set_property_path_value(
            box4, "Offset2.Base.z", v),
        subject="offset")
    doc4.recompute()
    check("r16_offset_dotted_bind",
          bound == 7.0 and abs(box4.Offset2.Base.z - 7) < 1e-9
          and abs(box4.Offset2.Base.x - 1) < 1e-9)
    check("r16_offset_dotted_unbind_keeps",
          P.unbind(
              box4, "Offset2.Base.z",
              read_value=lambda: P.property_path_value(
                  box4, "Offset2.Base.z"),
              write_value=lambda v: P.set_property_path_value(
                  box4, "Offset2.Base.z", v)) == 7.0
          and abs(box4.Offset2.Base.z - 7) < 1e-9
          and P.bound_expression(box4, "Offset2.Base.z") is None)
    check("r16_restore_placements_reports",
          Asm.restore_placements(
              doc4, {"Nope": App.Placement()}) == ["Nope"])

    # Restore / unbind failures are stated, never claimed away.
    doc5 = fresh_doc("R16RestoreFail")
    P.add_parameter(doc5, "width", 50, "mm")
    box5 = doc5.addObject("Part::Box", "Box")
    doc5.recompute()
    G.bind_feature_to_expression(box5, "Length", "=width", "mm")

    class Wrap(object):
        def __init__(self, obj):
            self._o = obj
            self.Document = obj.Document
            self.Name = obj.Name

        @property
        def State(self):
            return self._o.State

        @property
        def ExpressionEngine(self):
            return self._o.ExpressionEngine

        def evalExpression(self, expr):
            return self._o.evalExpression(expr)

        def setExpression(self, path, expr):
            if expr == "Parameters.width":
                raise RuntimeError("restore boom")
            return self._o.setExpression(path, expr)

    check("r16_restore_failure_stated",
          raises(lambda: P.bind_to_expression(
              Wrap(box5), "Length", "=width - 1000 mm", "mm",
              read_value=lambda: 50.0,
              write_value=lambda v: None, subject="Length"),
              "restore failed"))

    class WrapClear(Wrap):
        def setExpression(self, path, expr):
            raise RuntimeError("clear boom")

    check("r16_unbind_failure_stated",
          raises(lambda: P.unbind(
              WrapClear(box5), "Length",
              read_value=lambda: 50.0,
              write_value=lambda v: None, subject="Length"),
              "still bound"))

    # -- F: guided panel binding + restore failure in status ------
    doc6 = fresh_doc("R16Panel")
    body = doc6.addObject("PartDesign::Body", "Body")
    sk6 = doc6.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk6)
    ids = []
    for a, b in (((0, 0), (10, 0)), ((10, 0), (10, 10)),
                 ((10, 10), (0, 10)), ((0, 10), (0, 0))):
        ids.append(sk6.addGeometry(Part.LineSegment(
            App.Vector(a[0], a[1], 0),
            App.Vector(b[0], b[1], 0)), False))
    for i in range(4):
        sk6.addConstraint(Sketcher.Constraint(
            "Coincident", ids[i], 2, ids[(i + 1) % 4], 1))
    pad = doc6.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk6
    pad.Length = 5
    body.Tip = pad
    P.add_parameter(doc6, "depth", 8, "mm")
    doc6.recompute()
    wait(0.4)
    report_reset()
    Gui.Selection.clearSelection()
    opened = G.open_guided_edit(pad)
    wait(1.2)
    panel = G._active_panel
    check("r16_panel_open", opened and panel is not None)
    if panel is not None:
        ok, hint = panel._bind_field("length", "=depth")
        wait(0.4)
        check("r16_panel_bind_field",
              ok and "depth" in hint
              and G.feature_expression(panel.feature, "Length")
              == "Parameters.depth",
              "ok=%r hint=%r" % (ok, hint))
        ok, reason = panel._bind_field("length", "=nosuch")
        wait(0.4)
        check("r16_panel_bind_refused_keeps_binding",
              not ok and "nosuch" in reason
              and G.feature_expression(panel.feature, "Length")
              == "Parameters.depth",
              "reason=%r" % (reason,))
        # Corrupt three snapshot fields; the rest still restore
        # and the failures reach the status line.
        params = panel._snapshot_params()
        good = dict(params)
        params["type"] = "NoSuchType"
        params["length"] = "bogus"
        params["uptoface"] = ["GoneObject", "Face1"]
        params["length2"] = 33.0
        failures = panel._restore_params(params)
        panel._refresh_status()
        wait(0.3)
        check("r16_restore_failures_collected",
              len(failures) == 3
              and any("type" in f for f in failures)
              and any("length" in f for f in failures)
              and any("uptoface" in f for f in failures)
              and abs(panel.length2_spin.value() - 33.0) < 1e-9,
              "failures=%r" % (failures,))
        check("r16_restore_failure_in_status",
              "could not be restored" in panel.status_label.text()
              and "check the values" in panel.status_label.text(),
              "status=%r" % panel.status_label.text())
        failures = panel._restore_params(good)
        panel._refresh_status()
        wait(0.3)
        check("r16_restore_clean_clears_warning",
              failures == []
              and "could not be restored"
              not in panel.status_label.text(),
              "status=%r" % panel.status_label.text())
        Gui.Control.closeDialog()
        wait(0.8)
        check("r16_panel_close_clean",
              not G.guided_panel_open())
    check("r16_report_view_clean_happy_path",
          report_bad_lines() == [],
          "bad=%r" % (report_bad_lines(),))
except Exception as exc:
    import traceback
    traceback.print_exc()
    check("r16_gate_exception", False, repr(exc))
_rec.end_gate("gate_r16")
_rec.finish()
