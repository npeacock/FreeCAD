# verify_skh1_gui.py — SK-H1 one-click sketch cleanup, Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/skh1-gui-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_skh1_gui.py
# Modelled on verify_s8b_gui.py (poll-for-outcome, finish() ->
# QApplication.quit(), never sys.exit; diagnostics to the results
# file, never stdout). SK-H1 DoD (brief §5): the Clean up button
# removes exactly the 6 extras and the log gains 6 cleanup rows with
# plain-words notes; the status line says what was removed; the Pad
# builds at the analytic volume after the button cleanup; per-row
# Undo puts exactly that constraint back (same session — the log is
# per-session, _begin_session clears it, the S8b rule); Ctrl+Z undoes
# the whole cleanup; a conflicting sketch has the button disabled
# with the disagreeing pair named; the Modern_SketchCleanup command
# runs the same cleanup; the D8 toggle hides the section and
# restores it. Fixture is the scoping fixture verbatim
# (sk_health_probe3.py).
import math
import os
import time

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

PASS = []
FAIL = []
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_skh1_gui.results"), "w")
_finished = [False]
T0 = time.time()

BASE = [("Coincident", 0, 2, 1, 1), ("Coincident", 1, 2, 2, 1),
        ("Coincident", 2, 2, 3, 1), ("Coincident", 3, 2, 0, 1),
        ("Horizontal", 0), ("Vertical", 1), ("Horizontal", 2),
        ("Vertical", 3),
        ("Coincident", 0, 1, -1, 1),
        ("DistanceX", 0, 1, 0, 2, 44.0),
        ("DistanceY", 1, 1, 1, 2, 44.0),
        ("Radius", 4, 10.0),
        ("DistanceX", -1, 1, 4, 3, 22.0),
        ("DistanceY", -1, 1, 4, 3, 22.0)]
EXTRAS = [("Distance", 2, 44.0), ("Distance", 3, 44.0),
          ("DistanceX", 0, 1, 0, 2, 44.0), ("Radius", 4, 10.0),
          ("Horizontal", 2), ("DistanceX", 2, 2, 2, 1, 44.0)]
PAD_VOLUME = (44 * 44 - math.pi * 100) * 10
ROW_NOTES = [
    "Removed #7 Horizontal (line from (44, 44) to (0, 44)) "
    "— already fixed by the other constraints together.",
    "Removed #10 DistanceX 44.0000 mm "
    "(line from (0, 0) to (44, 0)) — already fixed by the "
    "other constraints together.",
    "Removed #18 Radius 10.0000 mm (circle, radius 10 mm) "
    "— the same size is still held by "
    "#10 Radius 10.0000 mm.",
    "Removed #15 DistanceX 44.0000 mm "
    "(line from (0, 0) to (44, 0)) — already fixed by the "
    "other constraints together.",
    "Removed #16 Horizontal (line from (44, 44) to (0, 44)) "
    "— already fixed by the other constraints together.",
    "Removed #15 DistanceX 44.0000 mm "
    "(line from (44, 44) to (0, 44)) — already fixed by "
    "the other constraints together."]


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
        "VERIFY_SKH1_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_SKH1_GUI_RESULT PASS=%d FAIL=%d %s\n"
                   % (len(PASS), len(FAIL), FAIL))
    _RESULTS.close()
    try:
        import ModernDisplaySketch as S
        if S.sketch_in_edit() is not None:
            S.finish_sketch()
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


def palette():
    import ModernDisplaySketch as S
    return S.sketch_palette()


def mgr():
    import ModernDisplaySketch as S
    return S.dimension_manager()


def entries_table():
    try:
        return mgr()._assumption_entries
    except Exception:
        return None


def entry_texts():
    t = entries_table()
    if t is None:
        return []
    out = []
    for r in range(t.rowCount()):
        try:
            item = t.item(r, 0)
            out.append(item.text() if item is not None else "")
        except Exception:
            out.append("")
    return out


def entry_button(row, col):
    try:
        return entries_table().cellWidget(row, col)
    except Exception:
        return None


def click_entry_button(row, col):
    btn = entry_button(row, col)
    if btn is None:
        return False
    try:
        palette().ensure_visible(btn)
        settle(0.5)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    except Exception:
        return False
    settle(0.5)
    return True


def click_checkbox(cb):
    """Click a QCheckBox's indicator (F2 lesson: a checkbox
    hit-tests its indicator + text, not the whole rect — a
    centre click can land in dead space and toggle nothing)."""
    try:
        opt = QtWidgets.QStyleOptionButton()
        opt.initFrom(cb)
        rect = cb.style().subElementRect(
            QtWidgets.QStyle.SE_CheckBoxIndicator, opt, cb)
        pos = rect.center()
    except Exception:
        pos = QtCore.QPoint(10, cb.height() // 2)
    before = cb.isChecked()
    try:
        palette().ensure_visible(cb)
        settle(0.5)
        QTest.mouseClick(cb, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier, pos)
        settle(0.5)
        # R-5: layout shift under the click can lose it (measured
        # on the health toggle); click again once, as a user would.
        if cb.isChecked() == before:
            palette().ensure_visible(cb)
            settle(0.5)
            QTest.mouseClick(cb, QtCore.Qt.LeftButton,
                             QtCore.Qt.NoModifier, pos)
    except Exception:
        return False
    settle(0.5)
    return True


def click_cleanup(pal, sk):
    """Click Clean up, retrying once if the click was lost to a
    scroll-area layout shift (R-5; measured on sketch C: button
    enabled/visible/widgetAt correct, clicked never fired)."""
    before = len(sk.Constraints)
    pal.ensure_visible(pal.health_cleanup_button)
    settle(0.5)
    QTest.mouseClick(pal.health_cleanup_button, QtCore.Qt.LeftButton)
    settle(0.5)
    if len(sk.Constraints) == before:
        pal.ensure_visible(pal.health_cleanup_button)
        settle(0.5)
        QTest.mouseClick(pal.health_cleanup_button,
                         QtCore.Qt.LeftButton)
        settle(0.5)


def make_sketch(doc, body, name, constraints):
    sk = doc.addObject("Sketcher::SketchObject", name)
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0),
                                    App.Vector(44, 0, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(44, 0, 0),
                                    App.Vector(44, 44, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(44, 44, 0),
                                    App.Vector(0, 44, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(0, 44, 0),
                                    App.Vector(0, 0, 0)), False)
    sk.addGeometry(Part.Circle(App.Vector(22, 22, 0),
                               App.Vector(0, 0, 1), 10.0), False)
    for args in constraints:
        sk.addConstraint(Sketcher.Constraint(*args))
    doc.recompute()
    return sk


def enter_edit(sk):
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    return poll(lambda: mgr()._session_sketch == sk.Name, timeout=5.0)


def pad_volume_or_none(pad):
    try:
        return pad.Shape.Volume
    except Exception:
        return None


def main():
    import ModernDisplayGuided as G
    import ModernDisplaySketch as S

    Gui.activateWorkbench("ModernDisplayWorkbench")
    settle(1.0)
    doc = G.ensure_document()
    body = G.ensure_body(doc)
    doc.recompute()
    settle(0.5)
    m = mgr()
    check("skh1_gui_manager_started",
          m is not None and m._timer.isActive())

    # --- sketch A: fixture + Pad; button cleanup; Pad volume ---------
    sk = make_sketch(doc, body, "SketchA", BASE + EXTRAS)
    check("skh1_gui_fixture", len(sk.Constraints) == 20
          and list(sk.RedundantConstraints) == [7, 10, 18],
          "red=%s" % list(sk.RedundantConstraints))
    pad = body.newObject("PartDesign::Pad", "PadA")
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    settle(0.5)
    check("skh1_gui_pad_invalid_before",
          pad_volume_or_none(pad) is None)
    check("skh1_gui_enter_edit", enter_edit(sk))
    check("skh1_gui_palette_present",
          poll(lambda: palette() is not None, timeout=5.0))
    pal = palette()
    check("skh1_gui_health_present",
          pal is not None and hasattr(pal, "health_status")
          and hasattr(pal, "health_cleanup_button")
          and hasattr(pal, "health_toggle"))
    check("skh1_gui_status_redundant",
          poll(lambda: "3 constraints are extra"
               in pal.health_status.text(), timeout=5.0),
          "status=%r" % pal.health_status.text())
    check("skh1_gui_button_enabled",
          pal.health_cleanup_button.isEnabled())
    log_before = entries_table().rowCount()
    click_cleanup(pal, sk)
    settle(1.0)
    check("skh1_gui_cleanup_rows",
          poll(lambda: entries_table().rowCount() == log_before + 6,
               timeout=5.0),
          "rows=%d before=%d" % (entries_table().rowCount(),
                                  log_before))
    check("skh1_gui_row_notes",
          entry_texts()[log_before:] == ROW_NOTES,
          str(entry_texts()[log_before:]))
    check("skh1_gui_cleanup_count",
          poll(lambda: len(sk.Constraints) == 14, timeout=5.0),
          "n=%d" % len(sk.Constraints))
    check("skh1_gui_status_after",
          poll(lambda: "Removed 6 extra constraints."
               in pal.health_status.text()
               and "Fully fixed" in pal.health_status.text(),
               timeout=5.0),
          "status=%r" % pal.health_status.text())
    check("skh1_gui_button_disabled_after",
          not pal.health_cleanup_button.isEnabled())
    try:
        S.finish_sketch()
    except Exception:
        pass
    settle(0.5)
    doc.recompute()
    settle(0.5)
    vol = pad_volume_or_none(pad)
    check("skh1_gui_pad_volume",
          vol is not None and abs(vol - PAD_VOLUME) < 1e-3
          and pad.isValid(),
          "vol=%s expected=%s" % (vol, PAD_VOLUME))

    # --- sketch B: per-row Undo, same session --------------------------
    skb = make_sketch(doc, body, "SketchB", BASE + EXTRAS)
    check("skh1_gui_enter_edit_b", enter_edit(skb))
    pal = palette()
    log_before_b = entries_table().rowCount()
    check("skh1_gui_log_fresh_session", log_before_b == 0,
          "rows=%d" % log_before_b)
    click_cleanup(pal, skb)
    settle(1.0)
    check("skh1_gui_cleanup_b",
          poll(lambda: len(skb.Constraints) == 14, timeout=5.0),
          "n=%d" % len(skb.Constraints))
    check("skh1_gui_undo_row",
          click_entry_button(log_before_b, 1))
    check("skh1_gui_undo_count",
          poll(lambda: len(skb.Constraints) == 15, timeout=5.0),
          "n=%d" % len(skb.Constraints))
    btn = entry_button(log_before_b, 1)
    check("skh1_gui_undo_button_dead",
          btn is not None and not btn.isEnabled())
    check("skh1_gui_undo_notice",
          poll(lambda: "is back — it's extra again"
               in pal.health_status.text(), timeout=5.0),
          "status=%r" % pal.health_status.text())
    for col, label in ((2, "No"), (3, "No+"), (4, "No++"),
                       (5, "No+++")):
        b = entry_button(log_before_b, col)
        check("skh1_gui_cleanup_no_decline_%s" % label,
              b is not None and not b.isEnabled())

    # --- sketch C: Ctrl+Z undoes the whole cleanup ---------------------
    skc = make_sketch(doc, body, "SketchC", BASE + EXTRAS)
    check("skh1_gui_enter_edit_c", enter_edit(skc))
    pal = palette()
    click_cleanup(pal, skc)
    settle(1.0)
    check("skh1_gui_cleanup_c",
          poll(lambda: len(skc.Constraints) == 14, timeout=5.0),
          "n=%d" % len(skc.Constraints))
    doc.undo()
    settle(1.0)
    check("skh1_gui_ctrlz_count",
          poll(lambda: len(skc.Constraints) == 20, timeout=5.0),
          "n=%d" % len(skc.Constraints))
    check("skh1_gui_ctrlz_redundant",
          poll(lambda: list(skc.RedundantConstraints) == [7, 10, 18],
               timeout=5.0),
          "red=%s" % list(skc.RedundantConstraints))
    check("skh1_gui_ctrlz_status",
          poll(lambda: "3 constraints are extra"
               in pal.health_status.text()
               and "Removed 6 extra constraints."
               not in pal.health_status.text(), timeout=5.0),
          "status=%r" % pal.health_status.text())

    # --- sketch D: conflicting — button disabled, pair named ------------
    skd = make_sketch(doc, body, "SketchD",
                      BASE + [("DistanceX", 0, 1, 0, 2, 50.0)])
    check("skh1_gui_enter_edit_d", enter_edit(skd))
    pal = palette()
    check("skh1_gui_conflict_button_disabled",
          poll(lambda: not pal.health_cleanup_button.isEnabled(),
               timeout=5.0))
    check("skh1_gui_conflict_status",
          poll(lambda: "#10 DistanceX 44.0000 mm and "
               "#15 DistanceX 50.0000 mm" in pal.health_status.text(),
               timeout=5.0),
          "status=%r" % pal.health_status.text())
    check("skh1_gui_conflict_noop",
          len(skd.Constraints) == 15)
    Gui.runCommand("Modern_SketchCleanup")
    settle(0.5)
    check("skh1_gui_conflict_command_noop",
          len(skd.Constraints) == 15)

    # --- sketch E: the command runs the same cleanup --------------------
    ske = make_sketch(doc, body, "SketchE", BASE + EXTRAS)
    check("skh1_gui_enter_edit_e", enter_edit(ske))
    pal = palette()
    check("skh1_gui_command_active",
          poll(lambda: pal.health_cleanup_button.isEnabled(),
               timeout=5.0))
    Gui.runCommand("Modern_SketchCleanup")
    settle(1.0)
    check("skh1_gui_command_cleanup",
          poll(lambda: len(ske.Constraints) == 14, timeout=5.0),
          "n=%d" % len(ske.Constraints))

    # --- D8 toggle hides the section and restores it --------------------
    check("skh1_gui_toggle_present",
          pal.health_toggle is not None)
    check("skh1_gui_toggle_checked_before",
          pal.health_toggle.isChecked())
    check("skh1_gui_toggle_off_click", click_checkbox(pal.health_toggle))
    check("skh1_gui_toggle_off",
          pal.health_status.isHidden()
          and pal.health_cleanup_button.isHidden()
          and S.sketch_health_enabled() is False,
          "hidden=%s/%s enabled=%s"
          % (pal.health_status.isHidden(),
             pal.health_cleanup_button.isHidden(),
             S.sketch_health_enabled()))
    check("skh1_gui_toggle_on_click", click_checkbox(pal.health_toggle))
    check("skh1_gui_toggle_on",
          not pal.health_status.isHidden()
          and not pal.health_cleanup_button.isHidden()
          and S.sketch_health_enabled() is True)

    finish()



try:
    main()
except Exception:
    import traceback as _tb
    try:
        check("skh1_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
