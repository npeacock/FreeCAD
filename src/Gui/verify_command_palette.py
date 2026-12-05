# verify_command_palette.py — native palette ranking tripwire (Xvfb).
#   HOME=<fresh> xvfb-run -a -s "-screen 0 1920x1080x24" \
#     <patched>/FreeCAD src/Gui/verify_command_palette.py
# Drives the native C++ command palette (Std_CommandPalette) once per
# query in command_palette_queries.json and checks the first row against
# the frozen expected answer. The frozen answers encode the 35/35
# ranking agreement with the Python palette measured at A2.3 P2, so any
# ranking change on either side that moves a first row fails loudly
# here instead of drifting silently.
#
# NOTE: pass no --options to the FreeCAD binary for this script —
# FreeCAD rejects unknown --options with a MODAL "Initialization
# failed" dialog at startup (MainGui.cpp displayCritical), which hangs
# an Xvfb run forever. Results go to <repo>/build/debug/
# verify_palette.results by default, or $PALETTE_RESULTS when set.
#
# Two queries have documented C++-vs-Python divergences (F2), where the
# C++ title cleaning changes the winner; the query set records the
# PYTHON answer and F2_EXPECTED below records the C++ answer the gate
# expects. Any other divergence is a failure, not an expectation.
#
# When the FusionDisplay workbench is installed in the test HOME, the
# script additionally compares each C++ first row against the live
# Python palette (true agreement check, same F2 rule); when it is not
# installed, only the frozen-query check runs and the script says so.
# Results print as CHECK lines plus a VERIFY_PALETTE_DONE trailer, and
# are also written to the results file (default
# <repo>/build/debug/verify_palette.results, or $PALETTE_RESULTS).
import json
import os
import sys
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtWidgets

HERE = os.path.dirname(os.path.abspath(__file__))
QUERY_FILE = os.path.join(HERE, "command_palette_queries.json")

# Documented F2 divergences (Native-Palette-Results.md §P2): the C++
# palette cleans titles, so these winners differ from the Python
# palette's. The query set records the Python answer; the gate expects
# the C++ answer below.
F2_EXPECTED = {
    "save": "Std_Save",
    "fit": "Std_ViewFitAll",
}

_RESULTS_PATH = None
_RESULTS = None
PASS = []
FAIL = []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    line = "CHECK %s %s %s\n" % ("PASS" if cond else "FAIL", name, extra)
    App.Console.PrintMessage(line)
    if _RESULTS is not None:
        _RESULTS.write(line)
        _RESULTS.flush()


def _log(msg):
    """Progress line to the results file (the durable trail: if a
    workbench activation blocks on a modal dialog, the last LOG line
    names the culprit)."""
    line = "LOG %s\n" % msg
    App.Console.PrintMessage(line)
    if _RESULTS is not None:
        _RESULTS.write(line)
        _RESULTS.flush()


def poll(fn, timeout=10.0, step=0.025):
    end = time.time() + timeout
    while time.time() < end:
        try:
            value = fn()
        except Exception:
            value = None
        if value:
            return value
        Gui.updateGui()
        time.sleep(step)
    return None


def first_row_name(dialog):
    lst = dialog.findChild(QtWidgets.QListWidget, "paletteResultList")
    if lst is None or lst.count() == 0:
        return None
    text = lst.item(0).text()
    # Rows are "Title  [shortcut]  — Name"; the name is after the dash.
    if " — " in text:
        return text.rsplit(" — ", 1)[-1].strip()
    return None


def main():
    global _RESULTS_PATH, _RESULTS
    # Results path: $PALETTE_RESULTS, else <repo>/build/debug/
    # verify_palette.results (the script lives in <repo>/src/Gui/).
    _RESULTS_PATH = os.environ.get("PALETTE_RESULTS")
    if not _RESULTS_PATH:
        repo_root = os.path.dirname(os.path.dirname(HERE))
        _RESULTS_PATH = os.path.join(
            repo_root, "build", "debug", "verify_palette.results")
    _RESULTS = open(_RESULTS_PATH, "w")

    with open(QUERY_FILE) as f:
        queries = json.load(f)
    check("palette_query_set_loads", len(queries) == 35,
          "entries=%d" % len(queries))

    # Activate every listed workbench, as the P2 gate did; the registry
    # the palette ranks over is the all-activated one.
    # BIM shows a modal first-run "Welcome to the BIM workbench!" dialog
    # (BIM InitGui: PARAMS FirstTime, default True, scheduled via
    # todo.ToDo.delay -> BIM_Welcome.exec_()), which blocks a headless
    # run forever. Clicking through it sets FirstTime False, so pre-set
    # it here — same end state, no dialog. 4 of the 35 frozen first rows
    # are BIM/Arch commands, so BIM must stay activated.
    try:
        App.ParamGet("User parameter:BaseApp/Preferences/Mod/BIM") \
            .SetBool("FirstTime", False)
        check("bim_firsttime_preset", True,
              "BIM FirstTime preset False so its welcome dialog never fires")
    except Exception as exc:  # noqa: BLE001 - keep the gate running
        check("bim_firsttime_preset", False, "cannot preset: %r" % exc)
    wbs = sorted(Gui.listWorkbenches())
    failed = []
    for wb in wbs:
        _log("activating workbench %s" % wb)
        try:
            Gui.activateWorkbench(wb)
            Gui.updateGui()
        except Exception as exc:  # noqa: BLE001 - record and continue
            failed.append([wb, str(exc)])
    check("palette_workbenches_activate", not failed,
          "listed=%d failed=%s" % (len(wbs), failed))
    time.sleep(1.0)
    Gui.updateGui()

    # Live Python palette, when the workbench is installed in this HOME.
    python_palette = None
    try:
        import FusionDisplayPalette as python_palette  # noqa: F401
    except Exception:
        python_palette = None
    App.Console.PrintMessage(
        "PALETTE_PYTHON_LIVE %s\n" % ("yes" if python_palette else "no")
    )

    Gui.runCommand("Std_CommandPalette")
    dialog = poll(
        lambda: Gui.getMainWindow().findChild(
            QtWidgets.QDialog, "Std_CommandPalette"
        ),
        timeout=10,
    )
    check("palette_dialog_opens", dialog is not None)
    if dialog is None:
        finish()
        return
    edit = dialog.findChild(QtWidgets.QLineEdit, "paletteSearchEdit")
    check("palette_search_edit_found", edit is not None)
    if edit is None:
        finish()
        return

    for entry in queries:
        query = entry["query"]
        expected = F2_EXPECTED.get(query, entry["expected_first"])
        edit.setText(query)
        got = poll(lambda: first_row_name(dialog) is not None, timeout=10)
        name = first_row_name(dialog)
        check("palette_first_%s" % query, got and name == expected,
              "query=%r want=%s got=%s" % (query, expected, name))
        if python_palette is not None:
            try:
                hits = python_palette.search_commands(query, limit=1)
                py_first = hits[0]["name"] if hits else None
            except Exception as exc:  # noqa: BLE001 - agreement is a check
                py_first = "ERROR %s" % exc
            py_expected = entry["expected_first"]
            agree = (py_first == name) or (
                query in F2_EXPECTED
                and py_first == py_expected
                and name == F2_EXPECTED[query]
            )
            check("palette_agree_%s" % query, agree,
                  "query=%r cpp=%s py=%s" % (query, name, py_first))

    dialog.close()
    finish()


def finish():
    trailer = "VERIFY_PALETTE_DONE PASS=%d FAIL=%d %s\n" % (
        len(PASS), len(FAIL), FAIL)
    App.Console.PrintMessage(trailer)
    if _RESULTS is not None:
        _RESULTS.write(trailer)
        _RESULTS.close()
    try:
        for d in list(App.listDocuments()):
            App.closeDocument(d)
    except Exception:
        pass
    QtWidgets.QApplication.instance().quit()


main()
