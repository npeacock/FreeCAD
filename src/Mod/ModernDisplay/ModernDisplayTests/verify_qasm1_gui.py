# verify_qasm1_gui.py -- Q-ASM1 component file model.
# Guided new component defaults to a separate file: the
# persisted preference defaults ON for a fresh profile
# (preference absent), an explicit earlier choice either
# way is respected (an explicit OFF is stored and reads
# back OFF against the new default), the in-panel choice
# remains in plain words, and toggling back to this
# document still creates the component here.
import os as _os
import sys as _sys
import tempfile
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
    "qasm1_gui", "VERIFY_QASM1_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_qasm1_gui.%d.results"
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
_rec.begin_gate("gate_qasm1")

try:
    import ModernDisplayAssembly as Assembly
    import ModernDisplayPanelBase as PanelBase

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    def ok_cancel():
        box = None
        for cand in mw.findChildren(
                QtWidgets.QDialogButtonBox):
            if cand.isVisible():
                box = cand
                break
            box = cand
        if box is None:
            return None, None
        return (box.button(QtWidgets.QDialogButtonBox.Ok),
                box.button(QtWidgets.QDialogButtonBox.Cancel))

    def pref_contents():
        group = App.ParamGet(Assembly.PARAM_GROUP)
        contents = group.GetContents() or []
        return dict((name, value)
                    for _kind, name, value in contents)

    # -- fresh profile: preference absent, default ON -----
    check("qasm1_pref_key_unchanged",
          Assembly.NEW_FILE_KEY
          == "AssemblyNewComponentInNewFile")
    check("qasm1_fresh_default_separate_file",
          Assembly.NEW_FILE_KEY not in pref_contents()
          and Assembly.new_component_in_new_file() is True,
          "contents=%r" % (pref_contents(),))

    # -- assembly document, saved (separate file links in) -
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("QAsm1Doc")
    Gui.setActiveDocument(doc.Name)
    Gui.runCommand("Modern_Assembly")
    wait(1.0)
    ok, _cancel = ok_cancel()
    ok.click()
    wait(1.0)
    tmp = tempfile.mkdtemp(prefix="qasm1-gate-")
    doc.saveAs(tmp + "/main.FCStd")
    wait(0.5)
    asm = doc.getObject("Assembly")
    check("qasm1_assembly_fixture",
          asm is not None and bool(doc.FileName)
          and not Gui.Control.activeDialog(),
          "asm=%r file=%r" % (asm, doc.FileName))

    # -- panel opens checked, wording plain ---------------
    Gui.runCommand("Modern_AssemblyNewComponent")
    wait(1.0)
    panel = PanelBase.get_active_panel()
    notes = [label.text() for label in
             panel.form.findChildren(QtWidgets.QLabel)
             if "own file" in label.text()]
    tooltip = Assembly.AssemblyNewComponentCommand(
    ).GetResources()["ToolTip"]
    check("qasm1_panel_checked_by_default",
          panel is not None
          and panel.new_file_check.isChecked()
          and panel.new_file_check.text()
          == "Create in a new file")
    check("qasm1_wording_plain",
          len(notes) == 1
          and "guided default" in notes[0]
          and "own file" in notes[0]
          and "this document" in notes[0]
          and "new file" in tooltip
          and all("Modern_" not in text and "::" not in text
                  and "stock" not in text.lower()
                  for text in notes + [tooltip]),
          "notes=%r tooltip=%r" % (notes, tooltip))

    # -- separate-file creation end to end ----------------
    path = tmp + "/Widget.FCStd"
    panel.component_name.setText("Widget")
    panel.new_file_path.setText(path)
    wait(0.5)
    ok, _cancel = ok_cancel()
    ok_enabled = ok is not None and ok.isEnabled()
    if ok_enabled:
        ok.click()
        wait(1.0)
    links = [o for o in doc.Objects
             if o.TypeId == "App::Link"
             and o.LinkedObject is not None
             and o.LinkedObject.Name == "Widget"
             and o.LinkedObject.Document is not doc]
    check("qasm1_separate_file_creation",
          ok_enabled and _os.path.exists(path)
          and len(links) == 1
          and not Gui.Control.activeDialog(),
          "path=%r links=%r" % (path, links))

    # -- toggle back to this document ---------------------
    Gui.runCommand("Modern_AssemblyNewComponent")
    wait(1.0)
    panel = PanelBase.get_active_panel()
    was_checked = panel.new_file_check.isChecked()
    panel.new_file_check.setChecked(False)
    wait(0.5)
    panel.component_name.setText("Gadget")
    wait(0.5)
    ok, _cancel = ok_cancel()
    ok_enabled = ok is not None and ok.isEnabled()
    if ok_enabled:
        ok.click()
        wait(1.0)
    gadget = doc.getObject("Gadget")
    glinks = [o for o in doc.Objects
              if o.TypeId == "App::Link"
              and o.LinkedObject is gadget]
    check("qasm1_toggle_back_same_file",
          was_checked and ok_enabled
          and gadget is not None
          and gadget.TypeId == "App::Part"
          and len(glinks) == 1
          and Assembly.new_component_in_new_file() is False,
          "gadget=%r links=%r" % (gadget, glinks))

    # -- explicit OFF respected against the new default ---
    group = App.ParamGet(Assembly.PARAM_GROUP)
    check("qasm1_explicit_off_respected",
          pref_contents().get(Assembly.NEW_FILE_KEY) is False
          and group.GetBool(Assembly.NEW_FILE_KEY, True)
          is False
          and Assembly.new_component_in_new_file() is False,
          "contents=%r" % (pref_contents(),))
    Gui.runCommand("Modern_AssemblyNewComponent")
    wait(1.0)
    panel = PanelBase.get_active_panel()
    unchecked = not panel.new_file_check.isChecked()
    _ok, cancel = ok_cancel()
    cancel.click()
    wait(1.0)
    check("qasm1_explicit_off_panel_unchecked",
          unchecked and not Gui.Control.activeDialog())

    # -- explicit ON respected too -------------------------
    Assembly.set_new_component_in_new_file(True)
    Gui.runCommand("Modern_AssemblyNewComponent")
    wait(1.0)
    panel = PanelBase.get_active_panel()
    checked = panel.new_file_check.isChecked()
    _ok, cancel = ok_cancel()
    cancel.click()
    wait(1.0)
    check("qasm1_explicit_on_respected",
          checked
          and pref_contents().get(Assembly.NEW_FILE_KEY)
          is True
          and Assembly.new_component_in_new_file() is True
          and not Gui.Control.activeDialog())
except Exception as exc:
    import traceback
    _rec.gate_error("gate_qasm1", exc)
    traceback.print_exc()

_rec.end_gate("gate_qasm1")
_rec.finish()
