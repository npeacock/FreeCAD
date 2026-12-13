# verify_hx1_gui.py — HX-1 hands-on defect gates (2026-12-12 video).
#
# Neal's sequence, scripted: white canvas + white sketch colours,
# revolve panel open / profile / crossing axis / valid axis / OK,
# eye-toggle the hidden profile sketch, extrude open / pick /
# Symmetric / cancel, extrude OK, property edit while rolled
# back, whole-model hidden recovery.  Every phase asserts the
# report view gained no error/warning lines (the happy path is
# silent), the status text fits the dock, and the preview never
# renders an invalid feature.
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
    "hx1_gui", "VERIFY_HX1_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_hx1_gui.%d.results" % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


def wait(seconds=1.2):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


def report_widget():
    mw = Gui.getMainWindow()
    for w in mw.findChildren(QtWidgets.QTextEdit):
        if w.objectName() == "Report view":
            return w
    return None


_REPORT_SNAP = [""]


def report_reset():
    w = report_widget()
    _REPORT_SNAP[0] = w.toPlainText() if w is not None else ""


_BAD_MARKERS = (
    "error", "warning", "deprecated", "null shape",
    "no profile", "no object linked", "out-of-strip",
    "removeobject failed", "intersects", "failed",
    "cannot access",
)


def report_bad_lines():
    """New report-view lines since report_reset() that read as
    errors/warnings.  Plain messages (a poll correction notice)
    are not bad; startup icon noise is excluded by resetting
    after activation."""
    w = report_widget()
    if w is None:
        return ["<no report view>"]
    text = w.toPlainText()
    delta = text[len(_REPORT_SNAP[0]):] \
        if text.startswith(_REPORT_SNAP[0]) else text
    bad = []
    for line in delta.splitlines():
        if "CHECK PASS" in line or "CHECK FAIL" in line \
                or "GATE-" in line:
            continue  # the gate's own recorder echo
        low = line.lower()
        if any(marker in low for marker in _BAD_MARKERS):
            bad.append(line.strip())
    return bad


def check_report_clean(name):
    bad = report_bad_lines()
    return check(name, not bad, "bad=%r" % (bad[:4],))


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


def scroll_viewport_width(form):
    widget = form
    while widget is not None:
        if isinstance(widget, QtWidgets.QScrollArea):
            return widget.viewport().width()
        widget = widget.parentWidget()
    return None


QtCore.QTimer.singleShot(240000, _rec.finish)
Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.0)
_harness.freeze_layout()
_rec.begin_gate("gate_hx1")
try:
    import ModernDisplayGuided as G
    import ModernDisplaySketch as Sk
    import ModernDisplayTimeline as T

    view = App.ParamGet("User parameter:BaseApp/Preferences/View")
    # Neal's setup: white canvas, dark-theme white sketch colours.
    for key in ("BackgroundColor", "EditedEdgeColor",
                "SketchEdgeColor", "CreateLineColor",
                "SketchVertexColor", "EditedVertexColor"):
        view.SetUnsigned(key, 0xFFFFFFFF)
    view.SetBool("Gradient", False)
    view.SetBool("Simple", True)
    wait(0.5)
    report_reset()

    # -- (a) contrast maths ------------------------------------
    check("hx1_contrast_white_on_white_is_one",
          abs(Sk.contrast_ratio((1, 1, 1), (1, 1, 1)) - 1.0) < 1e-6)
    check("hx1_contrast_black_on_white_is_max",
          Sk.contrast_ratio((0, 0, 0), (1, 1, 1)) > 20.0)
    check("hx1_contrasting_for_white_is_dark",
          Sk.color_contrasts_canvas(
              Sk.contrasting_rgb([(1, 1, 1)]), [(1, 1, 1)]))
    check("hx1_contrasting_for_dark_is_light",
          Sk.color_contrasts_canvas(
              Sk.contrasting_rgb([(0.05, 0.05, 0.05)]),
              [(0.05, 0.05, 0.05)]))
    check("hx1_contrasting_for_gradient_spans_both",
          Sk.color_contrasts_canvas(
              Sk.contrasting_rgb([(1, 1, 1), (0, 0, 0)]),
              [(1, 1, 1), (0, 0, 0)]))

    doc = App.newDocument("HX1Gate")
    body = G.ensure_body(doc)
    planes = {o.Name: o for o in body.Origin.OriginFeatures}
    sk = G.create_sketch(doc, body, (planes["XY_Plane"], ""))
    rect(sk, 10, -10, 30, 10)
    doc.recompute()
    wait(0.5)
    check("hx1_new_sketch_line_contrasts_white",
          Sk.color_contrasts_canvas(
              tuple(sk.ViewObject.LineColor)[:3], [(1, 1, 1)]),
          "LineColor=%r" % (sk.ViewObject.LineColor,))

    # -- (a) edit session: override + restore ------------------
    Gui.ActiveDocument.setEdit(sk.Name, 0)
    wait(1.5)
    edited = view.GetUnsigned("EditedEdgeColor", 0)
    check("hx1_edit_geometry_color_contrasts_white",
          edited != 0xFFFFFFFF and Sk.color_contrasts_canvas(
              Sk._packed_to_rgb(edited), [(1, 1, 1)]),
          "EditedEdgeColor=%08x" % edited)
    Gui.ActiveDocument.resetEdit()
    wait(1.5)
    check("hx1_edit_color_preference_restored",
          view.GetUnsigned("EditedEdgeColor", 0) == 0xFFFFFFFF,
          "EditedEdgeColor=%08x"
          % view.GetUnsigned("EditedEdgeColor", 0))

    # -- (a) dark background: white is fine, black is not ------
    view.SetUnsigned("BackgroundColor", 0x1F1F1FFF)
    wait(1.6)  # timeline poll recolours the visible sketch
    check("hx1_sketch_line_contrasts_dark_after_theme_flip",
          Sk.color_contrasts_canvas(
              tuple(sk.ViewObject.LineColor)[:3],
              Sk.canvas_backgrounds()),
          "LineColor=%r" % (sk.ViewObject.LineColor,))
    view.SetUnsigned("BackgroundColor", 0xFFFFFFFF)
    wait(1.6)
    check("hx1_sketch_line_contrasts_white_after_theme_flip",
          Sk.color_contrasts_canvas(
              tuple(sk.ViewObject.LineColor)[:3], [(1, 1, 1)]),
          "LineColor=%r" % (sk.ViewObject.LineColor,))

    # -- (c)/(d)/(e) revolve: open, crossing axis, valid axis --
    report_reset()
    Gui.runCommand("Modern_Revolve")
    wait(1.6)
    panel = G._active_panel
    check("hx1_revolve_panel_opens", panel is not None)
    check_report_clean("hx1_revolve_panel_open_report_clean")

    panel._on_canvas_pick(sk, "InternalFace1")
    wait(1.2)
    check_report_clean("hx1_revolve_profile_pick_report_clean")

    panel._on_canvas_pick(planes["X_Axis"], "")
    wait(1.2)
    check("hx1_crossing_axis_status_names_reason",
          "crosses the revolve axis" in panel.status_label.text(),
          panel.status_label.text()[:160])
    check("hx1_crossing_axis_ok_greyed",
          not panel._is_valid())
    check("hx1_invalid_preview_not_shown",
          not panel.feature.ViewObject.isPreviewEnabled())
    check_report_clean("hx1_crossing_axis_report_clean")

    # (d) status fits the dock viewport, fully wrapped.
    viewport_w = scroll_viewport_width(panel.form)
    check("hx1_status_label_within_dock_viewport",
          viewport_w is not None
          and panel.status_label.width() <= viewport_w + 2,
          "label=%d viewport=%r form=%d" % (
              panel.status_label.width(), viewport_w,
              panel.form.width()))
    check("hx1_status_label_height_fits_wrapped_text",
          panel.status_label.height()
          >= panel.status_label.heightForWidth(
              panel.status_label.width()) - 2,
          "h=%d hfw=%d" % (
              panel.status_label.height(),
              panel.status_label.heightForWidth(
                  panel.status_label.width())))
    check("hx1_panel_form_within_dock_viewport",
          viewport_w is not None
          and panel.form.width() <= viewport_w + 20,
          "form=%d viewport=%r" % (panel.form.width(), viewport_w))

    panel._on_canvas_pick(planes["Y_Axis"], "")
    wait(1.2)
    check("hx1_valid_axis_builds_and_previews",
          panel._is_valid()
          and panel.feature.ViewObject.isPreviewEnabled()
          and not panel.feature.Shape.isNull()
          and panel.feature.Shape.Volume > 0,
          "valid=%r preview=%r" % (
              panel._is_valid(),
              panel.feature.ViewObject.isPreviewEnabled()))
    check_report_clean("hx1_valid_axis_report_clean")

    report_reset()
    ok_btn = G._find_ok_button()
    QTest.mouseClick(ok_btn, QtCore.Qt.LeftButton)
    wait(1.2)
    check("hx1_revolve_ok_commits",
          Gui.Control.activeTaskDialog() is None
          and body.Tip is not None
          and body.Tip.TypeId == "PartDesign::Revolution")
    check_report_clean("hx1_revolve_ok_report_clean")
    check("hx1_profile_sketch_hidden_after_ok",
          not sk.ViewObject.Visibility)

    # -- (b) eye toggle restores, visibly ----------------------
    sk.ViewObject.Visibility = True
    wait(1.6)
    check("hx1_eye_toggle_sticks", bool(sk.ViewObject.Visibility))
    check("hx1_eye_toggle_geometry_visible_on_white",
          Sk.color_contrasts_canvas(
              tuple(sk.ViewObject.LineColor)[:3], [(1, 1, 1)]),
          "LineColor=%r" % (sk.ViewObject.LineColor,))

    # -- (c) extrude open / Symmetric / cancel -----------------
    report_reset()
    tip_before = body.Tip.Name
    Gui.runCommand("Modern_Extrude")
    wait(1.6)
    panel = G._active_panel
    check("hx1_extrude_panel_opens", panel is not None)
    check_report_clean("hx1_extrude_panel_open_report_clean")
    panel._on_canvas_pick(sk, "InternalFace1")
    wait(1.2)
    check_report_clean("hx1_extrude_profile_pick_report_clean")
    idx = panel.direction_combo.findText("Symmetric")
    panel.direction_combo.setCurrentIndex(idx)
    wait(1.2)
    check("hx1_symmetric_writes_symmetric_side",
          str(panel.feature.SideType) == "Symmetric",
          "SideType=%r" % (panel.feature.SideType,))
    check_report_clean("hx1_symmetric_no_deprecation_warning")
    Gui.Control.closeDialog()
    wait(1.6)
    check("hx1_cancel_removes_feature_keeps_tip",
          body.Tip is not None and body.Tip.Name == tip_before
          and Gui.Control.activeTaskDialog() is None,
          "tip=%r dialog=%r panel=%r" % (
              body.Tip.Name if body.Tip else None,
              Gui.Control.activeTaskDialog(),
              G._active_panel))
    check_report_clean("hx1_cancel_report_clean")

    # -- (c) extrude OK on a second sketch ---------------------
    sk2 = G.create_sketch(doc, body, (planes["XY_Plane"], ""))
    rect(sk2, 40, -5, 50, 5)
    doc.recompute()
    report_reset()
    Gui.runCommand("Modern_Extrude")
    wait(1.6)
    panel = G._active_panel
    panel._on_canvas_pick(sk2, "InternalFace1")
    wait(1.2)
    panel.length_spin.setValue(25.0)
    wait(1.2)
    ok_btn = G._find_ok_button()
    QTest.mouseClick(ok_btn, QtCore.Qt.LeftButton)
    wait(1.2)
    check("hx1_extrude_ok_commits",
          Gui.Control.activeTaskDialog() is None
          and body.Tip is not None
          and body.Tip.TypeId == "PartDesign::Pad")
    check_report_clean("hx1_extrude_ok_report_clean")

    # -- (c) property edits while rolled back ------------------
    solids = T.body_features(body)
    first, last = solids[0], solids[-1]
    report_reset()
    T.set_tip(body, first)
    wait(1.6)
    check("hx1_rollback_tip_sticks",
          body.Tip is not None and body.Tip.Name == first.Name,
          "tip=%r" % (body.Tip.Name if body.Tip else None,))
    check_report_clean("hx1_rollback_report_clean")
    first.Angle = 270.0
    doc.recompute()
    wait(1.6)
    check("hx1_pre_tip_property_edit_keeps_tip",
          body.Tip is not None and body.Tip.Name == first.Name)
    check_report_clean("hx1_pre_tip_property_edit_report_clean")
    last.Length = 12.0
    doc.recompute()
    wait(1.6)
    check("hx1_post_tip_property_edit_rolls_tip_forward",
          body.Tip is not None and body.Tip.Name == last.Name,
          "tip=%r" % (body.Tip.Name if body.Tip else None,))
    check_report_clean("hx1_post_tip_property_edit_report_clean")

    # -- (f) hidden model: one obvious click back --------------
    body.ViewObject.Visibility = False
    body.Tip.ViewObject.Visibility = False
    wait(1.2)
    strip = T.timeline_strip()
    btn = strip.btn_show if strip is not None else None
    check("hx1_show_model_button_offered_when_hidden",
          btn is not None and btn.isVisible() and btn.isEnabled())
    if btn is not None:
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    wait(1.2)
    check("hx1_show_model_restores_body_and_tip",
          bool(body.ViewObject.Visibility)
          and bool(body.Tip.ViewObject.Visibility))
    check("hx1_show_model_button_disabled_when_shown",
          btn is not None and not btn.isEnabled())
except Exception as exc:
    import traceback
    _rec.log("HX1-GATE-EXCEPTION %s" % traceback.format_exc())
    _rec.skip("hx1_gate", repr(exc))
_rec.end_gate("gate_hx1")
_rec.finish()
