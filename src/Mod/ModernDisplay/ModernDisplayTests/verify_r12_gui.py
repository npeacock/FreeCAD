# verify_r12_gui.py — R-12 honest placeholders + visible refusals.
import os as _os, sys as _sys, time, re
import FreeCAD as App
import FreeCADGui as Gui
import Part, Sketcher
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest
_here=_os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path: _sys.path.insert(0,_here)
import gate_harness as _harness
_rec=_harness.GateRecorder("r12_gui","VERIFY_R12_GUI_RESULT",_os.environ.get("MODERN_GATE_RESULTS","/tmp/verify_r12_gui.%d.results"%_os.getpid()))
def check(n,c,e=""): return _rec.check(n,c,e)
def wait(s=1.0):
    end=time.time()+s
    while time.time()<end:
        Gui.updateGui(); QTest.qWait(50)
def labels(form):
    return [w.text() for w in form.findChildren(QtWidgets.QLabel)]
def visible_single_combos(form):
    return [c for c in form.findChildren(QtWidgets.QComboBox)
            if c.isVisibleTo(form) and c.count()==1
            and c.itemText(0) not in ("\u2014", "")]
def notes(panel): return panel._unavailable_label.text()
def rect(sk,x0,y0,x1,y1):
    ids=[]
    for a,b in (((x0,y0),(x1,y0)),((x1,y0),(x1,y1)),((x1,y1),(x0,y1)),((x0,y1),(x0,y0))):
        ids.append(sk.addGeometry(Part.LineSegment(App.Vector(a[0],a[1],0),App.Vector(b[0],b[1],0)),False))
    for i in range(4):
        sk.addConstraint(Sketcher.Constraint("Coincident",ids[i],2,ids[(i+1)%4],1))
def open_panel(cmd):
    Gui.runCommand(cmd); wait(1.4)
    import ModernDisplayGuided as G
    return G._active_panel
def close_panel():
    Gui.Control.closeDialog(); wait(1.2)

QtCore.QTimer.singleShot(300000,_rec.finish)
Gui.activateWorkbench("ModernDisplayWorkbench"); wait(1.0)
_harness.freeze_layout()
_rec.begin_gate("gate_r12")
try:
    import ModernDisplayGuided as G
    import ModernDisplayPanelBase as PB
    import ModernDisplayQuickBar as QB
    import ModernDisplayRegistry as R
    import ModernDisplayTimeline as T
    import ModernDisplayPalette as Pal
    import ModernDisplaySketch as Sk

    # static lint: clean + seeded defects caught, internal excluded
    import lint_modern_display as L
    src_root=_os.path.dirname(_here)
    sources={}
    for fn in _os.listdir(src_root):
        if fn.endswith(".py"):
            with open(_os.path.join(src_root,fn),encoding="utf-8") as fh:
                sources[fn]=fh.read()
    check("r12_lint_real_sources_clean", L.user_string_issues(sources)==[],
          "%r"%(L.user_string_issues(sources)[:3],))
    seeded={"x.py":'a="Use the stock dialog (C-SH4) via Modern_Extrude"\n'
                    'b="Drives PartDesign::Pad with UpToFace"\n'
                    'App.Console.PrintWarning("stock C-SH4 warning here")\n'
                    'c="Modern_Extrude"\n'}
    seeded_issues=L.user_string_issues(seeded)
    check("r12_lint_seeded_defects_caught", len(seeded_issues)==2,
          "%r"%(seeded_issues,))
    check("r12_plain_text_sanitises",
          PB.plain_user_text("C-SH4 stock Modern_Extrude PartDesign::Pad UpToFace")
          .find("C-SH")<0 and "stock" not in PB.plain_user_text(
              "stock dialog").lower())

    # document + sketch + solid
    doc=App.newDocument("R12")
    body=doc.addObject("PartDesign::Body","Body")
    planes={o.Role:o for o in body.Origin.OriginFeatures}
    sk=G.create_sketch(doc,body,(planes["XY_Plane"],""))
    rect(sk,-10,-10,10,10); doc.recompute(); wait(0.5)

    # extrude: two-dimensions + conditional notes + D hint greyed
    panel=open_panel("Modern_Extrude")
    check("r12_extrude_panel_opens", panel is not None)
    n=notes(panel)
    check("r12_extrude_two_dimensions_reason",
          "Two dimensions" in n and "not available yet" in n, n[:200])
    check("r12_extrude_conditional_reason",
          "not applicable" in n, n[:200])
    check("r12_extrude_notes_visible_wrapped",
          panel._unavailable_label.isVisibleTo(panel.form)
          and panel._unavailable_label.wordWrap())
    check("r12_d_hint_greyed_no_false_promise",
          panel._d_hint_label.isVisibleTo(panel.form)
          and "cannot confirm yet" in panel._d_hint_label.text(),
          panel._d_hint_label.text())
    # D while greyed: visible refusal with reason
    QB.show_confirmation(); wait(0.4)
    check("r12_d_greyed_refusal_visible",
          QB._confirm_ok() is False
          and "Not ready to confirm yet" in PB.LAST_VISIBLE_MESSAGE["text"],
          PB.LAST_VISIBLE_MESSAGE["text"])
    QB.hide_confirmation()
    # strip click while panel open: visible refusal, panel stays
    Gui.runCommand("Modern_Pocket"); wait(0.8)
    check("r12_panel_open_refusal_visible",
          "panel is already open" in PB.LAST_VISIBLE_MESSAGE["text"]
          and G._active_panel is panel, PB.LAST_VISIBLE_MESSAGE["text"])
    mw=Gui.getMainWindow()
    check("r12_refusal_in_status_bar",
          PB.LAST_VISIBLE_MESSAGE["text"] in mw.statusBar().currentMessage(),
          mw.statusBar().currentMessage())
    # timeline Edit while dialog open: visible refusal
    feat=panel.feature
    check("r12_timeline_edit_refusal_visible",
          T.edit_feature(feat) is False
          and "Close the open dialog" in PB.LAST_VISIBLE_MESSAGE["text"],
          PB.LAST_VISIBLE_MESSAGE["text"])
    # pick profile -> D hint ready; confirm widget teaches
    panel._on_canvas_pick(sk,"InternalFace1"); wait(1.0)
    check("r12_d_hint_ready",
          "Press D" in panel._d_hint_label.text()
          and "click \u2713" in panel._d_hint_label.text(),
          panel._d_hint_label.text())
    QB.show_confirmation(); wait(0.4)
    teach=[w.text() for w in mw.findChildren(QtWidgets.QLabel)
           if w.objectName()=="ModernQuickConfirmTeach"]
    check("r12_confirm_widget_teaches",
          teach and "Click \u2713 to confirm" in teach[0], "%r"%(teach,))
    QB.hide_confirmation()
    ok_btn=G._find_ok_button(); QTest.mouseClick(ok_btn,QtCore.Qt.LeftButton); wait(1.2)
    check("r12_extrude_ok_commits", body.Tip is not None
          and Gui.Control.activeTaskDialog() is None)

    # single-option operation panels
    for cmd,name,phrase in (
            ("Modern_Pocket","pocket","always cuts"),
            ("Modern_Hole","hole","always cuts"),
            ("Modern_Fillet","fillet","always rounds"),
            ("Modern_Chamfer","chamfer","always bevels"),
            ("Modern_Shell","shell","always hollows"),
            ("Modern_Pattern","pattern","always repeats"),
            ("Modern_Mirror","mirror","always mirrors"),
            ("Modern_OffsetPlane","offset","always makes a plane"),
            ("Modern_SplitBody","split","always splits")):
        panel=open_panel(cmd)
        ok=panel is not None
        check("r12_%s_panel_opens"%name, ok)
        if not ok: continue
        check("r12_%s_operation_plain_label"%name,
              any(phrase in t for t in labels(panel.form)),
              "%r"%(labels(panel.form)[:6],))
        check("r12_%s_no_visible_single_combo"%name,
              visible_single_combos(panel.form)==[],
              "%r"%([(c.objectName(),[c.itemText(i) for i in range(c.count())]) for c in visible_single_combos(panel.form)],))
        if name=="hole":
            check("r12_hole_thread_offset_reason",
                  "Thread offset" in notes(panel)
                  and "not available yet" in notes(panel), notes(panel)[:200])
        if name=="fillet":
            check("r12_fillet_placeholder_reasons",
                  "Chord Length" in notes(panel)
                  and "Tangency weight" in notes(panel)
                  and "Corner type" in notes(panel), notes(panel)[:300])
        if name=="chamfer":
            check("r12_chamfer_corner_reason",
                  "Corner type" in notes(panel), notes(panel)[:200])
        if name=="pattern":
            check("r12_pattern_compute_plain",
                  any("Identical" in t and "not available yet" in t
                      for t in labels(panel.form)),
                  "%r"%(labels(panel.form),))
        if name=="split":
            check("r12_split_extend_reason",
                  "Extend splitting tool" in notes(panel)
                  or "not applicable" in notes(panel), notes(panel)[:200])
        close_panel()

    # loft + sweep placeholders
    panel=open_panel("Modern_Loft")
    check("r12_loft_panel_opens", panel is not None)
    if panel is not None:
        check("r12_loft_guide_condition_reasons",
              "Guide rails" in notes(panel)
              and "not available yet" in notes(panel), notes(panel)[:300])
        close_panel()
    panel=open_panel("Modern_Sweep")
    check("r12_sweep_panel_opens", panel is not None)
    if panel is not None:
        check("r12_sweep_placeholder_reasons",
              "Taper angle and twist angle" in notes(panel)
              and "Path distance" in notes(panel), notes(panel)[:300])
        close_panel()

    # timeline plain wording + reason label
    T.ensure_timeline_dock(); wait(0.8); dock=T._STRIP
    dock.list.setCurrentRow(-1); dock._update_action_states(); wait(0.4)
    check("r12_timeline_reason_label",
          dock.reason_label.isVisibleTo(dock.widget)
          and len(dock.reason_label.text())>0, dock.reason_label.text())
    check("r12_timeline_make_current",
          dock.btn_tip.text()=="Make current", dock.btn_tip.text())
    rows=[dock.list.item(i).text()
          for i in range(dock.list.count())]
    check("r12_timeline_rows_plain",
          rows and any("current" in r for r in rows)
          and not any("TIP" in r for r in rows), "%r"%(rows,))

    # palette row: no internal command name
    entry={"title":"Extrude","name":"Modern_Extrude","shortcut":"E"}
    check("r12_palette_row_plain",
          Pal.format_row(entry)=="Extrude  [E]", Pal.format_row(entry))

    # new-sketch entry consistency
    strip=[e for e in R.COMMANDS if e["name"]=="Modern_CreateSketch"]
    check("r12_new_sketch_strip_entry",
          strip and strip[0]["label"]=="New sketch"
          and strip[0]["section"]=="Sketch"
          and strip[0]["menu"] is not None
          and strip[0]["quick"], "%r"%(strip,))
    check("r12_new_sketch_alias",
          R.SHOWN_ALIASES.get("Sketcher_NewSketch")=="Modern_CreateSketch")
    check("r12_new_sketch_command_registered",
          Gui.Command.get("Modern_CreateSketch") is not None)
    Gui.runCommand("Modern_CreateSketch"); wait(1.2)
    dlg=Gui.Control.activeTaskDialog()
    check("r12_new_sketch_guided_dialog", dlg is not None)
    if dlg is not None:
        Gui.Control.closeDialog(); wait(1.0)

    # sketch palette placeholders + D hint + plain constraint text
    sk.ViewObject.Visibility=True
    Gui.Selection.clearSelection()
    doc.getObject(sk.Name).ViewObject.doubleClicked(); wait(1.6)
    pal=Sk.sketch_palette()
    check("r12_sketch_palette_opens", pal is not None)
    if pal is not None:
        wait(0.6)
        txt=pal.unavailable_label.text()
        check("r12_sketch_placeholder_reasons",
              "Curvature" in txt and "3D sketch" in txt
              and "not available yet" in txt, txt[:300])
        check("r12_sketch_d_hint",
              pal.d_hint_label.isVisibleTo(pal)
              and "Press D" in pal.d_hint_label.text(),
              pal.d_hint_label.text())
        check("r12_sketch_constraint_plain_text",
              pal._constraint_buttons["concentric"].text()=="Concentric"
              and pal._constraint_buttons["midpoint"].text()=="Midpoint")
        # finish sketch
        for b in pal.findChildren(QtWidgets.QPushButton):
            if "Finish" in b.text():
                QTest.mouseClick(b,QtCore.Qt.LeftButton); break
        wait(1.2)

    # assembly panel inherits notes + D hint; launch refusal visible
    import ModernDisplayAssembly as A
    panel=None
    try:
        Gui.runCommand("Modern_Assembly"); wait(1.4)
        panel=PB.get_active_panel()
    except Exception as exc:
        check("r12_assembly_panel_opens", False, repr(exc))
    if panel is not None:
        check("r12_assembly_panel_opens", True)
        check("r12_assembly_d_hint",
              panel._d_hint_label.isVisibleTo(panel.form),
              panel._d_hint_label.text())
        close_panel()
    elif "r12_assembly_panel_opens" not in _rec.passed+_rec.failed:
        check("r12_assembly_panel_opens", False, "no panel")
        check("r12_assembly_d_hint", False, "no panel")

    # macros / versions reason labels
    import ModernDisplayMacros as M, ModernDisplayVersions as V
    mp=M.MacrosPanel(); mp.build(); mp.refresh(); wait(0.3)
    check("r12_macros_reason",
          "not applicable" in mp._reason.text(), mp._reason.text())
    vp=V.VersionsPanel(); vp.build(); vp.refresh(); wait(0.3)
    check("r12_versions_reason",
          "not applicable" in vp._reason.text(), vp._reason.text())
except Exception as exc:
    import traceback; traceback.print_exc()
    check("r12_gate_exception", False, repr(exc))
_rec.end_gate("gate_r12")
_rec.finish()
