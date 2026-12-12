# verify_s9b_gui.py — Modern Display sketch S9b Xvfb GUI gate.
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved;
# corpus copy is a synced mirror). Manifest-pinned via
# check_manifest.json; see ../README.md.
#   HOME=/tmp/s9b-home xvfb-run -a -s "-screen 0 1920x1080x24"
#     build/debug/bin/FreeCAD /tmp/verify_s9b_gui.py
# Modelled on verify_s9_gui.py (deepest QOpenGLWidget,
# getPointOnViewport projection with the S1 Y-flip, QTest clicks,
# poll-for-outcome, finish() -> QApplication.quit(), never sys.exit).
# S9b DoD (plan §S9b): create a parameter, bind a sketch dimension to
# it, change the parameter, and the model rebuilds with the new value;
# an expression referencing two parameters solves; a bad expression
# fails loud with the parameter named, never silently a static value.
# Camera height 400; geometry lives in the y 100..140 zone (S8b/S9
# layout). The parameter dialog and the delete confirm are modal, so
# they are driven by repeating QTimers armed BEFORE the click that
# opens them (the dialog's exec() runs its own loop, so the timer
# fires inside it) — the S9 over-constrain-offer pattern.
import time
import os

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtGui, QtWidgets
from PySide6.QtTest import QTest

PASS = []
FAIL = []
_RESULTS = open(os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_s9b_gui.results"), "w")
_finished = [False]
T0 = time.time()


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
        "VERIFY_S9B_GUI_RESULT PASS=%d FAIL=%d %s\n"
        % (len(PASS), len(FAIL), FAIL))
    _RESULTS.write("VERIFY_S9B_GUI_RESULT PASS=%d FAIL=%d %s\n"
                   % (len(PASS), len(FAIL), FAIL))
    _RESULTS.close()
    try:
        import ModernDisplaySketch as _S
        if _S.sketch_in_edit() is not None:
            _S.finish_sketch()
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


def mw():
    return Gui.getMainWindow()


def gl_widget():
    for area in mw().findChildren(QtWidgets.QMdiArea):
        sub = area.activeSubWindow()
        if sub is not None and sub.widget() is not None:
            for w in sub.widget().findChildren(QtWidgets.QWidget):
                if w.metaObject().className() == "QOpenGLWidget":
                    return w
            return sub.widget()
    return None


def view():
    return Gui.ActiveDocument.ActiveView


def set_camera(height=400.0):
    cam = ("#Inventor V2.1 ascii\n\nOrthographicCamera {\n"
           "  viewportMapping ADJUST_CAMERA\n"
           "  position 0 0 100\n  orientation 0 0 1  0\n"
           "  nearDistance 1\n  farDistance 200\n"
           "  aspectRatio 1\n"
           "  focalDistance 100\n"
           "  height %s\n}\n" % height)
    view().setCamera(cam)
    settle(0.5)


def to_gl_local(v3d):
    if v3d is None:
        return None
    px = view().getPointOnViewport(v3d)
    try:
        x, y = int(px[0]), int(px[1])
    except Exception:
        x, y = int(px.x), int(px.y)
    gl = gl_widget()
    try:
        dpr = gl.devicePixelRatio() or 1.0
    except Exception:
        dpr = 1.0
    # Portrait GL: getPointOnViewport overstates offsets from the
    # centre by height/width; the renderer scales by the smaller
    # dimension.  Correct so aim lands where the point draws.
    if gl.width() < gl.height():
        k = gl.width() / float(gl.height())
        x = gl.width() * dpr / 2.0 + (x - gl.width() * dpr / 2.0) * k
        y = gl.height() * dpr / 2.0 + (y - gl.height() * dpr / 2.0) * k
    return QtCore.QPoint(int(round(x / dpr)),
                         int(round(gl.height() - y / dpr - 1)))


def clear_selection():
    try:
        Gui.Selection.clearSelection()
    except Exception:
        pass
    Gui.updateGui()


def click_at(v3d):
    clear_selection()
    QTest.mouseClick(gl_widget(), QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier, to_gl_local(v3d))
    settle(0.3)


def dblclick_at(v3d):
    QTest.mouseDClick(gl_widget(), QtCore.Qt.LeftButton,
                      QtCore.Qt.NoModifier, to_gl_local(v3d))
    settle(0.5)


def esc_tool():
    QTest.keyClick(gl_widget(), QtCore.Qt.Key_Escape)
    settle(0.5)


def palette():
    import ModernDisplaySketch as S
    return S.sketch_palette()


def mgr():
    import ModernDisplaySketch as S
    return S.dimension_manager()


def dim_box():
    try:
        return mgr()._box
    except Exception:
        return None


def box_field():
    try:
        return dim_box()._fields["value"][1]
    except Exception:
        return None


def box_open():
    try:
        b = dim_box()
        return b is not None and b.isVisible()
    except Exception:
        return False


def box_title():
    try:
        return dim_box().title_label.text()
    except Exception:
        return ""


def box_hint():
    try:
        return dim_box().hint_label.text()
    except Exception:
        return ""


def all_dims(sk):
    import ModernDisplaySketch as S
    return S.all_dimensional_constraint_indices(sk)


def is_driving(sk, idx):
    if idx is None:
        return None
    import ModernDisplaySketch as S
    return S.dimension_is_driving(sk, idx)


def dim_value(sk, idx):
    # None-guarded: an unguarded None here raised, main() had no
    # top-level guard, and the script re-executed against the
    # dirty document -- the S9b hang.
    if idx is None:
        return None
    import ModernDisplaySketch as S
    return S.dimension_current_value(sk, idx)[0]


def dim_expr(sk, idx):
    if idx is None:
        return None
    import ModernDisplaySketch as S
    return S.dimension_expression(sk, idx)


def count_dim(sk):
    return len(all_dims(sk))


def line_mid(sk, geo):
    g = sk.Geometry[geo]
    return g.StartPoint.add(g.EndPoint).multiply(0.5)


def line_len(sk, geo):
    return float(sk.Geometry[geo].length())


def param_table():
    try:
        return mgr()._parameters_table
    except Exception:
        return None


def param_rows():
    try:
        t = param_table()
        if t is None:
            return []
        out = []
        for row in range(t.rowCount()):
            out.append(tuple(
                (t.item(row, col).text()
                 if t.item(row, col) is not None else "")
                for col in range(5)))
        return out
    except Exception:
        return []


def param_message():
    try:
        return mgr()._parameters_message.text()
    except Exception:
        return ""


def dim_prompt():
    try:
        return palette()._options_note.text()
    except Exception:
        return ""


def select_param_row(name):
    """Select the table row for parameter ``name`` (rows sort by name)."""
    try:
        t = param_table()
        if t is None:
            return False
        for row in range(t.rowCount()):
            item = t.item(row, 0)
            if item is not None and item.text() == name:
                t.selectRow(row)
                return True
    except Exception:
        pass
    return False


def find_button(parent, object_name):
    try:
        for b in parent.findChildren(QtWidgets.QPushButton):
            if b.objectName() == object_name:
                return b
    except Exception:
        pass
    return None


def find_param_dialog():
    for w in QtWidgets.QApplication.topLevelWidgets():
        try:
            if w.objectName() == "ModernParameterDialog" \
                    and w.isVisible():
                return w
        except Exception:
            continue
    return None


def arm_param_dialog_filler(fields, state):
    """Repeating timer: when the parameter dialog appears, fill its
    fields from ``fields`` {objectName: text} (select-all first, so
    prefilled values are replaced) and click OK. ``state`` records
    seen/filled/clicked."""
    state["seen"] = False
    state["filled"] = False
    state["clicked"] = False
    state["closed"] = False
    state["error"] = None
    t = QtCore.QTimer()

    def _try():
        d = find_param_dialog()
        if d is None:
            if state["clicked"]:
                # Dialog closed after OK (or our Cancel): done.
                state["closed"] = True
                t.stop()
            return
        state["seen"] = True
        try:
            if state["clicked"]:
                # OK was clicked but the dialog is still open:
                # validation rejected it.  Record the error and
                # Cancel -- a rejection must be a loud FAIL in
                # the checks that follow, never a modal hang
                # (the old filler stopped its timer here).
                err = d.findChild(QtWidgets.QLabel,
                                  "ModernParameterDialogError")
                text = err.text() if err is not None else ""
                if text:
                    state["error"] = text
                    for bb in d.findChildren(
                            QtWidgets.QDialogButtonBox):
                        cancel = bb.button(
                            QtWidgets.QDialogButtonBox.Cancel)
                        if cancel is not None:
                            QTest.mouseClick(
                                cancel, QtCore.Qt.LeftButton)
                            return
                return
            for name, text in fields.items():
                w = d.findChild(QtWidgets.QLineEdit, name)
                if w is None:
                    continue
                if w.isReadOnly():
                    continue
                w.setFocus()
                w.selectAll()
                QTest.keyClicks(w, text)
            state["filled"] = True
            for bb in d.findChildren(QtWidgets.QDialogButtonBox):
                ok = bb.button(QtWidgets.QDialogButtonBox.Ok)
                if ok is not None:
                    QTest.mouseClick(ok, QtCore.Qt.LeftButton)
                    state["clicked"] = True
                    return
        except Exception:
            pass

    t.timeout.connect(_try)
    t.setInterval(100)
    t.start()
    state["timer"] = t
    return t


def disarm(state):
    try:
        if state.get("timer") is not None:
            state["timer"].stop()
    except Exception:
        pass


def arm_msgbox_clicker(button_text, state):
    """Repeating timer: click ``button_text`` in any visible
    QMessageBox (the delete confirm)."""
    state["seen"] = False
    state["clicked"] = False
    t = QtCore.QTimer()

    def _try():
        for w in QtWidgets.QApplication.topLevelWidgets():
            try:
                if isinstance(w, QtWidgets.QMessageBox) \
                        and w.isVisible():
                    state["seen"] = True
                    for b in w.findChildren(QtWidgets.QPushButton):
                        if button_text in b.text():
                            QTest.mouseClick(b, QtCore.Qt.LeftButton)
                            state["clicked"] = True
                            t.stop()
                            return
            except Exception:
                pass

    t.timeout.connect(_try)
    t.setInterval(100)
    t.start()
    state["timer"] = t
    return t


PLACE_DIAG = []


def place_dimension(mid, text):
    """Drive the Dimension tool: click the geometry at ``mid``, type
    ``text`` in the value box, Return. Returns True when the box
    opened and Return was sent."""
    opened = False
    for _attempt in range(3):
        click_at(mid)
        if poll(lambda: box_open(), timeout=2.0):
            opened = True
            break
    if not opened:
        return False
    field = box_field()
    if field is None:
        return False
    # Focus + select-all like a user clicking into the field:
    # show_for() does both, but a palette refresh between the
    # pick and the typing can steal focus/selection, and then
    # the typed text appends to the live value and Return
    # rejects it (bind episode: dims stayed 0).
    # A palette refresh can steal focus mid-typing and drop a
    # keystroke (measured: "=width" arrived as "=with"), so
    # verify the field holds exactly the text and retype like a
    # user would, up to 3 attempts.
    for _try in range(3):
        # Click into the field like a user: setFocus alone does
        # not take when the main window is inactive (measured
        # focus=None after the parameter dialog), and then the
        # app-level Dimension shortcut eats the "d" keystroke
        # ("=width" arrived as "=with").
        try:
            field.window().activateWindow()
        except Exception:
            pass
        QTest.mouseClick(field, QtCore.Qt.LeftButton)
        field.setFocus()
        field.selectAll()
        fw = QtWidgets.QApplication.focusWidget()
        PLACE_DIAG.append(
            "try%d focus=%r field_focus=%r selected=%r"
            % (_try, fw.objectName() if fw is not None else None,
               field.hasFocus(), field.selectedText()))
        QTest.keyClicks(field, text)
        settle(0.3)
        PLACE_DIAG.append(" -> %r" % (field.text(),))
        if field.text() == text:
            break
    QTest.keyClick(field, QtCore.Qt.Key_Return)
    settle(0.8)
    return True


def type_into_box(text):
    """Type into the dimension box field like a user: click in,
    select all, type, verify the field holds exactly the text
    (the app Dimension shortcut eats "d" when the window is
    inactive and the field never took focus)."""
    field = box_field()
    if field is None:
        return False
    for _try in range(3):
        try:
            field.window().activateWindow()
        except Exception:
            pass
        QTest.mouseClick(field, QtCore.Qt.LeftButton)
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, text)
        settle(0.3)
        if field.text() == text:
            return True
    return field.text() == text


def open_datum_editor(anchor):
    """Double-click near a datum anchor; True when the editor opened."""
    for _attempt in range(3):
        dblclick_at(anchor)
        if poll(lambda: box_open()
                and box_title() == "Edit dimension", timeout=2.0):
            return True
    return False


def main():
    import ModernDisplayGuided as G
    import ModernDisplaySketch as S

    Gui.activateWorkbench("ModernDisplayWorkbench")
    settle(1.0)
    doc = G.ensure_document()
    body = G.ensure_body(doc)
    doc.recompute()
    settle(0.5)

    # --- (0) manager + sketch in edit, camera fixed ----------------------
    m = mgr()
    check("s9b_manager_started", m is not None and m._timer.isActive())
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.AttachmentSupport = [(body.Origin.OriginFeatures[3], "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    settle(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    settle(1.0)
    set_camera(400.0)
    check("s9b_session_started",
          poll(lambda: m._session_sketch == sk.Name, timeout=5.0))
    check("s9b_parameters_section_visible",
          poll(lambda: palette() is not None
               and palette().parameters_group.isVisible(), timeout=5.0))
    check("s9b_parameters_table_empty", param_rows() == [])

    # --- base geometry (direct adds; no inferences fire) -----------------
    sk.addGeometry(Part.LineSegment(App.Vector(0, 100, 0),
                                    App.Vector(60, 100, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(60, 100, 0),
                                    App.Vector(60, 140, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", 0, 2, 1, 1))
    sk.addConstraint(Sketcher.Constraint("Horizontal", 0))
    sk.addConstraint(Sketcher.Constraint("Vertical", 1))
    sk.solve()
    doc.recompute()
    settle(0.5)
    check("s9b_base_placed", len(sk.Geometry) == 2
          and len(sk.Constraints) == 3)

    # --- (1) add parameter "width" = 50 mm via the panel dialog ----------
    t0 = time.time()
    state = {}
    arm_param_dialog_filler(
        {"ModernParameterDialogName": "width",
         "ModernParameterDialogValue": "50",
         "ModernParameterDialogComment": "test width"}, state)
    btn = find_button(palette(), "ModernSketchParametersAdd")
    check("s9b_add_button_present", btn is not None)
    if btn is not None:
        palette().ensure_visible(btn)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    filled = poll(lambda: state.get("clicked") is True, timeout=5.0)
    disarm(state)
    settle(0.5)
    mgr()._refresh_parameters_panel()
    rows = param_rows()
    check("s9b_add_dialog_filled", state.get("seen") is True
          and filled, "seen=%r filled=%r" % (state.get("seen"), filled))
    check("s9b_add_row_present", len(rows) == 1
          and rows[0][0] == "width" and rows[0][1] == "50.0000 mm"
          and rows[0][2] == "mm" and rows[0][4] == "test width",
          "rows=%r" % (rows,))
    check("s9b_add_time_le_4s", time.time() - t0 <= 4.0,
          "t=%.2fs" % (time.time() - t0))

    # --- (2) bind a dimension to "=width" via the Dimension tool ---------
    Gui.runCommand("Modern_Dimension")
    settle(0.5)
    t0 = time.time()
    before = count_dim(sk)
    ok = place_dimension(line_mid(sk, 0), "=width")
    placed = poll(lambda: count_dim(sk) == before + 1, timeout=5.0)
    t_bind = time.time() - t0
    check("s9b_bind_tool_places", ok and placed,
          "dims=%d ok=%r title=%r hint=%r field=%r"
          % (count_dim(sk), ok, box_title(), box_hint(),
             box_field().text() if box_field() is not None else None)
          + " diag=" + "; ".join(PLACE_DIAG))
    d0 = all_dims(sk)[-1] if placed else None
    if placed:
        check("s9b_bind_tool_driving", is_driving(sk, d0) is True)
        check("s9b_bind_tool_value", dim_value(sk, d0) == 50.0,
              "v=%r" % (dim_value(sk, d0),))
        check("s9b_bind_tool_expression",
              dim_expr(sk, d0) == "Parameters.width",
              "expr=%r" % (dim_expr(sk, d0),))
        check("s9b_bind_tool_solves", sk.solve() == 0)
        check("s9b_bind_tool_time_le_4s", t_bind <= 4.0,
              "t=%.2fs" % t_bind)
        check("s9b_bind_prompt_names_binding",
              "=width" in dim_prompt(), "prompt=%r" % dim_prompt())
    esc_tool()
    check("s9b_dim_tool_esc_ends", mgr()._dim is None)

    # --- (3) edit width to 60 in the panel -> the model rebuilds ---------
    t0 = time.time()
    select_param_row("width")
    state = {}
    arm_param_dialog_filler(
        {"ModernParameterDialogValue": "60"}, state)
    btn = find_button(palette(), "ModernSketchParametersEdit")
    check("s9b_edit_button_present", btn is not None)
    if btn is not None:
        palette().ensure_visible(btn)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    filled = poll(lambda: state.get("clicked") is True, timeout=5.0)
    disarm(state)
    rebuilt = poll(lambda: dim_value(sk, d0) == 60.0, timeout=5.0)
    t_rebuild = time.time() - t0
    check("s9b_edit_dialog_filled", state.get("seen") is True
          and filled, "seen=%r filled=%r" % (state.get("seen"), filled))
    check("s9b_rebuild_datum", rebuilt,
          "datum=%r" % (dim_value(sk, d0) if d0 is not None else None,))
    check("s9b_rebuild_geometry", abs(line_len(sk, 0) - 60.0) < 1e-6,
          "len=%r" % line_len(sk, 0))
    check("s9b_rebuild_table", len(param_rows()) == 1
          and param_rows()[0][1] == "60.0000 mm",
          "rows=%r" % (param_rows(),))
    check("s9b_rebuild_time_le_4s", t_rebuild <= 4.0,
          "t=%.2fs" % t_rebuild)
    check("s9b_rebuild_solves", sk.solve() == 0)

    # --- (4) two-parameter expression via the datum editor ---------------
    # Add "height" = 20 mm first.
    state = {}
    arm_param_dialog_filler(
        {"ModernParameterDialogName": "height",
         "ModernParameterDialogValue": "20"}, state)
    btn = find_button(palette(), "ModernSketchParametersAdd")
    if btn is not None:
        palette().ensure_visible(btn)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    poll(lambda: state.get("clicked") is True, timeout=5.0)
    disarm(state)
    settle(0.5)
    mgr()._refresh_parameters_panel()
    check("s9b_height_added", len(param_rows()) == 2,
          "rows=%r" % (param_rows(),))
    opened = open_datum_editor(line_mid(sk, 0))
    check("s9b_editor_opens_on_bound", opened,
          "title=%r hint=%r" % (box_title(), box_hint()))
    if opened:
        check("s9b_editor_shows_expression",
              box_field().text() == "=width",
              "field=%r" % box_field().text())
        check("s9b_editor_hint_names_binding",
              "Bound to" in box_hint() and "width" in box_hint(),
              "hint=%r" % box_hint())
        type_into_box("=width + height")
        QTest.keyClick(box_field(), QtCore.Qt.Key_Return)
        settle(0.8)
        check("s9b_two_param_expression",
              dim_expr(sk, d0) == "Parameters.width + Parameters.height",
              "expr=%r" % (dim_expr(sk, d0),))
        check("s9b_two_param_value", dim_value(sk, d0) == 80.0,
              "v=%r" % (dim_value(sk, d0),))
        check("s9b_two_param_geometry",
              abs(line_len(sk, 0) - 80.0) < 1e-6,
              "len=%r" % line_len(sk, 0))

    # --- (5) a bad expression fails loud, dimension unchanged ------------
    opened = open_datum_editor(line_mid(sk, 0))
    check("s9b_bad_editor_opens", opened)
    if opened:
        type_into_box("=nosuch * 2")
        QTest.keyClick(box_field(), QtCore.Qt.Key_Return)
        settle(0.8)
        check("s9b_bad_bind_unchanged",
              dim_expr(sk, d0) == "Parameters.width + Parameters.height"
              and dim_value(sk, d0) == 80.0,
              "expr=%r v=%r" % (dim_expr(sk, d0), dim_value(sk, d0)))
        check("s9b_bad_bind_prompt_names_parameter",
              "Could not bind" in dim_prompt()
              and "nosuch" in dim_prompt(),
              "prompt=%r" % dim_prompt())

    # --- (6) typing a plain value unbinds --------------------------------
    opened = open_datum_editor(line_mid(sk, 0))
    check("s9b_unbind_editor_opens", opened)
    if opened:
        type_into_box("55")
        QTest.keyClick(box_field(), QtCore.Qt.Key_Return)
        settle(0.8)
        check("s9b_unbind_expression_gone",
              dim_expr(sk, d0) is None, "expr=%r" % (dim_expr(sk, d0),))
        check("s9b_unbind_value", dim_value(sk, d0) == 55.0,
              "v=%r" % (dim_value(sk, d0),))
        check("s9b_unbind_geometry",
              abs(line_len(sk, 0) - 55.0) < 1e-6,
              "len=%r" % line_len(sk, 0))

    # --- (7) delete of a referenced parameter is refused ------------------
    # Re-bind to =width first (datum editor), then delete width.
    opened = open_datum_editor(line_mid(sk, 0))
    if opened:
        type_into_box("=width")
        QTest.keyClick(box_field(), QtCore.Qt.Key_Return)
        settle(0.8)
    check("s9b_rebind_for_delete", dim_expr(sk, d0) == "Parameters.width",
          "expr=%r" % (dim_expr(sk, d0),))
    select_param_row("width")
    state = {}
    arm_msgbox_clicker("Yes", state)
    btn = find_button(palette(), "ModernSketchParametersDelete")
    if btn is not None:
        palette().ensure_visible(btn)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    confirmed = poll(lambda: state.get("clicked") is True, timeout=5.0)
    disarm(state)
    settle(0.5)
    check("s9b_delete_confirm_seen", state.get("seen") is True
          and confirmed, "seen=%r clicked=%r"
          % (state.get("seen"), confirmed))
    check("s9b_delete_referenced_refused",
          "is used by" in param_message()
          and "width" in param_message(),
          "msg=%r" % param_message())
    check("s9b_delete_referenced_kept",
          any(r[0] == "width" for r in param_rows()),
          "rows=%r" % (param_rows(),))

    # --- (8) add an expression-driven parameter via the dialog -----------
    state = {}
    arm_param_dialog_filler(
        {"ModernParameterDialogName": "double",
         "ModernParameterDialogExpression": "=width * 2"}, state)
    btn = find_button(palette(), "ModernSketchParametersAdd")
    if btn is not None:
        palette().ensure_visible(btn)
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    poll(lambda: state.get("clicked") is True, timeout=5.0)
    disarm(state)
    settle(0.5)
    mgr()._refresh_parameters_panel()
    rows = {r[0]: r for r in param_rows()}
    check("s9b_expr_param_added", "double" in rows
          and rows["double"][1] == "120.0000 mm"
          and rows["double"][3] == "=width * 2",
          "rows=%r" % (param_rows(),))

    # --- (9) an external parameter change rebuilds + the panel follows ---
    S.set_parameter_value(doc, "width", 70.0)
    doc.recompute()
    settle(0.5)
    mgr()._refresh_parameters_panel()
    rows = {r[0]: r for r in param_rows()}
    check("s9b_external_rebuild_datum", dim_value(sk, d0) == 70.0,
          "v=%r" % (dim_value(sk, d0),))
    check("s9b_external_rebuild_geometry",
          abs(line_len(sk, 0) - 70.0) < 1e-6,
          "len=%r" % line_len(sk, 0))
    check("s9b_external_rebuild_table",
          rows.get("width", ("", ""))[1] == "70.0000 mm"
          and rows.get("double", ("", ""))[1] == "140.0000 mm",
          "rows=%r" % (param_rows(),))
    check("s9b_external_rebuild_solves", sk.solve() == 0)

    # --- (10) plain static dimensions still work --------------------------
    Gui.runCommand("Modern_Dimension")
    settle(0.5)
    before = count_dim(sk)
    ok = place_dimension(line_mid(sk, 1), "40")
    placed = poll(lambda: count_dim(sk) == before + 1, timeout=5.0)
    check("s9b_static_dim_still_places", ok and placed,
          "dims=%d" % count_dim(sk))
    d1 = all_dims(sk)[-1] if placed else None
    if placed:
        check("s9b_static_dim_unbound", dim_expr(sk, d1) is None)
        check("s9b_static_dim_value", dim_value(sk, d1) == 40.0,
              "v=%r" % (dim_value(sk, d1),))
    esc_tool()

    finish()



try:
    main()
except Exception:
    import traceback as _tb
    try:
        check("s9b_gate_exception", False,
              _tb.format_exc())
    except Exception:
        pass
    finish()
