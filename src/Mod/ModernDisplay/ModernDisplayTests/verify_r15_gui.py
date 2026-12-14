# verify_r15_gui.py -- R-15 transaction safety sweep.
# Macro replay atomic (failure rolls every action back, success is
# one undo, explicit Tip incl. Transformed), Form panel actions in
# one transaction each with fault-injected rollback, watcher /
# session / delete-guard keying by live document identity (close +
# reopen under the same name must not retarget), and mid-panel
# commit callers honouring a failed commit (fault injection).
import os as _os
import sys as _sys
import tempfile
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
    "r15_gui", "VERIFY_R15_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r15_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_r15")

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
    import ModernDisplayCmd as C
    import ModernDisplayForm as Form
    import ModernDisplayGuided as G
    import ModernDisplayMacros as M
    import ModernDisplaySketch as S
    import ModernDisplayTimeline as T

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

    def body_sketch(doc):
        body = doc.addObject("PartDesign::Body", "Body")
        sk = doc.addObject("Sketcher::SketchObject", "Sketch")
        body.addObject(sk)
        rect(sk, 0, 0, 10, 10)
        doc.recompute()
        wait(0.3)
        return body, sk

    def pad_action(name, length, base=None, profile="Sketch"):
        props = {"Profile": ("link", profile),
                 "Length": ("quantity", float(length), "mm")}
        if base:
            props["BaseFeature"] = ("link", base)
        return {"kind": "extrude", "type": "PartDesign::Pad",
                "name": name, "label": name, "body": "Body",
                "props": props,
                "prop_order": {"Profile": 1, "Length": 2,
                               "BaseFeature": 0},
                "expressions": [], "volume": None,
                "title": "Extrude %s mm" % length}

    def write_macro(source, name="Macro"):
        path = _os.path.join(tempfile.mkdtemp(), name + ".FCMacro")
        with open(path, "w") as fh:
            fh.write(source)
        return path

    def obj_names(doc):
        return [o.Name for o in doc.Objects]

    report_reset()

    # -- A: macro replay atomic + explicit Tip ---------------------
    doc = fresh_doc("R15Macro")
    body, sk = body_sketch(doc)
    src = M.render_macro("Two", [pad_action("Pad", 5),
                                 pad_action("Pad001", 3, "Pad")])
    check("r15_macro_script_one_transaction",
          src.count("openTransaction") == 1
          and "abortTransaction" in src
          and "_body.Tip = _pad" in src)
    undo0 = doc.UndoCount
    ok, out = M.replay_macro(write_macro(src, "Two"), doc)
    check("r15_macro_replay_ok_tip",
          ok and body.Tip is not None
          and body.Tip.Name == "Pad001", "out=%r" % out)
    check("r15_macro_replay_one_undo_step",
          doc.UndoCount - undo0 == 1,
          "delta=%r" % (doc.UndoCount - undo0))
    doc.undo()
    wait(0.3)
    check("r15_macro_one_undo_removes_all",
          doc.getObject("Pad") is None
          and doc.getObject("Pad001") is None
          and body.Tip is None)
    doc.redo()
    wait(0.3)
    check("r15_macro_redo_restores_tip",
          body.Tip is not None and body.Tip.Name == "Pad001")

    # Failure on action 3: actions 1-2 must not stay applied.
    doc = fresh_doc("R15MacroBad")
    body, sk = body_sketch(doc)
    bad = pad_action("PadBad", 2, "Pad001", profile="NoSuchSketch")
    src = M.render_macro("Bad", [pad_action("Pad", 5),
                                 pad_action("Pad001", 3, "Pad"), bad])
    before = obj_names(doc)
    undo0 = doc.UndoCount
    ok, out = M.replay_macro(write_macro(src, "Bad"), doc)
    check("r15_macro_failure_rolls_back",
          not ok and obj_names(doc) == before and body.Tip is None
          and doc.UndoCount == undo0, "out=%r" % out)
    check("r15_macro_failure_says_rolled_back",
          "rolled back" in out, "out=%r" % out)
    ok, out = M.replay_macro(
        write_macro(M.render_macro("Good", [pad_action("Pad", 5)]),
                    "Good"), doc)
    check("r15_macro_retry_no_name_collision",
          ok and body.Tip is not None and body.Tip.Name == "Pad",
          "out=%r" % out)

    # Pre-R-15 macro (commits as it goes) then fails: verify-remove.
    doc = fresh_doc("R15MacroOld")
    body, sk = body_sketch(doc)
    old_src = (
        "doc.openTransaction('x')\n"
        "p = doc.addObject('PartDesign::Pad', 'Pad')\n"
        "_b = doc.getObject('Body')\n"
        "_b.addObject(p)\n"
        "p.Profile = doc.getObject('Sketch')\n"
        "p.Length = 5\n"
        "doc.recompute()\n"
        "doc.commitTransaction()\n"
        "raise RuntimeError('boom')\n")
    before = obj_names(doc)
    ok, out = M.replay_macro(write_macro(old_src, "Old"), doc)
    check("r15_macro_old_style_verify_remove",
          not ok and obj_names(doc) == before and body.Tip is None,
          "objs=%r" % obj_names(doc))

    # Transformed replay advances the Tip explicitly.
    doc = fresh_doc("R15MacroPat")
    body, sk = body_sketch(doc)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 5
    body.Tip = pad
    doc.recompute()
    pat = {"kind": "pattern", "type": "PartDesign::LinearPattern",
           "name": "LinearPattern", "label": "LinearPattern",
           "body": "Body",
           "props": {"Originals": ("linklist", ["Pad"]),
                     "Direction": ("linksub", ["Sketch", ["H_Axis"]]),
                     "Length": ("quantity", 20.0, "mm"),
                     "Occurrences": ("number", 2),
                     "BaseFeature": ("link", "Pad")},
           "prop_order": {"Originals": 1, "Direction": 2,
                          "Length": 3, "Occurrences": 4,
                          "BaseFeature": 0},
           "expressions": [], "volume": None, "title": "Pattern x2"}
    ok, out = M.replay_macro(
        write_macro(M.render_macro("Pat", [pat]), "Pat"), doc)
    check("r15_macro_pattern_tip_explicit",
          ok and body.Tip is not None
          and body.Tip.Name == "LinearPattern", "out=%r" % out)

    # -- B: Form panel transactions --------------------------------
    doc = fresh_doc("R15Form")
    undo0 = doc.UndoCount
    box = Form.create_primitive(doc, "Box")
    check("r15_form_create_one_undo",
          box is not None and doc.UndoCount - undo0 == 1)
    undo0 = doc.UndoCount
    Form.subdivide_form(box)
    Form.subdivide_form(box)
    check("r15_form_subdivide_one_undo_each",
          doc.UndoCount - undo0 == 2)
    vol0 = Form.form_report(box)["volume"]
    undo0 = doc.UndoCount
    rep = Form.push_pull_form(box, 5.0, "Top (+Z)")
    check("r15_form_push_pull_one_undo",
          doc.UndoCount - undo0 == 1
          and rep["volume"] is not None
          and abs(rep["volume"] - vol0) > 1.0,
          "vol %r -> %r" % (vol0, rep["volume"]))
    doc.undo()
    wait(0.3)
    check("r15_form_one_undo_restores",
          abs(Form.form_report(box)["volume"] - vol0) < 1e-6)
    doc.redo()
    wait(0.3)
    undo0 = doc.UndoCount
    Form.convert_form(box)
    check("r15_form_convert_no_undo_step",
          doc.UndoCount == undo0)
    undo0 = doc.UndoCount
    try:
        Form.push_pull_form(box, 0.0)
        refused = False
    except Form.FormToolsError:
        refused = True
    check("r15_form_refusal_no_transaction",
          refused and doc.UndoCount == undo0)

    bad = report_bad_lines()
    check("r15_report_view_clean_happy_path", not bad,
          "bad=%r" % (bad[:4],))

    # Fault injection: subdivide fails after make_editable.
    import Forms
    doc = fresh_doc("R15FormFault")
    box = Form.create_primitive(doc, "Box")
    mode0, faces0 = box.CageMode, len(box.ControlFaces)
    undo0 = doc.UndoCount
    real_sub = Forms.subdivide_faces

    def boom_sub(obj, ids):
        raise RuntimeError("injected subdivide failure")

    Forms.subdivide_faces = boom_sub
    try:
        Form.subdivide_form(box)
        raised = False
    except RuntimeError:
        raised = True
    finally:
        Forms.subdivide_faces = real_sub
    check("r15_form_subdivide_failure_rolls_back",
          raised and box.CageMode == mode0
          and len(box.ControlFaces) == faces0
          and doc.UndoCount == undo0)
    # Fault injection: create fails after the object exists.
    real_create = Forms.create_box

    def boom_create(d):
        obj = real_create(d)
        raise RuntimeError("injected create failure")

    Forms.create_box = boom_create
    before = obj_names(doc)
    try:
        Form.create_primitive(doc, "Box")
        raised = False
    except RuntimeError:
        raised = True
    finally:
        Forms.create_box = real_create
    check("r15_form_create_failure_no_leak",
          raised and obj_names(doc) == before,
          "objs=%r" % obj_names(doc))

    # Form panel identity: same-named form in a new document is
    # not the remembered one.
    panel = Form.form_panel()
    panel._current_name = box.Name
    panel._current_doc = doc
    check("r15_form_panel_remembers_live_form",
          panel.current_form() is box)
    name = doc.Name
    box_name = box.Name
    App.closeDocument(name)
    doc2 = App.newDocument(name)
    Gui.setActiveDocument(doc2.Name)
    box2 = Form.create_primitive(doc2, "Box")
    check("r15_form_panel_not_retargeted_by_name",
          box2.Name == box_name
          and panel.current_form() is None)

    # -- C: watcher / snapshot identity -----------------------------
    doc = fresh_doc("R15Watch")
    body, sk = body_sketch(doc)
    snap = {"doc": doc.Name, "_doc_obj": doc, "sketch": sk.Name,
            "_sketch_obj": sk}
    check("r15_snapshot_live_doc_identity",
          G.snapshot_live_doc(snap) is doc)
    App.closeDocument(doc.Name)
    doc2 = App.newDocument("R15Watch")
    Gui.setActiveDocument(doc2.Name)
    body2, sk2 = body_sketch(doc2)
    check("r15_snapshot_stale_after_reopen",
          G.snapshot_live_doc(snap) is None)
    check("r15_flow_return_stale_noop",
          G.flow_return_for_sketch(snap) is False)
    check("r15_reopen_panel_stale_refused",
          G._reopen_guided_panel(
              {"panel": "extrude", "command": "Modern_Extrude",
               "doc": doc2.Name, "_doc_obj": doc,
               "body": "Body", "feature": "Pad"}) is False
          and not G.guided_panel_open())
    # Split-body return recorded in the closed document.
    G._SPLIT_BODY_RETURN = {"body": "Body", "planes_before": [],
                            "doc": doc2.Name, "_doc_obj": doc,
                            "_body_obj": body}
    G._reopen_split_body_after_offset_plane()
    wait(0.4)
    check("r15_split_return_stale_refused",
          G._SPLIT_BODY_PRESET is None
          and not G.guided_panel_open())

    # Timeline poll: dropped on close, fresh seed on reopen.
    doc = fresh_doc("R15Poll")
    body, sk = body_sketch(doc)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 5
    body.Tip = pad
    doc.recompute()
    T.seed_poll_snapshot(body)
    check("r15_poll_snapshot_seeded",
          id(body) in T._POLL_SNAPSHOTS
          and T.poll_correct(body) is None)
    App.closeDocument(doc.Name)
    check("r15_poll_snapshot_dropped_on_close",
          id(body) not in T._POLL_SNAPSHOTS)
    doc2 = App.newDocument("R15Poll")
    Gui.setActiveDocument(doc2.Name)
    body2, sk2 = body_sketch(doc2)
    check("r15_poll_reopen_fresh_seed",
          T.poll_correct(body2) is None)

    # Sketch session identity helpers + dimension manager.
    check("r15_sketch_session_identity",
          S.same_session(S.session_identity(sk2), sk2)
          and not S.same_session(S.session_identity(sk), sk2))
    mgr = S.dimension_manager()
    mgr._session_sketch = sk2.Name
    mgr._session_identity = S.session_identity(sk2)
    check("r15_dimension_session_live",
          mgr.session_sketch() is sk2)
    sk2_name = sk2.Name
    App.closeDocument(doc2.Name)
    doc3 = App.newDocument("R15Poll")
    Gui.setActiveDocument(doc3.Name)
    body3, sk3 = body_sketch(doc3)
    check("r15_dimension_session_not_retargeted",
          sk3.Name == sk2_name and mgr.session_sketch() is None)
    mgr._session_sketch = None
    mgr._session_identity = None

    # -- D: delete guard stale document -----------------------------
    doc = fresh_doc("R15Del")
    box = doc.addObject("Part::Box", "Box")
    doc.recompute()
    record = {"doc": doc,
              "deleted": {"Box": {"label": "Box",
                                  "type": "Part::Box",
                                  "body": None, "kind": None,
                                  "targets": [],
                                  "assembly": False}},
              "dependents": {}}
    C._DELETE_GUARD_RECORDS[id(doc)] = record
    App.closeDocument(doc.Name)
    doc2 = App.newDocument("R15Del")
    Gui.setActiveDocument(doc2.Name)
    box2 = doc2.addObject("Part::Box", "Box")
    doc2.recompute()
    undo0 = doc2.UndoCount
    C._delete_guard_handle_record(record)
    check("r15_delete_guard_stale_record_noop",
          doc2.getObject("Box") is not None
          and doc2.UndoCount == undo0
          and not C._doc_is_live(doc) and C._doc_is_live(doc2))
    # slotDeletedDocument pops only its own document's record.
    rec2 = {"doc": doc2, "deleted": {}, "dependents": {}}
    C._DELETE_GUARD_RECORDS[id(doc2)] = rec2
    obs = C._DeleteGuardObserver()
    obs.slotDeletedDocument(doc)
    check("r15_delete_guard_close_pops_own_only",
          C._DELETE_GUARD_RECORDS.get(id(doc2)) is rec2)
    obs.slotDeletedDocument(doc2)
    check("r15_delete_guard_close_pops_record",
          id(doc2) not in C._DELETE_GUARD_RECORDS)
    C._DELETE_GUARD_RECORDS.clear()
    # Dialog Remove on a closed document must not undo the new one.
    dlg = C._make_delete_warning_dialog(
        doc, [{"name": "Box", "label": "Box", "type": "Part::Box"}],
        [], [])
    dlg._on_remove()
    check("r15_delete_dialog_remove_stale_refused",
          "closed" in dlg._status.text()
          and doc2.UndoCount == undo0
          and doc2.getObject("Box") is not None,
          "status=%r" % dlg._status.text())
    dlg.close()

    # -- E: mid-panel commit callers honour failure -----------------
    doc = fresh_doc("R15Commit")
    body, sk = body_sketch(doc)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 5
    body.Tip = pad
    doc.recompute()
    wait(0.4)
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    panel = G._active_panel
    check("r15_extrude_panel_open", panel is not None)
    if panel is not None:
        real_commit = panel._commit_transaction

        def boom_commit():
            raise RuntimeError("injected commit failure")

        panel._commit_transaction = boom_commit
        before = obj_names(doc)
        panel._on_new_sketch()
        wait(0.4)
        check("r15_new_sketch_commit_failure_refused",
              "Cannot create a sketch" in panel.status_label.text()
              and obj_names(doc) == before
              and panel._txn_open,
              "status=%r" % panel.status_label.text())
        check("r15_edit_session_commit_failure_honest",
              panel._commit_edit_session() is False
              and panel._txn_open)
        panel._commit_transaction = real_commit
        Gui.Control.closeDialog()
        wait(0.8)
        check("r15_panel_close_after_failure_clean",
              not G.guided_panel_open()
              and doc.getObject("Pad") is not None
              and body.Tip.Name == "Pad")

    Gui.runCommand("Modern_Hole")
    wait(1.2)
    panel = G._active_panel
    check("r15_hole_panel_open", panel is not None)
    if panel is not None:
        real_commit = panel._commit_transaction
        panel._commit_transaction = boom_commit
        before = obj_names(doc)
        result = panel._create_face_sketch(
            pad, "Face6", pad.Shape.Faces[0])
        check("r15_hole_face_sketch_commit_failure_refused",
              result is None and obj_names(doc) == before
              and "Cannot place the hole"
              in panel.status_label.text(),
              "status=%r" % panel.status_label.text())
        panel._from_sketch = sk
        panel.sketch = None
        result = panel._ensure_from_sketch()
        check("r15_hole_from_sketch_commit_failure_refused",
              result is None and obj_names(doc) == before,
              "status=%r" % panel.status_label.text())
        panel._commit_transaction = real_commit
        Gui.Control.closeDialog()
        wait(0.8)

    # -- F: ensure_body decision ------------------------------------
    doc = fresh_doc("R15Body")
    Gui.Selection.clearSelection()
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    panel = G._active_panel
    check("r15_empty_doc_panel_open", panel is not None)
    Gui.Control.closeDialog()
    wait(0.8)
    bodies = [o for o in doc.Objects
              if o.isDerivedFrom("PartDesign::Body")]
    pads = [o for o in doc.Objects
            if o.TypeId == "PartDesign::Pad"]
    check("r15_cancel_leaves_empty_body_no_feature",
          len(bodies) == 1 and not pads
          and not G.guided_panel_open(),
          "objs=%r" % obj_names(doc))
except Exception as exc:
    import traceback
    traceback.print_exc()
    check("r15_gate_exception", False, repr(exc))
_rec.end_gate("gate_r15")
_rec.finish()
