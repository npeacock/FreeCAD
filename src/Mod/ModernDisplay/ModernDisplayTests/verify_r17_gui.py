# verify_r17_gui.py -- R-17 seam tidy.
# F14 guided-edit fallback diagnostics (kind recorded, broken
# distinguishable from not-guidable, C++ seam warns on a broken
# Python call and stays report-view silent on ordinary
# fallback); F17 shell thickness table validation (duplicates,
# link target, multi-solid, values-without-faces) with loud
# plain-words refusal and its D8 switch default ON / off =
# prior behaviour; Python Ctrl+K handler retired (native
# palette is the single handler: feature context, sketch
# context, first press after a workbench switch, exactly one
# palette); palette close-before-run (native + Python) and
# the dead declaration gone; QuickMeasure single-shot timer
# + stale-readout clear.
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "r17_gui", "VERIFY_R17_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r17_gui.%d.results" % _os.getpid()))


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
_rec.begin_gate("gate_r17")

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


def report_delta():
    w = _report_widget()
    if w is None:
        return ""
    text = w.toPlainText()
    if text.startswith(_REPORT_SNAP[0]):
        return text[len(_REPORT_SNAP[0]):]
    return text


try:
    import ModernDisplayCmd as Cmd
    import ModernDisplayGuided as G
    import ModernDisplayPalette as Pal
    import ModernDisplayRegistry as R

    mw = Gui.getMainWindow()

    def fresh_doc(name):
        for doc_name in list(App.listDocuments()):
            App.closeDocument(doc_name)
        Gui.updateGui()
        doc = App.newDocument(name)
        Gui.setActiveDocument(doc.Name)
        return doc

    def box_body(doc, name="Body", boxes=((0, 0, 0, 20, 20, 20),)):
        body = doc.addObject("PartDesign::Body", name)
        prev = None
        for i, (x, y, z, dx, dy, dz) in enumerate(boxes):
            b = doc.addObject("PartDesign::AdditiveBox", "Box%d" % i)
            body.addObject(b)
            b.Length = dx
            b.Width = dy
            b.Height = dz
            b.Placement = App.Placement(App.Vector(x, y, z),
                                        App.Rotation())
            prev = b
        body.Tip = prev
        doc.recompute()
        return body, prev

    def shell(doc, body, base, closing, table=None, values=None,
              link=None):
        th = doc.addObject("PartDesign::Thickness", "Shell")
        body.addObject(th)
        th.Base = (base, closing)
        th.Value = 2.0
        th.Mode = "Skin"
        th.Join = "Arc"
        th.Reversed = True
        if table is not None:
            th.ThicknessFaces = (link if link is not None else base,
                                 table)
            th.ThicknessValues = values
        report_reset()
        doc.recompute()
        wait(0.3)
        return th

    def vol(obj):
        try:
            if obj.Shape is None or obj.Shape.isNull():
                return None
            return float(obj.Shape.Volume)
        except Exception:
            return None

    # -- A: F17 table validation ----------------------------------
    check("r17_shell_check_default_on",
          Cmd.shell_table_validation_enabled()
          and R.toggle("shell_table_validation")["default"] is True
          and R.toggle("shell_table_validation")["param"]
          == "ShellTableValidation")

    doc = fresh_doc("R17Normal")
    body, base = box_body(doc)
    th = shell(doc, body, base, ["Face6"], ["Face1"], [4.0])
    check("r17_table_normal_builds",
          th.isValid() and vol(th) is not None
          and abs(vol(th) - 3968.0) < 1.0,
          "valid=%s vol=%r" % (th.isValid(), vol(th)))

    doc = fresh_doc("R17Dup")
    body, base = box_body(doc)
    th = shell(doc, body, base, ["Face6"], ["Face1", "Face1"],
               [4.0, 6.0])
    check("r17_table_duplicate_refused",
          not th.isValid()
          and "more than once" in report_delta()
          and "one row per face" in report_delta(),
          "valid=%s report=%r" % (th.isValid(),
                                  report_delta()[-300:]))

    doc = fresh_doc("R17Link")
    body, base = box_body(doc)
    _body2, base2 = box_body(doc, "Body2",
                             ((100, 0, 0, 20, 20, 20),))
    th = shell(doc, body, base, ["Face6"], ["Face1"], [4.0],
               link=base2)
    check("r17_table_wrong_link_refused",
          not th.isValid()
          and "different feature" in report_delta(),
          "valid=%s report=%r" % (th.isValid(),
                                  report_delta()[-300:]))

    doc = fresh_doc("R17ValuesOnly")
    body, base = box_body(doc)
    th = doc.addObject("PartDesign::Thickness", "Shell")
    body.addObject(th)
    th.Base = (base, ["Face6"])
    th.Value = 2.0
    th.Reversed = True
    th.ThicknessValues = [4.0]
    report_reset()
    doc.recompute()
    wait(0.3)
    check("r17_table_values_without_faces_refused",
          not th.isValid()
          and "different number of faces" in report_delta(),
          "valid=%s report=%r" % (th.isValid(),
                                  report_delta()[-300:]))

    doc = fresh_doc("R17Multi")
    body, base = box_body(doc, boxes=((0, 0, 0, 20, 20, 20),
                                      (40, 0, 0, 20, 20, 20)))
    th = shell(doc, body, base, ["Face6"], ["Face1"], [4.0])
    check("r17_table_multi_solid_refused",
          not th.isValid()
          and "one solid at a time" in report_delta(),
          "valid=%s report=%r" % (th.isValid(),
                                  report_delta()[-300:]))

    # D8 off restores the prior behaviour exactly: duplicate
    # keeps the first row, wrong link is ignored, multi-solid
    # fails without the plain-words refusal.
    Cmd.set_shell_table_validation(False)
    try:
        check("r17_shell_check_off",
              not Cmd.shell_table_validation_enabled())
        doc = fresh_doc("R17DupOff")
        body, base = box_body(doc)
        th = shell(doc, body, base, ["Face6"], ["Face1", "Face1"],
                   [4.0, 6.0])
        check("r17_table_duplicate_off_prior_behaviour",
              th.isValid() and vol(th) is not None
              and abs(vol(th) - 3968.0) < 1.0,
              "valid=%s vol=%r" % (th.isValid(), vol(th)))
        doc = fresh_doc("R17LinkOff")
        body, base = box_body(doc)
        _b2, base2 = box_body(doc, "Body2",
                              ((100, 0, 0, 20, 20, 20),))
        th = shell(doc, body, base, ["Face6"], ["Face1"], [4.0],
                   link=base2)
        check("r17_table_wrong_link_off_prior_behaviour",
              th.isValid() and vol(th) is not None
              and abs(vol(th) - 3968.0) < 1.0,
              "valid=%s vol=%r" % (th.isValid(), vol(th)))
        doc = fresh_doc("R17MultiOff")
        body, base = box_body(doc, boxes=((0, 0, 0, 20, 20, 20),
                                          (40, 0, 0, 20, 20, 20)))
        th = shell(doc, body, base, ["Face6"], ["Face1"], [4.0])
        check("r17_table_multi_off_no_plain_refusal",
              "one solid at a time" not in report_delta(),
              "valid=%s report=%r" % (th.isValid(),
                                      report_delta()[-300:]))
    finally:
        Cmd.set_shell_table_validation(True)
    check("r17_shell_check_back_on",
          Cmd.shell_table_validation_enabled())

    # -- B: F14 fallback diagnostics -------------------------------
    doc = fresh_doc("R17Guided")
    body, base = box_body(doc)
    G.LAST_GUIDED_EDIT_FALLBACK = {}
    opened = G.open_guided_edit(base)
    wait(0.3)
    fb = dict(G.LAST_GUIDED_EDIT_FALLBACK)
    check("r17_fallback_not_guidable_kind",
          not opened and fb.get("kind") == "not_guidable"
          and "standard dialog" in fb.get("reason", ""),
          "opened=%r fb=%r" % (opened, fb))

    # A guidable feature whose snapshot building blows up is an
    # error, not "not guidable" (fault injection).
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0),
                                    App.Vector(10, 0, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(10, 0, 0),
                                    App.Vector(10, 10, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(10, 10, 0),
                                    App.Vector(0, 10, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(0, 10, 0),
                                    App.Vector(0, 0, 0)), False)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 5
    body.Tip = pad
    doc.recompute()
    wait(0.4)

    _real_snapshot = G.edit_snapshot_for_feature

    def _boom_snapshot(feature):
        raise RuntimeError("r17 injected snapshot failure")

    G.edit_snapshot_for_feature = _boom_snapshot
    try:
        G.LAST_GUIDED_EDIT_FALLBACK = {}
        opened = G.open_guided_edit(pad)
    finally:
        G.edit_snapshot_for_feature = _real_snapshot
    fb = dict(G.LAST_GUIDED_EDIT_FALLBACK)
    check("r17_fallback_error_kind",
          not opened and fb.get("kind") == "error"
          and "r17 injected" in str(fb.get("detail"))
          and "hit a problem" in fb.get("reason", ""),
          "opened=%r fb=%r" % (opened, fb))

    _real_reopen = G._reopen_guided_panel
    G._reopen_guided_panel = lambda snapshot: False
    try:
        G.LAST_GUIDED_EDIT_FALLBACK = {}
        opened = G.open_guided_edit(pad)
    finally:
        G._reopen_guided_panel = _real_reopen
    fb = dict(G.LAST_GUIDED_EDIT_FALLBACK)
    check("r17_fallback_panel_failed_kind",
          not opened and fb.get("kind") == "panel_failed"
          and "could not open" in fb.get("reason", ""),
          "opened=%r fb=%r" % (opened, fb))

    _real_guard = G._open_guided_panel
    G._open_guided_panel = lambda name: False
    try:
        G.LAST_GUIDED_EDIT_FALLBACK = {}
        opened = G.open_guided_edit(pad)
    finally:
        G._open_guided_panel = _real_guard
    fb = dict(G.LAST_GUIDED_EDIT_FALLBACK)
    check("r17_fallback_already_open_kind",
          not opened and fb.get("kind") == "already_open",
          "opened=%r fb=%r" % (opened, fb))

    # C++ seam: a broken Python call warns in plain words and
    # the standard dialog still opens (double-click path).
    _real_open = G.open_guided_edit

    def _boom_open(feature):
        raise RuntimeError("r17 injected seam failure")

    G.open_guided_edit = _boom_open
    try:
        report_reset()
        Gui.ActiveDocument.getObject(pad.Name).doubleClicked()
        wait(1.0)
        delta = report_delta()
        dlg_open = Gui.Control.activeTaskDialog() is not None
        check("r17_cpp_seam_broken_warns_and_falls_back",
              dlg_open
              and delta.count("Guided edit could not be opened") == 1
              and "r17 injected seam failure" in delta,
              "dlg=%s report=%r" % (dlg_open, delta[-400:]))
    finally:
        G.open_guided_edit = _real_open
        Gui.Control.closeDialog()
        wait(0.8)

    # Ordinary fallback through the C++ seam: not-guidable
    # feature, standard dialog, no warning/error in the report
    # view (the reason is a message + status bar, HX-1).
    G.LAST_GUIDED_EDIT_FALLBACK = {}
    report_reset()
    Gui.ActiveDocument.getObject(base.Name).doubleClicked()
    wait(1.0)
    delta = report_delta()
    fb = dict(G.LAST_GUIDED_EDIT_FALLBACK)
    bad = [ln for ln in delta.splitlines()
           if "warning" in ln.lower() or "error" in ln.lower()]
    check("r17_cpp_seam_ordinary_fallback_quiet",
          Gui.Control.activeTaskDialog() is not None
          and fb.get("kind") == "not_guidable" and not bad,
          "fb=%r bad=%r" % (fb, bad))
    Gui.Control.closeDialog()
    wait(0.8)

    # -- C: Ctrl+K single native handler ---------------------------
    # A stale profile shortcut (the value the Python handler
    # used to write) is cleaned up by the retirement.
    _shortcut_group = App.ParamGet(
        "User parameter:BaseApp/Preferences/Shortcut")
    _shortcut_group.SetString("ModernDisplay_CommandPalette",
                              "Ctrl+K")
    App.saveParameter()
    retired = Pal.retire_python_palette_hotkey()
    check("r17_python_hotkey_retired_cleanup",
          retired
          and _shortcut_group.GetString(
              "ModernDisplay_CommandPalette", "") == "",
          "retired=%r param=%r" % (
              retired, _shortcut_group.GetString(
                  "ModernDisplay_CommandPalette", "")))
    _py_shortcuts = [c for c in mw.findChildren(QtGui.QShortcut)
                     if c.objectName()
                     == "ModernDisplay_PaletteHotkey"
                     and c.isEnabled()]
    check("r17_no_python_qshortcut", not _py_shortcuts,
          "shortcuts=%r" % (_py_shortcuts,))
    _res = Cmd.CommandPaletteCommand().GetResources()
    _info = Gui.Command.get("ModernDisplay_CommandPalette").getInfo()
    check("r17_python_command_claims_no_key",
          "Accel" not in _res
          and not (_info.get("shortcut") or ""),
          "res=%r shortcut=%r" % (_res, _info.get("shortcut")))

    def native_palette():
        return mw.findChild(QtWidgets.QDialog, "Std_CommandPalette")

    def native_visible():
        dlg = native_palette()
        return dlg is not None and dlg.isVisible()

    def python_visible():
        dlg = Pal.palette_dialog()
        return dlg is not None and dlg.isVisible()

    def press_ctrl_k():
        mw.setFocus()
        Gui.updateGui()
        QTest.keyClick(mw, QtCore.Qt.Key_K,
                       QtCore.Qt.ControlModifier)
        Gui.updateGui()

    def close_native():
        dlg = native_palette()
        if dlg is not None and dlg.isVisible():
            dlg.close()
        wait(0.4)

    # Feature context (Modern Display, document open).
    close_native()
    press_ctrl_k()
    check("r17_ctrlk_feature_context_native_once",
          poll(native_visible, timeout=5.0)
          and not python_visible()
          and len([d for d in mw.findChildren(
              QtWidgets.QDialog, "Std_CommandPalette")
              if d.isVisible()]) == 1)
    close_native()

    # First press after a workbench switch (the documented
    # dual-registration swallow).
    Gui.activateWorkbench("PartDesignWorkbench")
    wait(1.0)
    press_ctrl_k()
    check("r17_ctrlk_first_press_after_wb_switch",
          poll(native_visible, timeout=5.0)
          and not python_visible())
    close_native()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    wait(1.0)
    press_ctrl_k()
    check("r17_ctrlk_first_press_back_in_modern",
          poll(native_visible, timeout=5.0)
          and not python_visible())
    close_native()

    # Sketch context: sketch in edit, Ctrl+K still opens the
    # native palette exactly once.
    Gui.Selection.clearSelection()
    Gui.ActiveDocument.getObject(sk.Name).doubleClicked()
    wait(1.0)
    press_ctrl_k()
    check("r17_ctrlk_sketch_context_native_once",
          poll(native_visible, timeout=5.0)
          and not python_visible())
    close_native()
    Gui.Control.closeDialog()
    wait(0.8)

    # -- D: palette close-before-run + dead declaration ------------
    _probe_state = {}

    class _R17ProbeCommand(object):
        def GetResources(self):
            return {"MenuText": "R17 probe command",
                    "ToolTip": "R17 close-before-run probe"}

        def Activated(self):
            dlg = native_palette()
            _probe_state["native_visible_during"] = bool(
                dlg is not None and dlg.isVisible())
            _probe_state["python_visible_during"] = python_visible()
            _probe_state["ran"] = _probe_state.get("ran", 0) + 1

        def IsActive(self):
            return True

    Gui.addCommand("R17_ProbeCommand", _R17ProbeCommand())
    Gui.runCommand("Std_CommandPalette")
    wait(0.8)
    dlg = native_palette()
    edit = dlg.findChild(QtWidgets.QLineEdit, "paletteSearchEdit") \
        if dlg is not None else None
    check("r17_native_palette_open_for_probe",
          dlg is not None and dlg.isVisible() and edit is not None)
    if edit is not None:
        edit.setText("r17 probe")
        wait(0.6)
        QTest.keyClick(edit, QtCore.Qt.Key_Return)
        wait(0.8)
    check("r17_native_palette_closes_before_run",
          _probe_state.get("ran") == 1
          and _probe_state.get("native_visible_during") is False
          and not native_visible(),
          "state=%r" % (_probe_state,))

    _probe_state.clear()
    py_dlg = Pal.open_palette()
    wait(0.8)
    check("r17_python_palette_open_for_probe",
          py_dlg is not None and py_dlg.isVisible())
    if py_dlg is not None:
        py_dlg._edit.setText("r17 probe")
        wait(0.6)
        py_dlg._run_first()
        wait(0.8)
    check("r17_python_palette_closes_before_run",
          _probe_state.get("ran") == 1
          and _probe_state.get("python_visible_during") is False
          and not python_visible(),
          "state=%r" % (_probe_state,))

    # Dead declaration + retired handler are gone from source.
    _src_root = None
    _walk = _os.path.dirname(_os.path.abspath(__file__))
    for _ in range(8):
        if _os.path.exists(_os.path.join(
                _walk, "src", "Gui", "CommandPalette.h")):
            _src_root = _walk
            break
        _walk = _os.path.dirname(_walk)
    def _read(rel):
        with open(_os.path.join(_src_root, rel),
                  encoding="utf-8", errors="replace") as fh:
            return fh.read()
    try:
        _header = _read("src/Gui/CommandPalette.h")
        _pal_src = _read(
            "src/Mod/ModernDisplay/ModernDisplayPalette.py")
        _qm_src = _read("src/Mod/Measure/Gui/QuickMeasure.cpp")
        _src_ok = True
    except Exception:
        _header = _pal_src = _qm_src = ""
        _src_ok = False
    check("r17_dead_declaration_gone",
          _src_ok
          and "ensureCommandPaletteHotkey" not in _header
          and "ensure_palette_hotkey" not in _pal_src
          and "QShortcut(" not in _pal_src)

    # -- E: QuickMeasure -------------------------------------------
    check("r17_quickmeasure_single_shot_source",
          "setSingleShot(true)" in _qm_src
          and _qm_src.count('print(QStringLiteral(""))') >= 5)
    # Behaviour: a solid selection shows the readout; clearing
    # the selection clears it (no stale measurement left up).
    Cmd.set_status_readout(False)
    try:
        label = mw.statusBar().findChild(QtWidgets.QLabel,
                                         "rightSideLabel")
        Gui.Selection.clearSelection()
        wait(0.5)
        Gui.Selection.addSelection(pad)
        shown = poll(
            lambda: label is not None
            and ("Volume:" in label.text()
                 or "Area:" in label.text()),
            timeout=5.0)
        check("r17_quickmeasure_readout_shows", shown,
              "label=%r" % (label.text() if label else None,))
        Gui.Selection.clearSelection()
        cleared = poll(
            lambda: label is not None
            and "Volume:" not in label.text()
            and "Area:" not in label.text(),
            timeout=5.0)
        check("r17_quickmeasure_readout_clears", cleared,
              "label=%r" % (label.text() if label else None,))
    finally:
        Cmd.set_status_readout(True)
except Exception as exc:
    import traceback
    traceback.print_exc()
    check("r17_gate_exception", False, repr(exc))
_rec.end_gate("gate_r17")
_rec.finish()
