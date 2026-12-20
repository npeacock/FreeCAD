"""verify_f0_gui.py — F0 GUI gates (Xvfb): the shapes-phase gaps as
measured through the guided panels (canonical copy:
ModernDisplayTests/verify_f0_gui.py; corpus copy is a synced mirror).

R-1 (2026-12-11 review): checks are recorded per gate by the shared
gate_harness recorder and compared in finish() against the exact
check-name manifest (check_manifest.json); SKIP records a FAIL;
canvas clicks go through click_at_until (predicate + clear +
jitter + fresh projection + diagnostics); layout is frozen.

Every check asserts the DESIRED behaviour, so at F0 the gap checks
FAIL — that IS the baseline. F1-F13 turn them green one piece at a
time. Raise-proof: never raises; finish() quits the app. Each gate
is a function; a gate that cannot open its panel records the open
check FAIL and returns early (N5) instead of dereferencing a None
panel, and every gate runs inside try/except in main so one gate's
error cannot abort the rest.

Run: HOME=/tmp/f0-gui-home xvfb-run -a -s "-screen 0 1920x1080x24"
  build/debug/bin/FreeCAD verify_f0_gui.py
  (binary: /mnt/data8tb/freecad-dev/freecad-26.3/build/debug/bin/FreeCAD)

Gates:
  G-R1  R-1 repro: sketch never hides after OK; opening a panel
        re-shows a hidden sketch, so face clicks land on the sketch.
  G-DEL delete-guard dialog absent (F13): Std_Delete on Body1 with a
        dependent Body2 shows no warning. The gate matches the F13
        warning dialog by text + buttons (S4), not just any modal.
  G-2L  TwoLengths panel silent one-sided (F4): a 5+3 mm request
        builds one-sided 5 mm with no error.
  G-INC in-canvas input (F6): a floating input appears at the cursor
        on a valid pick; a typed value lands with 0 panel clicks
        (Esc cancels a typed-but-uncommitted value).
  G-PB  parameter binding in the panel (F7): the gate probes for a
        binding affordance (expression entry / parameter picker),
        because typing "=width" into the QDoubleSpinBox cannot work
        (N4). At F0 there is no such control.
  G-SOF new-sketch plane picker offers a face pick (F3): combo
        face entries + canvas pick, end-to-end attach/return/commit
        (1125.0 combo, 1250.0 canvas), non-planar refusal. The old
        whole-window face scan (N6, dialog_mentions_face) is retired
        — the gate now inspects the combo entries and the attach
        record directly.
  G-F2  face-as-profile + pick filter (F2). Sections A-E each build
        their own 10x10x10 block so the volumes are exact:
          A filter (Faces refuses a region, All picks it, Sketch
            regions refuses a face) + Extrude from the top face,
            5 mm -> 1500 mm^3
          B Extrude from a side face (front view), 5 mm -> 1500
          C Pocket from the top face: the default Reversed removes
            nothing (the panel says so), flipped it removes 500
            -> body 500 mm^3
          D Revolve from the top face: auto Cut (the shared rule —
            the tool intersects the base), flipped to Join ->
            3926.99 mm^3
          E Hole / Fillet / Chamfer still accept a face pick
        G-SOF is NOT touched here: the new-sketch plane picker
        still offers no face pick — that is F3's acceptance, and it
        stays FAIL until F3.
  G-F5  revolve axis candidates incl. other sketches (F5). Sections
        A-D, same sketch geometry as the F5 probe (profile XY rect
        (2,0)-(4,2); AxisSketch XY line; AxisSketch2 on the XZ plane
        offset to y=-5):
          A combo enumeration (exact list, no N_Axis) + combo pick
            V_Axis / Edge1 -> 75.3982 + combo refusal (XZ V_Axis)
            + offset-parallel allowed (XZ Edge2 -> 150.7964) +
            canvas refusal (XZ Edge1) + canvas pick equivalence
          B axis picked first, then a non-coplanar profile: the
            axis is dropped with the reason
          C mixed face profile + other-sketch axis -> 3926.99
          D sketch round-trip to an XZ plane drops the axis
        The N_Axis rule is asserted through the shared helper
        (the UI cannot deliver N_Axis: it is never listed and not
        canvas-clickable).
  G-F8  Extrude + Pocket + Revolve option completion (F8).
        Sections A-G, same sketch geometry as the F8 probes:
          A Direction (Extrude): Type offers Up to first / Up to
            face; "Two dimensions" stays disabled (F4 pin); Two
            sides 5+3 -> 800; Length2 only when two-sided;
            Symmetric 10 -> 1000, z -5..5; Midplane checkbox
            mirrors the Direction combo both ways; the new numeric
            fields are registered for parameter binding (F7)
          B Taper (Extrude): +5 deg -> 1185.18, top 138.06; -5 deg
            -> 835.23, top 68.07; tooltip names the convention
            (positive widens); Taper angle 2 only when two-sided;
            two-sided taper 5/10 -> valid, z -5..5
          C UpToFace (Extrude): on a block, 6x6 sketch at (2,2)-(8,8)
            (inside the block's 0..10 footprint), Type Up to face ->
            Length disabled, Select arms the pick, top face click ->
            the internal tool auto-detects a Cut, so a Pocket removes
            the column -> body 640; a vertical face refuses inline
            ("parallel"), a coplanar face refuses ("profile plane"),
            both stay armed with the target kept; Clear waits, OK
            greyed
          D UpToFirst (Extrude): same setup -> Pocket, body 640
          E Start (Extrude): Offset 2 + Length 5 -> own solid
            500, z 2..7; Reference to the top face -> own solid
            500, z 10..15; Start offset is binding-registered
          F Pocket: 20x20x10 base, 10x10 sketch on the top face
            (F3 flow); UpToFace to the bottom face -> body 3000;
            Dimension, Depth 5, Taper 5, Reversed off -> body
            3454.98; taper tooltip; taper + startoffset binding
            registered
          G Revolve Direction: F5 profile, axis Sketch V axis,
            Two sides 90+45 -> 28.27 (9*pi); Angle2 only when
            two-sided (or Type Two angles); Symmetric checks
            Midplane
  G-F9  Hole + Fillet + Chamfer + Shell option completion + Hole
        presets (F9). Sections A-F:
          A Hole cut/thread/drill: Counterbore 866.48, Countersink
            902.09, cosmetic M6 803.65 with the tap-drill status
            (Ø5.00), thread offset greyed (C-SH11), angled drill
            118 deg -> 841.64
          B Hole placement: the three modes offered; Single-point
            centre drag (5,5) -> (7.5,5); Reference lines with no
            lines refuses (OK greyed), one line + 3 mm -> (5,3);
            From sketch adopts a 2-point sketch by canvas point
            click, both points -> 803.65
          C Hole presets: both built-ins offered; M6 clearance /
            counterbore -> 3292.95 on a 20x20x10 block; 1/4-20
            tapped -> UNC / "1/4" / Normal / Ø5.1 -> 3795.72;
            Save/Delete round-trip; Show presets off hides the
            row, the panel still works, and the param is restored
            ON at the end of the section
          D Fillet sets + Full Round: radius type offers Constant /
            Full Round + greyed Chord Length / Variable; tangency
            weight / shape / corner type greyed; tangent chain
            checked + greyed; Full Round face pick on 20x10x12 ->
            2 edges, R4.9, 2193.90; + Add set -> 2 sets, invalid,
            OK greyed, Remove set back to 1; Constant R1 on the
            top face (one face pick) -> 2387.51
          E Chamfer types + flip: corner type / tangent chain
            greyed; Size 2 / Angle enabled only for their type;
            single top-edge pick -> Two distances (2,4) 960.00,
            Distance and Angle (2,30 deg) 988.45, Flip keeps
            988.45 with a "Flipped" status
          F Shell direction + no-face: Inside 424.00, Outside
            564.93, Both t2 988.93 with the "half each side"
            label; tangent chain checked + greyed; no face ->
            status names the would-be hollow (488) and that the
            stock shell does nothing, OK greyed; Both t12 refuses
            ("cannot form a cavity")
        (F10: the three "tangent chain checked + greyed" checks
        above are now the live-box checks — checked, enabled,
        labelled "Tangent chain (pick-time)".)
  G-F10 tangent chain emulation, labelled (F10). Sections A-G:
          A Fillet chain on the slot rim: one rim click -> 4
            edges, chain starts at the picked edge, status names
            the chain + "pick-time", R1 -> 1774.67
          B Chain off: the same click adds 1 edge only (the
            stored list is the single pick; the built solid is
            still 1774.67 — stock propagates, D6 note)
          C Closed loop starts at the pick: an arc-edge click
            (Front view — a Top click resolves the arc midpoint
            to the top face) chains the same 4 edges starting at
            that arc
          D Chamfer chain on the slot rim: 4 edges, 1.0 -> 1760.74
          E Shell face chain on the one-fillet block: top face
            -> 3 faces (top + fillet + side), t1 -> 920.28
          F No re-chain on edit: a committed 4-edge fillet,
            reopened in guided edit, keeps the same 4 edges
            after a radius change (no new expansion)
          G Label: the box reads "Tangent chain (pick-time)" and
            its tooltip names the pick-time-only rule
  G-F11 Pattern + Mirror completion (F11). Sections A-H, same
        fixtures as SH-14 (40x40 block + 2x2 pocket at (1,1);
        40x100 block + centred pocket at (21,49); cylinder r20
        + pocket at (16..18, -1..1)):
          A Second direction: dir1 V occ 3 -> 15880, enable dir2
            (H axis) occ2 2 -> 15760 — the B-sequence, proved by
            the volume (all-at-once would stay 15880)
          B Symmetric: centred pocket occ 3 -> 39880, Symmetric
            on -> 39800 (5 distinct), occ 5 -> 39640 (9 distinct);
            even occ 4 refused inline (OK greyed, status names
            the odd-count rule); Symmetric unchecks dir2
          C Suppression: 3x2 grid shows 6 boxes; unchecking (1,1)
            removes exactly one instance (15760 -> 15800);
            unchecking all greys OK; re-checking one restores it
          D Whole shape: mid-chain pocket + boss, features ->
            15900, Whole shape -> 24020; Mirror whole-shape
            across YZ -> 31920
          E Closed loop (corrected): Circular Extent 360x13 ->
            12046.37 (13 distinct, NO warning); Spacing 30x13 ->
            12086.37 (12 distinct, warning names "12 distinct
            holes"); Spacing 30x12 -> 12086.37, no warning
          F Compute Type row disabled, tooltip names C-SH14;
            high-quantity warning at 75: Cancel reverts the
            count (3) and the volume (15880); Proceed keeps 75
            -> 15840 (4 pockets inside)
          G Occurrences2 binding: "=n2" binds (ExpressionEngine
            shows Parameters.n2); n2 2->3 -> 15640, 3->2 -> 15760
          H Mirror: features across YZ -> 15960 (delta 0, OK
            greyed); Whole shape -> 31920; features across the
            x=20 datum plane -> 15920
        The original is picked by programmatic selection (the
        tree-click path — the panel's _try_feature_pick accepts
        any Part::Feature in the Body); directions come from the
        standard-axis combos (canvas direction picking already
        has coverage from G-F5). Panels open via Gui.runCommand:
        Pattern / Mirror have no strip button (COMMAND_SECTIONS
        lists only the Solid seven + Offset plane + Split Body).
  G-F12 Loft + Sweep + Offset + Split Gui completion (F12).
        Sections A-G, same fixtures as SH-15 (centred 40x40x10
        block; loft circle r10 z=0 -> rect 20x20 z=30; sweep
        profile r5 on YZ + path (0,0)->(50,0) on XZ; edge path
        = the block's top edges, profile 4x4 at x=-20):
          A Loft pick + Ruled/Closed + order + conditions +
            guide: 2 profiles -> 10742.86; Ruled on a 2-profile
            loft changes nothing (no discriminator); 3 profiles
            (circle z0, rect z15, circle z30) smooth 11165.97,
            Ruled 10742.86; out-of-order [z0,z60,z30] greys OK
            with the fold reason, Up reorders to in-order ->
            23153.83; condition "Direction" refused inline
            naming C-SH4 (Takeoff fields show, disabled);
            Guide Type "Rails" shows the guide box disabled
            naming C-SH4
          B Loft Operation flip (centred block + circle r10 at
            (15,0) z0 -> rect x=5..25 z30): Automatic -> Cut
            (auto-detect) 13386.64; Intersect 2613.36; Join
            24129.5; Cut 13386.64; New Body live is the fused
            24129.5 (Piece 7: the separation happens at OK) —
            checkbox offered, OK -> second Body 10742.86
          C Sweep basic + orientation + same-plane refusal:
            straight tube 3926.99; Orientation Parallel hides
            the Taper/Twist box (Mode Fixed, still 3926.99);
            Perpendicular shows it with both spins disabled
            naming C-SH17; same-plane profile+path greys OK
            with the parallel-planes reason
          D Sweep guide rail + sections + edge path: Sweep Type
            "Path + Guide Rail" with no rail greys OK; rail
            picked -> 3803.41; section r8 at x=50 +
            Transformation Multisection -> 6754.42; edge path
            with Chain on: one Edge4 click -> the 4 top edges,
            Right corner -> 21120.0; Transformed greys OK with
            the corner reason
          E Offset Plane methods: Offset from face, Distance 10
            on the top face -> plane at z=20; Plane at Angle 30
            deg about X -> normal (0,-0.5,0.866); Plane Along
            Path, Parameter 0.5 -> (25,0,0)
          F Split Extend: face tool -> Extend enabled, reason
            says the plane is already used; datum-plane tool ->
            Extend disabled, reason names the infinite plane
          G Sweep "Plane Along Path..." button opens the Offset
            Plane panel with Method "Plane Along Path" preset
        Picks are programmatic selections (the tree-click path —
        the panels' observers accept them, proven by the F12
        GUI probe: addSelection(sketch) lands in the Loft
        panel). Panels open via Gui.runCommand: Loft / Sweep
        have no strip button; Offset Plane / Split Body do.
"""
import math
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
import Part
import Sketcher
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

# Shared gate harness: sibling file in the canonical package and in
# every synced corpus mirror.  FreeCAD executes startup scripts
# twice (module pass, then __main__); __file__ is set on both.
_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "f0_gui", "VERIFY_F0_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS", "/tmp/verify_f0_gui.%d.results" % _os.getpid()))
doc = None  # shared across gates; each gate opening a fresh doc assigns it


def log(line):
    _rec.log(line)


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


def skip(where, reason):
    return _rec.skip(where, reason)


def finish():
    _rec.finish()


poll = _harness.poll


def vis(obj):
    try:
        return obj.ViewObject.Visibility
    except Exception:
        return "?"


def strip_button(command):
    mw = Gui.getMainWindow()
    for b in mw.findChildren(QtWidgets.QPushButton):
        if b.objectName() == "ModernStrip_" + command:
            return b
    return None




def strip_more_menu():
    mw = Gui.getMainWindow()
    return mw.findChild(QtWidgets.QMenu, "ModernStrip_MoreMenu")


def open_overflow():
    """Open the strip More menu (R-2 shown-subset model) and
    return it.  Hidden tools are reached through here, the same
    path a user takes."""
    mw = Gui.getMainWindow()
    more = mw.findChild(QtWidgets.QPushButton, "ModernStrip_More")
    if more is None:
        return None
    menu = strip_more_menu()
    if menu is not None and menu.isVisible():
        return menu
    QTest.mouseClick(more, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(400)
    Gui.updateGui()
    return strip_more_menu()


def overflow_action(command):
    menu = open_overflow()
    if menu is None:
        return None
    for action in menu.actions():
        if action.data() == command:
            return action
    return None


def overflow_commands_now():
    menu = open_overflow()
    if menu is None:
        return []
    return [a.data() for a in menu.actions() if a.data()]


def click_overflow(command):
    action = overflow_action(command)
    if action is None:
        return False
    action.trigger()
    Gui.updateGui()
    time.sleep(0.4)
    Gui.updateGui()
    return True


def open_settings():
    """Open the strip Settings popup (the seven D8 toggles live
    there since R-2) and return its menu."""
    mw = Gui.getMainWindow()
    button = mw.findChild(QtWidgets.QPushButton,
                          "ModernStrip_Settings")
    if button is None:
        return None
    menu = mw.findChild(QtWidgets.QMenu,
                        "ModernStrip_SettingsMenu")
    if menu is not None and menu.isVisible():
        return menu
    QTest.mouseClick(button, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(400)
    Gui.updateGui()
    return mw.findChild(QtWidgets.QMenu,
                        "ModernStrip_SettingsMenu")


def click_settings_toggle(object_name):
    """Click a D8 toggle in the Settings popup, then close the
    popup.  Returns True when the toggle was clicked."""
    mw = Gui.getMainWindow()
    menu = open_settings()
    toggle = mw.findChild(QtWidgets.QPushButton, object_name)
    if toggle is None or not toggle.isVisible():
        return False
    QTest.mouseClick(toggle, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    if menu is not None:
        menu.hide()
    Gui.updateGui()
    return True


def click_strip(command):
    QTest.qWait(300)
    Gui.updateGui()
    btn = strip_button(command)
    if btn is None:
        return False
    if not btn.isVisible():
        # R-2: the tool is not in the shown subset — reach it
        # through the More overflow, the user's path.
        return click_overflow(command)
    QTest.mouseClick(btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.4)
    if Gui.Control.activeTaskDialog() is None:
        btn2 = strip_button(command)
        if btn2 is not None:
            btn2.click()
            Gui.updateGui()
            time.sleep(0.4)
    return True


def ok_button():
    return __import__("ModernDisplayGuided")._find_ok_button()


def _settle_ok_button(timeout_s=3.0):
    streak = []
    end = time.time() + timeout_s
    while time.time() < end:
        try:
            btn = ok_button()
            if btn is None:
                return None
            sig = (id(btn), btn.isEnabled(), btn.isVisible(),
                   btn.geometry().getRect())
        except Exception:
            return None
        streak.append(sig)
        if len(streak) > 5:
            streak.pop(0)
        if len(streak) == 5 and len(set(streak)) == 1:
            return btn
        QTest.qWait(100)
        Gui.updateGui()
    return None


def click_ok(max_attempts=3):
    for _ in range(max_attempts):
        btn = _settle_ok_button()
        if btn is None or not btn.isEnabled():
            return False
        QTest.mouseClick(btn, QtCore.Qt.LeftButton)
        Gui.updateGui()
        time.sleep(0.5)
        if Gui.Control.activeTaskDialog() is None:
            return True
    return Gui.Control.activeTaskDialog() is None


gl_widget = _harness.gl_widget


def click_at(point3d, view="Top", predicate=None, clear=None,
             panel=None, label=""):
    """Click the 3D point in the canvas until ``predicate`` holds
    (default: non-empty selection).  ``view`` is the camera
    ("Top" default — the F2 side-face gate uses "Front", where a
    +/-Y face is front-most instead of edge-on).  Flaky edge picks
    pass a panel-state predicate + the panel Clear path so a
    wrong-kind pick retries instead of flaking (R-1)."""
    return _harness.click_at_until(
        _rec, point3d, view=view, predicate=predicate, clear=clear,
        panel=panel, label=label or ("click_at %r %s" % (point3d, view)))


def rect(sk, x0, y0, x1, y1):
    i0 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y0, 0),
                                         App.Vector(x1, y0, 0)), False)
    i1 = sk.addGeometry(Part.LineSegment(App.Vector(x1, y0, 0),
                                         App.Vector(x1, y1, 0)), False)
    i2 = sk.addGeometry(Part.LineSegment(App.Vector(x1, y1, 0),
                                         App.Vector(x0, y1, 0)), False)
    i3 = sk.addGeometry(Part.LineSegment(App.Vector(x0, y1, 0),
                                         App.Vector(x0, y0, 0)), False)
    sk.addConstraint(Sketcher.Constraint("Coincident", i0, 2, i1, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i1, 2, i2, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i2, 2, i3, 1))
    sk.addConstraint(Sketcher.Constraint("Coincident", i3, 2, i0, 1))


def find_combo_with_text(text):
    """A QComboBox in the active task dialog whose items include text."""
    dlg = Gui.Control.activeTaskDialog()
    if dlg is None:
        return None
    mw = Gui.getMainWindow()
    for combo in mw.findChildren(QtWidgets.QComboBox):
        if not combo.isVisible():
            continue
        items = [combo.itemText(i) for i in range(combo.count())]
        if any(text.lower() in it.lower() for it in items):
            return combo
    return None


def close_any_dialog():
    """Close whatever dialog / sketch edit is open (resetEdit +
    closeDialog, as the old G-SOF tail did), then wait for the
    task dialog to clear."""
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=3.0)


def _top_face_entry(panel):
    """(index, (obj, sub)) of the plane-combo entry whose face has
    outward normal +Z and the greatest centre z — the top face,
    resolved by geometry, never by assumed subname order (F0 §4
    finding 4). None when no +Z face is offered."""
    best = None
    for i, (label, support) in enumerate(
            getattr(panel, "_plane_entries", [])):
        if support is None or len(support) != 2:
            continue
        obj, sub = support
        if not isinstance(sub, str) or not sub.startswith("Face"):
            continue
        try:
            face = obj.getSubObject(sub)
            u0, u1, v0, v1 = face.ParameterRange
            n = face.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
            com = face.CenterOfMass
        except Exception:
            continue
        if abs(n.x) < 1e-6 and abs(n.y) < 1e-6 and n.z > 0.999:
            if best is None or com.z > best[2]:
                best = (i, (obj, sub), com.z)
    if best is None:
        return None
    return best[0], best[1]


def _attach_record(sk):
    """(ok, info) for a face-attached sketch: MapMode FlatFace,
    AttachmentSupport naming a Face sub, and the placement z.
    The support face's outward normal must be +Z. Returns the
    placement z so the caller can compare it with the face's plane."""
    try:
        sup = sk.AttachmentSupport
        subs = sup[0][1]
        subname = subs[0] if isinstance(subs, (list, tuple)) else subs
        face = sup[0][0].getSubObject(subname)
        u0, u1, v0, v1 = face.ParameterRange
        n = face.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
        ok = (sk.MapMode == "FlatFace"
              and isinstance(subname, str)
              and subname.startswith("Face")
              and abs(n.x) < 1e-6 and abs(n.y) < 1e-6 and n.z > 0.999)
        info = ("MapMode=%s Support=%s z=%.2f normal=%s"
                % (sk.MapMode, sup, sk.Placement.Base.z, n))
        return ok, info, sk.Placement.Base.z
    except Exception as exc:
        return False, "read failed: %r" % (exc,), None


def _panel_widget(panel):
    """The QWidget behind a guided panel object. Guided panels are
    plain Python objects (GuidedPanelBase) — they expose no
    findChildren; their form is the QWidget (self.form). Returns
    None when there is no widget to scan (callers treat that as
    "no control found", not an error)."""
    if panel is None:
        return None
    form = getattr(panel, "form", None)
    if form is not None:
        return form
    if isinstance(panel, QtWidgets.QWidget):
        return panel
    return None


def dialog_mentions_face(panel):
    """Whether the new-sketch plane picker offers a face pick (N6).

    Scoped to the guided panel's own widgets plus any visible dialog
    it opened — the old whole-main-window scan matched unrelated
    widgets (tree, status bar) mentioning "face". A whole word
    (\\bface\\b) so "Interface" and "Surface" do NOT match."""
    import re as _re
    roots = []
    pw = _panel_widget(panel)
    if pw is not None:
        roots.append(pw)
    mw = Gui.getMainWindow()
    for w in mw.findChildren(QtWidgets.QDialog):
        if w.isVisible():
            roots.append(w)
    types = (QtWidgets.QPushButton, QtWidgets.QLabel, QtWidgets.QComboBox,
             QtWidgets.QRadioButton, QtWidgets.QCheckBox)
    for root in roots:
        for w in [root] + root.findChildren(QtWidgets.QWidget):
            if not isinstance(w, types) or not w.isVisible():
                continue
            try:
                t = w.text()
            except Exception:
                continue
            if t and _re.search(r"\bface\b", t, _re.I):
                return True
    return False


def find_delete_warning_dialog():
    """The F13 warning dialog (S4): a visible modal QDialog whose text
    names the dependency (Body2 / Revolution / 'depend') AND whose
    buttons offer Remove / Delete Anyway / Cancel. Matching ANY modal
    is not enough — an unrelated dialog must not satisfy the gate."""
    mw = Gui.getMainWindow()
    for w in mw.findChildren(QtWidgets.QDialog):
        if not (w.isVisible() and w.isModal()):
            continue
        texts = []
        for c in w.findChildren(QtWidgets.QWidget):
            try:
                t = c.text()
            except Exception:
                t = ""
            if t:
                texts.append(t)
        blob = " ".join(texts)
        names_dep = any(k in blob
                        for k in ("depend", "Body2", "Revolution"))
        btns = [c.text() for c in w.findChildren(QtWidgets.QPushButton)]
        has_cancel = any("cancel" in b.lower() for b in btns)
        has_remove = any(("remove" in b.lower()
                          or "delete anyway" in b.lower()) for b in btns)
        if names_dep and has_cancel and has_remove:
            return w
    return None


def _find_binding_control(panel):
    """A parameter-binding affordance in the guided panel (N4): a
    QLineEdit that is NOT a spinbox's internal editor (an expression
    entry), or a button mentioning Parameter / Expression / fx.
    Returns the widget or None."""
    root = _panel_widget(panel)
    if root is None:
        return None
    for le in root.findChildren(QtWidgets.QLineEdit):
        if not le.isVisible():
            continue
        in_spin = False
        p = le.parent()
        while p is not None:
            if isinstance(p, QtWidgets.QAbstractSpinBox):
                in_spin = True
                break
            p = p.parent()
        if not in_spin:
            return le
    for b in root.findChildren(QtWidgets.QPushButton):
        t = b.text() or ""
        if b.isVisible() and any(k in t.lower() for k in
                                 ("param", "expression", "fx")):
            return b
    return None


# ---------------------------------------------------------------- G-R1 --
def gate_r1():
    """R-1 repro: sketch never hides after OK; opening a panel
    re-shows a hidden sketch, so face clicks land on the sketch."""
    global doc
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_r1_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-r1', 'Extrude panel did not open')
        return
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    sk = panel._edit_sketch
    check("g_r1_sketch_created", sk is not None)
    if sk is None:
        skip('g-r1', 'no sketch was created')
        return
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    returned = poll(lambda: G._active_panel is not None
                    and Gui.Control.activeTaskDialog() is not None,
                    timeout=8.0)
    check("g_r1_returned_to_panel", returned)
    panel = G._active_panel
    if panel is None:
        skip('g-r1', 'did not return to the panel after the sketch')
        return
    sel = click_at(App.Vector(5, 5, 0))
    check("g_r1_region_click_internalface",
          any("InternalFace" in s for _n, s in sel), "sel=%s" % (sel,))
    panel.length_spin.selectAll()
    QTest.keyClicks(panel.length_spin, "10")
    Gui.updateGui()
    poll(lambda: panel is not None and panel.feature is not None
         and panel.feature.isValid()
         and abs(panel.feature.Shape.Volume - 1000.0) < 1e-6, timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    pad = doc.getObject("Pad")
    check("g_r1_pad_1000", pad is not None
          and abs(pad.Shape.Volume - 1000.0) < 1e-6)
    # THE R-1 CHECKS (desired behaviour — FAIL at F0):
    check("g_r1_sketch_hidden_after_ok", vis(sk) is False,
          "sketch visible=%s after OK" % vis(sk))
    try:
        sk.ViewObject.Visibility = False
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.3)
    click_strip("Modern_Revolve")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_r1_revolve_panel_open", panel is not None)
    check("g_r1_panel_does_not_reshow_sketch", vis(sk) is False,
          "sketch visible=%s after opening Revolve" % vis(sk))
    sel = click_at(App.Vector(5, 5, 10))
    log("G-R1 top-face click sel=%s" % (sel,))
    check("g_r1_face_click_reaches_panel",
          any("Face" in s for _n, s in sel), "sel=%s" % (sel,))
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)


# ---------------------------------------------------------------- G-DEL --
def gate_del():
    """Body2 (copied-profile sketch + Revolution) depends on Body1's
    sketch via the Revolution's AXIS. Std_Delete on Body1 must warn
    (Remove / Delete Anyway / Cancel) — at F0 it does not. Post-delete
    reads are guarded (S3): a deleted object raises, so an abort here
    must not skip the later gates.

    The profile is a copied 10x10 sketch in Body2, NOT a ShapeBinder:
    a binder cannot carry a region profile (InternalFaceN is not a
    valid binder sub; the binder goes Invalid with a null shape and
    the setup check fails for the wrong reason — same finding as the
    headless SH-4 case). The AXIS reference is the dependency that
    the delete breaks."""
    sk = doc.getObject("Sketch")
    body2 = doc.addObject("PartDesign::Body", "Body2")
    sk2 = doc.addObject("Sketcher::SketchObject", "Sketch2")
    body2.addObject(sk2)
    rect(sk2, 0, 0, 10, 10)
    doc.recompute()
    face = None
    for i, f in enumerate(sk2.InternalShape.Faces):
        if abs(f.Area - 100.0) < 1.0:
            face = "InternalFace%d" % (i + 1)
            break
    rev = doc.addObject("PartDesign::Revolution", "Revolution")
    body2.addObject(rev)
    rev.Profile = (sk2, [face] if face is not None else ["InternalFace1"])
    rev.ReferenceAxis = (sk, ["Edge1"])
    rev.Angle = 360.0
    doc.recompute()
    try:
        setup_ok = (rev.isValid()
                    and abs(body2.Shape.Volume - 3141.59) < 0.5)
        setup_vol = body2.Shape.Volume
    except Exception:
        setup_ok = False
        setup_vol = None
    check("g_del_setup_body2_valid", setup_ok, "vol=%s" % (setup_vol,))
    body1 = doc.getObject("Body")
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(body1)
    Gui.runCommand("Std_Delete")
    Gui.updateGui()
    time.sleep(1.0)
    dlg = find_delete_warning_dialog()
    check("g_del_warning_dialog_shown", dlg is not None,
          "no warning dialog appeared on Std_Delete of a depended-on Body")
    if dlg is not None:
        try:
            dlg.reject()
        except Exception:
            pass
    Gui.updateGui()
    time.sleep(0.5)
    try:
        st_after = list(rev.State)
        invalid_after = "Invalid" in st_after
    except Exception:
        st_after = "?"
        invalid_after = False
    check("g_del_revolution_invalid_after_delete", invalid_after,
          "state=%s" % (st_after,))
    try:
        stale_vol = rev.Shape.Volume
    except Exception:
        stale_vol = None
    check("g_del_stale_volume_still_reads_old",
          stale_vol is not None and abs(stale_vol - 3141.59) < 0.5,
          "stale vol=%s (D6: never trust Shape alone)" % (stale_vol,))


# ---------------------------------------------------------------- G-F13 --
def _f13_click_dialog_button(dlg, text):
    """Click a QPushButton with the given text inside a dialog.
    Returns True when the button was found and clicked."""
    for b in dlg.findChildren(QtWidgets.QPushButton):
        try:
            if b.text() == text and b.isVisible():
                QTest.mouseClick(b, QtCore.Qt.LeftButton)
                Gui.updateGui()
                time.sleep(0.5)
                return True
        except Exception:
            continue
    return False


def _f13_build_dependent_doc(name):
    """Fresh doc: Body1 (10x10 Pad) + Body2 (copied 10x10 sketch +
    Revolution on Body1's sketch Edge1). Returns
    (doc, body1, body2, rev)."""
    doc = App.newDocument(name)
    body1 = doc.addObject("PartDesign::Body", "Body")
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body1.addObject(sk)
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body1.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    body1.Tip = pad
    doc.recompute()
    body2 = doc.addObject("PartDesign::Body", "Body2")
    sk2 = doc.addObject("Sketcher::SketchObject", "Sketch2")
    body2.addObject(sk2)
    rect(sk2, 0, 0, 10, 10)
    doc.recompute()
    face = None
    for i, f in enumerate(sk2.InternalShape.Faces):
        if abs(f.Area - 100.0) < 1.0:
            face = "InternalFace%d" % (i + 1)
            break
    rev = doc.addObject("PartDesign::Revolution", "Revolution")
    body2.addObject(rev)
    rev.Profile = (sk2, [face] if face is not None else ["InternalFace1"])
    rev.ReferenceAxis = (sk, ["Edge1"])
    rev.Angle = 360.0
    doc.recompute()
    return doc, body1, body2, rev


def _f13_delete_body(doc, body):
    """Std_Delete on a Body, the way the user does it; returns the
    warning dialog (or None) once it has had a chance to appear."""
    try:
        App.setActiveDocument(doc.Name)
    except Exception:
        pass
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(body)
    Gui.runCommand("Std_Delete")
    Gui.updateGui()
    time.sleep(1.0)
    Gui.updateGui()
    return find_delete_warning_dialog()


def _f13_dialog_text(dlg):
    try:
        return " ".join(
            [c.text() for c in dlg.findChildren(QtWidgets.QWidget)
             if hasattr(c, "text") and c.text()])
    except Exception:
        return ""


def gate_f13():
    """F13 delete protection: the post-delete repair dialog (Remove /
    Delete Anyway / Cancel). The guard is a document observer, so the
    dialog appears only AFTER Std_Delete returns (the observer's
    0 ms timer fires on the next event-loop pass) — shown with
    show(), never exec(). Sub 1: dialog appears, names the
    dependent, hides the stale shape, Remove restores everything.
    Sub 2: Delete Anyway keeps the deletion and the stale shape
    stays hidden. Sub 3: Cancel dismisses and the deletion stands.
    Sub 4: stock mode (PartDesign workbench) = no dialog. Sub 5:
    D8 off = no dialog, and the strip toggle follows the parameter.
    Sub 6: a face-reference dependent is named. Sub 7: while a
    guided panel is active the guard stays silent. Sub 8: deleting
    a post-Tip feature scrubs the rollback set (F11 segfault rule)
    and the doc survives the next poll ticks."""
    # ---- sub 1: dialog appears; Remove restores ----
    doc, body1, body2, rev = _f13_build_dependent_doc("F13-Gate")
    try:
        setup_ok = (rev.isValid()
                    and abs(body2.Shape.Volume - 3141.59) < 0.5)
    except Exception:
        setup_ok = False
    check("g_f13_setup_body2_valid", setup_ok)
    dlg = _f13_delete_body(doc, body1)
    check("g_f13_dialog_shown", dlg is not None,
          "no warning dialog appeared on Std_Delete of a depended-on Body")
    if dlg is not None:
        check("g_f13_dialog_names_revolution",
              "Revolution" in _f13_dialog_text(dlg),
              "dialog text does not name the dependent")
        check("g_f13_stale_hidden_while_dialog", vis(rev) is False,
              "Invalid Revolution still visible with the dialog up")
        check("g_f13_remove_button_clickable",
              _f13_click_dialog_button(dlg, "Remove"))
        restored = poll(lambda: doc.getObject("Body") is not None,
                        timeout=5.0)
        check("g_f13_remove_restores_body", restored)
        try:
            rev_ok = rev.isValid()
            rev_vol = rev.Shape.Volume
            rev_vis = vis(rev)
        except Exception:
            rev_ok = False
            rev_vol = None
            rev_vis = "?"
        check("g_f13_remove_restores_rev_valid", rev_ok)
        check("g_f13_remove_restores_rev_vol",
              rev_vol is not None and abs(rev_vol - 3141.59) < 0.5,
              "vol=%s" % (rev_vol,))
        check("g_f13_remove_restores_rev_visible", rev_vis is True,
              "vis=%s" % (rev_vis,))
    # ---- sub 2: Delete Anyway keeps the deletion, hides stale ----
    if doc.getObject("Body") is not None:
        dlg = _f13_delete_body(doc, doc.getObject("Body"))
        check("g_f13_dialog_shown_again", dlg is not None)
        if dlg is not None:
            check("g_f13_anyway_button_clickable",
                  _f13_click_dialog_button(dlg, "Delete Anyway"))
            gone = poll(lambda: doc.getObject("Body") is None,
                        timeout=5.0)
            check("g_f13_anyway_keeps_deletion", gone)
            try:
                inv = "Invalid" in list(rev.State)
                rev_vis = vis(rev)
            except Exception:
                inv = False
                rev_vis = "?"
            check("g_f13_anyway_rev_invalid", inv)
            check("g_f13_anyway_stale_hidden", rev_vis is False,
                  "Invalid Revolution still visible after Delete Anyway")
    # ---- sub 3: Cancel dismisses, deletion stands ----
    try:
        doc.undo()
        doc.recompute()
    except Exception:
        pass
    if doc.getObject("Body") is not None:
        dlg = _f13_delete_body(doc, doc.getObject("Body"))
        check("g_f13_dialog_shown_third", dlg is not None)
        if dlg is not None:
            check("g_f13_cancel_button_clickable",
                  _f13_click_dialog_button(dlg, "Cancel"))
            gone = poll(lambda: doc.getObject("Body") is None,
                        timeout=5.0)
            check("g_f13_cancel_leaves_deletion", gone)
            try:
                inv = "Invalid" in list(rev.State)
            except Exception:
                inv = False
            check("g_f13_cancel_rev_invalid", inv)
    # ---- sub 4: stock mode = no dialog ----
    try:
        doc.undo()
        doc.recompute()
    except Exception:
        pass
    if doc.getObject("Body") is not None:
        Gui.activateWorkbench("PartDesignWorkbench")
        Gui.updateGui()
        time.sleep(0.5)
        dlg = _f13_delete_body(doc, doc.getObject("Body"))
        check("g_f13_stock_mode_no_dialog", dlg is None,
              "guard warned outside Modern Display mode")
        Gui.activateWorkbench("ModernDisplayWorkbench")
        Gui.updateGui()
        time.sleep(0.5)
        try:
            doc.undo()
            doc.recompute()
        except Exception:
            pass
    # ---- sub 5: D8 off = no dialog; strip toggle follows ----
    if doc.getObject("Body") is not None:
        F.set_delete_guard(False)
        toggle_off = poll(
            lambda: (strip_button("DeleteGuard") is not None
                     and not strip_button("DeleteGuard").isChecked()),
            timeout=3.0)
        check("g_f13_strip_toggle_follows_param", toggle_off,
              "Delete guard strip toggle did not follow the off parameter")
        dlg = _f13_delete_body(doc, doc.getObject("Body"))
        check("g_f13_guard_off_no_dialog", dlg is None,
              "guard warned with the D8 switch off")
        try:
            doc.undo()
            doc.recompute()
        except Exception:
            pass
        F.set_delete_guard(True)
        poll(lambda: (strip_button("DeleteGuard") is not None
                      and strip_button("DeleteGuard").isChecked()),
             timeout=3.0)
    try:
        App.closeDocument(doc.Name)
    except Exception:
        pass
    # ---- sub 6: a face-reference dependent is named ----
    doc6 = App.newDocument("F13-Gate6")
    try:
        b1 = doc6.addObject("PartDesign::Body", "Body")
        s1 = doc6.addObject("Sketcher::SketchObject", "Sketch")
        b1.addObject(s1)
        rect(s1, 0, 0, 10, 10)
        doc6.recompute()
        p1 = doc6.addObject("PartDesign::Pad", "Pad")
        b1.addObject(p1)
        p1.Profile = s1
        p1.Length = 10.0
        doc6.recompute()
        b1.Tip = p1
        doc6.recompute()
        top = None
        for i, f in enumerate(p1.Shape.Faces):
            if abs(f.Area - 100.0) < 1.0 and \
                    abs(f.CenterOfMass.z - 10.0) < 0.5:
                top = "Face%d" % (i + 1)
                break
        b2 = doc6.addObject("PartDesign::Body", "Body2")
        p2 = doc6.addObject("PartDesign::Pad", "Pad2")
        b2.addObject(p2)
        p2.Profile = (p1, [top] if top is not None else ["Face6"])
        p2.Length = 5.0
        doc6.recompute()
        check("g_f13_face_setup_pad2_valid", p2.isValid())
        dlg = _f13_delete_body(doc6, b1)
        check("g_f13_face_dialog_shown", dlg is not None)
        if dlg is not None:
            check("g_f13_face_dialog_names_pad2",
                  "Pad2" in _f13_dialog_text(dlg),
                  "dialog text does not name the face-ref dependent")
            _f13_click_dialog_button(dlg, "Remove")
            restored = poll(lambda: doc6.getObject("Body") is not None,
                            timeout=5.0)
            check("g_f13_face_remove_restores", restored)
    finally:
        try:
            App.closeDocument(doc6.Name)
        except Exception:
            pass
    # ---- sub 7: guided panel active = guard stays silent ----
    doc7, body1, body2, rev = _f13_build_dependent_doc("F13-Gate7")
    try:
        click_strip("Modern_Extrude")
        Gui.updateGui()
        time.sleep(0.5)
        check("g_f13_panel_open", G._active_panel is not None,
              "Extrude panel did not open for the panel-active check")
        if G._active_panel is not None:
            doc7.openTransaction("Delete")
            try:
                doc7.removeObject("Sketch")
                doc7.removeObject("Pad")
                doc7.removeObject("Body")
            finally:
                doc7.commitTransaction()
            doc7.recompute()
            Gui.updateGui()
            time.sleep(1.5)
            Gui.updateGui()
            dlg = find_delete_warning_dialog()
            check("g_f13_panel_active_no_dialog", dlg is None,
                  "guard warned while a guided panel was active")
            check("g_f13_panel_active_delete_landed",
                  doc7.getObject("Body") is None,
                  "the API delete did not land while the panel was open")
        close_any_dialog()
    finally:
        try:
            App.closeDocument(doc7.Name)
        except Exception:
            pass
    # ---- sub 8: post-Tip delete scrubs the rollback set ----
    doc8 = App.newDocument("F13-Gate8")
    try:
        import ModernDisplayTimeline as T
        b = doc8.addObject("PartDesign::Body", "Body")
        s = doc8.addObject("Sketcher::SketchObject", "Sketch")
        b.addObject(s)
        rect(s, 0, 0, 10, 10)
        doc8.recompute()
        p = doc8.addObject("PartDesign::Pad", "Pad")
        b.addObject(p)
        p.Profile = s
        p.Length = 10.0
        doc8.recompute()
        b.Tip = p
        doc8.recompute()
        pat = doc8.addObject("PartDesign::LinearPattern", "Pattern")
        b.addObject(pat)
        pat.Originals = [p]
        pat.Direction = (s, ["V_Axis"])
        pat.Length = 20.0
        pat.Occurrences = 2
        doc8.recompute()
        check("g_f13_rollback_setup_pattern_post_tip",
              b.Tip is not None and b.Tip.Name == "Pad" and pat.isValid(),
              "Tip=%s pat valid=%s" % (b.Tip.Name if b.Tip else None,
                                       pat.isValid()))
        in_cache = poll(
            lambda: "Pattern" in T.rollback_excluded_names(doc8),
            timeout=5.0)
        check("g_f13_rollback_poll_wrote_pattern", in_cache,
              "the poll never wrote the post-Tip Pattern into the set")
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(pat)
        Gui.runCommand("Std_Delete")
        Gui.updateGui()
        time.sleep(1.0)
        Gui.updateGui()
        check("g_f13_rollback_pattern_gone",
              doc8.getObject("Pattern") is None)
        check("g_f13_rollback_scrubbed",
              "Pattern" not in T.rollback_excluded_names(doc8),
              "deleted Pattern still in the rollback cache")
        time.sleep(2.0)
        Gui.updateGui()
        doc8.recompute()
        try:
            tip_ok = b.Tip is not None and b.Tip.isValid()
        except Exception:
            tip_ok = False
        check("g_f13_rollback_no_crash_after_poll", tip_ok,
              "the doc did not survive the poll ticks after the delete")
    finally:
        try:
            App.closeDocument(doc8.Name)
        except Exception:
            pass
    # No dialog may be left open behind us (a modal one would block
    # every later gate's strip click).
    try:
        dlg = find_delete_warning_dialog()
        if dlg is not None:
            dlg.reject()
            Gui.updateGui()
            time.sleep(0.5)
    except Exception:
        pass


# ---------------------------------------------------------------- G-2L --
def gate_2l():
    """Fresh doc; guided Extrude, Type "Two dimensions", 5 + 3 mm.
    F4 (D6): the panel fails LOUD — the option is greyed with the
    reason, OK is greyed after a programmatic selection, the status
    names the failure, and the dialog stays open with nothing
    committed. At F0 it built one-sided 5 mm, silently."""
    global doc
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_2l_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-2l', 'Extrude panel did not open')
        return
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    sk = panel._edit_sketch
    if sk is None:
        skip('g-2l', 'no sketch was created')
        return
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    poll(lambda: G._active_panel is not None
         and Gui.Control.activeTaskDialog() is not None, timeout=8.0)
    panel = G._active_panel
    if panel is None:
        skip('g-2l', 'did not return to the panel after the sketch')
        return
    sel = click_at(App.Vector(5, 5, 0))
    combo = find_combo_with_text("Two dimensions")
    check("g_2l_two_dimensions_choice_exists", combo is not None)
    two_dim_disabled = None
    if combo is not None:
        idx = combo.findText("Two dimensions")
        try:
            item = combo.model().item(idx)
            two_dim_disabled = (item is not None
                                and not item.isEnabled())
        except Exception as e:
            two_dim_disabled = "model.item error: %s" % e
        # F4: the option is greyed with the reason; a programmatic
        # selection still exercises the _is_valid/_apply_params
        # backstop, which is the point of the rest of this gate.
        check("g_2l_option_disabled", two_dim_disabled is True,
              "item enabled=%s" % (
                  not two_dim_disabled
                  if isinstance(two_dim_disabled, bool)
                  else two_dim_disabled))
        combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    panel.length_spin.selectAll()
    QTest.keyClicks(panel.length_spin, "5")
    Gui.updateGui()
    # Second length field: the panel's length2 spinbox if it has one.
    len2 = getattr(panel, "length2_spin", None)
    if len2 is None:
        len2 = getattr(panel, "second_length_spin", None)
    if len2 is not None:
        len2.selectAll()
        QTest.keyClicks(len2, "3")
        Gui.updateGui()
    check("g_2l_second_length_field_present", len2 is not None)
    time.sleep(0.4)
    Gui.updateGui()
    btn = ok_button()
    check("g_2l_ok_disabled_after_select",
          btn is not None and not btn.isEnabled(),
          "OK enabled=%s" % (btn.isEnabled() if btn else None))
    status = ""
    try:
        status = panel.status_label.text()
    except Exception as e:
        status = "read error: %s" % e
    check("g_2l_status_names_failure",
          "Two dimensions" in status and "not available yet" in status,
          "status=%s" % status[:120])
    apply_err = getattr(panel, "_apply_error", "<no such attr>")
    check("g_2l_apply_error_set",
          isinstance(apply_err, str) and "Two dimensions" in apply_err,
          "apply_error=%s" % (str(apply_err)[:120],))
    clicked = click_ok()
    check("g_2l_ok_click_refused", clicked is False)
    time.sleep(0.5)
    Gui.updateGui()
    check("g_2l_dialog_stays_open",
          Gui.Control.activeTaskDialog() is not None)
    pad = doc.getObject("Pad")
    # Nothing committed: the dialog is still open and the live-preview
    # Pad keeps its previous valid one-sided Length state (10 mm) —
    # the 5+3 request never became a pad. (Pre-F4 this gate's final
    # check read the pad state after OK; post-F4 the loud outcome is
    # the dialog staying open with OK greyed.)
    check("g_2l_fails_loud_not_one_sided_5mm",
          Gui.Control.activeTaskDialog() is not None
          and pad is not None and pad.Type == "Length",
          "pad type=%s valid=%s vol=%s" % (
              pad.Type if pad is not None else None,
              pad.isValid() if pad is not None else None,
              pad.Shape.Volume if pad is not None and pad.Shape
              and not pad.Shape.isNull() else None))
    # Close the still-open dialog so the next gate starts clean.
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.4)


# ---------------------------------------------------------------- G-INC --
def overlay_field():
    """The visible in-canvas overlay field, or None (F6)."""
    w = gl_widget()
    if w is None:
        return None
    for le in w.findChildren(QtWidgets.QLineEdit):
        if le.isVisible():
            return le
    return None


def overlay_box_pos():
    f = overlay_field()
    if f is None:
        return None
    box = f.parent()
    return (box.x(), box.y())


def projected(point3d):
    v = Gui.ActiveDocument.ActiveView
    px = v.getPointOnViewport(point3d)
    try:
        x, y = int(px[0]), int(px[1])
    except Exception:
        x, y = int(px.x), int(px.y)
    gl = gl_widget()
    h = gl.height() if gl is not None else 1080
    w = gl.width() if gl is not None else 1920
    if w < h:
        k = w / float(h)
        x = w / 2.0 + (x - w / 2.0) * k
        y = h / 2.0 + (y - h / 2.0) * k
    return (x, h - y)


def _inc_setup_extrude():
    """Fresh doc + Extrude panel with a drawn 10x10 rect, returned
    to the panel (the G-INC doc flow). Returns the panel or None."""
    global doc
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    if panel is None:
        return None
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    sk = panel._edit_sketch
    if sk is None:
        return None
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    poll(lambda: G._active_panel is not None
         and Gui.Control.activeTaskDialog() is not None, timeout=8.0)
    return G._active_panel


def gate_inc():
    """In-canvas numeric input (F6): a floating input appears at
    the cursor on a valid pick, so a value can be typed at the cursor
    with 0 panel clicks (strip open + region click = 2 clicks to a
    typed value, pick -> typed value ~0.7 s). Esc cancels a
    typed-but-uncommitted value. Replaces the F0 baseline (no
    floating input; the Length spinbox auto-focused)."""
    global doc
    # Session 1: Esc cancels a typed-but-uncommitted value.
    panel = _inc_setup_extrude()
    check("g_inc_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-inc', 'Extrude panel did not open')
        return
    sel = click_at(App.Vector(5, 5, 0))
    f = overlay_field()
    check("g_inc_overlay_visible", f is not None)
    check("g_inc_overlay_field_focused",
          f is not None and f.hasFocus())
    proj = projected(App.Vector(5, 5, 0))
    pos = overlay_box_pos()
    if pos is not None and proj is not None:
        dx, dy = abs(pos[0] - proj[0]), abs(pos[1] - proj[1])
        check("g_inc_overlay_at_cursor", dx <= 60 and dy <= 60,
              "box=%s proj=%s" % (pos, proj))
    else:
        check("g_inc_overlay_at_cursor", False,
              "box=%s proj=%s" % (pos, proj))
    if f is not None:
        QTest.keyClicks(f, "30")
        Gui.updateGui()
        time.sleep(0.2)
        QTest.keyClick(f, QtCore.Qt.Key_Escape)
        Gui.updateGui()
        time.sleep(0.3)
        check("g_inc_esc_hides", overlay_field() is None)
        check("g_inc_esc_length_unchanged",
              abs(float(panel.length_spin.value()) - 10.0) < 0.01,
              "length=%s" % (panel.length_spin.value(),))
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)
    # Session 2: the typed value lands with no click into the panel.
    # (A fresh session: after Esc the preview solid covers the region,
    # so a re-click would hit the Pad face — the re-show handle, not
    # the region — and the counted flow restarts from a new panel.)
    panel = _inc_setup_extrude()
    check("g_inc_extrude_panel_open_2", panel is not None)
    if panel is None:
        skip('g-inc', 'second Extrude panel did not open')
        return
    t0 = time.time()
    sel = click_at(App.Vector(5, 5, 0))
    f = overlay_field()
    check("g_inc_overlay_visible_2", f is not None)
    if f is not None:
        QTest.keyClicks(f, "25")
        Gui.updateGui()
        time.sleep(0.2)
        QTest.keyClick(f, QtCore.Qt.Key_Return)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_inc_typed_value_lands",
          abs(float(panel.length_spin.value()) - 25.0) < 0.01)
    check("g_inc_vol_2500",
          feat_vol(panel) is not None
          and abs(feat_vol(panel) - 2500.0) < 1.0,
          "vol=%s" % (feat_vol(panel),))
    log("G-INC (F6): floating input at the cursor, typed value lands "
        "with 0 panel clicks (strip open + region click), pick -> "
        "typed value %.2f s; Esc cancels." % (time.time() - t0))
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass


def gate_pb():
    """Parameter binding in the panel (F7). The Extrude panel offers
    an expression entry beside Length; typing "=width" binds Length
    to Parameters.width, the spinbox goes read-only, the status and
    the in-canvas overlay share the "Bound to =width" hint, and a
    parameter change rebuilds the feature. A bad expression fails
    loud (the old binding survives, the edit keeps the bad text for
    fixing); a plain number unbinds and sets the static value.
    Reuses the G-INC doc (its sketch is still there)."""
    import ModernDisplaySketch as Sk
    doc = App.ActiveDocument
    Sk.add_parameter(doc, "width", 25.0, "mm")
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_pb_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-pb', 'Extrude panel did not open')
        return
    sel = click_at(App.Vector(5, 5, 0))
    ctl = _find_binding_control(panel)
    check("g_pb_binding_control_present", ctl is not None,
          "no expression/parameter control in the Extrude panel")
    if ctl is None:
        return
    # Bind: type the expression and press Return (the edit consumes
    # Return — it must not close the panel via the OK button).
    ctl.setFocus()
    Gui.updateGui()
    ctl.selectAll()
    QTest.keyClicks(ctl, "=width")
    Gui.updateGui()
    time.sleep(0.2)
    QTest.keyClick(ctl, QtCore.Qt.Key_Return)
    Gui.updateGui()
    time.sleep(0.5)
    check("g_pb_panel_stays_open", G._active_panel is panel,
          "Return closed the panel")
    if G._active_panel is not panel:
        return
    eng = {}
    try:
        eng = dict(panel.feature.ExpressionEngine or [])
    except Exception:
        pass
    check("g_pb_length_binds_to_width",
          eng.get("Length") == "Parameters.width",
          "panel feature ExpressionEngine=%s" % (eng,))
    check("g_pb_spinbox_readonly_while_bound",
          panel.length_spin.isReadOnly()
          and panel.length_spin.buttonSymbols()
          == QtWidgets.QAbstractSpinBox.NoButtons,
          "readOnly=%s" % (panel.length_spin.isReadOnly(),))
    check("g_pb_hint_shows_binding",
          "Bound to =width" in (panel.status_label.text() or ""),
          "status=%r" % (panel.status_label.text(),))
    # The overlay shows the same bound expression + the same hint.
    shown = False
    try:
        shown = bool(panel._show_incanvas_input())
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.3)
    f = overlay_field()
    hint = None
    try:
        box = getattr(panel, "_incanvas_box", None)
        if box is not None:
            for lb in box.findChildren(QtWidgets.QLabel):
                if "Bound to" in (lb.text() or ""):
                    hint = lb.text()
                    break
    except Exception:
        pass
    check("g_pb_overlay_bound_hint",
          shown and f is not None and (f.text() or "") == "=width"
          and hint == panel._binding_hint_text("length"),
          "shown=%s overlay=%r hint=%r" % (
              shown, (f.text() if f is not None else None), hint))
    # A parameter change rebuilds the feature.
    Sk.set_parameter_value(doc, "width", 30.0)
    ok = poll(lambda: panel.feature is not None
              and abs(float(panel.feature.Length) - 30.0) < 1e-6,
              timeout=5.0)
    check("g_pb_param_change_rebuilds", ok,
          "Length=%s" % (panel.feature.Length
                         if panel.feature is not None else None,))
    # A bad expression fails loud; the old binding survives.
    ctl.setFocus()
    Gui.updateGui()
    ctl.selectAll()
    QTest.keyClicks(ctl, "=nosuch")
    Gui.updateGui()
    time.sleep(0.2)
    QTest.keyClick(ctl, QtCore.Qt.Key_Return)
    Gui.updateGui()
    time.sleep(0.5)
    check("g_pb_bad_expression_fails_loud",
          "nosuch" in (panel.status_label.text() or ""),
          "status=%r" % (panel.status_label.text(),))
    try:
        eng = dict(panel.feature.ExpressionEngine or [])
    except Exception:
        eng = {}
    check("g_pb_bad_keeps_binding",
          eng.get("Length") == "Parameters.width",
          "engine=%s" % (eng,))
    # A plain number unbinds and sets the static value.
    ctl.setFocus()
    Gui.updateGui()
    ctl.selectAll()
    QTest.keyClicks(ctl, "12")
    Gui.updateGui()
    time.sleep(0.2)
    QTest.keyClick(ctl, QtCore.Qt.Key_Return)
    Gui.updateGui()
    time.sleep(0.5)
    try:
        eng = dict(panel.feature.ExpressionEngine or [])
    except Exception:
        eng = {}
    check("g_pb_plain_number_unbinds",
          eng.get("Length") is None
          and abs(float(panel.length_spin.value()) - 12.0) < 0.01,
          "engine=%s length=%s" % (eng, panel.length_spin.value()))
    check("g_pb_spinbox_editable_again",
          panel.length_spin.isEnabled()
          and not panel.length_spin.isReadOnly())
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)


# ---------------------------------------------------------------- G-SOF --
def gate_sof():
    """New-sketch plane picker offers a face pick (F3).

    Flow A (combo path, the DoD): block -> Extrude panel -> the
    plane combo lists the base solid's faces and the canvas entry ->
    pick the top face (resolved by geometry, never by subname) ->
    New sketch -> sketch attached FlatFace to it -> draw 5x5 ->
    return pre-filled -> Pad 5 -> body 1125.0, sketch hidden after OK.
    Flow B (canvas path): new Extrude panel -> "Pick a face…" ->
    New sketch arms the canvas pick -> click the new top face ->
    same attach/return/commit -> body 1250.0.
    Flow C (non-planar refusal): a spherical face handed to the
    armed plane pick refuses inline with the reason — no sketch,
    still armed, panel open.
    """
    # -- Flow A: combo path ----------------------------------------
    doc, sk0, pad0 = build_block_via_panel()
    check("g_sof_setup_block_1000", pad0 is not None
          and abs(pad0.Shape.Volume - 1000.0) < 1e-6,
          "vol=%s" % (pad0.Shape.Volume if pad0 is not None else None))
    if pad0 is None:
        skip('g-sof', 'block build failed')
        return
    body = doc.getObject("Body")
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_sof_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-sof', 'Extrude panel did not open')
        return
    items = [panel.plane_combo.itemText(i)
             for i in range(panel.plane_combo.count())]
    has_face = any("Face" in it and " of " in it for it in items)
    has_canvas = any("Pick a face" in it for it in items)
    check("g_sof_plane_picker_offers_face_pick", has_face and has_canvas,
          "items=%s" % (items,))
    top = _top_face_entry(panel)
    check("g_sof_top_face_entry_found", top is not None,
          "top=%s" % (top,))
    if top is None:
        close_any_dialog()
        return
    top_idx, (top_obj, top_sub) = top
    panel.plane_combo.setCurrentIndex(top_idx)
    Gui.updateGui()
    time.sleep(0.3)
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(600)
    sk = panel._edit_sketch
    if sk is None:
        check("g_sof_combo_attach_flatface", False, "no sketch created")
        close_any_dialog()
        return
    ok, info, z = _attach_record(sk)
    check("g_sof_combo_attach_flatface",
          ok and z is not None and abs(z - 10.0) < 1e-6, info)
    rect(sk, 0, 0, 5, 5)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    if not poll(lambda: G._active_panel is not None
                and Gui.Control.activeTaskDialog() is not None,
                timeout=8.0):
        check("g_sof_combo_return_prefilled", False, "no return panel")
        close_any_dialog()
        return
    panel2 = G._active_panel
    check("g_sof_combo_return_prefilled",
          panel2.feature is not None and panel is not None
          and panel2.feature.Name == panel.feature.Name
          and panel2.sketch is not None
          and panel2.sketch.Name == sk.Name
          and panel2.profile_btn.text() == "1 selected",
          "feature=%s sketch=%s btn=%s" % (
              panel2.feature.Name if panel2.feature is not None else None,
              panel2.sketch.Name if panel2.sketch is not None else None,
              panel2.profile_btn.text()))
    panel2.length_spin.selectAll()
    QTest.keyClicks(panel2.length_spin, "5")
    Gui.updateGui()
    poll(lambda: panel2.feature is not None and panel2.feature.isValid()
         and abs(panel2.feature.Shape.Volume - 1125.0) < 1e-6, timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    check("g_sof_combo_pad_1125",
          body is not None and abs(body.Shape.Volume - 1125.0) < 1e-6,
          "vol=%s" % (body.Shape.Volume if body is not None else None))
    try:
        hidden = not sk.ViewObject.Visibility
    except Exception:
        hidden = False
    check("g_sof_combo_sketch_hidden_after_ok", hidden,
          "visible=%s" % (sk.ViewObject.Visibility
                          if sk is not None else None))
    # -- Flow B: canvas path ---------------------------------------
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    if panel is None:
        check("g_sof_canvas_pick_prompts", False, "no panel")
        return
    idx = None
    for i in range(panel.plane_combo.count()):
        if "Pick a face" in panel.plane_combo.itemText(i):
            idx = i
            break
    if idx is None:
        check("g_sof_canvas_pick_prompts", False, "no canvas entry")
        close_any_dialog()
        return
    panel.plane_combo.setCurrentIndex(idx)
    Gui.updateGui()
    time.sleep(0.3)
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    check("g_sof_canvas_pick_prompts",
          panel._plane_pick_armed
          and "Click a flat solid face" in panel.status_label.text()
          and Gui.Control.activeTaskDialog() is not None,
          "armed=%s status=%s" % (panel._plane_pick_armed,
                                  panel.status_label.text()))
    if not panel._plane_pick_armed:
        close_any_dialog()
        return
    click_at(App.Vector(2.5, 2.5, 15))
    Gui.updateGui()
    QTest.qWait(600)
    sk = panel._edit_sketch
    if sk is None:
        check("g_sof_canvas_attach_flatface", False,
              "no sketch created on the canvas pick")
        close_any_dialog()
        return
    ok, info, z = _attach_record(sk)
    check("g_sof_canvas_attach_flatface",
          ok and z is not None and abs(z - 15.0) < 1e-6, info)
    rect(sk, 0, 0, 5, 5)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    if not poll(lambda: G._active_panel is not None
                and Gui.Control.activeTaskDialog() is not None,
                timeout=8.0):
        check("g_sof_canvas_return_prefilled", False, "no return panel")
        close_any_dialog()
        return
    panel2 = G._active_panel
    check("g_sof_canvas_return_prefilled",
          panel2.feature is not None and panel is not None
          and panel2.feature.Name == panel.feature.Name
          and panel2.sketch is not None
          and panel2.sketch.Name == sk.Name
          and panel2.profile_btn.text() == "1 selected",
          "feature=%s sketch=%s btn=%s" % (
              panel2.feature.Name if panel2.feature is not None else None,
              panel2.sketch.Name if panel2.sketch is not None else None,
              panel2.profile_btn.text()))
    panel2.length_spin.selectAll()
    QTest.keyClicks(panel2.length_spin, "5")
    Gui.updateGui()
    poll(lambda: panel2.feature is not None and panel2.feature.isValid()
         and abs(panel2.feature.Shape.Volume - 1250.0) < 1e-6, timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    check("g_sof_canvas_pad_1250",
          body is not None and abs(body.Shape.Volume - 1250.0) < 1e-6,
          "vol=%s" % (body.Shape.Volume if body is not None else None))
    # -- Flow C: non-planar refusal --------------------------------
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc2 = App.ActiveDocument
    body2 = doc2.addObject("PartDesign::Body", "Body")
    sk2 = doc2.addObject("Sketcher::SketchObject", "Sketch")
    body2.addObject(sk2)
    rect(sk2, 0, 0, 10, 10)
    doc2.recompute()
    pad2 = doc2.addObject("PartDesign::Pad", "Pad")
    body2.addObject(pad2)
    pad2.Profile = sk2
    pad2.Length = 10.0
    doc2.recompute()
    sph = doc2.addObject("PartDesign::AdditiveSphere", "Sphere")
    body2.addObject(sph)
    sph.Radius = 3.0
    sph.Placement = App.Placement(App.Vector(5, 5, 10), App.Rotation())
    doc2.recompute()
    sph_sub = None
    tip = body2.Tip
    try:
        for i, f in enumerate(tip.Shape.Faces):
            if f.Surface.TypeId != "Part::GeomPlane":
                sph_sub = "Face%d" % (i + 1)
                break
    except Exception:
        sph_sub = None
    check("g_sof_dome_fixture_has_sphere_face", sph_sub is not None,
          "sub=%s" % (sph_sub,))
    if sph_sub is None:
        close_any_dialog()
        return
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel3 = G._active_panel
    if panel3 is None:
        check("g_sof_nonplanar_refused", False, "no panel")
        return
    idx = None
    for i in range(panel3.plane_combo.count()):
        if "Pick a face" in panel3.plane_combo.itemText(i):
            idx = i
            break
    panel3.plane_combo.setCurrentIndex(idx)
    Gui.updateGui()
    time.sleep(0.3)
    QTest.mouseClick(panel3.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    armed = panel3._plane_pick_armed
    # Hand the armed handler the spherical face directly: the canvas
    # delivery path is already proven by flow B; this exercises the
    # refusal branch itself.
    refused = panel3._try_plane_pick(tip, sph_sub)
    Gui.updateGui()
    time.sleep(0.3)
    check("g_sof_nonplanar_refused",
          armed and refused
          and "not flat" in panel3.status_label.text()
          and panel3._edit_sketch is None
          and panel3._plane_pick_armed
          and Gui.Control.activeTaskDialog() is not None,
          "armed=%s refused=%s status=%s edit_sketch=%s still_armed=%s"
          % (armed, refused, panel3.status_label.text(),
             panel3._edit_sketch, panel3._plane_pick_armed))
    close_any_dialog()


# ------------------------------------------------------------------ G-F2 --
def build_block_via_panel():
    """Fresh doc, 10x10x10 block via the guided Extrude panel (the
    G-R1 flow). Returns (doc, sketch, pad); pad is None when the
    build failed. Every F2 section starts from this state so its
    volumes are exact."""
    global doc
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    if panel is None:
        return doc, None, None
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    sk = panel._edit_sketch
    if sk is None:
        return doc, None, None
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    if not poll(lambda: G._active_panel is not None
                and Gui.Control.activeTaskDialog() is not None,
                timeout=8.0):
        return doc, sk, None
    panel = G._active_panel
    click_at(App.Vector(5, 5, 0))
    panel.length_spin.selectAll()
    QTest.keyClicks(panel.length_spin, "10")
    Gui.updateGui()
    poll(lambda: panel is not None and panel.feature is not None
         and panel.feature.isValid()
         and abs(panel.feature.Shape.Volume - 1000.0) < 1e-6, timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    return doc, sk, doc.getObject("Pad")


def gate_f2():
    """Face-as-profile (F2) + pick filter, through the guided
    panels. Sections A-E each build their own 10x10x10 block so
    the volumes are exact (see the module docstring)."""
    # -- Section A: filter + Extrude from the top face --------------
    doc, sk, pad = build_block_via_panel()
    check("g_f2_a_setup_block_1000", pad is not None
          and abs(pad.Shape.Volume - 1000.0) < 1e-6,
          "vol=%s" % (pad.Shape.Volume if pad is not None else None))
    if pad is None:
        skip('g-f2-a', 'block build failed')
        return
    body = doc.getObject("Body")
    try:
        sk.ViewObject.Visibility = True
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.3)
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f2_a_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-f2-a', 'Extrude panel did not open')
        return
    # Filter Faces: a region click is refused inline.
    QTest.mouseClick(panel._filter_buttons["face"], QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(5, 5, 0))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f2_a_filter_faces_refuses_region",
          "Pick filter is set to Faces" in panel.status_label.text()
          and panel.sketch is None and panel._face_profile is None,
          "status=%s" % panel.status_label.text())
    # A refused pick still selects in the view — clear it, or the
    # next click on the same region fires no selection change and
    # the observer never runs.
    Gui.Selection.clearSelection()
    Gui.updateGui()
    # Filter All: the same region click is picked.
    QTest.mouseClick(panel._filter_buttons["all"], QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(5, 5, 0))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f2_a_filter_all_picks_region",
          panel.sketch is not None
          and panel.profile_btn.text() == "1 selected",
          "btn=%s" % panel.profile_btn.text())
    QTest.mouseClick(panel.clear_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    # Filter Sketch regions: a face click is refused inline. The
    # sketch must be hidden so the solid is the pick target.
    try:
        sk.ViewObject.Visibility = False
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)
    QTest.mouseClick(panel._filter_buttons["sketch"],
                     QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(5, 5, 10))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f2_a_filter_sketch_refuses_face",
          "Pick filter is set to Sketch regions"
          in panel.status_label.text()
          and panel.sketch is None and panel._face_profile is None,
          "status=%s" % panel.status_label.text())
    Gui.Selection.clearSelection()
    Gui.updateGui()
    # Filter All: the top face is picked as the profile.
    QTest.mouseClick(panel._filter_buttons["all"], QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(5, 5, 10))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f2_a_face_pick_top",
          panel._face_profile is not None
          and panel.profile_btn.text() == "1 selected",
          "face=%s" % (panel._face_profile,))
    check("g_f2_a_face_status_area",
          "100.0" in panel.status_label.text(),
          "status=%s" % panel.status_label.text())
    prof = panel.feature.Profile if panel.feature is not None else None
    check("g_f2_a_face_profile_link",
          prof is not None and len(prof) > 1 and prof[1]
          and prof[1][0].startswith("Face"),
          "profile=%s" % (prof,))
    panel.length_spin.selectAll()
    QTest.keyClicks(panel.length_spin, "5")
    Gui.updateGui()
    poll(lambda: panel.feature is not None and panel.feature.isValid()
         and abs(panel.feature.Shape.Volume - 1500.0) < 1e-6, timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    check("g_f2_a_extrude_face_top_1500",
          body is not None and abs(body.Shape.Volume - 1500.0) < 1e-6,
          "vol=%s" % (body.Shape.Volume if body is not None else None))

    # -- Section B: Extrude from a side face (front view) -----------
    doc, sk, pad = build_block_via_panel()
    check("g_f2_b_setup_block_1000", pad is not None
          and abs(pad.Shape.Volume - 1000.0) < 1e-6)
    if pad is None:
        skip('g-f2-b', 'block build failed')
        return
    body = doc.getObject("Body")
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f2_b_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-f2-b', 'Extrude panel did not open')
        return
    click_at(App.Vector(5, 10, 5), view="Front")
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f2_b_face_pick_side",
          panel._face_profile is not None,
          "face=%s" % (panel._face_profile,))
    n = panel._profile_normal() if panel._face_profile is not None \
        else None
    check("g_f2_b_side_normal_not_z",
          n is not None and abs(n.y) > 0.99 and abs(n.z) < 0.01,
          "normal=%s" % (n,))
    panel.length_spin.selectAll()
    QTest.keyClicks(panel.length_spin, "5")
    Gui.updateGui()
    poll(lambda: panel.feature is not None and panel.feature.isValid()
         and abs(panel.feature.Shape.Volume - 1500.0) < 1e-6, timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    check("g_f2_b_extrude_face_side_1500",
          body is not None and abs(body.Shape.Volume - 1500.0) < 1e-6,
          "vol=%s" % (body.Shape.Volume if body is not None else None))

    # -- Section C: Pocket from the top face -------------------------
    doc, sk, pad = build_block_via_panel()
    check("g_f2_c_setup_block_1000", pad is not None
          and abs(pad.Shape.Volume - 1000.0) < 1e-6)
    if pad is None:
        skip('g-f2-c', 'block build failed')
        return
    body = doc.getObject("Body")
    click_strip("Modern_Pocket")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f2_c_pocket_panel_open", panel is not None)
    if panel is None:
        skip('g-f2-c', 'Pocket panel did not open')
        return
    click_at(App.Vector(5, 5, 10))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f2_c_face_pick_top",
          panel._face_profile is not None,
          "face=%s" % (panel._face_profile,))
    # Default Reversed (True) cuts +normal, away from the block:
    # the panel must say it removes nothing (the D6 headline
    # check, now for a face profile too).
    check("g_f2_c_reversed_removes_nothing",
          panel._removed_volume() is not None
          and abs(panel._removed_volume()) < 1e-6
          and "removes nothing" in panel.status_label.text(),
          "removed=%s status=%s"
          % (panel._removed_volume(), panel.status_label.text()))
    # QTest.mouseClick(widget) clicks the widget CENTER — for this
    # 499 px wide checkbox the center is dead space past the label
    # (a checkbox hit-tests its indicator + text, not the whole
    # rect), so the click must land on the indicator. Probed
    # Dec 9: center clicks never toggle it (press leaves isDown
    # False, no clicked/toggled), indicator clicks do.
    QTest.mouseClick(panel.reversed_check, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(10, panel.reversed_check.height() // 2))
    Gui.updateGui()
    time.sleep(0.3)
    check("g_f2_c_flipped_removes_500",
          panel.reversed_check.isChecked() is False
          and panel._removed_volume() is not None
          and abs(panel._removed_volume() - 500.0) < 1e-6
          and "removes 500.0" in panel.direction_label.text(),
          "removed=%s dir=%s"
          % (panel._removed_volume(), panel.direction_label.text()))
    panel.depth_spin.selectAll()
    QTest.keyClicks(panel.depth_spin, "5")
    Gui.updateGui()
    poll(lambda: panel.feature is not None and panel.feature.isValid()
         and abs(panel.feature.Shape.Volume - 500.0) < 1e-6, timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    check("g_f2_c_pocket_face_top_500",
          body is not None and abs(body.Shape.Volume - 500.0) < 1e-6,
          "vol=%s" % (body.Shape.Volume if body is not None else None))

    # -- Section D: Revolve from the top face ------------------------
    doc, sk, pad = build_block_via_panel()
    check("g_f2_d_setup_block_1000", pad is not None
          and abs(pad.Shape.Volume - 1000.0) < 1e-6)
    if pad is None:
        skip('g-f2-d', 'block build failed')
        return
    body = doc.getObject("Body")
    click_strip("Modern_Revolve")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f2_d_revolve_panel_open", panel is not None)
    if panel is None:
        skip('g-f2-d', 'Revolve panel did not open')
        return
    click_at(App.Vector(5, 5, 10))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f2_d_face_pick_top",
          panel._face_profile is not None,
          "face=%s" % (panel._face_profile,))
    # No profile sketch exists, so the sketch axes are not
    # offered — the Body X axis is the same line (the sketch lay
    # on the XY plane) and is what the panel offers.
    idx = panel.axis_combo.findText("Body X axis")
    check("g_f2_d_body_x_axis_offered", idx >= 0)
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f2_d_axis_set", panel.axis is not None,
          "axis=%s" % (panel.axis,))
    # Auto-detect is Cut: the swept tube intersects the base
    # (the shared rule — the recording's Revolve #1 did the same).
    check("g_f2_d_auto_cut",
          "Cut (auto" in panel.operation_label.text(),
          "op=%s" % panel.operation_label.text())
    panel.operation_combo.setCurrentText("Join")
    Gui.updateGui()
    time.sleep(0.4)
    check("g_f2_d_flipped_join",
          panel._resolved_operation()[0] == "Join",
          "op=%s" % (panel._resolved_operation(),))
    panel.angle_spin.selectAll()
    QTest.keyClicks(panel.angle_spin, "360")
    Gui.updateGui()
    poll(lambda: panel.feature is not None and panel.feature.isValid()
         and abs(panel.feature.Shape.Volume - 3926.99) < 1.0, timeout=5.0)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    check("g_f2_d_revolve_face_join_3926",
          body is not None and abs(body.Shape.Volume - 3926.99) < 1.0,
          "vol=%s" % (body.Shape.Volume if body is not None else None))

    # -- Section E: Hole / Fillet / Chamfer face picks --------------
    doc, sk, pad = build_block_via_panel()
    check("g_f2_e_setup_block_1000", pad is not None
          and abs(pad.Shape.Volume - 1000.0) < 1e-6)
    if pad is None:
        skip('g-f2-e', 'block build failed')
        return
    click_strip("Modern_Hole")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f2_e_hole_panel_open", panel is not None)
    if panel is not None:
        click_at(App.Vector(5, 5, 10))
        poll(lambda: panel._face is not None, timeout=3.0)
        Gui.updateGui()
        check("g_f2_e_hole_face_pick",
              panel._face is not None, "face=%s" % (panel._face,))
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        Gui.updateGui()
        time.sleep(0.5)
    click_strip("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f2_e_fillet_panel_open", panel is not None)
    if panel is not None:
        click_at(App.Vector(5, 5, 10))
        poll(lambda: len(panel._faces) >= 1, timeout=3.0)
        Gui.updateGui()
        check("g_f2_e_fillet_face_pick",
              len(panel._faces) >= 1, "faces=%s" % (panel._faces,))
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        Gui.updateGui()
        time.sleep(0.5)
    click_strip("Modern_Chamfer")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f2_e_chamfer_panel_open", panel is not None)
    if panel is not None:
        click_at(App.Vector(5, 5, 10))
        poll(lambda: len(panel._faces) >= 1, timeout=3.0)
        Gui.updateGui()
        check("g_f2_e_chamfer_face_pick",
              len(panel._faces) >= 1, "faces=%s" % (panel._faces,))
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        Gui.updateGui()
        time.sleep(0.5)


def feat_vol(panel):
    """Feature volume, or None — a read on an Invalid feature raises
    ("shape is invalid") and must not kill the script (S10 trap:
    an exception in the GUI script leaves the GUI idle and the run
    hangs until the timeout)."""
    try:
        if panel is not None and panel.feature is not None:
            shape = panel.feature.Shape
            if shape is not None and not shape.isNull():
                return shape.Volume
    except Exception:
        pass
    return None


def _attach_sketch(sk, plane):
    try:
        sk.AttachmentSupport = [(plane, "")]
    except Exception:
        sk.Support = [(plane, "")]
    sk.MapMode = "FlatFace"


def _origin_plane(body, role):
    return [o for o in body.Origin.OriginFeatures
            if getattr(o, "Role", "") == role][0]


def _fresh_doc(name):
    for n in list(App.listDocuments()):
        App.closeDocument(n)
    Gui.updateGui()
    doc = App.newDocument(name)
    body = doc.addObject("PartDesign::Body", "Body")
    return doc, body


def _setup_axis_sketches(doc, body):
    """Profile XY rect (2,0)-(4,2); AxisSketch XY line (0,0)-(0,10);
    AxisSketch2 on the XZ plane offset to y=-5 (AttachmentOffset
    +5 along the XZ normal): Edge1 (5,-5,0)-(5,-5,10) Z-dir
    (perpendicular), Edge2 (0,-5,3)-(10,-5,3) X-dir at z=3
    (offset-parallel). Returns (profile, axis_sketch, axis_sketch_2).
    The offset keeps Edge1's canvas point (5,5,5) in Front view off
    the origin Z axis, the XZ origin plane, and Edge2."""
    skp = body.newObject("Sketcher::SketchObject", "ProfileSketch")
    _attach_sketch(skp, _origin_plane(body, "XY_Plane"))
    rect(skp, 2, 0, 4, 2)
    ska = body.newObject("Sketcher::SketchObject", "AxisSketch")
    _attach_sketch(ska, _origin_plane(body, "XY_Plane"))
    ska.addGeometry(Part.LineSegment(App.Vector(0, 0, 0),
                                     App.Vector(0, 10, 0)), False)
    sk2 = body.newObject("Sketcher::SketchObject", "AxisSketch2")
    _attach_sketch(sk2, _origin_plane(body, "XZ_Plane"))
    sk2.AttachmentOffset = App.Placement(App.Vector(0, 0, 5),
                                         App.Rotation())
    sk2.addGeometry(Part.LineSegment(App.Vector(5, 0, 0),
                                     App.Vector(5, 10, 0)), False)
    sk2.addGeometry(Part.LineSegment(App.Vector(0, 3, 0),
                                     App.Vector(10, 3, 0)), False)
    doc.recompute()
    return skp, ska, sk2


def _combo_items(panel):
    return [panel.axis_combo.itemText(i)
            for i in range(panel.axis_combo.count())]


def gate_f5():
    """Revolve axis candidates incl. other sketches (F5), through
    the guided Revolve panel. Sections A-D (see the module
    docstring)."""
    global doc
    # -- Section A: combo + picks + refusals ------------------------
    doc, body = _fresh_doc("F5A")
    skp, ska, sk2 = _setup_axis_sketches(doc, body)
    # The N_Axis rule through the shared helper (the UI cannot
    # deliver N_Axis: never listed, not canvas-clickable).
    check("g_f5_n_axis_rule",
          G.axis_refusal_reason((ska, "N_Axis"), skp) is not None
          and "perpendicular"
          in G.axis_refusal_reason((ska, "N_Axis"), skp)
          and G.axis_refusal_reason((ska, "V_Axis"), skp) is None,
          "reason=%s" % (G.axis_refusal_reason((ska, "N_Axis"), skp),))
    click_strip("Modern_Revolve")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f5_a_revolve_panel_open", panel is not None)
    if panel is None:
        skip('g-f5-a', 'Revolve panel did not open')
        return
    click_at(App.Vector(3, 1, 0))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f5_a_profile_set",
          panel.sketch is not None and panel.sketch.Name == "ProfileSketch",
          "sketch=%s" % (panel.sketch.Name if panel.sketch else None))
    items = _combo_items(panel)
    expected = ["Standard axis…", "Sketch H axis", "Sketch V axis",
                "Body X axis", "Body Y axis", "Body Z axis",
                "AxisSketch H axis", "AxisSketch V axis",
                "AxisSketch Edge1",
                "AxisSketch2 H axis", "AxisSketch2 V axis",
                "AxisSketch2 Edge1", "AxisSketch2 Edge2"]
    check("g_f5_a_combo_lists_others", items == expected,
          "items=%s" % (items,))
    check("g_f5_a_combo_no_n_axis",
          not any("N_Axis" in t or "normal" in t.lower() for t in items))
    # Combo pick: AxisSketch V axis -> 75.3982.
    idx = panel.axis_combo.findText("AxisSketch V axis")
    check("g_f5_a_combo_v_axis_found", idx >= 0)
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f5_a_combo_v_axis_set",
          panel.axis is not None and panel.axis[0].Name == "AxisSketch"
          and panel.axis[1] == "V_Axis",
          "axis=%s" % (panel.axis,))
    ok = poll(lambda: panel.feature is not None and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 75.3982) < 1e-3, timeout=5.0)
    check("g_f5_a_combo_v_axis_75", ok, "vol=%s" % (feat_vol(panel),))
    # Combo pick: AxisSketch Edge1 -> same 75.3982.
    idx = panel.axis_combo.findText("AxisSketch Edge1")
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f5_a_combo_edge1_set",
          panel.axis is not None and panel.axis[0].Name == "AxisSketch"
          and panel.axis[1] == "Edge1",
          "axis=%s" % (panel.axis,))
    ok = poll(lambda: panel.feature is not None and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 75.3982) < 1e-3, timeout=5.0)
    check("g_f5_a_combo_edge1_75", ok)
    # Combo refusal: AxisSketch2 V axis (perpendicular).
    idx = panel.axis_combo.findText("AxisSketch2 V axis")
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f5_a_combo_xz_v_refused",
          panel.axis is not None and panel.axis[1] == "Edge1"
          and "perpendicular" in panel.status_label.text(),
          "axis=%s status=%s" % (panel.axis, panel.status_label.text()))
    # Offset-parallel is NOT refused: AxisSketch2 Edge2 -> 150.7964
    # (48*pi: annulus 24*pi x x-length 2).
    idx = panel.axis_combo.findText("AxisSketch2 Edge2")
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f5_a_combo_xz_edge2_allowed",
          panel.axis is not None and panel.axis[0].Name == "AxisSketch2"
          and panel.axis[1] == "Edge2",
          "axis=%s status=%s" % (panel.axis, panel.status_label.text()))
    ok = poll(lambda: panel.feature is not None and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 150.7964) < 0.5, timeout=5.0)
    check("g_f5_a_combo_xz_edge2_150", ok, "vol=%s" % (feat_vol(panel),))
    # Back to AxisSketch Edge1 for the canvas refusal.
    idx = panel.axis_combo.findText("AxisSketch Edge1")
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    # Canvas refusal: AxisSketch2 Edge1 in Front view at (5,5,5) —
    # on Edge1 only (offset sketch: off the origin Z axis and the
    # XZ origin plane, and off Edge2 at z=3).
    Gui.Selection.clearSelection()
    Gui.updateGui()
    click_at(App.Vector(5, 5, 5), view="Front")
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f5_a_canvas_xz_edge1_refused",
          panel.axis is not None and panel.axis[1] == "Edge1"
          and "perpendicular" in panel.status_label.text(),
          "axis=%s status=%s" % (panel.axis, panel.status_label.text()))
    # Canvas pick equivalence: AxisSketch Edge1 at (0,8,0), Top view
    # ((0,5,0) would also hit AxisSketch2 Edge2's projection at y=5).
    Gui.Selection.clearSelection()
    Gui.updateGui()
    QTest.mouseClick(panel.axis_clear_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(0, 8, 0))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f5_a_canvas_edge1_set",
          panel.axis is not None and panel.axis[0].Name == "AxisSketch"
          and panel.axis[1] == "Edge1",
          "axis=%s" % (panel.axis,))
    ok = poll(lambda: panel.feature is not None and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 75.3982) < 1e-3, timeout=5.0)
    check("g_f5_a_canvas_edge1_75", ok)
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)

    # -- Section B: axis first, then a non-coplanar profile ---------
    doc, body = _fresh_doc("F5B")
    skp, ska, sk2 = _setup_axis_sketches(doc, body)
    skx = body.newObject("Sketcher::SketchObject", "ProfileSketchXZ")
    _attach_sketch(skx, _origin_plane(body, "XZ_Plane"))
    rect(skx, 2, 0, 4, 2)
    doc.recompute()
    click_strip("Modern_Revolve")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f5_b_revolve_panel_open", panel is not None)
    if panel is None:
        skip('g-f5-b', 'Revolve panel did not open')
        return
    # Axis first, no profile yet: AxisSketch Edge1 at (0,8,0).
    click_at(App.Vector(0, 8, 0))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f5_b_axis_first_set",
          panel.axis is not None and panel.axis[0].Name == "AxisSketch"
          and panel.axis[1] == "Edge1",
          "axis=%s" % (panel.axis,))
    # Now pick the XZ profile region in Front view at (3,0,1).
    Gui.Selection.clearSelection()
    Gui.updateGui()
    click_at(App.Vector(3, 0, 1), view="Front")
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f5_b_profile_xz_set",
          panel.sketch is not None
          and panel.sketch.Name == "ProfileSketchXZ",
          "sketch=%s" % (panel.sketch.Name if panel.sketch else None))
    check("g_f5_b_axis_dropped_with_reason",
          panel.axis is None
          and "perpendicular" in panel.status_label.text(),
          "axis=%s status=%s" % (panel.axis, panel.status_label.text()))
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)

    # -- Section C: mixed face profile + other-sketch axis -----------
    doc, body = _fresh_doc("F5C")
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, 0, 0, 10, 10)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    check("g_f5_c_setup_block_1000",
          pad is not None and abs(pad.Shape.Volume - 1000.0) < 1e-6,
          "vol=%s" % (pad.Shape.Volume if pad is not None else None))
    if pad is None:
        skip('g-f5-c', 'block build failed')
        return
    ska = body.newObject("Sketcher::SketchObject", "AxisSketch")
    _attach_sketch(ska, _origin_plane(body, "XY_Plane"))
    ska.addGeometry(Part.LineSegment(App.Vector(0, 0, 0),
                                     App.Vector(10, 0, 0)), False)
    doc.recompute()
    # Hide both sketches BEFORE opening the panel (gate_f2 D lesson,
    # extended): with any body sketch visible the panel hides the
    # solid for region-picking, and a later sketch-hide leaves the
    # solid hidden, so the face click hits nothing. The combo lists
    # hidden sketches, so hiding AxisSketch does not affect it.
    try:
        sk.ViewObject.Visibility = False
        ska.ViewObject.Visibility = False
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)
    click_strip("Modern_Revolve")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f5_c_revolve_panel_open", panel is not None)
    if panel is None:
        skip('g-f5-c', 'Revolve panel did not open')
        return
    click_at(App.Vector(5, 5, 10))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f5_c_face_pick_top", panel._face_profile is not None,
          "face=%s" % (panel._face_profile,))
    idx = panel.axis_combo.findText("AxisSketch Edge1")
    check("g_f5_c_combo_other_edge_offered", idx >= 0)
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f5_c_axis_set",
          panel.axis is not None and panel.axis[0].Name == "AxisSketch"
          and panel.axis[1] == "Edge1",
          "axis=%s" % (panel.axis,))
    check("g_f5_c_auto_cut", "Cut (auto" in panel.operation_label.text(),
          "op=%s" % panel.operation_label.text())
    panel.operation_combo.setCurrentText("Join")
    Gui.updateGui()
    time.sleep(0.4)
    panel.angle_spin.selectAll()
    QTest.keyClicks(panel.angle_spin, "360")
    Gui.updateGui()
    ok = poll(lambda: panel.feature is not None and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 3926.99) < 1.0, timeout=5.0)
    check("g_f5_c_mixed_3926", ok, "vol=%s" % (feat_vol(panel),))
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    Gui.updateGui()
    check("g_f5_c_mixed_body_3926",
          body is not None and abs(body.Shape.Volume - 3926.99) < 1.0,
          "vol=%s" % (body.Shape.Volume if body is not None else None))

    # -- Section D: sketch round-trip re-check -----------------------
    doc, body = _fresh_doc("F5D")
    skp, ska, sk2 = _setup_axis_sketches(doc, body)
    click_strip("Modern_Revolve")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f5_d_revolve_panel_open", panel is not None)
    if panel is None:
        skip('g-f5-d', 'Revolve panel did not open')
        return
    click_at(App.Vector(3, 1, 0))
    QTest.qWait(300)
    Gui.updateGui()
    idx = panel.axis_combo.findText("AxisSketch V axis")
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f5_d_axis_set",
          panel.axis is not None and panel.axis[1] == "V_Axis",
          "axis=%s" % (panel.axis,))
    # New sketch on the XZ plane (G-SOF round-trip pattern).
    idx = panel.plane_combo.findText("XZ plane")
    check("g_f5_d_plane_xz_offered", idx >= 0,
          "planes=%s" % ([panel.plane_combo.itemText(i) for i in range(
              panel.plane_combo.count())],))
    if idx >= 0:
        panel.plane_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.3)
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(600)
    check("g_f5_d_sketch_created",
          panel._edit_sketch is not None,
          "edit_sketch=%s" % (panel._edit_sketch,))
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    ok_back = poll(lambda: G._active_panel is not None
                   and Gui.Control.activeTaskDialog() is not None,
                   timeout=8.0)
    check("g_f5_d_returned_to_panel", ok_back)
    panel = G._active_panel
    if panel is not None:
        check("g_f5_d_axis_dropped_after_roundtrip",
              panel.axis is None
              and "perpendicular" in panel.status_label.text(),
              "axis=%s status=%s"
              % (panel.axis, panel.status_label.text()))
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        Gui.updateGui()
        time.sleep(0.5)


def gate_f6b():
    """Drag-face editing (F6b): a committed Pad's driving face shows
    the Length in the shared overlay; press-drag resizes it live (1 mm
    snap, release commits one transaction); dragging past zero flips
    Pad -> Pocket; with Instant3D off the same face click selects
    only. Fixture: base Pad 10x10x10 + boss Pad 5x5 (Length 5) on the
    XY plane offset +10, vol 1125; view isometric (the +Z normal needs
    a screen component)."""
    global doc
    import ModernDisplayGuided as _G
    import ModernDisplayCmd as _F
    _F.install_drag_manager()
    check("g_f6b_mgr_installed", _F.drag_manager_installed())
    manager = _G.get_drag_face_manager()
    check("g_f6b_mgr_object", manager is not None)
    if manager is None:
        skip('g-f6b', 'drag manager did not install')
        return
    # A previous gate may have closed its panel via closeDialog();
    # the drag manager keys off the live task dialog (E16), not the
    # _active_panel global (which can go stale after a sketch
    # round-trip). Wait for the dialog to be gone before starting.
    if Gui.Control.activeTaskDialog() is not None:
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        ok = poll(lambda: Gui.Control.activeTaskDialog() is None,
                  timeout=5.0)
        check("g_f6b_no_panel_after_close", ok)
    try:
        _F.set_instant3d(True)
    except Exception:
        pass
    doc, body = _fresh_doc("F6B")
    sk = body.newObject("Sketcher::SketchObject", "BaseSketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    base = body.newObject("PartDesign::Pad", "Pad")
    base.Profile = sk
    base.Length = 10.0
    doc.recompute()
    sk2 = body.newObject("Sketcher::SketchObject", "BossSketch")
    _attach_sketch(sk2, _origin_plane(body, "XY_Plane"))
    sk2.AttachmentOffset = App.Placement(App.Vector(0, 0, 10),
                                         App.Rotation())
    rect(sk2, 2.5, 2.5, 7.5, 7.5)
    doc.recompute()
    boss = body.newObject("PartDesign::Pad", "BossPad")
    boss.Profile = sk2
    boss.Length = 5.0
    doc.recompute()
    Gui.updateGui()
    check("g_f6b_fixture_1125",
          abs(body.Shape.Volume - 1125.0) < 1.0,
          "vol=%s" % (body.Shape.Volume,))

    def drag(delta_mm):
        """Press-drag-release from the selected face's screen point,
        delta_mm along the face normal's screen direction."""
        sel = Gui.Selection.getSelectionEx()
        if len(sel) != 1 or len(sel[0].SubElementNames or []) != 1:
            return False
        target = _G._drag_face_target(sel[0].Object,
                                      sel[0].SubElementNames[0])
        if target is None:
            return False
        direction, scale = manager._screen_dir_and_scale(target)
        if direction is None:
            return False
        widget = gl_widget()
        # projected() returns a tuple (x, y), not a QPoint.
        px, py = projected(sel[0].Object.Shape.getElement(
            sel[0].SubElementNames[0]).CenterOfMass)
        press = QtCore.QPoint(px, py)
        dx = int(round(direction[0] * scale * delta_mm))
        dy = int(round(direction[1] * scale * delta_mm))
        end = QtCore.QPoint(press.x() + dx, press.y() + dy)
        QTest.mousePress(widget, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier, press)
        Gui.updateGui()
        time.sleep(0.2)
        for i in range(1, 5):
            pt = QtCore.QPoint(
                press.x() + int(round(dx * i / 4)),
                press.y() + int(round(dy * i / 4)))
            QTest.mouseMove(widget, pt)
            Gui.updateGui()
            time.sleep(0.15)
        QTest.mouseRelease(widget, QtCore.Qt.LeftButton,
                           QtCore.Qt.NoModifier, end)
        Gui.updateGui()
        time.sleep(0.5)
        return True

    # Drag-live: click the boss top face, drag +3 mm.
    sel = click_at(App.Vector(5, 5, 15), view="Isometric")
    check("g_f6b_face_selected", len(sel) > 0, "sel=%s" % (sel,))
    try:
        log("g_f6b_diag active=%s panel=%s inedit=%s target=%s box=%s"
            % (manager._active(), _G._active_panel,
               Gui.ActiveDocument.getInEdit(),
               manager._target is not None,
               (manager._box is not None
                and manager._box.isVisible())
               if manager._box is not None else None))
    except Exception as exc:
        log("g_f6b_diag err %r" % (exc,))
    check("g_f6b_overlay_visible", overlay_field() is not None)
    check("g_f6b_drag_started", drag(3.0))
    check("g_f6b_length_8",
          abs(float(body.Tip.Length) - 8.0) < 0.01,
          "length=%s" % (body.Tip.Length,))
    check("g_f6b_vol_1200",
          abs(body.Shape.Volume - 1200.0) < 1.0,
          "vol=%s" % (body.Shape.Volume,))
    # Flip: from Length 8, drag -11 mm -> Pocket(3).
    check("g_f6b_flip_drag_started", drag(-11.0))
    check("g_f6b_flipped_to_pocket",
          body.Tip.TypeId == "PartDesign::Pocket",
          "type=%s" % (body.Tip.TypeId,))
    check("g_f6b_pocket_length_3",
          abs(float(body.Tip.Length) - 3.0) < 0.01,
          "length=%s" % (body.Tip.Length,))
    check("g_f6b_vol_925",
          abs(body.Shape.Volume - 925.0) < 1.0,
          "vol=%s" % (body.Shape.Volume,))
    # Off-state: toggle off -> face click selects only, no overlay.
    btn = strip_button("Instant3D")
    check("g_f6b_toggle_found", btn is not None)
    if btn is not None:
        click_settings_toggle("ModernStrip_Instant3D")
        Gui.updateGui()
        time.sleep(0.6)
        check("g_f6b_toggle_off", not _F.instant3d_enabled())
        # The Pocket floor centre (5,5,7) is not pickable in isometric
        # view (the oblique ray hits the base top face first); use the
        # visible floor point (3.5,6.5,7) — same trap as the F6b probe.
        sel = click_at(App.Vector(3.5, 6.5, 7), view="Isometric")
        check("g_f6b_face_selected_off", len(sel) > 0,
              "sel=%s" % (sel,))
        check("g_f6b_no_overlay_when_off", overlay_field() is None)
        click_settings_toggle("ModernStrip_Instant3D")
        Gui.updateGui()
        time.sleep(0.6)
        check("g_f6b_toggle_on", _F.instant3d_enabled())
        sel = click_at(App.Vector(3.5, 6.5, 7), view="Isometric")
        check("g_f6b_overlay_returns", overlay_field() is not None)


# ---------------------------------------------------------------- G-F8 --
def _f8_set_combo(combo, text):
    """Set a combo by visible text; False when the text is absent."""
    idx = combo.findText(text)
    if idx < 0:
        return False
    combo.setCurrentIndex(idx)
    Gui.updateGui()
    time.sleep(0.4)
    return True


def _f8_type_spin(spin, text):
    spin.selectAll()
    QTest.keyClicks(spin, text)
    Gui.updateGui()
    time.sleep(0.3)


def _f8_own(panel):
    """(volume, bbox) of the panel feature's own solid, or (None, None)."""
    try:
        if panel is not None and panel.feature is not None:
            sh = panel.feature.AddSubShape
            if sh is not None and not sh.isNull():
                return sh.Volume, sh.BoundBox
    except Exception:
        pass
    return None, None


def _f8_top_area(shape, z):
    try:
        areas = [f.Area for f in shape.Faces
                 if abs(f.CenterOfMass.z - z) < 1e-6]
        return max(areas) if areas else None
    except Exception:
        return None


def _f8_new_sketch_on_plane(panel, x0, y0, x1, y1,
                            plane_text="XY plane"):
    """On an open Extrude/Pocket panel: pick the plane, New sketch,
    rect, return to the panel. Returns (panel2, sketch) or
    (None, None)."""
    idx = panel.plane_combo.findText(plane_text)
    if idx >= 0:
        panel.plane_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.3)
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    sk = panel._edit_sketch
    if sk is None:
        return None, None
    rect(sk, x0, y0, x1, y1)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    if not poll(lambda: G._active_panel is not None
                and Gui.Control.activeTaskDialog() is not None,
                timeout=8.0):
        return None, None
    return G._active_panel, sk


def gate_f8():
    """Extrude + Pocket + Revolve option completion (F8), through
    the guided panels. Sections A-G (see the module docstring)."""
    global doc
    # -- Section A: Direction (Extrude) --------------------------------
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f8_a_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-f8-a', 'Extrude panel did not open')
        return
    panel, sk = _f8_new_sketch_on_plane(panel, 0, 0, 10, 10)
    check("g_f8_a_sketch_return", panel is not None and sk is not None)
    if panel is None:
        close_any_dialog()
        return
    click_at(App.Vector(5, 5, 0))
    QTest.qWait(300)
    Gui.updateGui()
    items = [panel.type_combo.itemText(i)
             for i in range(panel.type_combo.count())]
    check("g_f8_a_type_offers_upto",
          "Up to first" in items and "Up to face" in items,
          "items=%s" % (items,))
    idx = panel.type_combo.findText("Two dimensions")
    two_dim_disabled = None
    if idx >= 0:
        try:
            item = panel.type_combo.model().item(idx)
            two_dim_disabled = (item is not None
                                and not item.isEnabled())
        except Exception as e:
            two_dim_disabled = "model.item error: %s" % e
    check("g_f8_a_two_dim_still_disabled", two_dim_disabled is True,
          "item enabled=%s" % (not two_dim_disabled
                               if isinstance(two_dim_disabled, bool)
                               else two_dim_disabled))
    # Direction "Two sides": Length 5 + Length2 3 -> own solid 800.
    check("g_f8_a_direction_set",
          _f8_set_combo(panel.direction_combo, "Two sides"))
    _f8_type_spin(panel.length_spin, "5")
    _f8_type_spin(panel.length2_spin, "3")
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 800.0) < 1e-3, timeout=5.0)
    check("g_f8_a_two_sides_800", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f8_a_length2_enabled_two_sides",
          panel.length2_spin.isEnabled())
    # Direction "One side": Length2 disabled.
    _f8_set_combo(panel.direction_combo, "One side")
    check("g_f8_a_length2_disabled_one_side",
          not panel.length2_spin.isEnabled())
    # Direction "Symmetric", Length 10 -> 1000, z -5..5.
    _f8_set_combo(panel.direction_combo, "Symmetric")
    _f8_type_spin(panel.length_spin, "10")
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1000.0) < 1e-3, timeout=5.0)
    check("g_f8_a_symmetric_1000", ok, "vol=%s" % (feat_vol(panel),))
    bb = None
    try:
        bb = panel.feature.Shape.BoundBox
    except Exception:
        pass
    check("g_f8_a_symmetric_z",
          bb is not None and abs(bb.ZMin + 5) < 1e-6
          and abs(bb.ZMax - 5) < 1e-6,
          "z=[%s, %s]" % ((bb.ZMin, bb.ZMax) if bb else (None, None)))
    # Midplane checkbox mirrors the Direction combo both ways.
    check("g_f8_a_midplane_checked_symmetric",
          panel.midplane_check.isChecked())
    _f8_set_combo(panel.direction_combo, "Two sides")
    check("g_f8_a_midplane_unchecked_two_sides",
          not panel.midplane_check.isChecked())
    _f8_set_combo(panel.direction_combo, "One side")
    check("g_f8_a_midplane_unchecked_one_side",
          not panel.midplane_check.isChecked())
    QTest.mouseClick(panel.midplane_check, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(10, panel.midplane_check.height() // 2))
    Gui.updateGui()
    time.sleep(0.4)
    check("g_f8_a_midplane_click_sets_symmetric",
          panel.direction_combo.currentText() == "Symmetric")
    QTest.mouseClick(panel.midplane_check, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(10, panel.midplane_check.height() // 2))
    Gui.updateGui()
    time.sleep(0.4)
    check("g_f8_a_midplane_unclick_sets_one_side",
          panel.direction_combo.currentText() == "One side")
    # The new numeric fields are registered for parameter binding (F7).
    check("g_f8_a_binding_keys",
          all(k in getattr(panel, "_binding_fields", {})
              for k in ("taper", "taper2", "startoffset")),
          "keys=%s" % (list(getattr(panel, "_binding_fields", {}).keys()),))

    # -- Section B: Taper (Extrude), same panel -----------------------
    _f8_set_combo(panel.type_combo, "Dimension")
    _f8_set_combo(panel.direction_combo, "One side")
    _f8_type_spin(panel.length_spin, "10")
    _f8_type_spin(panel.taper_spin, "5")
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1185.18) < 0.5, timeout=5.0)
    top = None
    try:
        top = _f8_top_area(panel.feature.Shape, 10.0)
    except Exception:
        pass
    check("g_f8_b_taper_plus5_1185", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f8_b_taper_plus5_top_138", top is not None
          and abs(top - 138.06) < 0.5, "top=%s" % (top,))
    _f8_type_spin(panel.taper_spin, "-5")
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 835.23) < 0.5, timeout=5.0)
    top = None
    try:
        top = _f8_top_area(panel.feature.Shape, 10.0)
    except Exception:
        pass
    check("g_f8_b_taper_minus5_835", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f8_b_taper_minus5_top_68", top is not None
          and abs(top - 68.07) < 0.5, "top=%s" % (top,))
    check("g_f8_b_taper_tooltip_names_convention",
          "positive widens" in (panel.taper_spin.toolTip() or ""),
          "tip=%r" % (panel.taper_spin.toolTip(),))
    # Taper angle 2 only when two-sided.
    _f8_set_combo(panel.direction_combo, "Two sides")
    check("g_f8_b_taper2_enabled_two_sides",
          panel.taper2_spin.isEnabled())
    _f8_set_combo(panel.direction_combo, "One side")
    check("g_f8_b_taper2_disabled_one_side",
          not panel.taper2_spin.isEnabled())
    _f8_set_combo(panel.direction_combo, "Two sides")
    _f8_type_spin(panel.length_spin, "5")
    _f8_type_spin(panel.length2_spin, "5")
    _f8_type_spin(panel.taper_spin, "5")
    _f8_type_spin(panel.taper2_spin, "10")
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid(), timeout=5.0)
    bb = None
    try:
        bb = panel.feature.Shape.BoundBox
    except Exception:
        pass
    ztxt = ("[%s, %s]" % (bb.ZMin, bb.ZMax)) if bb is not None \
        else "[None, None]"
    check("g_f8_b_two_sided_taper_valid_z",
          ok and bb is not None
          and abs(bb.ZMin + 5) < 1e-6 and abs(bb.ZMax - 5) < 1e-6,
          "valid=%s z=%s" % (ok, ztxt))
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)

    # -- Section C: UpToFace (Extrude), on a block --------------------
    doc, sk0, pad0 = build_block_via_panel()
    check("g_f8_c_setup_block_1000", pad0 is not None
          and abs(pad0.Shape.Volume - 1000.0) < 1e-6,
          "vol=%s" % (pad0.Shape.Volume if pad0 is not None else None))
    if pad0 is None:
        skip('g-f8-c', 'block build failed')
        close_any_dialog()
        return
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f8_c_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-f8-c', 'Extrude panel did not open')
        return
    panel, sk = _f8_new_sketch_on_plane(panel, 2, 2, 8, 8)
    check("g_f8_c_sketch_return", panel is not None and sk is not None)
    if panel is None:
        close_any_dialog()
        return
    click_at(App.Vector(5, 5, 0))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f8_c_type_set",
          _f8_set_combo(panel.type_combo, "Up to face"))
    check("g_f8_c_length_disabled_uptoface",
          not panel.length_spin.isEnabled())
    QTest.mouseClick(panel.uptoface_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    check("g_f8_c_target_pick_armed",
          getattr(panel, "_target_pick_slot", None) == "uptoface"
          and "Click the face" in panel.status_label.text(),
          "slot=%s status=%s" % (getattr(panel, "_target_pick_slot", None),
                                 panel.status_label.text()))
    click_at(App.Vector(5, 5, 10))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f8_c_uptoface_pick_set",
          getattr(panel, "_uptoface_target", None) is not None,
          "target=%s" % (getattr(panel, "_uptoface_target", None),))
    # The 6x6 tool is fully inside the block, so the panel
    # auto-detects a Cut (probe 9): a Pocket that removes the column
    # -> body 640. (The sketch must sit inside the block's 0..10
    # footprint: a -3..3 sketch only overlaps it by a quarter, 90.)
    check("g_f8_c_auto_cut",
          panel.feature is not None
          and panel.feature.TypeId == "PartDesign::Pocket",
          "type=%s" % (panel.feature.TypeId
                       if panel.feature is not None else None))
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 640.0) < 1e-3, timeout=5.0)
    check("g_f8_c_uptoface_640", ok, "vol=%s" % (feat_vol(panel),))
    # Vertical face refused inline, stays armed, target kept.
    QTest.mouseClick(panel.uptoface_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    target_before = getattr(panel, "_uptoface_target", None)
    click_at(App.Vector(4.5, 0, 5), view="Front")
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f8_c_vertical_refused",
          "parallel" in panel.status_label.text()
          and getattr(panel, "_target_pick_slot", None) == "uptoface"
          and getattr(panel, "_uptoface_target", None) == target_before,
          "status=%s" % (panel.status_label.text(),))
    # Coplanar face (the block bottom, in the profile plane) refused.
    # The click must sit outside the sketch (2..8) but on the bottom
    # face (0..10): (9,9,0).
    click_at(App.Vector(9, 9, 0), view="Bottom")
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f8_c_coplanar_refused",
          "profile plane" in panel.status_label.text()
          and getattr(panel, "_target_pick_slot", None) == "uptoface"
          and getattr(panel, "_uptoface_target", None) == target_before,
          "status=%s" % (panel.status_label.text(),))
    # Clear waits for a new target; OK is greyed.
    QTest.mouseClick(panel.uptoface_clear_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    btn = ok_button()
    check("g_f8_c_clear_waits",
          getattr(panel, "_uptoface_target", None) is None
          and btn is not None and not btn.isEnabled(),
          "target=%s ok_enabled=%s" % (
              getattr(panel, "_uptoface_target", None),
              btn.isEnabled() if btn is not None else None))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section D: UpToFirst (Extrude) -------------------------------
    doc, sk0, pad0 = build_block_via_panel()
    check("g_f8_d_setup_block_1000", pad0 is not None
          and abs(pad0.Shape.Volume - 1000.0) < 1e-6,
          "vol=%s" % (pad0.Shape.Volume if pad0 is not None else None))
    if pad0 is None:
        skip('g-f8-d', 'block build failed')
        close_any_dialog()
        return
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f8_d_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-f8-d', 'Extrude panel did not open')
        return
    panel, sk = _f8_new_sketch_on_plane(panel, 2, 2, 8, 8)
    check("g_f8_d_sketch_return", panel is not None and sk is not None)
    if panel is None:
        close_any_dialog()
        return
    click_at(App.Vector(5, 5, 0))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f8_d_type_set",
          _f8_set_combo(panel.type_combo, "Up to first"))
    check("g_f8_d_length_disabled_uptofirst",
          not panel.length_spin.isEnabled())
    # Same auto-Cut as section C: the internal 6x6 tool is a Pocket
    # that removes the column -> body 640.
    check("g_f8_d_auto_cut",
          panel.feature is not None
          and panel.feature.TypeId == "PartDesign::Pocket",
          "type=%s" % (panel.feature.TypeId
                       if panel.feature is not None else None))
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 640.0) < 1e-3, timeout=5.0)
    check("g_f8_d_uptofirst_640", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section E: Start (Extrude) -----------------------------------
    doc, sk0, pad0 = build_block_via_panel()
    check("g_f8_e_setup_block_1000", pad0 is not None
          and abs(pad0.Shape.Volume - 1000.0) < 1e-6,
          "vol=%s" % (pad0.Shape.Volume if pad0 is not None else None))
    if pad0 is None:
        skip('g-f8-e', 'block build failed')
        close_any_dialog()
        return
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f8_e_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-f8-e', 'Extrude panel did not open')
        return
    panel, sk = _f8_new_sketch_on_plane(panel, 0, 0, 10, 10)
    check("g_f8_e_sketch_return", panel is not None and sk is not None)
    if panel is None:
        close_any_dialog()
        return
    click_at(App.Vector(5, 5, 0))
    QTest.qWait(300)
    Gui.updateGui()
    # Start Offset 2 + Length 5 -> own solid z 2..7, vol 500.
    check("g_f8_e_start_set",
          _f8_set_combo(panel.start_combo, "Offset"))
    check("g_f8_e_start_offset_enabled",
          panel.start_offset_spin.isEnabled())
    _f8_type_spin(panel.start_offset_spin, "2")
    _f8_type_spin(panel.length_spin, "5")
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and _f8_own(panel)[0] is not None
              and abs(_f8_own(panel)[0] - 500.0) < 1e-3, timeout=5.0)
    vol, bb = _f8_own(panel)
    check("g_f8_e_offset_500", ok, "ownvol=%s" % (vol,))
    check("g_f8_e_offset_z27", bb is not None
          and abs(bb.ZMin - 2) < 1e-6 and abs(bb.ZMax - 7) < 1e-6,
          "z=[%s, %s]" % ((bb.ZMin, bb.ZMax) if bb else (None, None)))
    # Start Reference to the top face -> own solid z 10..15, vol 500.
    check("g_f8_e_start_ref_set",
          _f8_set_combo(panel.start_combo, "Reference"))
    QTest.mouseClick(panel.start_ref_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    check("g_f8_e_start_ref_armed",
          getattr(panel, "_target_pick_slot", None) == "startref",
          "slot=%s" % (getattr(panel, "_target_pick_slot", None),))
    click_at(App.Vector(5, 5, 10))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f8_e_start_ref_set_target",
          getattr(panel, "_start_reference", None) is not None,
          "ref=%s" % (getattr(panel, "_start_reference", None),))
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and _f8_own(panel)[0] is not None
              and abs(_f8_own(panel)[0] - 500.0) < 1e-3, timeout=5.0)
    vol, bb = _f8_own(panel)
    check("g_f8_e_reference_500", ok, "ownvol=%s" % (vol,))
    check("g_f8_e_reference_z1015", bb is not None
          and abs(bb.ZMin - 10) < 1e-6 and abs(bb.ZMax - 15) < 1e-6,
          "z=[%s, %s]" % ((bb.ZMin, bb.ZMax) if bb else (None, None)))
    check("g_f8_e_startoffset_bound",
          "startoffset" in getattr(panel, "_binding_fields", {}),
          "keys=%s" % (list(getattr(panel, "_binding_fields", {}).keys()),))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section F: Pocket UpToFace + Taper ---------------------------
    # 20x20x10 base via the Extrude panel (the SH-8 numbers need the
    # widening taper to stay inside the base).
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f8_f_base_panel_open", panel is not None)
    if panel is None:
        skip('g-f8-f', 'Extrude panel did not open')
        return
    panel, sk = _f8_new_sketch_on_plane(panel, -10, -10, 10, 10)
    check("g_f8_f_base_sketch_return",
          panel is not None and sk is not None)
    if panel is None:
        close_any_dialog()
        return
    click_at(App.Vector(0, 0, 0))
    QTest.qWait(300)
    Gui.updateGui()
    _f8_type_spin(panel.length_spin, "10")
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 4000.0) < 1e-3, timeout=5.0)
    check("g_f8_f_base_4000", ok, "vol=%s" % (feat_vol(panel),))
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    # Pocket panel, new sketch on the top face (F3 flow).
    click_strip("Modern_Pocket")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f8_f_pocket_panel_open", panel is not None)
    if panel is None:
        skip('g-f8-f', 'Pocket panel did not open')
        return
    top = _top_face_entry(panel)
    check("g_f8_f_top_face_entry_found", top is not None,
          "top=%s" % (top,))
    if top is None:
        close_any_dialog()
        return
    top_idx, (top_obj, top_sub) = top
    panel.plane_combo.setCurrentIndex(top_idx)
    Gui.updateGui()
    time.sleep(0.3)
    QTest.mouseClick(panel.new_sketch_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(600)
    sk = panel._edit_sketch
    if sk is None:
        check("g_f8_f_pocket_sketch_created", False, "no sketch created")
        close_any_dialog()
        return
    ok, info, z = _attach_record(sk)
    check("g_f8_f_pocket_sketch_on_top",
          ok and z is not None and abs(z - 10.0) < 1e-6, info)
    rect(sk, -5, -5, 5, 5)
    doc.recompute()
    Gui.updateGui()
    QTest.qWait(400)
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    if not poll(lambda: G._active_panel is not None
                and Gui.Control.activeTaskDialog() is not None,
                timeout=8.0):
        check("g_f8_f_pocket_return", False, "no return panel")
        close_any_dialog()
        return
    panel = G._active_panel
    check("g_f8_f_pocket_return",
          panel is not None and panel.sketch is not None
          and panel.sketch.Name == sk.Name
          and panel.profile_btn.text() == "1 selected",
          "sketch=%s btn=%s" % (
              panel.sketch.Name
              if panel is not None and panel.sketch else None,
              panel.profile_btn.text() if panel is not None else None))
    # UpToFace to the bottom face -> body 3000.
    check("g_f8_f_type_set",
          _f8_set_combo(panel.type_combo, "Up to face"))
    QTest.mouseClick(panel.uptoface_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(4.5, 4.5, 0), view="Bottom")
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f8_f_uptoface_pick_set",
          getattr(panel, "_uptoface_target", None) is not None,
          "target=%s" % (getattr(panel, "_uptoface_target", None),))
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 3000.0) < 1e-3, timeout=5.0)
    check("g_f8_f_pocket_uptoface_3000", ok, "vol=%s" % (feat_vol(panel),))
    # Taper: back to Dimension, Depth 5, Taper 5, Reversed OFF
    # (the default Reversed cuts up, away from the solid).
    check("g_f8_f_taper_type_set",
          _f8_set_combo(panel.type_combo, "Dimension"))
    _f8_type_spin(panel.depth_spin, "5")
    _f8_type_spin(panel.taper_spin, "5")
    if panel.reversed_check.isChecked():
        QTest.mouseClick(panel.reversed_check, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier,
                         QtCore.QPoint(10,
                                       panel.reversed_check.height() // 2))
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f8_f_reversed_off_for_taper",
          not panel.reversed_check.isChecked())
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 3454.98) < 0.5, timeout=5.0)
    check("g_f8_f_pocket_taper_3455", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f8_f_pocket_taper_tooltip",
          "positive widens" in (panel.taper_spin.toolTip() or ""),
          "tip=%r" % (panel.taper_spin.toolTip(),))
    check("g_f8_f_pocket_binding_keys",
          all(k in getattr(panel, "_binding_fields", {})
              for k in ("taper", "startoffset")),
          "keys=%s" % (list(getattr(panel, "_binding_fields", {}).keys()),))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section G: Revolve Direction ----------------------------------
    doc, body = _fresh_doc("F8G")
    skp, ska, sk2 = _setup_axis_sketches(doc, body)
    click_strip("Modern_Revolve")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f8_g_revolve_panel_open", panel is not None)
    if panel is None:
        skip('g-f8-g', 'Revolve panel did not open')
        return
    click_at(App.Vector(3, 1, 0))
    QTest.qWait(300)
    Gui.updateGui()
    check("g_f8_g_profile_set",
          panel.sketch is not None and panel.sketch.Name == "ProfileSketch",
          "sketch=%s" % (panel.sketch.Name if panel.sketch else None))
    idx = panel.axis_combo.findText("Sketch V axis")
    check("g_f8_g_axis_v_found", idx >= 0)
    if idx >= 0:
        panel.axis_combo.setCurrentIndex(idx)
        Gui.updateGui()
        time.sleep(0.4)
    check("g_f8_g_direction_set",
          _f8_set_combo(panel.direction_combo, "Two sides"))
    _f8_type_spin(panel.angle_spin, "90")
    _f8_type_spin(panel.angle2_spin, "45")
    check("g_f8_g_angle2_enabled_two_sides",
          panel.angle2_spin.isEnabled())
    ok = poll(lambda: panel.feature is not None
              and panel.feature.isValid()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 28.27) < 0.5, timeout=5.0)
    check("g_f8_g_two_sides_28", ok, "vol=%s" % (feat_vol(panel),))
    _f8_set_combo(panel.direction_combo, "One side")
    check("g_f8_g_angle2_disabled_one_side",
          not panel.angle2_spin.isEnabled())
    _f8_set_combo(panel.direction_combo, "Symmetric")
    check("g_f8_g_midplane_checked_symmetric",
          panel.midplane_check.isChecked())
    close_any_dialog()
    time.sleep(0.5)


# ---------------------------------------------------------------- G-F9 --
def _f9_combo_items(combo):
    try:
        return [combo.itemText(i) for i in range(combo.count())]
    except Exception:
        return []


def _f9_click_check(check):
    """Click a checkbox's indicator (F2 lesson: it hit-tests the
    indicator + text, not the whole rect)."""
    QTest.mouseClick(check, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier,
                     QtCore.QPoint(10, check.height() // 2))
    Gui.updateGui()
    time.sleep(0.3)


def _f9_block(x1, y1, z):
    """Headless block in the active doc: rect sketch + Pad.
    Returns (body, pad)."""
    d = App.ActiveDocument
    body = d.addObject("PartDesign::Body", "Body")
    sk = d.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    rect(sk, 0, 0, x1, y1)
    pad = d.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = z
    d.recompute()
    Gui.updateGui()
    time.sleep(0.3)
    return body, pad


def _f9_fresh_block(x1, y1, z):
    """Fresh doc + headless block. Returns (doc, body, pad)."""
    global doc
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    body, pad = _f9_block(x1, y1, z)
    return doc, body, pad


def _f9_centre(panel):
    """(x, y) parsed from the Hole centre label, or None."""
    import re as _re
    try:
        m = _re.search(r"\(([0-9.]+), ([0-9.]+)\)",
                       panel.centre_label.text())
        if m:
            return (float(m.group(1)), float(m.group(2)))
    except Exception:
        pass
    return None


def _f10_edge_by_points(shape, p1, p2):
    """Edge subname whose endpoints are p1/p2 (either order) —
    geometry-resolved, never by assumed subname order (F0 §4
    finding 4)."""
    for i, e in enumerate(shape.Edges):
        try:
            a = e.valueAt(e.FirstParameter)
            b = e.valueAt(e.LastParameter)
        except Exception:
            continue
        if ((a - p1).Length < 1e-6 and (b - p2).Length < 1e-6) or \
           ((a - p2).Length < 1e-6 and (b - p1).Length < 1e-6):
            return "Edge%d" % (i + 1)
    return None


def _f10_slot_block():
    """Fresh doc + capsule-profile Pad (20x10 slot, h10, 1785.40).
    Returns (doc, body, pad). The top rim is a closed tangent loop
    of 4 edges — the F10 fixture. The sketch is unconstrained
    (S0: fully-constrained is not required to pad)."""
    global doc
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    body = doc.addObject("PartDesign::Body", "Body")
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    sk.addGeometry(Part.LineSegment(App.Vector(5, 0, 0),
                                    App.Vector(15, 0, 0)), False)
    sk.addGeometry(Part.ArcOfCircle(
        Part.Circle(App.Vector(15, 5, 0), App.Vector(0, 0, 1), 5),
        -math.pi / 2, math.pi / 2), False)
    sk.addGeometry(Part.LineSegment(App.Vector(15, 10, 0),
                                    App.Vector(5, 10, 0)), False)
    sk.addGeometry(Part.ArcOfCircle(
        Part.Circle(App.Vector(5, 5, 0), App.Vector(0, 0, 1), 5),
        math.pi / 2, 3 * math.pi / 2), False)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    Gui.updateGui()
    time.sleep(0.3)
    return doc, body, pad


def _f10_one_fillet_block():
    """Fresh doc + 20x20x10 block with ONE top edge filleted R2
    (3982.83). Returns (doc, body, pad, fil). The top face's
    tangent face chain is {top, fillet, side} — the F10 Shell
    fixture (stock Thickness does not propagate; the chain is
    what makes the shell buildable)."""
    doc, body, pad = _f9_fresh_block(20, 20, 10)
    top_sub = None
    for i, e in enumerate(pad.Shape.Edges):
        try:
            a = e.valueAt(e.FirstParameter)
            b = e.valueAt(e.LastParameter)
        except Exception:
            continue
        if abs(a.z - 10) < 1e-6 and abs(b.z - 10) < 1e-6 \
           and abs(a.y) < 1e-6 and abs(b.y) < 1e-6:
            top_sub = "Edge%d" % (i + 1)
            break
    fil = doc.addObject("PartDesign::Fillet", "Fillet")
    body.addObject(fil)
    fil.Base = (pad, [top_sub])
    fil.Radius = 2.0
    doc.recompute()
    Gui.updateGui()
    time.sleep(0.3)
    return doc, body, pad, fil


def gate_f9():
    """Hole + Fillet + Chamfer + Shell option completion + Hole
    presets (F9), through the guided panels. Sections A-F (see the
    module docstring)."""
    global doc
    # -- Section A: Hole cut / thread / drill ------------------------
    doc, sk0, pad0 = build_block_via_panel()
    click_strip("Modern_Hole")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f9_a_hole_panel_open", panel is not None)
    if panel is None:
        skip('g-f9-a', 'Hole panel did not open')
        return
    click_at(App.Vector(5, 5, 10))
    poll(lambda: panel._face is not None, timeout=3.0)
    check("g_f9_a_face_pick", panel._face is not None)
    _f8_type_spin(panel.diameter_spin, "3")
    _f8_type_spin(panel.depth_spin, "10")
    check("g_f9_a_cuttype_offers",
          "Counterbore" in _f9_combo_items(panel.cuttype_combo)
          and "Countersink" in _f9_combo_items(panel.cuttype_combo)
          and "Counterdrill" in _f9_combo_items(panel.cuttype_combo))
    _f8_set_combo(panel.cuttype_combo, "Counterbore")
    _f8_type_spin(panel.cutdiameter_spin, "7")
    _f8_type_spin(panel.cutdepth_spin, "2")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 866.48) < 0.5, timeout=5.0)
    check("g_f9_a_counterbore_866", ok, "vol=%s" % (feat_vol(panel),))
    _f8_set_combo(panel.cuttype_combo, "Countersink")
    _f8_type_spin(panel.cutdiameter_spin, "7")
    _f8_type_spin(panel.cutangle_spin, "90")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 902.09) < 0.5, timeout=5.0)
    check("g_f9_a_countersink_902", ok, "vol=%s" % (feat_vol(panel),))
    _f8_set_combo(panel.cuttype_combo, "None")
    _f9_click_check(panel.threaded_check)
    check("g_f9_a_threaded_checked", panel.threaded_check.isChecked())
    _f8_set_combo(panel.threadtype_combo, "ISOMetricProfile")
    ok = poll(lambda: "M6x1.0" in _f9_combo_items(panel.threadsize_combo),
              timeout=5.0)
    check("g_f9_a_threadsize_m6", ok)
    _f8_set_combo(panel.threadsize_combo, "M6x1.0")
    _f8_type_spin(panel.diameter_spin, "6")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 803.65) < 0.5, timeout=5.0)
    check("g_f9_a_cosmetic_m6_803", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f9_a_tapdrill_status",
          "5.00" in panel.status_label.text(),
          "status=%s" % panel.status_label.text()[:120])
    check("g_f9_a_threadoffset_disabled",
          not panel.threadoffset_spin.isEnabled())
    _f9_click_check(panel.threaded_check)
    check("g_f9_a_threaded_off", not panel.threaded_check.isChecked())
    _f8_set_combo(panel.drillpoint_combo, "Angled")
    _f8_type_spin(panel.drillpointangle_spin, "118")
    _f8_type_spin(panel.depth_spin, "5")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 841.64) < 0.5, timeout=5.0)
    check("g_f9_a_angled_drill_841", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section B: Hole placement -----------------------------------
    doc, sk0, pad0 = build_block_via_panel()
    body = pad0.getParentGeoFeatureGroup()
    src = doc.addObject("Sketcher::SketchObject", "SourcePts")
    body.addObject(src)
    src.Placement = App.Placement(App.Vector(0, 0, 10), App.Rotation())
    src.addGeometry(Part.Point(App.Vector(3, 3, 0)), False)
    src.addGeometry(Part.Point(App.Vector(7, 7, 0)), False)
    doc.recompute()
    Gui.updateGui()
    time.sleep(0.3)
    click_strip("Modern_Hole")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f9_b_hole_panel_open", panel is not None)
    if panel is None:
        skip('g-f9-b', 'Hole panel did not open')
        return
    check("g_f9_b_placement_offers",
          _f9_combo_items(panel.placement_combo)
          == ["Single point", "Reference lines", "From sketch"],
          "items=%s" % (_f9_combo_items(panel.placement_combo),))
    click_at(App.Vector(5, 5, 10))
    poll(lambda: panel._face is not None, timeout=3.0)
    check("g_f9_b_face_pick", panel._face is not None)
    # Single point: drag the centre and watch it follow.
    c0 = _f9_centre(panel)
    check("g_f9_b_drag_start_centre", c0 is not None
          and abs(c0[0] - 5.0) < 0.05 and abs(c0[1] - 5.0) < 0.05,
          "centre=%s" % (c0,))
    if c0 is not None:
        w = gl_widget()
        px, py = projected(App.Vector(c0[0], c0[1], 10))
        tx, ty = projected(App.Vector(c0[0] + 2.5, c0[1], 10))
        QTest.mousePress(w, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier, QtCore.QPoint(px, py))
        Gui.updateGui()
        for f in (0.33, 0.66, 1.0):
            mx = int(px + (tx - px) * f)
            my = int(py + (ty - py) * f)
            QTest.mouseMove(w, QtCore.QPoint(mx, my))
            Gui.updateGui()
            QTest.qWait(100)
        QTest.mouseRelease(w, QtCore.Qt.LeftButton,
                           QtCore.Qt.NoModifier, QtCore.QPoint(tx, ty))
        Gui.updateGui()
        ok = poll(lambda: _f9_centre(panel) is not None
                  and abs(_f9_centre(panel)[0] - (c0[0] + 2.5)) < 0.15
                  and abs(_f9_centre(panel)[1] - c0[1]) < 0.15,
                  timeout=5.0)
        check("g_f9_b_drag_moves_centre", ok,
              "centre=%s" % (_f9_centre(panel),))
    # Reference lines: no lines -> invalid; one line + 3 mm -> (5, 3).
    _f8_set_combo(panel.placement_combo, "Reference lines")
    check("g_f9_b_ref_no_lines_invalid", not panel._is_valid())
    btn = _settle_ok_button()
    check("g_f9_b_ref_no_lines_ok_grey",
          btn is not None and not btn.isEnabled())
    QTest.mouseClick(panel._ref_rows[0][0], QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(5, -0.02, 10),
             predicate=lambda: panel._ref_lines[0] is not None,
             panel=panel, label="g-f9-b ref line edge")
    ok = poll(lambda: panel._ref_lines[0] is not None, timeout=5.0)
    check("g_f9_b_ref_line_picked", ok, "lines=%s" % (panel._ref_lines,))
    _f8_type_spin(panel._ref_rows[0][1], "3")
    ok = poll(lambda: _f9_centre(panel) is not None
              and abs(_f9_centre(panel)[0] - 5.0) < 0.05
              and abs(_f9_centre(panel)[1] - 3.0) < 0.05, timeout=5.0)
    check("g_f9_b_ref_centre_5_3", ok, "centre=%s" % (_f9_centre(panel),))
    # From sketch: click one of the source points in the canvas.
    _f8_set_combo(panel.placement_combo, "From sketch")
    QTest.mouseClick(panel.from_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(3, 3, 10))
    ok = poll(lambda: panel._from_sketch is not None, timeout=5.0)
    check("g_f9_b_from_sketch_adopted", ok)
    ok = poll(lambda: panel.from_list.count() == 2, timeout=5.0)
    check("g_f9_b_from_list_two", ok,
          "count=%s" % (panel.from_list.count(),))
    if panel.from_list.count() == 2:
        for i in range(2):
            panel.from_list.item(i).setCheckState(QtCore.Qt.Checked)
        Gui.updateGui()
        ok = poll(lambda: feat_vol(panel) is not None
                  and abs(feat_vol(panel) - 803.65) < 0.5, timeout=5.0)
        check("g_f9_b_from_sketch_803", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section C: Hole presets + Show presets off ------------------
    doc, body, pad = _f9_fresh_block(20, 20, 10)
    click_strip("Modern_Hole")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f9_c_hole_panel_open", panel is not None)
    if panel is None:
        skip('g-f9-c', 'Hole panel did not open')
        return
    click_at(App.Vector(10, 10, 10),
             predicate=lambda: panel._face is not None,
             clear=panel._on_clear_face, panel=panel,
             label="g-f9-c face")
    poll(lambda: panel._face is not None, timeout=3.0)
    check("g_f9_c_face_pick", panel._face is not None)
    items = _f9_combo_items(panel.preset_combo)
    check("g_f9_c_presets_offered",
          "M6 clearance / counterbore" in items
          and "1/4-20 tapped" in items, "items=%s" % (items,))
    _f8_set_combo(panel.preset_combo, "M6 clearance / counterbore")
    check("g_f9_c_m6_fields",
          abs(panel.diameter_spin.value() - 6.6) < 0.01
          and panel.cuttype_combo.currentText() == "Counterbore"
          and abs(panel.cutdiameter_spin.value() - 11.0) < 0.01
          and abs(panel.cutdepth_spin.value() - 6.0) < 0.01,
          "dia=%s cut=%s" % (panel.diameter_spin.value(),
                             panel.cuttype_combo.currentText()))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 3292.95) < 0.5, timeout=5.0)
    check("g_f9_c_m6_preset_3292", ok, "vol=%s" % (feat_vol(panel),))
    _f8_set_combo(panel.preset_combo, "1/4-20 tapped")
    check("g_f9_c_quarter_fields",
          panel.threadtype_combo.currentText() == "UNC"
          and panel.threadsize_combo.currentText() == "1/4"
          and panel.threadfit_combo.currentText() == "Normal"
          and abs(panel.diameter_spin.value() - 5.1) < 0.01,
          "type=%s size=%s fit=%s dia=%s"
          % (panel.threadtype_combo.currentText(),
             panel.threadsize_combo.currentText(),
             panel.threadfit_combo.currentText(),
             panel.diameter_spin.value()))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 3795.72) < 0.5, timeout=5.0)
    check("g_f9_c_quarter_preset_3795", ok, "vol=%s" % (feat_vol(panel),))
    panel.preset_name.setFocus()
    panel.preset_name.selectAll()
    QTest.keyClicks(panel.preset_name, "GateTest")
    QTest.mouseClick(panel.preset_save_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    ok = poll(lambda: "GateTest" in _f9_combo_items(panel.preset_combo),
              timeout=5.0)
    check("g_f9_c_save_roundtrip", ok)
    _f8_set_combo(panel.preset_combo, "GateTest")
    QTest.mouseClick(panel.preset_delete_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    ok = poll(lambda: "GateTest" not in _f9_combo_items(panel.preset_combo),
              timeout=5.0)
    check("g_f9_c_delete_roundtrip", ok)
    _f9_click_check(panel.show_presets_check)
    check("g_f9_c_show_off_row_hidden", not panel.preset_row.isVisible())
    check("g_f9_c_show_off_param", not G.hole_presets_shown())
    check("g_f9_c_show_off_still_works", panel.diameter_spin.isEnabled())
    _f9_click_check(panel.show_presets_check)
    check("g_f9_c_show_on_restored",
          panel.preset_row.isVisible() and G.hole_presets_shown())
    close_any_dialog()
    time.sleep(0.5)
    # -- Section D: Fillet sets + Full Round -------------------------
    doc, body, pad = _f9_fresh_block(20, 10, 12)
    click_strip("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f9_d_fillet_panel_open", panel is not None)
    if panel is None:
        skip('g-f9-d', 'Fillet panel did not open')
        return
    rt_items = _f9_combo_items(panel.radiustype_combo)
    check("g_f9_d_radiustype_offers",
          rt_items == ["Constant", "Full Round", "Chord Length",
                       "Variable"], "items=%s" % (rt_items,))
    try:
        model = panel.radiustype_combo.model()
        chord_off = not model.item(2).isEnabled()
        var_off = not model.item(3).isEnabled()
    except Exception:
        chord_off = var_off = False
    check("g_f9_d_chord_variable_disabled", chord_off and var_off)
    check("g_f9_d_greyed_controls",
          not panel.tangency_spin.isEnabled()
          and not panel.filletshape_combo.isEnabled()
          and not panel.cornertype_combo.isEnabled()
          # F10: the chain box is now live (checked, enabled,
          # labelled pick-time) — no longer a greyed placeholder.
          and panel.tangent_chain_check.isChecked()
          and panel.tangent_chain_check.isEnabled()
          and panel.tangent_chain_check.text()
          == "Tangent chain (pick-time)")
    _f8_set_combo(panel.radiustype_combo, "Full Round")
    click_at(App.Vector(10, 5, 12),
             predicate=lambda: len(panel._edges) == 2,
             clear=panel._on_clear_selection, panel=panel,
             label="g-f9-d full-round face")
    ok = poll(lambda: len(panel._edges) == 2, timeout=5.0)
    check("g_f9_d_fullround_two_edges", ok, "edges=%s" % (panel._edges,))
    check("g_f9_d_fullround_radius_49",
          abs(panel.radius_spin.value() - 4.9) < 0.05,
          "radius=%s" % (panel.radius_spin.value(),))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 2193.90) < 0.5, timeout=5.0)
    check("g_f9_d_fullround_2193", ok, "vol=%s" % (feat_vol(panel),))
    QTest.mouseClick(panel.add_set_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    ok = poll(lambda: panel.sets_list.count() == 2, timeout=3.0)
    check("g_f9_d_add_set_two", ok,
          "count=%s" % (panel.sets_list.count(),))
    check("g_f9_d_second_set_invalid", not panel._is_valid())
    btn = _settle_ok_button()
    check("g_f9_d_second_set_ok_grey",
          btn is not None and not btn.isEnabled())
    QTest.mouseClick(panel.remove_set_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    ok = poll(lambda: panel.sets_list.count() == 1, timeout=3.0)
    check("g_f9_d_remove_set_one", ok)
    check("g_f9_d_back_to_valid", panel._is_valid())
    close_any_dialog()
    time.sleep(0.5)
    doc, body, pad = _f9_fresh_block(20, 10, 12)
    click_strip("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f9_d_fillet_panel_open2", panel is not None)
    if panel is not None:
        _f8_type_spin(panel.radius_spin, "1")
        click_at(App.Vector(10, 5, 12),
                 predicate=lambda: len(panel._faces) == 1,
                 clear=panel._on_clear_selection, panel=panel,
                 label="g-f9-d face")
        ok = poll(lambda: len(panel._faces) == 1, timeout=5.0)
        check("g_f9_d_face_pick_one_face", ok,
              "faces=%s edges=%s" % (panel._faces, panel._edges))
        ok = poll(lambda: feat_vol(panel) is not None
                  and abs(feat_vol(panel) - 2387.51) < 0.5, timeout=5.0)
        check("g_f9_d_face_r1_2387", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section E: Chamfer types + flip -----------------------------
    doc, body, pad = _f9_fresh_block(10, 10, 10)
    click_strip("Modern_Chamfer")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f9_e_chamfer_panel_open", panel is not None)
    if panel is None:
        skip('g-f9-e', 'Chamfer panel did not open')
        return
    check("g_f9_e_greyed_controls",
          not panel.chamfer_cornertype_combo.isEnabled()
          # F10: the chain box is now live (checked, enabled,
          # labelled pick-time) — no longer a greyed placeholder.
          and panel.tangent_chain_check.isChecked()
          and panel.tangent_chain_check.isEnabled()
          and panel.tangent_chain_check.text()
          == "Tangent chain (pick-time)"
          and not panel.size2_spin.isEnabled()
          and not panel.angle_spin.isEnabled())
    click_at(App.Vector(5, 10.02, 10),
             predicate=lambda: len(panel._edges) == 1
             and panel._edges[0] is not None,
             clear=panel._on_clear_selection, panel=panel,
             label="g-f9-e edge")
    edge_ok = poll(lambda: len(panel._edges) == 1, timeout=5.0)
    check("g_f9_e_single_edge_pick", edge_ok,
          "edges=%s faces=%s" % (panel._edges, panel._faces))
    if edge_ok:
        check("g_f9_e_type_offers",
              _f9_combo_items(panel.chamfertype_combo)
              == ["Equal distance", "Two distances",
                  "Distance and Angle"])
        _f8_set_combo(panel.chamfertype_combo, "Two distances")
        check("g_f9_e_size2_enabled_two_dist",
              panel.size2_spin.isEnabled())
        _f8_type_spin(panel.size_spin, "2")
        _f8_type_spin(panel.size2_spin, "4")
        ok = poll(lambda: feat_vol(panel) is not None
                  and abs(feat_vol(panel) - 960.00) < 0.5, timeout=5.0)
        check("g_f9_e_two_dist_960", ok, "vol=%s" % (feat_vol(panel),))
        _f8_set_combo(panel.chamfertype_combo, "Distance and Angle")
        check("g_f9_e_angle_enabled_da",
              panel.angle_spin.isEnabled()
              and not panel.size2_spin.isEnabled())
        _f8_type_spin(panel.angle_spin, "30")
        ok = poll(lambda: feat_vol(panel) is not None
                  and abs(feat_vol(panel) - 988.45) < 0.5, timeout=5.0)
        check("g_f9_e_dist_angle_988", ok, "vol=%s" % (feat_vol(panel),))
        _f9_click_check(panel.flip_check)
        ok = poll(lambda: feat_vol(panel) is not None
                  and abs(feat_vol(panel) - 988.45) < 0.5, timeout=5.0)
        check("g_f9_e_flip_invariant_988", ok,
              "vol=%s" % (feat_vol(panel),))
        check("g_f9_e_flip_status",
              "Flipped" in panel.status_label.text(),
              "status=%s" % panel.status_label.text()[:120])
    close_any_dialog()
    time.sleep(0.5)
    # -- Section F: Shell direction + no-face ------------------------
    doc, body, pad = _f9_fresh_block(10, 10, 10)
    click_strip("Modern_Shell")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f9_f_shell_panel_open", panel is not None)
    if panel is None:
        skip('g-f9-f', 'Shell panel did not open')
        return
    check("g_f9_f_direction_offers",
          _f9_combo_items(panel.direction_combo)
          == ["Inside", "Outside", "Both"])
    click_at(App.Vector(5, 5, 10))
    ok = poll(lambda: len(panel._faces) == 1, timeout=5.0)
    check("g_f9_f_face_pick", ok, "faces=%s" % (panel._faces,))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 424.00) < 0.5, timeout=5.0)
    check("g_f9_f_inside_424", ok, "vol=%s" % (feat_vol(panel),))
    _f8_set_combo(panel.direction_combo, "Outside")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 564.93) < 0.5, timeout=5.0)
    check("g_f9_f_outside_564", ok, "vol=%s" % (feat_vol(panel),))
    _f8_set_combo(panel.direction_combo, "Both")
    _f8_type_spin(panel.thickness_spin, "2")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 988.93) < 0.5, timeout=5.0)
    check("g_f9_f_both_988", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f9_f_both_label_half",
          "half each side" in panel.thickness_label.text(),
          "label=%s" % panel.thickness_label.text())
    check("g_f9_f_chain_live",
          # F10: the chain box is now live (checked, enabled,
          # labelled pick-time) — no longer a greyed placeholder.
          panel.tangent_chain_check.isChecked()
          and panel.tangent_chain_check.isEnabled()
          and panel.tangent_chain_check.text()
          == "Tangent chain (pick-time)")
    close_any_dialog()
    time.sleep(0.5)
    doc, body, pad = _f9_fresh_block(10, 10, 10)
    click_strip("Modern_Shell")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f9_f_shell_panel_open2", panel is not None)
    if panel is not None:
        ok = poll(lambda: "does nothing" in panel.status_label.text(),
                  timeout=5.0)
        check("g_f9_f_noface_status", ok,
              "status=%s" % panel.status_label.text()[:160])
        check("g_f9_f_noface_hollow_488",
              "488" in panel.status_label.text())
        check("g_f9_f_noface_invalid", not panel._is_valid())
        btn = _settle_ok_button()
        check("g_f9_f_noface_ok_grey",
              btn is not None and not btn.isEnabled())
        click_at(App.Vector(5, 5, 10))
        poll(lambda: len(panel._faces) == 1, timeout=5.0)
        _f8_set_combo(panel.direction_combo, "Both")
        _f8_type_spin(panel.thickness_spin, "12")
        ok = poll(lambda: "cannot form a cavity"
                  in panel.status_label.text(), timeout=5.0)
        check("g_f9_f_both_too_large", ok,
              "status=%s" % panel.status_label.text()[:160])
        check("g_f9_f_both_too_large_invalid", not panel._is_valid())
    close_any_dialog()
    time.sleep(0.5)


# ---------------------------------------------------------------- G-F10 --
def gate_f10():
    """Tangent chain emulation, labelled (F10). Sections A-G.
    Pinned volumes (SH-13): slot 1785.40; Fillet R1 on the 4-edge
    chain 1774.67; Chamfer 1.0 on the chain 1760.74; one-fillet
    block 3982.83; Shell t1 Inside on the 3-face chain 920.28.
    Panel defaults are R1 / size 1.0 / thickness 1.0, so no typing
    is needed for the volume checks."""
    # -- Section A: Fillet chain on the slot rim -------------------
    doc, body, pad = _f10_slot_block()
    check("g_f10_a_slot_1785",
          abs(pad.Shape.Volume - 1785.40) < 0.5,
          "vol=%s" % (pad.Shape.Volume,))
    bottom = _f10_edge_by_points(
        pad.Shape, App.Vector(5, 0, 10), App.Vector(15, 0, 10))
    check("g_f10_a_bottom_edge_found", bottom is not None,
          "sub=%s" % (bottom,))
    click_strip("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f10_a_fillet_panel_open", panel is not None)
    if panel is None:
        skip('g-f10-a', 'Fillet panel did not open')
        return
    check("g_f10_a_chain_box_live",
          panel.tangent_chain_check.isChecked()
          and panel.tangent_chain_check.isEnabled()
          and panel.tangent_chain_check.text()
          == "Tangent chain (pick-time)")
    check("g_f10_a_chain_tooltip",
          "do not re-chain" in panel.tangent_chain_check.toolTip(),
          "tip=%s" % panel.tangent_chain_check.toolTip()[:120])
    click_at(App.Vector(10, -0.02, 10),
             predicate=lambda: panel._edges[:1] == [bottom]
             and len(panel._edges) == 4,
             clear=panel._on_clear_selection, panel=panel,
             label="g-f10-a rim edge")
    ok = poll(lambda: len(panel._edges) == 4, timeout=5.0)
    check("g_f10_a_one_click_four_edges", ok,
          "edges=%s" % (panel._edges,))
    check("g_f10_a_chain_starts_at_pick",
          bool(panel._edges) and panel._edges[0] == bottom,
          "edges=%s bottom=%s" % (panel._edges, bottom))
    ok = poll(lambda: "Tangent chain" in panel.status_label.text()
              and "pick-time" in panel.status_label.text(), timeout=5.0)
    check("g_f10_a_status_names_chain", ok,
          "status=%s" % panel.status_label.text()[:160])
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1774.67) < 0.5, timeout=5.0)
    check("g_f10_a_r1_1774", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section B: chain off -> one edge only ---------------------
    doc, body, pad = _f10_slot_block()
    bottom = _f10_edge_by_points(
        pad.Shape, App.Vector(5, 0, 10), App.Vector(15, 0, 10))
    click_strip("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f10_b_fillet_panel_open", panel is not None)
    if panel is None:
        skip('g-f10-b', 'Fillet panel did not open')
        return
    _f9_click_check(panel.tangent_chain_check)
    check("g_f10_b_chain_off_unchecked",
          not panel.tangent_chain_check.isChecked())
    click_at(App.Vector(10, -0.02, 10),
             predicate=lambda: panel._edges == [bottom],
             clear=panel._on_clear_selection, panel=panel,
             label="g-f10-b rim edge")
    ok = poll(lambda: len(panel._edges) == 1, timeout=5.0)
    check("g_f10_b_one_edge_only", ok, "edges=%s" % (panel._edges,))
    check("g_f10_b_stored_is_single_pick",
          panel._edges == [bottom],
          "edges=%s bottom=%s" % (panel._edges, bottom))
    ok = poll(lambda: "Tangent chain" not in panel.status_label.text(),
              timeout=5.0)
    check("g_f10_b_no_chain_status", ok,
          "status=%s" % panel.status_label.text()[:160])
    # D8 note: chain-off restores the F9 single-edge pick exactly —
    # the built solid is still 1774.67 because stock OCC fillets
    # propagate along tangent edges from a seeded edge (SH-13 C).
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1774.67) < 0.5, timeout=5.0)
    check("g_f10_b_stock_propagates_1774", ok,
          "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section C: closed loop starts at the pick ------------------
    doc, body, pad = _f10_slot_block()
    arc = _f10_edge_by_points(
        pad.Shape, App.Vector(15, 0, 10), App.Vector(15, 10, 10))
    check("g_f10_c_arc_edge_found", arc is not None,
          "sub=%s" % (arc,))
    click_strip("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f10_c_fillet_panel_open", panel is not None)
    if panel is None:
        skip('g-f10-c', 'Fillet panel did not open')
        return
    # The arc midpoint sits on the top face's boundary, so a Top
    # click resolves to the face, not the arc (run 1). The Fillet
    # panel has no F2 pick filter (that row lives only on the
    # profile panels) — but in Front view the arc's extreme point
    # is a silhouette and the click lands on the edge itself
    # (probe f10_arc_probe.py: edges start at Edge7, faces empty).
    click_at(App.Vector(20.02, 5, 10), "Front",
             predicate=lambda: panel._edges[:1] == [arc]
             and len(panel._edges) == 4 and not panel._faces,
             clear=panel._on_clear_selection, panel=panel,
             label="g-f10-c arc edge")
    ok = poll(lambda: len(panel._edges) == 4, timeout=5.0)
    check("g_f10_c_arc_click_four_edges", ok,
          "edges=%s faces=%s" % (panel._edges, panel._faces))
    check("g_f10_c_pick_was_edge", not panel._faces,
          "faces=%s" % (panel._faces,))
    check("g_f10_c_chain_starts_at_arc",
          bool(panel._edges) and panel._edges[0] == arc,
          "edges=%s arc=%s" % (panel._edges, arc))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section D: Chamfer chain ----------------------------------
    doc, body, pad = _f10_slot_block()
    click_strip("Modern_Chamfer")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f10_d_chamfer_panel_open", panel is not None)
    if panel is None:
        skip('g-f10-d', 'Chamfer panel did not open')
        return
    check("g_f10_d_chain_box_live",
          panel.tangent_chain_check.isChecked()
          and panel.tangent_chain_check.isEnabled()
          and panel.tangent_chain_check.text()
          == "Tangent chain (pick-time)")
    click_at(App.Vector(10, -0.02, 10),
             predicate=lambda: len(panel._edges) == 4,
             clear=panel._on_clear_selection, panel=panel,
             label="g-f10-d rim edge")
    ok = poll(lambda: len(panel._edges) == 4, timeout=5.0)
    check("g_f10_d_chamfer_four_edges", ok,
          "edges=%s" % (panel._edges,))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1760.74) < 0.5, timeout=5.0)
    check("g_f10_d_chamfer_1760", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section E: Shell face chain -------------------------------
    doc, body, pad, fil = _f10_one_fillet_block()
    check("g_f10_e_one_fillet_3982",
          abs(fil.Shape.Volume - 3982.83) < 0.5,
          "vol=%s" % (fil.Shape.Volume,))
    click_strip("Modern_Shell")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f10_e_shell_panel_open", panel is not None)
    if panel is None:
        skip('g-f10-e', 'Shell panel did not open')
        return
    check("g_f10_e_chain_box_live",
          panel.tangent_chain_check.isChecked()
          and panel.tangent_chain_check.isEnabled()
          and panel.tangent_chain_check.text()
          == "Tangent chain (pick-time)")
    click_at(App.Vector(10, 10, 10),
             predicate=lambda: len(panel._faces) == 3,
             clear=panel._on_clear_selection, panel=panel,
             label="g-f10-e shell face")
    ok = poll(lambda: len(panel._faces) == 3, timeout=5.0)
    check("g_f10_e_top_face_three_faces", ok,
          "faces=%s" % (panel._faces,))
    ok = poll(lambda: "Tangent chain" in panel.status_label.text()
              and "pick-time" in panel.status_label.text(), timeout=5.0)
    check("g_f10_e_status_names_chain", ok,
          "status=%s" % panel.status_label.text()[:160])
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 920.28) < 0.5, timeout=5.0)
    check("g_f10_e_shell_920", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section F: no re-chain on edit ----------------------------
    doc, body, pad = _f10_slot_block()
    click_strip("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f10_f_fillet_panel_open", panel is not None)
    if panel is None:
        skip('g-f10-f', 'Fillet panel did not open')
        return
    click_at(App.Vector(10, -0.02, 10),
             predicate=lambda: len(panel._edges) == 4,
             clear=panel._on_clear_selection, panel=panel,
             label="g-f10-f rim edge")
    ok = poll(lambda: len(panel._edges) == 4, timeout=5.0)
    check("g_f10_f_setup_four_edges", ok, "edges=%s" % (panel._edges,))
    committed = list(panel._edges)
    ok = click_ok()
    check("g_f10_f_commit_ok", ok)
    fil = doc.getObject("Fillet")
    check("g_f10_f_feature_exists", fil is not None)
    if fil is not None:
        _base_edges = fil.Base[1] if fil.Base else []
        check("g_f10_f_stored_four_edges",
              sorted(_base_edges) == sorted(committed),
              "base=%s" % (_base_edges,))
        check("g_f10_f_committed_1774",
              abs(fil.Shape.Volume - 1774.67) < 0.5,
              "vol=%s" % (fil.Shape.Volume,))
        opened = G.open_guided_edit(fil)
        Gui.updateGui()
        time.sleep(0.4)
        check("g_f10_f_edit_opens", opened)
        panel2 = G._active_panel
        check("g_f10_f_edit_panel_open", panel2 is not None)
        if panel2 is not None:
            check("g_f10_f_edit_same_edges",
                  sorted(panel2._edges) == sorted(committed),
                  "edges=%s" % (panel2._edges,))
            check("g_f10_f_edit_no_chain_note",
                  not getattr(panel2, "_chain_note", ""),
                  "note=%s" % getattr(panel2, "_chain_note", ""))
            _f8_type_spin(panel2.radius_spin, "2")
            Gui.updateGui()
            ok = poll(lambda: sorted(panel2._edges)
                      == sorted(committed), timeout=3.0)
            check("g_f10_f_radius_change_keeps_edges", ok,
                  "edges=%s" % (panel2._edges,))
            _base_edges = fil.Base[1] if fil.Base else []
            check("g_f10_f_stored_still_four",
                  sorted(_base_edges) == sorted(committed),
                  "base=%s" % (_base_edges,))
            ok = click_ok()
            check("g_f10_f_edit_commit_ok", ok)
            check("g_f10_f_r2_changed_volume",
                  abs(fil.Shape.Volume - 1774.67) > 1.0,
                  "vol=%s" % (fil.Shape.Volume,))
    close_any_dialog()
    time.sleep(0.5)
    # -- Section G: the label on all three panels ------------------
    doc, body, pad = _f9_fresh_block(10, 10, 10)
    for cmd in ("Modern_Fillet", "Modern_Chamfer", "Modern_Shell"):
        click_strip(cmd)
        Gui.updateGui()
        time.sleep(0.4)
        panel = G._active_panel
        check("g_f10_g_label_%s" % cmd,
              panel is not None
              and panel.tangent_chain_check.text()
              == "Tangent chain (pick-time)"
              and "do not re-chain"
              in panel.tangent_chain_check.toolTip())
        close_any_dialog()
        time.sleep(0.5)


# ---------------------------------------------------------------- G-F11 --
def _f11_block(w, h, px, py):
    """w x h x 10 block + 2x2 pocket at (px, py). Returns
    (doc, body, pad, pocket). The pocket sketch attaches to the XY
    origin plane with a z=10 offset (the SH-6 pattern) — no
    face-subname lookup."""
    doc, body = _fresh_doc("F11")
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, 0, 0, w, h)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    sk2 = body.newObject("Sketcher::SketchObject", "SketchP")
    _attach_sketch(sk2, _origin_plane(body, "XY_Plane"))
    sk2.AttachmentOffset = App.Placement(App.Vector(0, 0, 10),
                                         App.Rotation())
    rect(sk2, px, py, px + 2, py + 2)
    pocket = doc.addObject("PartDesign::Pocket", "Pocket")
    body.addObject(pocket)
    pocket.Profile = sk2
    pocket.Length = 10.0
    doc.recompute()
    return doc, body, pad, pocket


def _f11_cylinder():
    """Cylinder r20 h10 + 2x2 pocket at (16..18, -1..1). Returns
    (doc, body, pad, pocket)."""
    doc, body = _fresh_doc("F11")
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    sk.addGeometry(Part.Circle(App.Vector(0, 0, 0),
                               App.Vector(0, 0, 1), 20), False)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    sk2 = body.newObject("Sketcher::SketchObject", "SketchP")
    _attach_sketch(sk2, _origin_plane(body, "XY_Plane"))
    sk2.AttachmentOffset = App.Placement(App.Vector(0, 0, 10),
                                         App.Rotation())
    rect(sk2, 16, -1, 18, 1)
    pocket = doc.addObject("PartDesign::Pocket", "Pocket")
    body.addObject(pocket)
    pocket.Profile = sk2
    pocket.Length = 10.0
    doc.recompute()
    return doc, body, pad, pocket


def _f11_pick_original(panel, pocket):
    """Tree-click equivalent: programmatic selection of the feature.
    True when the panel's original becomes the pocket."""
    Gui.Selection.clearSelection()
    Gui.updateGui()
    Gui.Selection.addSelection(pocket)
    Gui.updateGui()
    return poll(lambda: getattr(panel, "_original", None) is pocket,
                timeout=5.0)


def _f11_combo_items(combo):
    return [combo.itemText(i) for i in range(combo.count())]


def _f11_combo_set(combo, label):
    idx = combo.findText(label)
    if idx < 0:
        return False
    combo.setCurrentIndex(idx)
    Gui.updateGui()
    time.sleep(0.4)
    return True


def _f11_ok_is_enabled():
    try:
        b = ok_button()
        return b is not None and b.isEnabled()
    except Exception:
        return False


def _f11_find_hq_dialog():
    """The F11 high-quantity warning modal: a visible modal QDialog
    whose text names the large pattern (the
    find_delete_warning_dialog pattern, matched on the dialog's
    own text)."""
    mw = Gui.getMainWindow()
    for w in mw.findChildren(QtWidgets.QDialog):
        if not (w.isVisible() and w.isModal()):
            continue
        texts = []
        for c in w.findChildren(QtWidgets.QWidget):
            try:
                t = c.text()
            except Exception:
                t = ""
            if t:
                texts.append(t)
        if ("Large pattern" in " ".join(texts)
                or w.windowTitle() == "Large pattern"):
            return w
    return None


def _f11_click_hq_button(label):
    dlg = _f11_find_hq_dialog()
    if dlg is None:
        return False
    for b in dlg.findChildren(QtWidgets.QPushButton):
        if (b.text() or "").strip().lower() == label.lower():
            QTest.mouseClick(b, QtCore.Qt.LeftButton)
            Gui.updateGui()
            return True
    return False


def _f11_open_panel(command):
    """Open a guided panel through the task strip (shown subset
    or the More overflow -- the user's path).  R-3 put Pattern /
    Mirror / Loft / Sweep into the registry + strip overflow, so
    click_strip reaches them; before R-3 this helper had to use
    runCommand, which is why no gate caught them being hidden."""
    click_strip(command)
    Gui.updateGui()
    time.sleep(0.4)
    return G._active_panel


def gate_f11():
    """Pattern + Mirror completion (F11). Sections A-H (see the
    module docstring)."""
    global doc
    # -- Section A: second direction --------------------------------
    doc, body, pad, pocket = _f11_block(40, 40, 1, 1)
    check("g_f11_a_setup_15960",
          abs(pocket.Shape.Volume - 15960.0) < 0.5,
          "vol=%s" % (pocket.Shape.Volume,))
    panel = _f11_open_panel("Modern_Pattern")
    check("g_f11_a_pattern_panel_open", panel is not None)
    if panel is None:
        skip('g-f11-a', 'Pattern panel did not open')
        return
    check("g_f11_a_rect_mode", panel._mode == "rect",
          "mode=%s" % (panel._mode,))
    ok = _f11_pick_original(panel, pocket)
    check("g_f11_a_original_picked", ok,
          "original=%s" % (panel._original,))
    items = _f11_combo_items(panel.direction_combo)
    check("g_f11_a_dir_combo_lists_sketch_axes",
          "Sketch V axis" in items and "Sketch H axis" in items,
          "items=%s" % (items,))
    # The dir2 SECTION is visible in rect mode (it holds the
    # enable box); what is off at open is the dir2 INPUTS.
    check("g_f11_a_dir2_inputs_disabled",
          not panel.direction2_combo.isEnabled()
          and not panel.size2_spin.isEnabled()
          and not panel.occurrences2_spin.isEnabled())
    _f11_combo_set(panel.direction_combo, "Sketch V axis")
    ok = poll(lambda: panel._direction is not None
              and panel._direction[1] == "V_Axis", timeout=5.0)
    check("g_f11_a_dir1_v_axis", ok, "dir=%s" % (panel._direction,))
    panel.occurrences_spin.setValue(3)
    panel.size_spin.setValue(10.0)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15880.0) < 0.5, timeout=5.0)
    check("g_f11_a_1dir_15880", ok, "vol=%s" % (feat_vol(panel),))
    _f9_click_check(panel.dir2_enable_check)
    ok = poll(lambda: panel._dir2_enabled, timeout=5.0)
    check("g_f11_a_dir2_enabled", ok)
    check("g_f11_a_dir2_section_shown",
          panel.dir2_section.isVisible())
    check("g_f11_a_dir2_inputs_enabled",
          panel.direction2_combo.isEnabled()
          and panel.size2_spin.isEnabled()
          and panel.occurrences2_spin.isEnabled())
    _f11_combo_set(panel.direction2_combo, "Sketch H axis")
    ok = poll(lambda: panel._direction2 is not None
              and panel._direction2[1] == "H_Axis", timeout=5.0)
    check("g_f11_a_dir2_h_axis", ok, "dir2=%s" % (panel._direction2,))
    panel.occurrences2_spin.setValue(2)
    panel.size2_spin.setValue(10.0)
    Gui.updateGui()
    # The volume IS the B-sequence proof: had the panel written
    # dir2 before the first compute, stock would ignore it
    # forever (SH-14 A) and the volume would stay 15880.
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15760.0) < 0.5, timeout=5.0)
    check("g_f11_a_2dir_15760", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section B: Symmetric ---------------------------------------
    doc, body, pad, pocket = _f11_block(40, 100, 21, 49)
    panel = _f11_open_panel("Modern_Pattern")
    check("g_f11_b_pattern_panel_open", panel is not None)
    if panel is None:
        skip('g-f11-b', 'Pattern panel did not open')
        return
    _f11_pick_original(panel, pocket)
    _f11_combo_set(panel.direction_combo, "Sketch V axis")
    panel.occurrences_spin.setValue(3)
    panel.size_spin.setValue(10.0)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 39880.0) < 0.5, timeout=5.0)
    check("g_f11_b_dir1_39880", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_b_symmetric_visible",
          panel.symmetric_check.isVisible()
          and not panel.symmetric_check.isChecked())
    _f9_click_check(panel.symmetric_check)
    ok = poll(lambda: panel._symmetric, timeout=5.0)
    check("g_f11_b_symmetric_on", ok)
    check("g_f11_b_symmetric_unchecks_dir2",
          not panel.dir2_enable_check.isChecked())
    # Total semantics (tooltip): spin 3 stays 3 distinct
    # instances (39880) — the proof of the symmetric spread is
    # the per-side writes (k=2 each side), not the volume
    # (dir1-only gives the same volume on the centred fixture);
    # the geometry of k/k is proven by SH-14 B.
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 39880.0) < 0.5, timeout=5.0)
    check("g_f11_b_symmetric_total_39880", ok,
          "vol=%s" % (feat_vol(panel),))
    check("g_f11_b_symmetric_props_k2",
          panel.feature.Occurrences == 2
          and panel.feature.Occurrences2 == 2
          and panel.feature.Reversed2
          and panel.feature.Direction2[0]
          is panel.feature.Direction[0]
          and panel.feature.Direction2[1]
          == panel.feature.Direction[1],
          "occ=%s occ2=%s rev2=%s dir2=%s dir=%s"
          % (panel.feature.Occurrences,
             panel.feature.Occurrences2,
             panel.feature.Reversed2,
             panel.feature.Direction2,
             panel.feature.Direction))
    check("g_f11_b_status_names_symmetric",
          "Symmetric" in (panel.status_label.text() or ""),
          "status=%s" % (panel.status_label.text()[:160],))
    panel.occurrences_spin.setValue(5)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 39800.0) < 0.5, timeout=5.0)
    check("g_f11_b_symmetric_k5_total_39800", ok,
          "vol=%s" % (feat_vol(panel),))
    check("g_f11_b_symmetric_props_k3",
          panel.feature.Occurrences == 3
          and panel.feature.Occurrences2 == 3
          and panel.feature.Reversed2,
          "occ=%s occ2=%s rev2=%s"
          % (panel.feature.Occurrences,
             panel.feature.Occurrences2,
             panel.feature.Reversed2))
    panel.occurrences_spin.setValue(4)
    Gui.updateGui()
    time.sleep(0.5)
    ok = poll(lambda: not _f11_ok_is_enabled(), timeout=5.0)
    check("g_f11_b_even_occ_ok_greyed", ok)
    check("g_f11_b_even_occ_status_names_odd",
          "odd" in (panel.status_label.text() or "").lower(),
          "status=%s" % (panel.status_label.text()[:160],))
    panel.occurrences_spin.setValue(5)
    Gui.updateGui()
    ok = poll(lambda: _f11_ok_is_enabled(), timeout=5.0)
    check("g_f11_b_odd_again_ok_enabled", ok)
    close_any_dialog()
    time.sleep(0.5)

    # -- Section C: suppression -------------------------------------
    doc, body, pad, pocket = _f11_block(40, 40, 1, 1)
    panel = _f11_open_panel("Modern_Pattern")
    check("g_f11_c_pattern_panel_open", panel is not None)
    if panel is None:
        skip('g-f11-c', 'Pattern panel did not open')
        return
    _f11_pick_original(panel, pocket)
    _f11_combo_set(panel.direction_combo, "Sketch V axis")
    panel.occurrences_spin.setValue(3)
    panel.size_spin.setValue(10.0)
    _f9_click_check(panel.dir2_enable_check)
    _f11_combo_set(panel.direction2_combo, "Sketch H axis")
    panel.occurrences2_spin.setValue(2)
    panel.size2_spin.setValue(10.0)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15760.0) < 0.5, timeout=5.0)
    check("g_f11_c_2dir_15760", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_c_suppression_box_hidden",
          not panel.suppression_box.isVisible())
    _f9_click_check(panel.suppression_check)
    ok = poll(lambda: len(panel._suppression_boxes) == 6, timeout=5.0)
    check("g_f11_c_six_boxes", ok,
          "boxes=%s" % (sorted(panel._suppression_boxes.keys(),
                               key=str),))
    check("g_f11_c_suppression_box_shown",
          panel.suppression_box.isVisible())
    _f9_click_check(panel._suppression_boxes[(1, 1)])
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15800.0) < 0.5, timeout=5.0)
    check("g_f11_c_suppress_one_15800", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_c_box_unchecked",
          not panel._suppression_boxes[(1, 1)].isChecked())
    check("g_f11_c_status_counts_suppressed",
          "1 of 6 instances suppressed"
          in (panel.status_label.text() or ""),
          "status=%s" % (panel.status_label.text()[:200],))
    for key in sorted(panel._suppression_boxes.keys(), key=str):
        if panel._suppression_boxes[key].isChecked():
            _f9_click_check(panel._suppression_boxes[key])
    Gui.updateGui()
    ok = poll(lambda: not _f11_ok_is_enabled(), timeout=5.0)
    check("g_f11_c_suppress_all_ok_greyed", ok)
    _f9_click_check(panel._suppression_boxes[(1, 1)])
    Gui.updateGui()
    ok = poll(lambda: _f11_ok_is_enabled(), timeout=5.0)
    check("g_f11_c_recheck_one_ok_enabled", ok)
    # Uncheck-all + re-check one box leaves exactly 1 active
    # instance -> 15960 (not 15800: that is 5 active).
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15960.0) < 0.5, timeout=5.0)
    check("g_f11_c_recheck_one_15960", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section D: whole shape -------------------------------------
    doc, body, pad, pocket = _f11_block(40, 40, 1, 1)
    # Boss on top (SH-14 D fixture): 2x2 at (30,30), height 5.
    skb = body.newObject("Sketcher::SketchObject", "SketchB")
    _attach_sketch(skb, _origin_plane(body, "XY_Plane"))
    skb.AttachmentOffset = App.Placement(App.Vector(0, 0, 10),
                                         App.Rotation())
    rect(skb, 30, 30, 32, 32)
    boss = doc.addObject("PartDesign::Pad", "Boss")
    body.addObject(boss)
    boss.Profile = skb
    boss.Length = 5.0
    doc.recompute()
    check("g_f11_d_midchain_setup_15980",
          abs(boss.Shape.Volume - 15980.0) < 0.5,
          "vol=%s" % (boss.Shape.Volume,))
    panel = _f11_open_panel("Modern_Pattern")
    check("g_f11_d_pattern_panel_open", panel is not None)
    if panel is None:
        skip('g-f11-d', 'Pattern panel did not open')
        return
    _f11_pick_original(panel, pocket)
    _f11_combo_set(panel.direction_combo, "Sketch V axis")
    panel.occurrences_spin.setValue(3)
    panel.size_spin.setValue(10.0)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15900.0) < 0.5, timeout=5.0)
    check("g_f11_d_features_15900", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_d_transform_default_features",
          panel.transform_combo.currentText() == "Features")
    _f11_combo_set(panel.transform_combo, "Whole shape")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 24020.0) < 0.5, timeout=5.0)
    check("g_f11_d_whole_shape_24020", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_d_status_warns_subtractive",
          "fill it back in" in (panel.status_label.text() or ""),
          "status=%s" % (panel.status_label.text()[:200],))
    _f11_combo_set(panel.transform_combo, "Features")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15900.0) < 0.5, timeout=5.0)
    check("g_f11_d_back_to_features_15900", ok,
          "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section E: closed loop (corrected) -------------------------
    doc, body, pad, pocket = _f11_cylinder()
    panel = _f11_open_panel("Modern_Pattern")
    check("g_f11_e_pattern_panel_open", panel is not None)
    if panel is None:
        skip('g-f11-e', 'Pattern panel did not open')
        return
    _f11_pick_original(panel, pocket)
    _f11_combo_set(panel.mode_combo, "Circular")
    ok = poll(lambda: panel._mode == "circ", timeout=5.0)
    check("g_f11_e_circ_mode", ok, "mode=%s" % (panel._mode,))
    check("g_f11_e_normal_axis_listed",
          "Sketch normal axis"
          in _f11_combo_items(panel.direction_combo),
          "items=%s" % (_f11_combo_items(panel.direction_combo),))
    _f11_combo_set(panel.direction_combo, "Sketch normal axis")
    ok = poll(lambda: panel._direction is not None
              and panel._direction[1] == "N_Axis", timeout=5.0)
    check("g_f11_e_axis_n_axis", ok, "dir=%s" % (panel._direction,))
    _f11_combo_set(panel.type_combo, "Extent")
    panel.size_spin.setValue(360.0)
    panel.occurrences_spin.setValue(13)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 12046.371) < 0.5, timeout=5.0)
    check("g_f11_e_extent_360x13_12046", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_e_extent_no_warning",
          "Closed loop" not in (panel.status_label.text() or ""),
          "status=%s" % (panel.status_label.text()[:200],))
    _f11_combo_set(panel.type_combo, "Spacing")
    panel.size_spin.setValue(30.0)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 12086.371) < 0.5, timeout=5.0)
    check("g_f11_e_spacing_30x13_12086", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_e_spacing_warning_shown",
          "Closed loop" in (panel.status_label.text() or "")
          and "12 distinct holes" in (panel.status_label.text() or ""),
          "status=%s" % (panel.status_label.text()[:240],))
    panel.occurrences_spin.setValue(12)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 12086.371) < 0.5, timeout=5.0)
    check("g_f11_e_spacing_30x12_12086", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_e_spacing_12_no_warning",
          "Closed loop" not in (panel.status_label.text() or ""),
          "status=%s" % (panel.status_label.text()[:200],))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section F: Compute Type + high-quantity warning ------------
    doc, body, pad, pocket = _f11_block(40, 40, 1, 1)
    panel = _f11_open_panel("Modern_Pattern")
    check("g_f11_f_pattern_panel_open", panel is not None)
    if panel is None:
        skip('g-f11-f', 'Pattern panel did not open')
        return
    _f11_pick_original(panel, pocket)
    _f11_combo_set(panel.direction_combo, "Sketch V axis")
    panel.occurrences_spin.setValue(3)
    panel.size_spin.setValue(10.0)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15880.0) < 0.5, timeout=5.0)
    check("g_f11_f_setup_15880", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_f_compute_identical_only",
          _f11_combo_items(panel.compute_combo) == ["Identical"]
          and panel.compute_combo.currentText() == "Identical")
    check("g_f11_f_compute_disabled",
          not panel.compute_combo.isEnabled())
    check("g_f11_f_compute_tooltip_names_csh14",
          not panel.compute_combo.isVisible()
          and "not available yet" in panel._unavailable_label.text()
          or "Identical" in " ".join(
              w.text() for w in panel.form.findChildren(
                  QtWidgets.QLabel)),
          "notes=%s" % (panel._unavailable_label.text()[:160],))
    # Cancel path: schedule the dismiss BEFORE setting occ=75 —
    # the modal blocks the GUI thread, so the timer fires inside
    # the modal's own event loop.
    QtCore.QTimer.singleShot(0, lambda: _f11_click_hq_button("Cancel"))
    panel.occurrences_spin.setValue(75)
    Gui.updateGui()
    time.sleep(0.5)
    check("g_f11_f_hq_cancel_reverts_count",
          panel.occurrences_spin.value() == 3,
          "occ=%s" % (panel.occurrences_spin.value(),))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15880.0) < 0.5, timeout=5.0)
    check("g_f11_f_hq_cancel_reverts_vol", ok,
          "vol=%s" % (feat_vol(panel),))
    # Proceed path: the same crossing fires again (Cancel reset
    # the previous-values record), Ok keeps 75 -> 4 pockets
    # inside the block (y=1,11,21,31) -> 15840.
    QtCore.QTimer.singleShot(0, lambda: _f11_click_hq_button("OK"))
    panel.occurrences_spin.setValue(75)
    Gui.updateGui()
    ok = poll(lambda: panel.occurrences_spin.value() == 75, timeout=5.0)
    check("g_f11_f_hq_proceed_keeps_75", ok,
          "occ=%s" % (panel.occurrences_spin.value(),))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15840.0) < 0.5, timeout=10.0)
    check("g_f11_f_hq_proceed_15840", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section G: Occurrences2 binding ----------------------------
    import ModernDisplaySketch as Sk
    doc, body, pad, pocket = _f11_block(40, 40, 1, 1)
    Sk.add_parameter(doc, "n2", 2, "")
    panel = _f11_open_panel("Modern_Pattern")
    check("g_f11_g_pattern_panel_open", panel is not None)
    if panel is None:
        skip('g-f11-g', 'Pattern panel did not open')
        return
    _f11_pick_original(panel, pocket)
    _f11_combo_set(panel.direction_combo, "Sketch V axis")
    panel.occurrences_spin.setValue(3)
    panel.size_spin.setValue(10.0)
    _f9_click_check(panel.dir2_enable_check)
    _f11_combo_set(panel.direction2_combo, "Sketch H axis")
    panel.occurrences2_spin.setValue(2)
    panel.size2_spin.setValue(10.0)
    Gui.updateGui()
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15760.0) < 0.5, timeout=5.0)
    check("g_f11_g_2dir_15760", ok, "vol=%s" % (feat_vol(panel),))
    edit = panel._binding_fields["occurrences2"]["edit"]
    check("g_f11_g_occ2_edit_present", edit is not None)
    check("g_f11_g_occ2_edit_enabled", edit.isEnabled())
    if edit is None:
        close_any_dialog()
        return
    edit.setFocus()
    Gui.updateGui()
    edit.selectAll()
    QTest.keyClicks(edit, "=n2")
    Gui.updateGui()
    time.sleep(0.2)
    QTest.keyClick(edit, QtCore.Qt.Key_Return)
    Gui.updateGui()
    time.sleep(0.5)
    eng = {}
    try:
        eng = dict(panel.feature.ExpressionEngine or [])
    except Exception:
        pass
    check("g_f11_g_occ2_binds_to_n2",
          eng.get("Occurrences2") == "Parameters.n2",
          "engine=%s" % (eng,))
    Sk.set_parameter_value(doc, "n2", 3)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15640.0) < 0.5, timeout=5.0)
    check("g_f11_g_n2_3_15640", ok, "vol=%s" % (feat_vol(panel),))
    Sk.set_parameter_value(doc, "n2", 2)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15760.0) < 0.5, timeout=5.0)
    check("g_f11_g_n2_2_15760", ok, "vol=%s" % (feat_vol(panel),))
    close_any_dialog()
    time.sleep(0.5)

    # -- Section H: Mirror TransformMode + status -------------------
    doc, body, pad, pocket = _f11_block(40, 40, 21, 1)
    yz = [o for o in body.Origin.OriginFeatures
          if getattr(o, "Role", "") == "YZ_Plane"][0]
    plane = body.newObject("PartDesign::Plane", "MidPlane")
    plane.AttachmentSupport = [(yz, "")]
    plane.MapMode = "FlatFace"
    plane.AttachmentOffset = App.Placement(App.Vector(0, 0, 20),
                                           App.Rotation())
    doc.recompute()
    panel = _f11_open_panel("Modern_Mirror")
    check("g_f11_h_mirror_panel_open", panel is not None)
    if panel is None:
        skip('g-f11-h', 'Mirror panel did not open')
        return
    _f11_pick_original(panel, pocket)
    check("g_f11_h_original_picked",
          getattr(panel, "_original", None) is pocket)
    check("g_f11_h_plane_combo_lists_yz_and_datum",
          "YZ plane" in _f11_combo_items(panel.plane_combo)
          and "MidPlane" in _f11_combo_items(panel.plane_combo),
          "items=%s" % (_f11_combo_items(panel.plane_combo),))
    _f11_combo_set(panel.plane_combo, "YZ plane")
    ok = poll(lambda: panel._plane is not None
              and panel._plane[0] is yz, timeout=5.0)
    check("g_f11_h_plane_yz_set", ok, "plane=%s" % (panel._plane,))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15960.0) < 0.5, timeout=5.0)
    check("g_f11_h_features_yz_15960", ok, "vol=%s" % (feat_vol(panel),))
    ok = poll(lambda: not _f11_ok_is_enabled(), timeout=5.0)
    check("g_f11_h_delta0_ok_greyed", ok)
    check("g_f11_h_status_adds_nothing",
          "adds nothing" in (panel.status_label.text() or ""),
          "status=%s" % (panel.status_label.text()[:200],))
    check("g_f11_h_transform_default_features",
          panel.transform_combo.currentText() == "Features")
    _f11_combo_set(panel.transform_combo, "Whole shape")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 31920.0) < 0.5, timeout=5.0)
    check("g_f11_h_whole_shape_31920", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f11_h_status_names_whole_shape",
          "Whole shape" in (panel.status_label.text() or ""),
          "status=%s" % (panel.status_label.text()[:200],))
    ok = poll(lambda: _f11_ok_is_enabled(), timeout=5.0)
    check("g_f11_h_whole_shape_ok_enabled", ok)
    _f11_combo_set(panel.transform_combo, "Features")
    _f11_combo_set(panel.plane_combo, "MidPlane")
    ok = poll(lambda: panel._plane is not None
              and panel._plane[0] is plane, timeout=5.0)
    check("g_f11_h_plane_datum_set", ok, "plane=%s" % (panel._plane,))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 15920.0) < 0.5, timeout=5.0)
    check("g_f11_h_features_datum_15920", ok,
          "vol=%s" % (feat_vol(panel),))
    ok = poll(lambda: _f11_ok_is_enabled(), timeout=5.0)
    check("g_f11_h_datum_ok_enabled", ok)
    close_any_dialog()
    time.sleep(0.5)


def _f12_select(obj, sub=""):
    """Programmatic selection (the tree-click path): clear, then
    select the object (with a subname when given). The panels'
    observers accept it — proven by the F12 GUI probe."""
    Gui.Selection.clearSelection()
    Gui.updateGui()
    if sub:
        Gui.Selection.addSelection(obj, sub)
    else:
        Gui.Selection.addSelection(obj)
    Gui.updateGui()
    time.sleep(0.3)


def _f12_block_centred():
    """Centred 40x40x10 block (the SH-15 edge-path / operation
    fixture). Returns (doc, body, pad)."""
    doc, body = _fresh_doc("F12")
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, -20, -20, 20, 20)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    return doc, body, pad


def _f12_loft_sketch(doc, body, name, zoff, geos):
    sk = body.newObject("Sketcher::SketchObject", name)
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    if zoff:
        sk.AttachmentOffset = App.Placement(App.Vector(0, 0, zoff),
                                            App.Rotation())
    for g in geos:
        sk.addGeometry(g, False)
    doc.recompute()
    return sk


def _f12_rect_geos(h):
    V = App.Vector
    return [Part.LineSegment(V(-h, -h, 0), V(h, -h, 0)),
            Part.LineSegment(V(h, -h, 0), V(h, h, 0)),
            Part.LineSegment(V(h, h, 0), V(-h, h, 0)),
            Part.LineSegment(V(-h, h, 0), V(-h, -h, 0))]


def _f12_top_face(pad):
    """The top-face subname of a pad, resolved by geometry (normal
    +Z, greatest centre z) — never by assumed subname order."""
    best = None
    for i, f in enumerate(pad.Shape.Faces):
        try:
            u0, u1, v0, v1 = f.ParameterRange
            n = f.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
            com = f.CenterOfMass
        except Exception:
            continue
        if abs(n.x) < 1e-6 and abs(n.y) < 1e-6 and n.z > 0.999:
            if best is None or com.z > best[1]:
                best = ("Face%d" % (i + 1), com.z)
    return best[0] if best else None


def _f12_edge_by_endpoints(shape, p1, p2):
    for i, e in enumerate(shape.Edges):
        try:
            a = e.Vertexes[0].Point
            b = e.Vertexes[-1].Point
        except Exception:
            continue
        if ((a - p1).Length < 1e-6 and (b - p2).Length < 1e-6) or \
           ((a - p2).Length < 1e-6 and (b - p1).Length < 1e-6):
            return "Edge%d" % (i + 1)
    return None


def _f12_sweep_setup(doc, body):
    """Sweep fixtures (SH-15 C/D): profile circle r5 on YZ, path
    line (0,0)->(50,0) on XZ, rail line (0,8)->(50,8) on XZ.
    Returns (prof, path, rail)."""
    V = App.Vector
    Z = V(0, 0, 1)
    prof = body.newObject("Sketcher::SketchObject", "Prof")
    _attach_sketch(prof, _origin_plane(body, "YZ_Plane"))
    prof.addGeometry(Part.Circle(V(0, 0, 0), Z, 5.0), False)
    doc.recompute()
    path = body.newObject("Sketcher::SketchObject", "Path")
    _attach_sketch(path, _origin_plane(body, "XZ_Plane"))
    path.addGeometry(Part.LineSegment(V(0, 0, 0), V(50, 0, 0)),
                     False)
    doc.recompute()
    rail = body.newObject("Sketcher::SketchObject", "Rail")
    _attach_sketch(rail, _origin_plane(body, "XZ_Plane"))
    rail.addGeometry(Part.LineSegment(V(0, 8, 0), V(50, 8, 0)),
                     False)
    doc.recompute()
    return prof, path, rail


def gate_f12():
    """Loft + Sweep + Offset + Split Gui completion (F12).
    Sections A-G (see the module docstring)."""
    global doc
    V = App.Vector
    Z = V(0, 0, 1)

    # -- Section A: Loft pick + Ruled/Closed + order + conditions --
    doc, body = _fresh_doc("F12-A")
    s1 = _f12_loft_sketch(doc, body, "P1", 0,
                          [Part.Circle(V(0, 0, 0), Z, 10.0)])
    s2 = _f12_loft_sketch(doc, body, "P2", 30, _f12_rect_geos(10))
    panel = _f11_open_panel("Modern_Loft")
    check("g_f12_a_loft_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-a', 'Loft panel did not open')
        return
    _f12_select(s1)
    ok = poll(lambda: len(panel._profiles) == 1, timeout=5.0)
    check("g_f12_a_profile1_picked", ok,
          "profiles=%s" % (panel._profiles,))
    _f12_select(s2)
    ok = poll(lambda: len(panel._profiles) == 2, timeout=5.0)
    check("g_f12_a_profile2_picked", ok,
          "profiles=%s" % (panel._profiles,))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 10742.86) < 0.5, timeout=5.0)
    check("g_f12_a_loft_10742", ok, "vol=%s" % (feat_vol(panel),))
    items = _f11_combo_items(panel.operation_combo)
    check("g_f12_a_operation_items",
          items == ["Automatic", "Join", "Cut", "New Body",
                    "Intersect"], "items=%s" % (items,))
    check("g_f12_a_operation_automatic",
          panel.operation_combo.currentText() == "Automatic")
    check("g_f12_a_ruled_unchecked", not panel.ruled_check.isChecked())
    check("g_f12_a_closed_unchecked",
          not panel.closed_check.isChecked())
    _f9_click_check(panel.ruled_check)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 10742.86) < 0.5, timeout=5.0)
    check("g_f12_a_ruled_2prof_no_change", ok,
          "vol=%s (2-profile lofts cannot tell Ruled from smooth)"
          % (feat_vol(panel),))
    _f9_click_check(panel.ruled_check)
    # Per-profile condition: Direction is refused inline (C-SH4).
    check("g_f12_a_condition_rows",
          len(panel._condition_rows) == 2,
          "rows=%d" % (len(panel._condition_rows),))
    _f11_combo_set(panel._condition_rows[0]["combo"], "Direction")
    ok = poll(lambda: not _f11_ok_is_enabled(), timeout=5.0)
    check("g_f12_a_condition_direction_greys_ok", ok)
    check("g_f12_a_condition_direction_names_csh4",
          "not available yet" in panel.status_label.text(),
          "status=%s" % panel.status_label.text())
    check("g_f12_a_takeoff_shows_disabled",
          panel._condition_rows[0]["weight"].isVisible()
          and not panel._condition_rows[0]["weight"].isEnabled()
          and panel._condition_rows[0]["angle"].isVisible()
          and not panel._condition_rows[0]["angle"].isEnabled())
    _f11_combo_set(panel._condition_rows[0]["combo"], "Connected")
    ok = poll(lambda: _f11_ok_is_enabled(), timeout=5.0)
    check("g_f12_a_condition_back_to_connected", ok)
    # Guide Type: Rails shows the guide box disabled (C-SH4).
    _f11_combo_set(panel.guide_combo, "Rails")
    check("g_f12_a_guide_rails_shows_box",
          panel.guide_box.isVisible())
    check("g_f12_a_guide_rails_disabled",
          not panel.guide_rails_btn.isEnabled()
          and not panel.guide_centreline_btn.isEnabled())
    check("g_f12_a_guide_reason_names_csh4",
          "not available yet" in panel.guide_reason_label.text(),
          "reason=%s" % panel.guide_reason_label.text())
    _f11_combo_set(panel.guide_combo, "None")
    check("g_f12_a_guide_none_hides_box",
          not panel.guide_box.isVisible())
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)

    # -- Section A2: 3-profile Ruled discriminator + order ---------
    doc, body = _fresh_doc("F12-A2")
    s1 = _f12_loft_sketch(doc, body, "P1", 0,
                          [Part.Circle(V(0, 0, 0), Z, 10.0)])
    s2 = _f12_loft_sketch(doc, body, "P2", 15, _f12_rect_geos(10))
    s3 = _f12_loft_sketch(doc, body, "P3", 30,
                          [Part.Circle(V(0, 0, 0), Z, 10.0)])
    panel = _f11_open_panel("Modern_Loft")
    check("g_f12_a2_loft_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-a2', 'Loft panel did not open')
        return
    _f12_select(s1)
    _f12_select(s2)
    _f12_select(s3)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 11165.97) < 0.5, timeout=5.0)
    check("g_f12_a2_smooth_11165", ok, "vol=%s" % (feat_vol(panel),))
    _f9_click_check(panel.ruled_check)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 10742.86) < 0.5, timeout=5.0)
    check("g_f12_a2_ruled_10742", ok, "vol=%s" % (feat_vol(panel),))
    _f9_click_check(panel.ruled_check)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)

    # -- Section A3: out-of-order refusal + Up reorder --------------
    doc, body = _fresh_doc("F12-A3")
    s1 = _f12_loft_sketch(doc, body, "P1", 0,
                          [Part.Circle(V(0, 0, 0), Z, 10.0)])
    s2 = _f12_loft_sketch(doc, body, "P2", 30, _f12_rect_geos(10))
    s3 = _f12_loft_sketch(doc, body, "P3", 60, _f12_rect_geos(10))
    panel = _f11_open_panel("Modern_Loft")
    check("g_f12_a3_loft_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-a3', 'Loft panel did not open')
        return
    _f12_select(s1)
    _f12_select(s3)
    _f12_select(s2)
    ok = poll(lambda: len(panel._profiles) == 3, timeout=5.0)
    check("g_f12_a3_three_profiles_picked", ok)
    ok = poll(lambda: not _f11_ok_is_enabled(), timeout=5.0)
    check("g_f12_a3_out_of_order_greys_ok", ok)
    check("g_f12_a3_out_of_order_names_fold",
          "fold" in panel.status_label.text(),
          "status=%s" % panel.status_label.text())
    # Reorder: the 3rd entry (P2, z=30) moves Up -> in-order.
    panel.order_combo.setCurrentIndex(2)
    Gui.updateGui()
    QTest.mouseClick(panel.order_up_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    ok = poll(lambda: _f11_ok_is_enabled(), timeout=5.0)
    check("g_f12_a3_reorder_enables_ok", ok)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 23153.83) < 0.5, timeout=5.0)
    check("g_f12_a3_reordered_23153", ok,
          "vol=%s" % (feat_vol(panel),))
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)

    # -- Section B: Loft Operation flip ------------------------------
    doc, body, pad = _f12_block_centred()
    check("g_f12_b_setup_block_16000",
          abs(pad.Shape.Volume - 16000.0) < 0.5,
          "vol=%s" % (pad.Shape.Volume,))
    e1 = _f12_loft_sketch(doc, body, "PE1", 0,
                          [Part.Circle(V(15, 0, 0), Z, 10.0)])
    e2 = _f12_loft_sketch(doc, body, "PE2", 30,
                          [Part.LineSegment(V(5, -10, 0),
                                            V(25, -10, 0)),
                           Part.LineSegment(V(25, -10, 0),
                                            V(25, 10, 0)),
                           Part.LineSegment(V(25, 10, 0),
                                            V(5, 10, 0)),
                           Part.LineSegment(V(5, 10, 0),
                                            V(5, -10, 0))])
    panel = _f11_open_panel("Modern_Loft")
    check("g_f12_b_loft_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-b', 'Loft panel did not open')
        return
    _f12_select(e1)
    _f12_select(e2)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 13386.64) < 0.5, timeout=5.0)
    check("g_f12_b_automatic_cut_13386", ok,
          "vol=%s (auto-detect: the loft intersects the block)"
          % (feat_vol(panel),))
    _f11_combo_set(panel.operation_combo, "Intersect")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 2613.36) < 0.5, timeout=5.0)
    check("g_f12_b_intersect_2613", ok, "vol=%s" % (feat_vol(panel),))
    _f11_combo_set(panel.operation_combo, "Join")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 24129.5) < 0.5, timeout=5.0)
    check("g_f12_b_join_24129", ok, "vol=%s" % (feat_vol(panel),))
    _f11_combo_set(panel.operation_combo, "Cut")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 13386.64) < 0.5, timeout=5.0)
    check("g_f12_b_cut_13386", ok, "vol=%s" % (feat_vol(panel),))
    _f11_combo_set(panel.operation_combo, "New Body")
    # Piece 7: during the session the loft is still in this Body,
    # so the live preview is the fused volume (the Extrude live
    # behaviour — the separation happens at OK, via the checkbox).
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 24129.5) < 0.5, timeout=5.0)
    check("g_f12_b_new_body_live_fused_24129", ok,
          "vol=%s" % (feat_vol(panel),))
    check("g_f12_b_new_body_box_offered",
          panel.new_body_check.isVisible(),
          "visible=%s" % (panel.new_body_check.isVisible(),))
    _f9_click_check(panel.new_body_check)
    check("g_f12_b_new_body_box_checked",
          panel.new_body_check.isChecked())
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    bodies = [o for o in doc.Objects
              if o.TypeId == "PartDesign::Body"]
    check("g_f12_b_new_body_second_body", len(bodies) == 2,
          "bodies=%s" % ([b.Name for b in bodies],))
    new_vol = None
    try:
        for b in bodies:
            if b.Name != body.Name:
                new_vol = b.Shape.Volume
    except Exception:
        pass
    check("g_f12_b_new_body_10742",
          new_vol is not None and abs(new_vol - 10742.86) < 0.5,
          "vol=%s" % (new_vol,))
    time.sleep(0.5)

    # -- Section C: Sweep basic + orientation + same-plane -----------
    doc, body = _fresh_doc("F12-C")
    prof, path, rail = _f12_sweep_setup(doc, body)
    panel = _f11_open_panel("Modern_Sweep")
    check("g_f12_c_sweep_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-c', 'Sweep panel did not open')
        return
    _f12_select(prof)
    ok = poll(lambda: panel._profile is not None, timeout=5.0)
    check("g_f12_c_profile_picked", ok)
    _f12_select(path)
    ok = poll(lambda: panel._path is not None, timeout=5.0)
    check("g_f12_c_path_picked", ok, "path=%s" % (panel._path,))
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 3926.99) < 0.5, timeout=5.0)
    check("g_f12_c_straight_3926", ok, "vol=%s" % (feat_vol(panel),))
    check("g_f12_c_sweep_type_items",
          _f11_combo_items(panel.sweep_type_combo)
          == ["Single Path", "Path + Guide Rail"],
          "items=%s" % (_f11_combo_items(panel.sweep_type_combo),))
    check("g_f12_c_orientation_items",
          _f11_combo_items(panel.orientation_combo)
          == ["Perpendicular", "Parallel"],
          "items=%s" % (_f11_combo_items(panel.orientation_combo),))
    check("g_f12_c_transition_items",
          _f11_combo_items(panel.transition_combo)
          == ["Transformed", "Right corner", "Round corner"],
          "items=%s" % (_f11_combo_items(panel.transition_combo),))
    check("g_f12_c_taper_twist_shown_perpendicular",
          panel.taper_twist_box.isVisible())
    check("g_f12_c_taper_twist_disabled_csh17",
          not panel.taper_spin.isEnabled()
          and not panel.twist_spin.isEnabled(),
          "taper reason visible: %s"
          % ("not available yet" in panel._unavailable_label.text()))
    _f11_combo_set(panel.orientation_combo, "Parallel")
    ok = poll(lambda: panel.taper_twist_box.isHidden(), timeout=5.0)
    check("g_f12_c_parallel_hides_taper_twist", ok)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 3926.99) < 0.5, timeout=5.0)
    check("g_f12_c_parallel_still_3926", ok,
          "vol=%s (Fixed = the straight-equivalent volume)"
          % (feat_vol(panel),))
    _f11_combo_set(panel.orientation_combo, "Perpendicular")
    ok = poll(lambda: panel.taper_twist_box.isVisible(), timeout=5.0)
    check("g_f12_c_perpendicular_shows_taper_twist", ok)
    # Piece 7: New Body — the box is offered for a sketch path,
    # and OK moves the sweep to a second Body (3926.99 there).
    _f11_combo_set(panel.operation_combo, "New Body")
    check("g_f12_c_new_body_box_offered",
          panel.new_body_check.isVisible(),
          "visible=%s" % (panel.new_body_check.isVisible(),))
    _f9_click_check(panel.new_body_check)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)
    bodies = [o for o in doc.Objects
              if o.TypeId == "PartDesign::Body"]
    check("g_f12_c_new_body_second_body", len(bodies) == 2,
          "bodies=%s" % ([b.Name for b in bodies],))
    new_vol = None
    try:
        for b in bodies:
            if b.Name != body.Name:
                new_vol = b.Shape.Volume
    except Exception:
        pass
    check("g_f12_c_new_body_3926",
          new_vol is not None and abs(new_vol - 3926.99) < 0.5,
          "vol=%s" % (new_vol,))
    time.sleep(0.5)

    # -- Section C2: same-plane sweep refused ------------------------
    doc, body = _fresh_doc("F12-C2")
    prof = body.newObject("Sketcher::SketchObject", "Prof")
    _attach_sketch(prof, _origin_plane(body, "XY_Plane"))
    prof.addGeometry(Part.Circle(V(0, 0, 0), Z, 5.0), False)
    doc.recompute()
    path = body.newObject("Sketcher::SketchObject", "Path")
    _attach_sketch(path, _origin_plane(body, "XY_Plane"))
    path.addGeometry(Part.LineSegment(V(0, 0, 0), V(50, 0, 0)),
                     False)
    doc.recompute()
    panel = _f11_open_panel("Modern_Sweep")
    check("g_f12_c2_sweep_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-c2', 'Sweep panel did not open')
        return
    _f12_select(prof)
    _f12_select(path)
    ok = poll(lambda: not _f11_ok_is_enabled(), timeout=5.0)
    check("g_f12_c2_same_plane_greys_ok", ok)
    check("g_f12_c2_same_plane_names_parallel",
          "parallel" in panel.status_label.text(),
          "status=%s" % panel.status_label.text())
    close_any_dialog()
    time.sleep(0.5)

    # -- Section D: guide rail + sections + edge path ----------------
    doc, body = _fresh_doc("F12-D")
    prof, path, rail = _f12_sweep_setup(doc, body)
    panel = _f11_open_panel("Modern_Sweep")
    check("g_f12_d_sweep_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-d', 'Sweep panel did not open')
        return
    _f12_select(prof)
    _f12_select(path)
    _f11_combo_set(panel.sweep_type_combo, "Path + Guide Rail")
    ok = poll(lambda: not _f11_ok_is_enabled(), timeout=5.0)
    check("g_f12_d_no_rail_greys_ok", ok)
    check("g_f12_d_no_rail_names_rail",
          "guide rail" in panel.status_label.text().lower(),
          "status=%s" % panel.status_label.text())
    _f12_select(rail)
    ok = poll(lambda: panel._guide_rail is not None, timeout=5.0)
    check("g_f12_d_rail_picked", ok)
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 3803.41) < 0.5, timeout=5.0)
    check("g_f12_d_guide_rail_3803", ok, "vol=%s" % (feat_vol(panel),))
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)

    # -- Section D2: sections + Multisection --------------------------
    doc, body = _fresh_doc("F12-D2")
    prof, path, rail = _f12_sweep_setup(doc, body)
    sec = doc.addObject("Sketcher::SketchObject", "Section")
    body.addObject(sec)
    plm = _origin_plane(body, "YZ_Plane").Placement.copy()
    plm.Base = V(50, 0, 0)
    sec.Placement = plm
    sec.MapMode = "Deactivated"
    sec.addGeometry(Part.Circle(V(0, 0, 0), Z, 8.0), False)
    doc.recompute()
    panel = _f11_open_panel("Modern_Sweep")
    check("g_f12_d2_sweep_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-d2', 'Sweep panel did not open')
        return
    _f12_select(prof)
    _f12_select(path)
    QTest.mouseClick(panel.sections_add_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    _f12_select(sec)
    ok = poll(lambda: len(panel._sections) == 1, timeout=5.0)
    check("g_f12_d2_section_added", ok,
          "sections=%s" % (panel._sections,))
    _f11_combo_set(panel.transformation_combo, "Multisection")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 6754.42) < 0.5, timeout=5.0)
    check("g_f12_d2_multisection_6754", ok,
          "vol=%s" % (feat_vol(panel),))
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)

    # -- Section D3: edge path with Chain ------------------------------
    doc, body, pad = _f12_block_centred()
    V = App.Vector
    prof = body.newObject("Sketcher::SketchObject", "ProfL")
    # The profile sits ON the path start: a YZ square centred on
    # Edge4's first vertex (-20,-20,10). An AttachmentOffset on a
    # YZ sketch moves in the attachment frame (local X = global
    # Y), so the old fixture (AttachmentOffset (-20,0,0) + local
    # centre (-20,10)) landed at (0,-40,10) — 18 mm off the path —
    # and the panel correctly refused it. Explicit Placement,
    # MapMode Deactivated (the D2 section pattern).
    plm = _origin_plane(body, "YZ_Plane").Placement.copy()
    plm.Base = V(-20, -20, 10)
    prof.Placement = plm
    prof.MapMode = "Deactivated"
    for p1, p2 in [((-2, -2), (2, -2)), ((2, -2), (2, 2)),
                   ((2, 2), (-2, 2)), ((-2, 2), (-2, -2))]:
        prof.addGeometry(Part.LineSegment(V(p1[0], p1[1], 0),
                                          V(p2[0], p2[1], 0)), False)
    doc.recompute()
    edge4 = _f12_edge_by_endpoints(pad.Shape, V(-20, -20, 10),
                                   V(20, -20, 10))
    check("g_f12_d3_edge4_resolves", edge4 == "Edge4",
          "edge=%s" % (edge4,))
    panel = _f11_open_panel("Modern_Sweep")
    check("g_f12_d3_sweep_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-d3', 'Sweep panel did not open')
        return
    check("g_f12_d3_chain_default_on", panel.chain_check.isChecked())
    _f12_select(prof)
    ok = poll(lambda: panel._profile is not None, timeout=5.0)
    check("g_f12_d3_profile_picked", ok)
    _f12_select(pad, edge4)
    ok = poll(lambda: panel._path is not None
              and len(panel._path[1]) == 4, timeout=5.0)
    check("g_f12_d3_chain_expands_to_4", ok,
          "path=%s" % (panel._path,))
    _f11_combo_set(panel.transition_combo, "Right corner")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 17952.0) < 0.5, timeout=5.0)
    check("g_f12_d3_closed_loop_17952", ok,
          "vol=%s" % (feat_vol(panel),))
    _f11_combo_set(panel.transition_combo, "Transformed")
    ok = poll(lambda: not _f11_ok_is_enabled(), timeout=5.0)
    check("g_f12_d3_transformed_greys_ok", ok)
    check("g_f12_d3_transformed_names_corner",
          "fails at the corner" in panel.status_label.text(),
          "status=%s" % panel.status_label.text())
    _f11_combo_set(panel.transition_combo, "Right corner")
    ok = poll(lambda: _f11_ok_is_enabled(), timeout=5.0)
    check("g_f12_d3_right_corner_restores_ok", ok)
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)

    # -- Section E: Offset Plane methods -------------------------------
    doc, body, pad = _f12_block_centred()
    top = _f12_top_face(pad)
    check("g_f12_e_top_face_resolves", top is not None,
          "top=%s" % (top,))
    panel = _f11_open_panel("Modern_OffsetPlane")
    check("g_f12_e_offset_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-e', 'Offset Plane panel did not open')
        return
    check("g_f12_e_method_items",
          _f11_combo_items(panel.method_combo)
          == ["Offset from face", "Plane at Angle",
              "Plane Along Path"],
          "items=%s" % (_f11_combo_items(panel.method_combo),))
    check("g_f12_e_offset_box_shown",
          panel.offset_box.isVisible()
          and not panel.angle_box.isVisible()
          and not panel.path_box.isVisible())
    QTest.mouseClick(panel.plane_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    _f12_select(pad, top)
    ok = poll(lambda: panel._face is not None, timeout=5.0)
    check("g_f12_e_face_picked", ok)
    panel.distance_spin.setValue(10.0 / 25.4)  # inches: 10 mm
    Gui.updateGui()
    # The sign rule (measured, scope §1.1): a positive distance
    # offsets INTO the solid by default (local -Z) — the face is
    # at z=10, so the plane lands at z=0. Flip reverses it (out
    # of the solid, z=20). Both directions are pinned here.
    ok = poll(lambda: panel.feature is not None
              and abs(panel.feature.Placement.Base.z - 0.0) < 0.5,
              timeout=5.0)
    check("g_f12_e_offset_10_into_solid_z0", ok,
          "z=%s" % (panel.feature.Placement.Base.z
                    if panel.feature is not None else None))
    _f9_click_check(panel.flip_check)
    ok = poll(lambda: panel.feature is not None
              and abs(panel.feature.Placement.Base.z - 20.0) < 0.5,
              timeout=5.0)
    check("g_f12_e_offset_10_flipped_z20", ok,
          "z=%s" % (panel.feature.Placement.Base.z
                    if panel.feature is not None else None))
    _f9_click_check(panel.flip_check)  # back to the default (into)
    # Plane at Angle: 30 deg about X -> normal (0,-0.5,0.866).
    # The Distance row stays visible (Distance is part of the
    # Angle method — the plane is offset AND rotated); only the
    # path row stays hidden.
    _f11_combo_set(panel.method_combo, "Plane at Angle")
    check("g_f12_e_angle_box_shown",
          panel.angle_box.isVisible()
          and panel.offset_box.isVisible()
          and not panel.path_box.isVisible())
    panel.angle_spin.setValue(30.0)
    Gui.updateGui()
    ok = poll(lambda: panel.feature is not None, timeout=5.0)
    if panel.feature is not None:
        n = panel.feature.Placement.Rotation.multVec(Z)
        ok = (abs(n.x) < 1e-6 and abs(n.y + 0.5) < 1e-6
              and abs(n.z - 0.8660254) < 1e-6)
    check("g_f12_e_angle_30_normal", ok,
          "normal=%s" % (panel.feature.Placement.Rotation.multVec(Z)
                         if panel.feature is not None else None))
    # Plane Along Path: Parameter 0.5 -> (25,0,0).
    _f11_combo_set(panel.method_combo, "Plane Along Path")
    check("g_f12_e_path_box_shown",
          panel.path_box.isVisible()
          and not panel.angle_box.isVisible())
    path = body.newObject("Sketcher::SketchObject", "Path")
    _attach_sketch(path, _origin_plane(body, "XZ_Plane"))
    path.addGeometry(Part.LineSegment(V(0, 0, 0), V(50, 0, 0)),
                     False)
    doc.recompute()
    QTest.mouseClick(panel.plane_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    _f12_select(path, "Edge1")
    ok = poll(lambda: panel._path is not None, timeout=5.0)
    check("g_f12_e_path_picked", ok, "path=%s" % (panel._path,))
    panel.param_spin.setValue(0.5)
    Gui.updateGui()
    ok = poll(lambda: panel.feature is not None
              and (panel.feature.Placement.Base - V(25, 0, 0)).Length
              < 0.01, timeout=5.0)
    check("g_f12_e_along_path_halfway", ok,
          "base=%s" % (panel.feature.Placement.Base
                       if panel.feature is not None else None))
    click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    time.sleep(0.5)

    # -- Section F: Split Extend ----------------------------------------
    doc, body, pad = _f12_block_centred()
    top = _f12_top_face(pad)
    panel = _f11_open_panel("Modern_SplitBody")
    check("g_f12_f_split_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-f', 'Split panel did not open')
        return
    check("g_f12_f_extend_disabled_no_tool",
          not panel.extend_check.isEnabled())
    QTest.mouseClick(panel.tool_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    _f12_select(pad, top)
    ok = poll(lambda: panel._tool is not None
              and panel._tool[0] == "face", timeout=5.0)
    check("g_f12_f_face_tool_picked", ok, "tool=%s" % (panel._tool,))
    check("g_f12_f_extend_enabled_face_tool",
          panel.extend_check.isEnabled())
    check("g_f12_f_extend_reason_face",
          "already uses" in panel.extend_reason_label.text(),
          "reason=%s" % panel.extend_reason_label.text())
    QTest.mouseClick(panel.tool_clear_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    plane = body.newObject("PartDesign::Plane", "Datum")
    plane.AttachmentSupport = [(pad, top)]
    plane.MapMode = "FlatFace"
    doc.recompute()
    QTest.mouseClick(panel.tool_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    _f12_select(plane)
    ok = poll(lambda: panel._tool is not None
              and panel._tool[0] == "plane", timeout=5.0)
    check("g_f12_f_plane_tool_picked", ok, "tool=%s" % (panel._tool,))
    check("g_f12_f_extend_disabled_plane_tool",
          not panel.extend_check.isEnabled()
          and not panel.extend_check.isChecked())
    check("g_f12_f_extend_reason_plane",
          "infinite" in panel.extend_reason_label.text(),
          "reason=%s" % panel.extend_reason_label.text())
    close_any_dialog()
    time.sleep(0.5)

    # -- Section G: Sweep Plane-Along-Path button ------------------------
    doc, body = _fresh_doc("F12-G")
    prof, path, rail = _f12_sweep_setup(doc, body)
    panel = _f11_open_panel("Modern_Sweep")
    check("g_f12_g_sweep_panel_open", panel is not None)
    if panel is None:
        skip('g-f12-g', 'Sweep panel did not open')
        return
    QTest.mouseClick(panel.plane_along_path_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    ok = poll(lambda: G._active_panel is not None
              and G._active_panel is not panel
              and type(G._active_panel).__name__
              == "GuidedOffsetPlanePanel", timeout=8.0)
    check("g_f12_g_button_opens_offset_plane", ok,
          "active=%s" % (type(G._active_panel).__name__
                         if G._active_panel is not None else None))
    if ok:
        new_panel = G._active_panel
        check("g_f12_g_method_preset_along_path",
              new_panel.method_combo.currentText()
              == "Plane Along Path",
              "method=%s" % new_panel.method_combo.currentText())
    close_any_dialog()
    time.sleep(0.5)


# ---------------------------------------------------------------- G-F14 --
def _f14_tree_index(name):
    """(tree, QModelIndex) of the tree row whose display text starts
    with ``name`` (the tree label, e.g. 'Pad'), via the tree model —
    never a held QTreeWidgetItem (those go stale and raise libshiboken
    'already deleted' when the tree rebuilds; F14 probe4)."""
    mw = Gui.getMainWindow()
    for t in mw.findChildren(QtWidgets.QTreeWidget):
        if not (t.isVisible() and t.topLevelItemCount() > 0):
            continue
        model = t.model()

        def walk(parent):
            for row in range(model.rowCount(parent)):
                idx = model.index(row, 0, parent)
                try:
                    txt = str(model.data(idx) or "")
                except Exception:
                    txt = ""
                if txt.startswith(name):
                    return t, idx
                sub = walk(idx)
                if sub is not None:
                    return sub
            return None

        found = walk(QtCore.QModelIndex())
        if found is not None:
            return found
    return None, None


def _f14_tree_double_click(name):
    """Double-click the tree row for ``name``; re-finds the index
    after expandAll (the expand can rebuild items). Polls for the
    index first — the tree populates asynchronously after the doc
    is built, so a single immediate lookup can miss it. Returns
    True when the double-click was delivered."""
    end = time.time() + 5.0
    t = idx = None
    while time.time() < end:
        t, idx = _f14_tree_index(name)
        if t is not None:
            break
        QTest.qWait(200)
        Gui.updateGui()
    if t is None:
        return False
    t.expandAll()
    Gui.updateGui()
    time.sleep(0.3)
    t, idx = _f14_tree_index(name)
    if t is None or not idx.isValid():
        return False
    rect = t.visualRect(idx)
    if rect.isNull() or rect.height() <= 0:
        return False
    QTest.mouseDClick(t.viewport(), QtCore.Qt.LeftButton,
                      QtCore.Qt.NoModifier, rect.center())
    Gui.updateGui()
    time.sleep(1.0)
    return True


def _f14_dismiss_message_box(timeout_s=3.0):
    """Dismiss any visible modal QMessageBox WITHOUT closing the
    open dialog (the stock 'A dialog is already open in the task
    panel / Close this dialog?' prompt). Clicks the 'No' button —
    the FIRST button is 'Yes' (close it), which would close the
    guided panel and let the stock edit proceed. Returns True when
    one was dismissed."""
    end = time.time() + timeout_s
    while time.time() < end:
        for w in Gui.getMainWindow().findChildren(QtWidgets.QMessageBox):
            if w.isVisible():
                btns = [b for b in w.findChildren(QtWidgets.QPushButton)
                        if b.isVisible() and b.isEnabled()]
                no_btn = None
                for b in btns:
                    try:
                        label = b.text().replace("&", "")
                    except Exception:
                        label = ""
                    if label == "No":
                        no_btn = b
                        break
                target = no_btn if no_btn is not None else None
                if target is None:
                    # No 'No' button: click any button that is not
                    # the close-it one ('Yes' / 'Close').
                    for b in btns:
                        try:
                            label = b.text().replace("&", "")
                        except Exception:
                            label = ""
                        if label not in ("Yes", "Close"):
                            target = b
                            break
                if target is not None:
                    QTest.mouseClick(target, QtCore.Qt.LeftButton)
                    Gui.updateGui()
                    return True
        QTest.qWait(100)
        Gui.updateGui()
    return False


def gate_f14():
    """F14: tree double-click -> guided edit panel (Gui C++ hook in
    PartDesignGui::ViewProvider::doubleClicked + setEdit(Default)).
    A guided open, B edit+OK+undo, C D8 off -> stock, D non-guidable
    stays stock, E Cancel is a no-op, F double-click while a panel is
    open, G doc.setEdit -> guided."""
    global doc
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    body = doc.addObject("PartDesign::Body", "Body")
    doc.recompute()
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 5.0
    doc.recompute()
    # AdditiveBox in a second body for gate D (a genuinely
    # non-guidable feature; R-11 made Loft guidable, so it can
    # no longer prove the stock fallback).
    body2 = doc.addObject("PartDesign::Body", "Body2")
    doc.recompute()
    box = doc.addObject("PartDesign::AdditiveBox", "Box")
    body2.addObject(box)
    box.Length = 10.0
    box.Width = 10.0
    box.Height = 10.0
    doc.recompute()
    check("g_f14_setup_pad_500", pad is not None
          and abs(pad.Shape.Volume - 500.0) < 1e-6,
          "vol=%s" % (pad.Shape.Volume if pad else None,))
    check("g_f14_setup_box", box is not None and box.isValid())
    # -- A: double-click Pad -> guided Extrude panel, pre-filled --
    delivered = _f14_tree_double_click("Pad")
    check("g_f14_a_dclick_delivered", delivered)
    opened = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_f14_a_guided_panel_open", opened)
    panel = G._active_panel
    if panel is None:
        skip('g-f14', 'guided panel did not open on double-click')
        return
    check("g_f14_a_workbench_stays",
          Gui.activeWorkbench().name() == "ModernDisplayWorkbench",
          "wb=%s" % Gui.activeWorkbench().name())
    check("g_f14_a_feature_is_pad",
          getattr(panel, "feature", None) is pad)
    try:
        length_val = panel.length_spin.value()
    except Exception as exc:
        length_val = None
        log("g_f14_a length read failed: %r" % (exc,))
    check("g_f14_a_length_prefilled", length_val is not None
          and abs(length_val - 5.0) < 1e-9, "length=%s" % (length_val,))
    # -- B: edit Length 5->8, OK -> 800; one undo restores 500 --
    try:
        panel.length_spin.selectAll()
        QTest.keyClicks(panel.length_spin, "8")
    except Exception as exc:
        log("g_f14_b length edit failed: %r" % (exc,))
    Gui.updateGui()
    poll(lambda: pad.isValid()
         and abs(pad.Shape.Volume - 800.0) < 1e-6, timeout=5.0)
    check("g_f14_b_preview_800", abs(pad.Shape.Volume - 800.0) < 1e-6,
          "vol=%s" % pad.Shape.Volume)
    ok = click_ok()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("g_f14_b_ok_closes", ok
          and Gui.Control.activeTaskDialog() is None)
    check("g_f14_b_vol_800", abs(pad.Shape.Volume - 800.0) < 1e-6,
          "vol=%s" % pad.Shape.Volume)
    try:
        doc.undo()
    except Exception as exc:
        log("g_f14_b undo failed: %r" % (exc,))
    Gui.updateGui()
    poll(lambda: abs(pad.Shape.Volume - 500.0) < 1e-6, timeout=5.0)
    check("g_f14_b_undo_500", abs(pad.Shape.Volume - 500.0) < 1e-6,
          "vol=%s" % pad.Shape.Volume)
    # -- C: D8 off -> stock dialog, workbench switches to PartDesign --
    try:
        F.set_tree_double_click_guided_edit(False)
    except Exception as exc:
        log("g_f14_c toggle off failed: %r" % (exc,))
    _f14_tree_double_click("Pad")
    stock = poll(lambda: Gui.Control.activeTaskDialog() is not None
                 and G._active_panel is None, timeout=8.0)
    check("g_f14_c_stock_dialog", stock)
    check("g_f14_c_workbench_partdesign",
          Gui.activeWorkbench().name() == "PartDesignWorkbench",
          "wb=%s" % Gui.activeWorkbench().name())
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    try:
        F.set_tree_double_click_guided_edit(True)
    except Exception as exc:
        log("g_f14_c toggle on failed: %r" % (exc,))
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(0.5)
    # -- D: non-guidable double-click stays stock --
    _f14_tree_double_click("Sketch")
    sketcher = poll(
        lambda: Gui.activeWorkbench().name() == "SketcherWorkbench"
        or Gui.ActiveDocument.getInEdit() is not None, timeout=8.0)
    check("g_f14_d_sketch_opens_sketcher", sketcher,
          "wb=%s inEdit=%s" % (Gui.activeWorkbench().name(),
                               Gui.ActiveDocument.getInEdit()))
    try:
        Gui.ActiveDocument.resetEdit()
    except Exception:
        pass
    Gui.updateGui()
    time.sleep(0.5)
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(0.5)
    G.LAST_GUIDED_EDIT_FALLBACK = {}
    _f14_tree_double_click("Box")
    box_stock = poll(
        lambda: Gui.Control.activeTaskDialog() is not None
        and G._active_panel is None, timeout=8.0)
    check("g_f14_d_box_stays_stock", box_stock)
    check("g_f14_d_box_workbench_partdesign",
          Gui.activeWorkbench().name() == "PartDesignWorkbench",
          "wb=%s" % Gui.activeWorkbench().name())
    # R-11: the fallback is announced in plain words, never
    # silent -- the status bar and the gate-readable record.
    check("g_f14_d_fallback_announced",
          "standard dialog" in
          G.LAST_GUIDED_EDIT_FALLBACK.get("reason", "")
          and "standard dialog" in
          Gui.getMainWindow().statusBar().currentMessage(),
          "fallback=%r" % (G.LAST_GUIDED_EDIT_FALLBACK,))
    try:
        Gui.Control.closeDialog()
    except Exception:
        pass
    Gui.updateGui()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(0.5)
    # -- E: Cancel is a no-op (volume unchanged, no extra undo step) --
    try:
        undo_before = doc.UndoCount
    except Exception:
        undo_before = None
    _f14_tree_double_click("Pad")
    opened_e = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_f14_e_panel_open", opened_e)
    if opened_e:
        close_any_dialog()
        poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("g_f14_e_vol_unchanged",
          abs(pad.Shape.Volume - 500.0) < 1e-6,
          "vol=%s" % pad.Shape.Volume)
    if undo_before is not None:
        try:
            undo_after = doc.UndoCount
        except Exception:
            undo_after = None
        check("g_f14_e_no_undo_step", undo_after == undo_before,
              "undo %s -> %s" % (undo_before, undo_after))
    # -- F: double-click while a panel is open -> no second panel --
    _f14_tree_double_click("Pad")
    opened_f = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_f14_f_panel_open", opened_f)
    if opened_f:
        panel1 = G._active_panel
        QtCore.QTimer.singleShot(
            800, lambda: _f14_dismiss_message_box(3.0))
        _f14_tree_double_click("Pad")
        time.sleep(1.0)
        Gui.updateGui()
        check("g_f14_f_no_second_panel",
              G._active_panel is panel1)
        check("g_f14_f_dialog_still_open",
              Gui.Control.activeTaskDialog() is not None)
        close_any_dialog()
        poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    # -- G: doc.setEdit(pad, 0) -> guided panel --
    try:
        Gui.getDocument(doc.Name).setEdit(pad, 0)
    except Exception:
        try:
            Gui.getDocument(doc.Name).setEdit(pad)
        except Exception as exc:
            log("g_f14_g setEdit failed: %r" % (exc,))
    opened_g = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_f14_g_setedit_guided_panel", opened_g)
    check("g_f14_g_workbench_stays",
          Gui.activeWorkbench().name() == "ModernDisplayWorkbench",
          "wb=%s" % Gui.activeWorkbench().name())
    close_any_dialog()
    poll(lambda: Gui.Control.activeTaskDialog() is None, timeout=5.0)
    check("g_f14_final_vol_500", abs(pad.Shape.Volume - 500.0) < 1e-6,
          "vol=%s" % pad.Shape.Volume)


def gate_f15():
    """F15: local version history — Versions panel over local git.
    A open via the strip Versions button -> 2 rows with summary /
    author / time; B Compare -> diff dialog shows the 5.0 -> 8.0
    lines, close it; C Restore v1 -> volume back to 9680.0; D D8 off
    hides the strip button + closes the dock, on again restores it;
    E no-repo doc -> panel shows the reason string; F dirty doc ->
    Restore refused with the status naming unsaved changes."""
    global doc
    import subprocess
    import tempfile
    import shutil
    import ModernDisplayVersions as V

    def _git(args, cwd):
        proc = subprocess.run(args, cwd=cwd, capture_output=True,
                              text=True)
        if proc.returncode != 0:
            raise RuntimeError("git %s failed: %s"
                               % (args, proc.stderr.strip()[:200]))
        return proc.stdout.strip()

    repo = tempfile.mkdtemp(prefix="f15-gate-")
    norepo_dir = tempfile.mkdtemp(prefix="f15-gate-norepo-")
    try:
        if shutil.which("git") is None:
            check("g_f15_git_available", False, "git not on PATH")
            return
        _git(["git", "init", "-q"], repo)
        _git(["git", "config", "user.email", "f15-gate@example.local"],
             repo)
        _git(["git", "config", "user.name", "F15 Gate"], repo)
        # -- build the SH-17 fixture (44x44 Pad 5 -> 8) --
        for name in list(App.listDocuments()):
            App.closeDocument(name)
        Gui.updateGui()
        Gui.runCommand("Std_New")
        Gui.updateGui()
        time.sleep(0.5)
        doc = App.ActiveDocument
        body = doc.addObject("PartDesign::Body", "Body")
        doc.recompute()
        sk = body.newObject("Sketcher::SketchObject", "Sketch")
        _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
        rect(sk, 0, 0, 44, 44)
        doc.recompute()
        pad = doc.addObject("PartDesign::Pad", "Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Length = 5.0
        doc.recompute()
        path = _os.path.join(repo, "model.FCStd")
        doc.saveAs(path)
        check("g_f15_setup_vol_9680",
              abs(body.Shape.Volume - 9680.0) < 0.5,
              "vol=%s" % body.Shape.Volume)
        _git(["git", "add", "model.FCStd"], repo)
        _git(["git", "commit", "-qm", "v1 pad 5"], repo)
        pad.Length = 8.0
        doc.recompute()
        doc.save()
        check("g_f15_setup_vol_15488",
              abs(body.Shape.Volume - 15488.0) < 0.5,
              "vol=%s" % body.Shape.Volume)
        _git(["git", "add", "model.FCStd"], repo)
        _git(["git", "commit", "-qm", "v2 pad 8"], repo)

        mw = Gui.getMainWindow()

        def _strip_button():
            return mw.findChild(QtWidgets.QPushButton,
                                "ModernStrip_Modern_Versions")

        def _versions_dock():
            return mw.findChild(QtWidgets.QDockWidget,
                                "ModernVersionsDock")

        def _panel_widgets():
            dock = _versions_dock()
            if dock is None:
                return (None, None, None, None)
            widget = dock.widget()
            if widget is None:
                return (None, None, None, None)
            lst = widget.findChild(QtWidgets.QListWidget)
            status = widget.findChild(QtWidgets.QLabel)
            btns = {}
            for b in widget.findChildren(QtWidgets.QPushButton):
                btns[b.text()] = b
            return (lst, status, btns, dock)

        # -- A: open via the strip button -> 2 rows --
        btn = _strip_button()
        check("g_f15_a_strip_button_exists", btn is not None)
        if btn is None:
            skip('g-f15', 'no strip Versions button')
            return
        # R-2: Versions is an overflow tool by default (not in
        # the shown subset); open it through More, the user path.
        check("g_f15_a_strip_button_in_overflow",
              not btn.isVisible()
              and "Modern_Versions" in overflow_commands_now())
        if not click_overflow("Modern_Versions"):
            Gui.runCommand("Modern_Versions")
        Gui.updateGui()
        opened = poll(
            lambda: _versions_dock() is not None
            and _versions_dock().isVisible(), timeout=8.0)
        check("g_f15_a_dock_open", opened)
        rows_ok = poll(
            lambda: _panel_widgets()[0] is not None
            and _panel_widgets()[0].count() == 2, timeout=10.0)
        check("g_f15_a_two_rows", rows_ok)
        lst, status, btns, dock = _panel_widgets()
        if lst is None or lst.count() != 2:
            skip('g-f15', 'Versions list did not show 2 rows')
            return
        row0 = lst.item(0).text()
        row1 = lst.item(1).text()
        check("g_f15_a_row0_summary", "Pad Length 5 -> 8" in row0,
              "row0=%r" % row0)
        check("g_f15_a_row0_author", "F15 Gate" in row0, "row0=%r" % row0)
        check("g_f15_a_row1_initial", "Initial version" in row1,
              "row1=%r" % row1)
        # -- B: Compare -> diff dialog shows the 5.0 -> 8.0 lines --
        seen = {}

        def _dismiss_compare():
            for w in QtWidgets.QApplication.topLevelWidgets():
                if isinstance(w, QtWidgets.QDialog) \
                        and w.windowTitle().startswith("Compare "):
                    te = w.findChild(QtWidgets.QTextEdit)
                    if te is not None:
                        seen["text"] = te.toPlainText()
                    for b in w.findChildren(QtWidgets.QPushButton):
                        if b.text() == "Close":
                            b.click()
                            break
                    return

        # A modal dialog blocks the GUI thread: schedule the dismiss
        # BEFORE triggering Compare (twice, in case the first fires
        # before the dialog exists).
        QtCore.QTimer.singleShot(400, _dismiss_compare)
        QtCore.QTimer.singleShot(2500, _dismiss_compare)
        lst.setCurrentRow(0)
        Gui.updateGui()
        try:
            btns["Compare"].click()
        except Exception as exc:
            log("g_f15_b compare click failed: %r" % (exc,))
        got = poll(lambda: "text" in seen, timeout=8.0)
        check("g_f15_b_compare_dialog_seen", got)
        diff_text = seen.get("text", "")
        check("g_f15_b_diff_has_5", "5.0" in diff_text)
        check("g_f15_b_diff_has_8", "8.0" in diff_text)
        check("g_f15_b_diff_names_length", "Length" in diff_text)
        # -- C: Restore v1 -> volume back to 9680.0 --
        lst.setCurrentRow(1)
        Gui.updateGui()
        try:
            btns["Restore"].click()
        except Exception as exc:
            log("g_f15_c restore click failed: %r" % (exc,))
        Gui.updateGui()
        doc = App.ActiveDocument
        restored = poll(
            lambda: App.ActiveDocument is not None
            and any(o.TypeId == "PartDesign::Body"
                    for o in App.ActiveDocument.Objects)
            and abs([o for o in App.ActiveDocument.Objects
                     if o.TypeId == "PartDesign::Body"][0].Shape.Volume
                    - 9680.0) < 0.5, timeout=10.0)
        check("g_f15_c_restored_vol_9680", restored,
              "vol=%s" % ([o for o in App.ActiveDocument.Objects
                           if o.TypeId == "PartDesign::Body"][0]
                          .Shape.Volume
                          if App.ActiveDocument else None))
        if App.ActiveDocument is not None:
            rpad = App.ActiveDocument.getObject("Pad")
            check("g_f15_c_restored_pad_5",
                  rpad is not None and abs(float(rpad.Length) - 5.0) < 1e-9,
                  "length=%s" % (rpad.Length if rpad else None))
        # -- D: D8 off hides the strip button + closes the dock --
        try:
            F.set_versions_panel(False)
        except Exception as exc:
            log("g_f15_d toggle off failed: %r" % (exc,))
        off_ok = poll(
            lambda: (_strip_button() is None
                     or not _strip_button().isVisible())
            and (_versions_dock() is None
                 or not _versions_dock().isVisible()), timeout=5.0)
        check("g_f15_d_off_hides_button_and_dock", off_ok)
        try:
            F.set_versions_panel(True)
        except Exception as exc:
            log("g_f15_d toggle on failed: %r" % (exc,))
        on_ok = poll(
            lambda: "Modern_Versions" in overflow_commands_now(),
            timeout=5.0)
        check("g_f15_d_on_restores_overflow", on_ok)
        _menu = strip_more_menu()
        if _menu is not None:
            _menu.hide()
        Gui.updateGui()
        # -- E: no-repo doc -> panel shows the reason string --
        Gui.runCommand("Std_New")
        Gui.updateGui()
        time.sleep(0.5)
        other = App.ActiveDocument
        other_path = _os.path.join(norepo_dir, "norepo.FCStd")
        other.saveAs(other_path)
        if _versions_dock() is not None \
                and not _versions_dock().isVisible():
            if not click_overflow("Modern_Versions"):
                Gui.runCommand("Modern_Versions")
        Gui.updateGui()
        try:
            V.versions_panel().refresh()
        except Exception as exc:
            log("g_f15_e refresh failed: %r" % (exc,))
        Gui.updateGui()
        _lst, status_e, _btns, _dock = _panel_widgets()
        status_text = status_e.text() if status_e is not None else ""
        check("g_f15_e_norepo_reason",
              "not in a git repository" in status_text,
              "status=%r" % status_text)
        # -- F: dirty doc -> Restore refused, status names it --
        try:
            App.closeDocument(other.Name)
        except Exception:
            pass
        Gui.updateGui()
        time.sleep(0.5)
        doc = App.ActiveDocument
        rpad = doc.getObject("Pad") if doc is not None else None
        if rpad is not None:
            rpad.Length = 9.0
            doc.recompute()
        Gui.updateGui()
        try:
            V.versions_panel().refresh()
        except Exception as exc:
            log("g_f15_f refresh failed: %r" % (exc,))
        lst_f, status_f, btns_f, _d = _panel_widgets()
        if lst_f is not None and lst_f.count() >= 1:
            lst_f.setCurrentRow(0)
            Gui.updateGui()
            try:
                btns_f["Restore"].click()
            except Exception as exc:
                log("g_f15_f restore click failed: %r" % (exc,))
            # Read the status BEFORE Gui.updateGui(): the click sets it
            # synchronously, and an updateGui lets the panel's 5 s poll
            # tick run refresh() (which used to clobber an action
            # message with the plain note — fixed product-side by
            # _set_note, but the read belongs here regardless).
            _l2, status_f2, _b2, _d2 = _panel_widgets()
            status_text_f = status_f2.text() if status_f2 is not None \
                else ""
            Gui.updateGui()
            check("g_f15_f_dirty_refused",
                  "Unsaved changes" in status_text_f,
                  "status=%r" % status_text_f)
        else:
            check("g_f15_f_dirty_refused", False, "no rows to restore")
        # cleanup: revert the dirty edit so the gate ends clean
        if rpad is not None:
            try:
                rpad.Length = 5.0
                doc.recompute()
                doc.save()
            except Exception as exc:
                log("g_f15_f revert failed: %r" % (exc,))
        try:
            V.versions_panel().refresh()
        except Exception:
            pass
    finally:
        shutil.rmtree(repo, ignore_errors=True)
        shutil.rmtree(norepo_dir, ignore_errors=True)


def gate_f16():
    """F16: Macros & automation — record guided-panel steps as a named
    macro, replay it on a fresh document, inline console output.
    A strip Macros button opens the dock (empty list on a fresh HOME);
    B Record -> Extrude 5 mm OK -> one action "Extrude 5 mm";
    C Fillet R2 OK (face pick) -> second action "Fillet R2 mm", the
    body volume drops; D Stop and save -> GateMacro.FCMacro exists,
    the list shows 2 actions; E Replay on a fresh doc (same-named
    Body+Sketch) -> volumes match, the output pane shows both lines;
    F D8 off hides the button + closes the dock and stops a
    recording, on restores it."""
    global doc
    import os as _os
    import ModernDisplayMacros as M

    def _strip_button():
        return mw.findChild(QtWidgets.QPushButton,
                            "ModernStrip_Modern_Macros")

    def _macros_dock():
        return mw.findChild(QtWidgets.QDockWidget, "ModernMacrosDock")

    def _panel_widgets():
        dock = _macros_dock()
        if dock is None:
            return (None, None, None, None, None)
        widget = dock.widget()
        if widget is None:
            return (None, None, None, None, None)
        name_field = widget.findChild(QtWidgets.QLineEdit)
        lst = widget.findChild(QtWidgets.QListWidget)
        output = widget.findChild(QtWidgets.QTextEdit)
        btns = {}
        for b in widget.findChildren(QtWidgets.QPushButton):
            btns[b.text()] = b
        return (name_field, lst, output, btns, dock)

    def _fresh_sketch_doc():
        for name in list(App.listDocuments()):
            App.closeDocument(name)
        Gui.updateGui()
        Gui.runCommand("Std_New")
        Gui.updateGui()
        time.sleep(0.5)
        _doc = App.ActiveDocument
        body = _doc.addObject("PartDesign::Body", "Body")
        _doc.recompute()
        sk = body.newObject("Sketcher::SketchObject", "Sketch")
        _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
        rect(sk, 0, 0, 10, 10)
        _doc.recompute()
        return _doc, body, sk

    mw = Gui.getMainWindow()
    # -- A: strip button opens the dock, empty list on a fresh HOME --
    btn = _strip_button()
    check("g_f16_a_strip_button_exists", btn is not None)
    if btn is None:
        skip('g-f16', 'no strip Macros button')
        return
    # R-2: Macros is an overflow tool by default.
    check("g_f16_a_strip_button_in_overflow",
          not btn.isVisible()
          and "Modern_Macros" in overflow_commands_now())
    if not click_overflow("Modern_Macros"):
        Gui.runCommand("Modern_Macros")
    Gui.updateGui()
    opened = poll(lambda: _macros_dock() is not None
                  and _macros_dock().isVisible(), timeout=8.0)
    check("g_f16_a_dock_open", opened)
    name_field, lst, output, btns, dock = _panel_widgets()
    check("g_f16_a_list_empty",
          lst is not None and lst.count() == 0,
          "count=%s" % (lst.count() if lst is not None else None))
    check("g_f16_a_record_button",
          "Record" in (btns or {}))
    # -- B: Record -> Extrude 5 mm OK -> one action --
    doc, body, sk = _fresh_sketch_doc()
    if name_field is not None:
        name_field.setText("GateMacro")
    Gui.updateGui()
    try:
        btns["Record"].click()
    except Exception as exc:
        log("g_f16_b record click failed: %r" % (exc,))
    Gui.updateGui()
    check("g_f16_b_recording",
          M.is_recording() and M.recording_name() == "GateMacro",
          "recording=%s name=%s" % (M.is_recording(),
                                     M.recording_name()))
    click_strip("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f16_b_extrude_panel_open", panel is not None)
    if panel is None:
        skip('g-f16-b', 'Extrude panel did not open')
        return
    sel = click_at(App.Vector(5, 5, 0))
    ok = poll(lambda: len(getattr(panel, "_subs", [])) > 0, timeout=8.0)
    check("g_f16_b_region_picked", ok, "subs=%s" % (panel._subs,))
    _f8_type_spin(panel.length_spin, "5")
    Gui.updateGui()
    clicked = click_ok()
    check("g_f16_b_extrude_ok", clicked)
    pad = doc.getObject("Pad")
    check("g_f16_b_pad_vol_500",
          pad is not None and abs(pad.Shape.Volume - 500.0) < 0.5,
          "vol=%s" % (pad.Shape.Volume if pad is not None else None))
    actions = M.recorded_actions()
    check("g_f16_b_one_action", len(actions) == 1, "n=%d" % len(actions))
    check("g_f16_b_action_title",
          len(actions) == 1 and actions[0]["title"] == "Extrude 5 mm",
          "title=%s" % (actions[0]["title"] if actions else None))
    # -- C: Fillet R2 OK (face pick) -> second action, volume drops --
    click_strip("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f16_c_fillet_panel_open", panel is not None)
    if panel is None:
        skip('g-f16-c', 'Fillet panel did not open')
        return
    picked = False
    for _attempt in range(3):
        click_at(App.Vector(5, 5, 5))
        picked = poll(lambda: len(getattr(panel, "_faces", [])) == 1
                      or len(getattr(panel, "_edges", [])) >= 1,
                      timeout=3.0)
        if picked:
            break
    check("g_f16_c_face_picked", picked,
          "faces=%s edges=%s" % (panel._faces, panel._edges))
    _f8_type_spin(panel.radius_spin, "2")
    Gui.updateGui()
    clicked = click_ok()
    check("g_f16_c_fillet_ok", clicked)
    filleted_vol = body.Shape.Volume
    check("g_f16_c_fillet_cut_something",
          400.0 < filleted_vol < 500.0, "vol=%s" % filleted_vol)
    actions = M.recorded_actions()
    check("g_f16_c_two_actions", len(actions) == 2, "n=%d" % len(actions))
    check("g_f16_c_action_titles",
          len(actions) == 2
          and [a["title"] for a in actions]
          == ["Extrude 5 mm", "Fillet R2 mm"],
          "titles=%s" % ([a["title"] for a in actions],))
    # -- D: Stop and save -> file exists, list shows 2 actions --
    _nf, lst, _out, btns, _dock = _panel_widgets()
    check("g_f16_d_stop_button", "Stop and save" in (btns or {}))
    try:
        btns["Stop and save"].click()
    except Exception as exc:
        log("g_f16_d stop click failed: %r" % (exc,))
    Gui.updateGui()
    check("g_f16_d_not_recording", not M.is_recording())
    macro_path = _os.path.join(M.macro_dir(), "GateMacro.FCMacro")
    check("g_f16_d_file_exists", _os.path.isfile(macro_path),
          "path=%s" % macro_path)
    _nf, lst, _out, btns, _dock = _panel_widgets()
    check("g_f16_d_list_one_row",
          lst is not None and lst.count() == 1,
          "count=%s" % (lst.count() if lst is not None else None))
    if lst is not None and lst.count() == 1:
        check("g_f16_d_row_names_actions",
              "GateMacro" in lst.item(0).text()
              and "2 actions" in lst.item(0).text(),
              "row=%r" % lst.item(0).text())
    # -- E: Replay on a fresh doc -> volumes match, output shows both --
    doc2, body2, sk2 = _fresh_sketch_doc()
    _nf, lst, output, btns, _dock = _panel_widgets()
    if lst is not None and lst.count() == 1:
        lst.setCurrentRow(0)
    Gui.updateGui()
    try:
        btns["Replay"].click()
    except Exception as exc:
        log("g_f16_e replay click failed: %r" % (exc,))
    Gui.updateGui()
    replayed = poll(
        lambda: doc2.getObject("Fillet") is not None
        and abs(doc2.getObject("Fillet").Shape.Volume
                - filleted_vol) < 0.5, timeout=10.0)
    check("g_f16_e_replayed_vol_matches", replayed,
          "vol=%s expected=%s" % (
              doc2.getObject("Fillet").Shape.Volume
              if doc2.getObject("Fillet") is not None else None,
              filleted_vol))
    out_text = output.toPlainText() if output is not None else ""
    check("g_f16_e_output_extrude_line",
          "Pad: Extrude 5 mm -> 500.00" in out_text,
          "out=%r" % out_text[:200])
    check("g_f16_e_output_fillet_line",
          "Fillet: Fillet R2 mm" in out_text,
          "out=%r" % out_text[:200])
    # -- F: D8 off hides the button + closes the dock, stops recording --
    _nf, _lst, _out, btns, _dock = _panel_widgets()
    try:
        btns["Record"].click()
    except Exception as exc:
        log("g_f16_f record click failed: %r" % (exc,))
    Gui.updateGui()
    check("g_f16_f_recording_before_off", M.is_recording())
    try:
        F.set_macros_panel(False)
    except Exception as exc:
        log("g_f16_f toggle off failed: %r" % (exc,))
    off_ok = poll(
        lambda: (_strip_button() is None
                 or not _strip_button().isVisible())
        and (_macros_dock() is None
             or not _macros_dock().isVisible())
        and not M.is_recording(), timeout=5.0)
    check("g_f16_f_off_hides_button_dock_and_stops", off_ok)
    try:
        F.set_macros_panel(True)
    except Exception as exc:
        log("g_f16_f toggle on failed: %r" % (exc,))
    on_ok = poll(
        lambda: "Modern_Macros" in overflow_commands_now(),
        timeout=5.0)
    check("g_f16_f_on_restores_overflow", on_ok)
    _menu = strip_more_menu()
    if _menu is not None:
        _menu.hide()
    Gui.updateGui()
    close_any_dialog()
    time.sleep(0.5)


def gate_f17():
    """F17: per-face shell thickness (multi-thickness Shell).
    A table + Multi-thickness box (default ON) on the Shell panel;
    B arm once, pick the y=0 side face (Front view — it is front-most
    there) then the y=10 side face (Rear view), set 6.0 / 2.5 ->
    1831.25 on a 20x10x10 block (cavity 15 x 1.5 x 7.5);
    C a closing-face pick is refused as a thickness face (the rows
    stay, the status names the refusal);
    D D8 off hides the table and restores the single-thickness
    build (1437.5), on restores the rows and 1831.25;
    E OK commits the table (2 faces, values [6.0, 2.5]);
    F edit reopen shows the box on with both rows intact;
    G row spins cannot go to zero (minimum 0.001 mm)."""
    global doc

    def _row_com(sub):
        try:
            return pad.Shape.getElement(sub).CenterOfMass
        except Exception:
            return None

    # -- A: table present, box on by default, top face -> 1437.5 ----
    doc, body, pad = _f9_fresh_block(20, 10, 10)
    click_strip("Modern_Shell")
    Gui.updateGui()
    time.sleep(0.4)
    panel = G._active_panel
    check("g_f17_a_shell_panel_open", panel is not None)
    if panel is None:
        skip('g-f17', 'Shell panel did not open')
        return
    check("g_f17_a_multi_present",
          hasattr(panel, "multi_check")
          and hasattr(panel, "_tface_rows")
          and hasattr(panel, "tface_add_btn"))
    check("g_f17_a_multi_default_on",
          panel.multi_check.isChecked())
    check("g_f17_a_table_visible",
          panel._tface_section.isVisible())
    check("g_f17_a_hint_visible",
          panel._tface_hint.isVisible())
    click_at(App.Vector(10, 5, 10))
    ok = poll(lambda: len(panel._faces) == 1, timeout=5.0)
    check("g_f17_a_face_pick", ok, "faces=%s" % (panel._faces,))
    _f8_type_spin(panel.thickness_spin, "2.5")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1437.5) < 0.5, timeout=5.0)
    check("g_f17_a_single_1437", ok, "vol=%s" % (feat_vol(panel),))
    # -- B: arm once, pick both side faces, set thicknesses ----------
    QTest.mouseClick(panel.tface_add_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    check("g_f17_b_armed",
          panel.tface_add_btn.isChecked()
          and "Click a face" in panel.status_label.text(),
          "status=%s" % panel.status_label.text()[:120])
    click_at(App.Vector(10, 0, 5), view="Front")
    ok = poll(lambda: len(panel._tface_rows) == 1, timeout=5.0)
    check("g_f17_b_first_row", ok, "rows=%s" % (panel._tface_rows,))
    com = _row_com(panel._tface_rows[0]["sub"]) \
        if panel._tface_rows else None
    check("g_f17_b_first_row_is_y0",
          com is not None and abs(com.y) < 1e-6, "com=%s" % (com,))
    check("g_f17_b_hint_hidden",
          not panel._tface_hint.isVisible())
    check("g_f17_b_spin_min",
          abs(panel._tface_rows[0]["spin"].minimum() - 0.001) < 1e-9)
    _f8_type_spin(panel._tface_rows[0]["spin"], "6")
    ok = poll(lambda: "Per-face thickness" in panel.status_label.text(),
              timeout=5.0)
    check("g_f17_b_status_names_rows", ok,
          "status=%s" % panel.status_label.text()[:160])
    # The pick stays armed after a row is added (no re-arm click —
    # clicking the button again would toggle it OFF).
    click_at(App.Vector(10, 10, 5), view="Rear")
    ok = poll(lambda: len(panel._tface_rows) == 2, timeout=5.0)
    check("g_f17_b_second_row", ok, "rows=%s" % (panel._tface_rows,))
    com = _row_com(panel._tface_rows[1]["sub"]) \
        if len(panel._tface_rows) > 1 else None
    check("g_f17_b_second_row_is_y10",
          com is not None and abs(com.y - 10.0) < 1e-6, "com=%s" % (com,))
    _f8_type_spin(panel._tface_rows[1]["spin"], "2.5")
    ok = poll(lambda: feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1831.25) < 0.5, timeout=5.0)
    check("g_f17_b_perface_1831", ok, "vol=%s" % (feat_vol(panel),))
    QTest.mouseClick(panel.tface_add_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    check("g_f17_b_disarmed", not panel.tface_add_btn.isChecked())
    # -- C: closing face refused as a thickness face ------------------
    QTest.mouseClick(panel.tface_add_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    click_at(App.Vector(10, 5, 10))
    ok = poll(lambda: "has no wall thickness" in panel.status_label.text(),
              timeout=5.0)
    check("g_f17_c_closing_refused", ok,
          "status=%s" % panel.status_label.text()[:160])
    check("g_f17_c_rows_unchanged", len(panel._tface_rows) == 2)
    QTest.mouseClick(panel.tface_add_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.3)
    # -- D: D8 off -> single thickness; on -> rows back ---------------
    _f9_click_check(panel.multi_check)
    ok = poll(lambda: not panel._tface_section.isVisible()
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1437.5) < 0.5, timeout=5.0)
    check("g_f17_d_off_single_1437", ok, "vol=%s" % (feat_vol(panel),))
    _f9_click_check(panel.multi_check)
    ok = poll(lambda: len(panel._tface_rows) == 2
              and feat_vol(panel) is not None
              and abs(feat_vol(panel) - 1831.25) < 0.5, timeout=5.0)
    check("g_f17_d_on_rows_back_1831", ok,
          "rows=%d vol=%s" % (len(panel._tface_rows), feat_vol(panel)))
    # -- E: OK commits the table --------------------------------------
    ok = click_ok()
    check("g_f17_e_ok_closes", ok
          and Gui.Control.activeTaskDialog() is None)
    ths = [o for o in body.Group
           if o.isDerivedFrom("PartDesign::Thickness")]
    check("g_f17_e_one_shell", len(ths) == 1)
    if ths:
        th = ths[0]
        check("g_f17_e_committed_vol",
              abs(th.Shape.Volume - 1831.25) < 0.5,
              "vol=%s" % (th.Shape.Volume,))
        check("g_f17_e_committed_faces", len(list(th.ThicknessFaces[1])) == 2,
              "faces=%s" % (list(th.ThicknessFaces[1]),))
        check("g_f17_e_committed_values",
              [round(v, 3) for v in list(th.ThicknessValues)] == [6.0, 2.5],
              "values=%s" % (list(th.ThicknessValues),))
    # -- F: edit reopen shows the box on with both rows --------------
    delivered = _f14_tree_double_click("Thickness")
    check("g_f17_f_dclick_delivered", delivered)
    opened = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_f17_f_panel_reopened", opened)
    panel = G._active_panel
    if panel is None:
        skip('g-f17-f', 'Shell panel did not reopen on double-click')
        return
    check("g_f17_f_multi_on", panel.multi_check.isChecked())
    check("g_f17_f_two_rows", len(panel._tface_rows) == 2,
          "rows=%s" % (panel._tface_rows,))
    check("g_f17_f_row_values",
          [round(r["spin"].value(), 3) for r in panel._tface_rows]
          == [6.0, 2.5],
          "values=%s" % ([r["spin"].value()
                          for r in panel._tface_rows],))
    click_ok()
    close_any_dialog()
    time.sleep(0.5)


def gate_f18():
    """F18: S-key quick bar at the cursor + D confirmation check.
    A strip toggle present + checked (D8 default ON), key filter
    installed; S in feature mode pops the bar at the cursor with
    the feature set; B drag-customise: a strip command dropped on
    the bar joins the set and persists, right-click removes it,
    Reset restores the defaults, strip buttons carry the drag
    mime; C run from the bar (Extrude panel opens, bar hides) and
    D raises the green check at the cursor — clicking it confirms
    the panel (Pad 1000); D sketch mode: S shows the sketch set
    (stock S/D sketch shortcuts are claimed at ShortcutOverride),
    Esc dismisses, D + green check finishes the sketch;
    E typing guard: S in a line edit types, no bar;
    F D8 off via the strip toggle: S does nothing, D still
    raises the check (R-13 split switches, even with a sketch
    in edit), Ctrl+K still opens the palette; on again
    restores the bar."""
    global doc
    import ModernDisplayQuickBar as Q
    from PySide import QtGui

    mw = Gui.getMainWindow()

    def _toggle():
        return mw.findChild(QtWidgets.QPushButton,
                            "ModernStrip_QuickBar")

    def _press(key, target=None):
        if target is None:
            target = QtWidgets.QApplication.focusWidget() or mw
        QTest.keyClick(target, key)
        Gui.updateGui()
        time.sleep(0.3)
        Gui.updateGui()

    # -- A: toggle + S in feature mode --------------------------------
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    body = doc.addObject("PartDesign::Body", "Body")
    doc.recompute()
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    Gui.updateGui()
    Q.reset_commands("feature")
    Q.reset_commands("sketch")
    F.set_quick_bar(True)
    toggle = _toggle()
    check("g_f18_a_toggle_exists", toggle is not None)
    if toggle is None:
        skip('g-f18', 'no strip quick bar toggle')
        return
    check("g_f18_a_toggle_checked_default_on",
          poll(lambda: _toggle().isChecked(), timeout=3.0))
    check("g_f18_a_filter_installed", Q.quick_bar_installed())
    cursor_at = mw.mapToGlobal(QtCore.QPoint(600, 400))
    QtGui.QCursor.setPos(cursor_at)
    mw.setFocus()
    Gui.updateGui()
    _press(QtCore.Qt.Key_S, mw)
    check("g_f18_a_bar_visible", Q.quick_bar_visible())
    check("g_f18_a_feature_mode", Q.quick_bar_mode() == "feature",
          "mode=%s" % Q.quick_bar_mode())
    bar = Q.quick_bar_widget()
    check("g_f18_a_feature_set",
          bar is not None
          and bar.commands_shown() == list(Q.DEFAULT_FEATURE_COMMANDS),
          "shown=%s" % (bar.commands_shown() if bar else None,))
    if bar is not None:
        delta = bar.pos() - QtGui.QCursor.pos()
        check("g_f18_a_bar_at_cursor",
              abs(delta.x()) <= 80 and abs(delta.y()) <= 80,
              "bar=%s cursor=%s" % (bar.pos(), QtGui.QCursor.pos()))
        extrude_btn = bar.button_for("Modern_Extrude")
        check("g_f18_a_button_label_icon",
              extrude_btn is not None
              and bool(extrude_btn.text())
              and not extrude_btn.icon().isNull(),
              "text=%r" % (extrude_btn.text() if extrude_btn else None,))
    if bar is None:
        skip('g-f18', 'bar did not appear')
        return

    # -- B: drag-customise (drop / right-click remove / Reset) --------
    strip_btn = strip_button("Modern_SplitBody")
    check("g_f18_b_strip_drag_source",
          strip_btn is not None
          and strip_btn.property("modernQuickDrag")
          == "Modern_SplitBody",
          "prop=%s" % (strip_btn.property("modernQuickDrag")
                       if strip_btn else None,))
    mime = Q.make_drag_mime("Modern_SplitBody")
    check("g_f18_b_drag_mime",
          mime.hasFormat(Q.MIME_TYPE)
          and bytes(mime.data(Q.MIME_TYPE)) == b"Modern_SplitBody")
    # Qt only delivers a real drop through the drag manager (a
    # sendEvent QDropEvent is refused — probed 2026-12-11), so the
    # gate calls the bar's drop handler with the same event a real
    # drag delivers; the drag source + mime above are the other
    # half of the path.
    drop = QtGui.QDropEvent(
        QtCore.QPointF(10, 10), QtCore.Qt.CopyAction, mime,
        QtCore.Qt.LeftButton, QtCore.Qt.NoModifier)
    bar.dropEvent(drop)
    Gui.updateGui()
    check("g_f18_b_drop_adds_to_bar",
          "Modern_SplitBody" in bar.commands_shown(),
          "shown=%s" % (bar.commands_shown(),))
    check("g_f18_b_drop_persists",
          "Modern_SplitBody" in Q.commands_for_mode("feature"))
    split_btn = bar.button_for("Modern_SplitBody")
    if split_btn is not None:
        QtWidgets.QApplication.sendEvent(
            split_btn,
            QtGui.QContextMenuEvent(
                QtGui.QContextMenuEvent.Mouse, QtCore.QPoint(5, 5)))
        Gui.updateGui()
        time.sleep(0.3)
    check("g_f18_b_rightclick_removes",
          "Modern_SplitBody" not in bar.commands_shown()
          and "Modern_SplitBody" not in Q.commands_for_mode("feature"),
          "shown=%s" % (bar.commands_shown(),))
    reset_btn = bar.findChild(QtWidgets.QPushButton,
                              "ModernQuickBarReset")
    check("g_f18_b_reset_button", reset_btn is not None)
    # Re-add, then Reset restores the defaults exactly.
    # Hold the mime in a variable: QDropEvent does not take
    # ownership, and an inline temporary is collected under the
    # event (segfault, probed 2026-12-11). A real drag's mime is
    # owned by the QDrag for the whole gesture.
    mime2 = Q.make_drag_mime("Modern_SplitBody")
    bar.dropEvent(QtGui.QDropEvent(
        QtCore.QPointF(10, 10), QtCore.Qt.CopyAction, mime2,
        QtCore.Qt.LeftButton, QtCore.Qt.NoModifier))
    Gui.updateGui()
    if reset_btn is not None:
        reset_btn.click()
        Gui.updateGui()
    check("g_f18_b_reset_restores_defaults",
          bar.commands_shown() == list(Q.DEFAULT_FEATURE_COMMANDS)
          and Q.commands_for_mode("feature")
          == list(Q.DEFAULT_FEATURE_COMMANDS))

    # -- C: run from the bar + D confirmation (guided panel) ----------
    extrude_btn = bar.button_for("Modern_Extrude")
    QTest.mouseClick(extrude_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.5)
    panel = G._active_panel
    check("g_f18_c_extrude_panel_open", panel is not None)
    check("g_f18_c_bar_hidden_after_run", not Q.quick_bar_visible())
    if panel is None:
        skip('g-f18-c', 'Extrude panel did not open from the bar')
        return
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(sk, "InternalFace1")
    Gui.updateGui()
    ok = poll(lambda: len(getattr(panel, "_subs", [])) > 0,
              timeout=8.0)
    check("g_f18_c_region_picked", ok, "subs=%s" % (panel._subs,))
    mw.setFocus()
    Gui.updateGui()
    _press(QtCore.Qt.Key_D, mw)
    check("g_f18_c_confirm_visible", Q.confirmation_visible())
    check("g_f18_c_confirm_context_guided",
          Q.confirmation_context() == "guided")
    confirm_ok = Q.confirmation_widget().findChild(
        QtWidgets.QPushButton, "ModernQuickConfirmOk")
    check("g_f18_c_green_check_present", confirm_ok is not None)
    if confirm_ok is not None:
        QTest.mouseClick(confirm_ok, QtCore.Qt.LeftButton)
        Gui.updateGui()
        time.sleep(0.5)
    check("g_f18_c_confirm_closed_panel", G._active_panel is None)
    pad = doc.getObject("Pad")
    check("g_f18_c_pad_vol_1000",
          pad is not None and abs(pad.Shape.Volume - 1000.0) < 0.5,
          "vol=%s" % (pad.Shape.Volume if pad else None))

    # -- D: sketch mode set + D finishes the sketch -------------------
    Gui.ActiveDocument.getObject(sk.Name).doubleClicked()
    Gui.updateGui()
    time.sleep(0.5)
    check("g_f18_d_sketch_mode", Q.current_mode() == "sketch",
          "mode=%s" % Q.current_mode())
    _press(QtCore.Qt.Key_S)
    check("g_f18_d_sketch_bar_visible", Q.quick_bar_visible())
    check("g_f18_d_sketch_set",
          Q.quick_bar_mode() == "sketch"
          and bar.commands_shown() == list(Q.DEFAULT_SKETCH_COMMANDS),
          "mode=%s shown=%s" % (Q.quick_bar_mode(),
                                bar.commands_shown()))
    _press(QtCore.Qt.Key_Escape)
    check("g_f18_d_esc_dismisses_bar", not Q.quick_bar_visible())
    _press(QtCore.Qt.Key_D)
    check("g_f18_d_sketch_confirm_visible",
          Q.confirmation_visible()
          and Q.confirmation_context() == "sketch")
    confirm_ok = Q.confirmation_widget().findChild(
        QtWidgets.QPushButton, "ModernQuickConfirmOk")
    if confirm_ok is not None:
        QTest.mouseClick(confirm_ok, QtCore.Qt.LeftButton)
        Gui.updateGui()
        time.sleep(0.5)
    check("g_f18_d_check_finishes_sketch",
          poll(lambda: Q.current_mode() == "feature", timeout=5.0),
          "mode=%s" % Q.current_mode())

    # -- E: typing guard ----------------------------------------------
    edit = QtWidgets.QLineEdit(mw)
    edit.show()
    edit.setFocus()
    Gui.updateGui()
    QTest.keyClick(edit, QtCore.Qt.Key_S)
    Gui.updateGui()
    time.sleep(0.3)
    check("g_f18_e_s_types_in_line_edit",
          edit.text() == "s" and not Q.quick_bar_visible(),
          "text=%r bar=%s" % (edit.text(), Q.quick_bar_visible()))
    edit.hide()
    edit.deleteLater()
    mw.setFocus()
    Gui.updateGui()

    # -- F: D8 off (strip toggle) + Ctrl+K unchanged ------------------
    # R-13: S and D have separate switches; turning S off must
    # not take D with it.
    click_settings_toggle("ModernStrip_QuickBar")
    off = poll(lambda: not F.quick_bar_enabled()
               and not _toggle().isChecked(), timeout=5.0)
    check("g_f18_f_toggle_off", off)
    mw.setFocus()
    Gui.updateGui()
    _press(QtCore.Qt.Key_S, mw)
    check("g_f18_f_s_does_nothing_off", not Q.quick_bar_visible())
    Gui.ActiveDocument.getObject(sk.Name).doubleClicked()
    Gui.updateGui()
    time.sleep(0.5)
    _press(QtCore.Qt.Key_D)
    check("g_f18_f_d_works_with_s_off",
          Q.confirmation_visible())
    _press(QtCore.Qt.Key_Escape)
    close_any_dialog()
    Gui.updateGui()
    time.sleep(0.5)
    mw.setFocus()
    Gui.updateGui()
    QTest.keyClick(mw, QtCore.Qt.Key_K, QtCore.Qt.ControlModifier)
    Gui.updateGui()

    def _palette_visible():
        dlg = mw.findChild(QtWidgets.QDialog, "Std_CommandPalette")
        return dlg is not None and dlg.isVisible()

    check("g_f18_f_ctrlk_palette_unchanged",
          poll(_palette_visible, timeout=5.0))
    dlg = mw.findChild(QtWidgets.QDialog, "Std_CommandPalette")
    if dlg is not None and dlg.isVisible():
        dlg.close()
        Gui.updateGui()
        time.sleep(0.3)
    click_settings_toggle("ModernStrip_QuickBar")
    on = poll(lambda: F.quick_bar_enabled() and _toggle().isChecked(),
              timeout=5.0)
    check("g_f18_f_toggle_on_restores", on)
    mw.setFocus()
    Gui.updateGui()
    _press(QtCore.Qt.Key_S, mw)
    check("g_f18_f_s_works_again", Q.quick_bar_visible())
    _press(QtCore.Qt.Key_Escape, mw)
    check("g_f18_f_esc_dismisses", not Q.quick_bar_visible())
    Q.reset_commands("feature")
    Q.reset_commands("sketch")
    close_any_dialog()
    time.sleep(0.5)


def gate_f19():
    """F19: Form tools surfaced in Modern Display mode.
    A strip Form entry + Form tools toggle present and checked
    (D8 default ON); B the strip entry opens the guided Form panel
    and primitive -> subdivide x2 -> push/pull +5 -> convert/check
    builds a closed valid solid through the panel buttons;
    C palette section: Modern_Form is tagged Form and searchable
    while on; D D8 off via the strip toggle: Form entry + section
    label hidden, panel closed, palette drops Modern_Form and the
    Forms_* commands; on again restores the entry."""
    global doc
    import ModernDisplayForm as Form
    import ModernDisplayPalette as Palette

    mw = Gui.getMainWindow()

    def _toggle():
        return mw.findChild(QtWidgets.QPushButton,
                            "ModernStrip_FormTools")

    def _dock():
        return mw.findChild(QtWidgets.QDockWidget, "ModernFormDock")

    def _widget(name):
        dock = _dock()
        return dock.findChild(QtWidgets.QWidget, name) if dock else None

    def _status():
        label = _widget("ModernForm_Status")
        return label.text() if label is not None else ""

    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    F.set_form_tools(True)
    Gui.updateGui()
    time.sleep(0.6)

    # -- A: strip entry + toggle -------------------------------------
    toggle = _toggle()
    check("g_f19_a_toggle_exists", toggle is not None)
    if toggle is None:
        skip('g-f19', 'no strip form tools toggle')
        return
    check("g_f19_a_toggle_checked_default_on",
          poll(lambda: _toggle().isChecked(), timeout=3.0))
    entry = strip_button("Modern_Form")
    # R-2: Form is an overflow tool by default.
    check("g_f19_a_strip_entry_in_overflow",
          entry is not None and not entry.isVisible()
          and "Modern_Form" in overflow_commands_now())

    # -- B: guided flow through the panel ----------------------------
    click_overflow("Modern_Form")
    Gui.updateGui()
    time.sleep(0.5)
    check("g_f19_b_panel_opens",
          poll(lambda: _dock() is not None and _dock().isVisible(),
               timeout=5.0))
    create = _widget("ModernForm_Create")
    check("g_f19_b_create_button", create is not None)
    if create is None:
        skip('g-f19', 'no panel create button')
        return
    QTest.mouseClick(create, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(1.0)
    forms = [o for o in doc.Objects if Form.is_form(o)]
    check("g_f19_b_primitive_created", len(forms) == 1,
          "forms=%s" % [o.Name for o in forms])
    if not forms:
        skip('g-f19', 'primitive not created')
        return
    box = forms[0]
    check("g_f19_b_status_solid", _status().startswith("Solid:"),
          "status=%r" % _status())
    subdivide = _widget("ModernForm_Subdivide")
    for _ in range(2):
        QTest.mouseClick(subdivide, QtCore.Qt.LeftButton)
        Gui.updateGui()
        time.sleep(1.0)
    rep = Form.form_report(box)
    check("g_f19_b_subdivided_solid",
          rep["closed"] and rep["valid"] and rep["solids"] == 1
          and abs(rep["volume"] - 6294.848) <= 2.0,
          "rep=%s" % rep)
    distance = _widget("ModernForm_Distance")
    if distance is not None:
        distance.setValue(5.0)
    pull = _widget("ModernForm_PushPull")
    QTest.mouseClick(pull, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(1.0)
    rep = Form.form_report(box)
    check("g_f19_b_pulled_solid",
          rep["closed"] and rep["valid"] and rep["solids"] == 1
          and abs(rep["volume"] - 6544.194) <= 3.0
          and 0.0 < rep["deviation"] < 0.05,
          "rep=%s" % rep)
    convert = _widget("ModernForm_Convert")
    QTest.mouseClick(convert, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.5)
    check("g_f19_b_convert_status", _status().startswith("Solid:"),
          "status=%r" % _status())

    # -- C: palette section while on ---------------------------------
    hits = Palette.search_commands("form", limit=50)
    names = [h["name"] for h in hits]
    check("g_f19_c_palette_has_modern_form", "Modern_Form" in names,
          "names=%s" % names)
    check("g_f19_c_palette_section_tag",
          any(h["name"] == "Modern_Form"
              and h.get("section") == "Form" for h in hits))

    # -- D: D8 off / on ----------------------------------------------
    # Register the Forms_* commands so the palette exclusion below
    # is a real check, then come back to Modern Display.
    try:
        Gui.activateWorkbench("FormsWorkbench")
        Gui.updateGui()
        time.sleep(0.5)
        Gui.activateWorkbench("ModernDisplayWorkbench")
        Gui.updateGui()
        time.sleep(0.5)
    except Exception as exc:
        log("g-f19: Forms workbench activation failed: %r" % exc)
    check("g_f19_d_forms_commands_registered",
          "Forms_CreateBox" in Gui.listCommands())
    click_settings_toggle("ModernStrip_FormTools")
    off = poll(lambda: not F.form_tools_enabled()
               and not _toggle().isChecked(), timeout=5.0)
    check("g_f19_d_toggle_off", off)
    time.sleep(0.6)
    Gui.updateGui()
    entry = strip_button("Modern_Form")
    check("g_f19_d_strip_entry_hidden",
          entry is not None and not entry.isVisible())
    check("g_f19_d_panel_closed",
          _dock() is None or not _dock().isVisible())
    hits = Palette.search_commands("form", limit=50)
    names = [h["name"] for h in hits]
    check("g_f19_d_palette_drops_form",
          "Modern_Form" not in names
          and not any(n.startswith("Forms_") for n in names),
          "names=%s" % names)
    click_settings_toggle("ModernStrip_FormTools")
    on = poll(lambda: F.form_tools_enabled() and _toggle().isChecked(),
              timeout=5.0)
    check("g_f19_d_toggle_on_restores", on)
    time.sleep(0.6)
    Gui.updateGui()
    entry = strip_button("Modern_Form")
    check("g_f19_d_strip_entry_back_in_overflow",
          entry is not None
          and "Modern_Form" in overflow_commands_now())
    _menu = strip_more_menu()
    if _menu is not None:
        _menu.hide()
    Gui.updateGui()
    close_any_dialog()
    time.sleep(0.5)



def gate_r2():
    """R-2: strip shown-subset model (Neal 2026-12-11).
    A defaults fit a laptop: at 1400x800 the window is not forced
    wider, strip minimum width <= 1400, shown = feature defaults,
    More + Settings present, no duplicate labels, no internal
    names in tooltips; B overflow reveals hidden tools and one
    works (Versions dock opens from More); C right-click in the
    overflow pins Split Body into the shown list (persisted
    parameter), right-click on the strip removes it; D per-mode
    lists: a feature pin does not leak into the sketch subset,
    entering sketch edit swaps the row; E Reset in the overflow
    restores the feature defaults; F Settings popup holds all
    toggles, reachable at 1400 wide, and one flips."""
    global doc
    import ModernDisplayTaskStrip as T
    from PySide import QtGui

    mw = Gui.getMainWindow()
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    close_any_dialog()
    T.reset_shown("feature")
    T.reset_shown("sketch")
    F.set_versions_panel(True)
    F.set_macros_panel(True)
    F.set_form_tools(True)
    F.set_assembly_tools(True)
    F.set_guided_joint_panel(True)
    F.set_instant3d(True)
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(0.8)
    Gui.updateGui()

    dock = mw.findChild(QtWidgets.QDockWidget,
                        "ModernTaskStripDock")
    strip = dock.widget() if dock is not None else None
    check("g_r2_a_strip_present", strip is not None)
    if strip is None:
        skip('g-r2', 'no task strip dock')
        return
    mw.resize(1400, 800)
    Gui.updateGui()
    QTest.qWait(600)
    Gui.updateGui()
    check("g_r2_a_window_not_forced_wider", mw.width() <= 1400,
          "mw=%d" % mw.width())
    check("g_r2_a_strip_min_width_le_1400",
          strip.minimumSizeHint().width() <= 1400,
          "min=%d" % strip.minimumSizeHint().width())
    check("g_r2_a_shown_is_feature_defaults",
          poll(lambda: T.shown_commands("feature")
               == list(T.DEFAULT_SHOWN["feature"]), timeout=5.0),
          "shown=%s" % (T.shown_commands("feature"),))
    visible_cmds = [b.objectName()[len("ModernStrip_"):]
                    for b in strip.findChildren(
                        QtWidgets.QPushButton)
                    if b.isVisible()
                    and b.objectName().startswith("ModernStrip_")
                    and b.objectName() not in (
                        "ModernStrip_More", "ModernStrip_Settings")]
    check("g_r2_a_row_shows_subset_only",
          sorted(visible_cmds)
          == sorted(T.DEFAULT_SHOWN["feature"]),
          "visible=%s" % (visible_cmds,))
    more = mw.findChild(QtWidgets.QPushButton, "ModernStrip_More")
    settings = mw.findChild(QtWidgets.QPushButton,
                            "ModernStrip_Settings")
    check("g_r2_a_more_and_settings_present",
          more is not None and more.isVisible()
          and settings is not None and settings.isVisible())
    texts = [b.text() for b in strip.findChildren(
        QtWidgets.QPushButton) if b.text()]
    check("g_r2_a_no_duplicate_labels",
          len(texts) == len(set(texts)), "texts=%s" % (texts,))
    extrude = strip_button("Modern_Extrude")
    check("g_r2_a_short_label_no_internal_name",
          extrude is not None and extrude.text() == "Extrude"
          and "Modern_" not in extrude.toolTip(),
          "text=%r tip=%r" % (
              extrude.text() if extrude else None,
              extrude.toolTip() if extrude else None))

    # -- B: overflow reveals hidden tools, one works ---------------
    menu = open_overflow()
    check("g_r2_b_overflow_opens",
          menu is not None and menu.isVisible())
    overflow = [a.data() for a in menu.actions() if a.data()] \
        if menu is not None else []
    check("g_r2_b_overflow_holds_hidden_tools",
          sorted(overflow) == sorted(
              ["Modern_Pattern", "Modern_Mirror", "Modern_Loft",
               "Modern_Sweep", "Modern_ConfigureComponent",
               "Modern_ConfigurationTable",
               "Modern_OffsetPlane",
               "Modern_SplitBody", "Modern_Assembly",
               "Modern_AssemblyInsert",
               "Modern_AssemblyNewComponent",
               "Modern_AssemblyJoint",
               "Modern_AssemblyJointTangent",
               "Modern_AssemblyJointRatio",
               "Modern_AssemblyGround",
               "Modern_AssemblyRigidGroup",
               "Modern_AssemblySuppress",
               "Modern_AssemblyDrive",
               "Modern_AssemblyDiagnostics",
               "Modern_AssemblyInterference",
               "Modern_AssemblyPattern",
               "Modern_AssemblyMirror",
               "Modern_AssemblyExploded",
               "Modern_AssemblySnapshot",
               "Modern_AssemblyBom",
               "Modern_AssemblyIsolate",
               "Modern_AssemblySimulation",
               "Modern_AssemblyContactSets",
               "Modern_AssemblyEnableContactSets",
               "Modern_Form",
               "Modern_Versions", "Modern_Macros"]),
          "overflow=%s" % (overflow,))
    check("g_r2_b_shown_tools_not_in_overflow",
          "Modern_Extrude" not in overflow)
    versions_action = overflow_action("Modern_Versions")
    if versions_action is not None:
        versions_action.trigger()
    Gui.updateGui()
    versions_dock = mw.findChild(QtWidgets.QDockWidget,
                                 "ModernVersionsDock")
    check("g_r2_b_overflow_tool_works",
          poll(lambda: versions_dock is not None
               and versions_dock.isVisible(), timeout=8.0))
    if versions_dock is not None:
        versions_dock.hide()
    Gui.updateGui()

    # -- C: right-click pin / unpin ---------------------------------
    menu = open_overflow()
    split_action = overflow_action("Modern_SplitBody")
    check("g_r2_c_split_in_overflow", split_action is not None)
    if split_action is not None and menu is not None:
        action_rect = menu.actionGeometry(split_action)
        QTest.mouseClick(menu, QtCore.Qt.RightButton,
                         QtCore.Qt.NoModifier,
                         action_rect.center())
        Gui.updateGui()
        QTest.qWait(400)
        Gui.updateGui()
    check("g_r2_c_rightclick_pins",
          "Modern_SplitBody" in T.shown_commands("feature"))
    split_btn = strip_button("Modern_SplitBody")
    check("g_r2_c_pinned_button_shown",
          split_btn is not None and split_btn.isVisible())
    param = App.ParamGet(T._SHOWN_PARAM_GROUP).GetString(
        T._SHOWN_KEYS["feature"], "")
    check("g_r2_c_pin_persisted_in_parameter",
          "Modern_SplitBody" in param, "param=%r" % param)
    if menu is not None:
        menu.hide()
    Gui.updateGui()
    if split_btn is not None:
        QtWidgets.QApplication.sendEvent(
            split_btn,
            QtGui.QContextMenuEvent(
                QtGui.QContextMenuEvent.Mouse,
                QtCore.QPoint(5, 5)))
        Gui.updateGui()
        QTest.qWait(400)
        Gui.updateGui()
    check("g_r2_c_rightclick_unpins",
          "Modern_SplitBody" not in T.shown_commands("feature")
          and split_btn is not None
          and not split_btn.isVisible())

    # -- D: per-mode shown lists ------------------------------------
    T.pin_command("feature", "Modern_SplitBody")
    Gui.updateGui()
    QTest.qWait(700)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    body = doc.addObject("PartDesign::Body", "Body")
    doc.recompute()
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    Gui.updateGui()
    Gui.ActiveDocument.getObject(sk.Name).doubleClicked()
    Gui.updateGui()
    time.sleep(0.8)
    check("g_r2_d_sketch_mode_detected",
          poll(lambda: T.current_strip_mode() == "sketch",
               timeout=5.0),
          "mode=%s" % T.current_strip_mode())
    check("g_r2_d_sketch_subset_differs",
          T.shown_commands("sketch")
          == list(T.DEFAULT_SHOWN["sketch"])
          and T.shown_commands("sketch")
          != T.shown_commands("feature"))
    check("g_r2_d_feature_pin_not_in_sketch_row",
          poll(lambda: split_btn is not None
               and not split_btn.isVisible(), timeout=5.0))
    offset_btn = strip_button("Modern_OffsetPlane")
    check("g_r2_d_sketch_row_swapped",
          poll(lambda: offset_btn is not None
               and offset_btn.isVisible(), timeout=5.0))
    close_any_dialog()
    Gui.updateGui()
    time.sleep(0.8)
    check("g_r2_d_back_to_feature_mode",
          poll(lambda: T.current_strip_mode() == "feature"
               and split_btn is not None
               and split_btn.isVisible(), timeout=5.0),
          "mode=%s" % T.current_strip_mode())

    # -- E: Reset restores defaults ---------------------------------
    menu = open_overflow()
    reset_action = None
    if menu is not None:
        for action in menu.actions():
            if action.objectName() == "ModernStrip_OverflowReset":
                reset_action = action
    check("g_r2_e_reset_in_overflow", reset_action is not None)
    if reset_action is not None:
        reset_action.trigger()
    Gui.updateGui()
    QTest.qWait(400)
    Gui.updateGui()
    check("g_r2_e_reset_restores_defaults",
          T.shown_commands("feature")
          == list(T.DEFAULT_SHOWN["feature"])
          and split_btn is not None
          and not split_btn.isVisible())

    # -- F: Settings popup, toggles reachable ------------------------
    smenu = open_settings()
    check("g_r2_f_settings_opens",
          smenu is not None and smenu.isVisible())
    toggle_names = ("ModernStrip_Instant3D",
                    "ModernStrip_DeleteGuard",
                    "ModernStrip_TreeDoubleClick",
                    "ModernStrip_VersionsPanel",
                    "ModernStrip_MacrosPanel",
                    "ModernStrip_QuickBar",
                    "ModernStrip_FormTools",
                    "ModernStrip_AssemblyTools",
                    "ModernStrip_GuidedJointPanel")
    toggles = [mw.findChild(QtWidgets.QPushButton, name)
               for name in toggle_names]
    check("g_r2_f_toggles_reachable",
          all(t is not None and t.isVisible() for t in toggles),
          "toggles=%s" % ([(t.text(), t.isVisible())
                           if t else None for t in toggles],))
    instant = toggles[0]
    if instant is not None:
        QTest.mouseClick(instant, QtCore.Qt.LeftButton)
        Gui.updateGui()
        QTest.qWait(300)
    check("g_r2_f_toggle_flips",
          not F.instant3d_enabled())
    if instant is not None:
        QTest.mouseClick(instant, QtCore.Qt.LeftButton)
        Gui.updateGui()
        QTest.qWait(300)
    check("g_r2_f_toggle_restores", F.instant3d_enabled())
    if smenu is not None:
        smenu.hide()
    mw.resize(1920, 1080)
    Gui.updateGui()
    T.reset_shown("feature")
    T.reset_shown("sketch")
    close_any_dialog()
    time.sleep(0.5)


def gate_r3():
    """R-3: panel/command/toggle registry.  A coverage: the
    registry is coherent, every registered command is live, the
    menu carries Versions/Macros/Clean-up, and strip / quick-bar
    defaults / icons / edit+reopen maps / Settings toggles all
    derive from it; a pre-R-3 persisted shown list naming the
    stock sketch command migrates to the guided flow.  B
    Pattern/Mirror/Loft/Sweep sit in the strip overflow, not the
    default shown subset.  C the strip Sketch button is the
    guided create command.  D every registered panel opens by
    clicking through the strip (shown or More) -- never
    runCommand."""
    global doc
    import ModernDisplayRegistry as R
    import ModernDisplayTaskStrip as T
    import ModernDisplayQuickBar as Q

    mw = Gui.getMainWindow()
    close_any_dialog()
    T.reset_shown("feature")
    T.reset_shown("sketch")
    F.set_versions_panel(True)
    F.set_macros_panel(True)
    F.set_form_tools(True)
    F.set_assembly_tools(True)
    F.set_guided_joint_panel(True)
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(0.8)
    Gui.updateGui()

    check("g_r3_a_coverage_clean", R.coverage_errors() == [],
          "errors=%s" % (R.coverage_errors(),))
    live = set(Gui.listCommands())
    check("g_r3_a_all_registered",
          all(name in live for name in R.command_names()),
          "missing=%s" % ([n for n in R.command_names()
                            if n not in live],))
    menu_texts = []
    for menu in mw.findChildren(QtWidgets.QMenu):
        if menu.title() == "Modern Display":
            menu_texts = [a.text() for a in menu.actions()]
    check("g_r3_a_menu_has_versions_macros_cleanup",
          all(t in menu_texts
              for t in ("Versions", "Macros", "Clean up sketch")),
          "menu=%s" % (menu_texts,))
    check("g_r3_a_strip_sections_from_registry",
          T.COMMAND_SECTIONS == R.strip_sections())
    check("g_r3_a_quickbar_defaults_from_registry",
          Q.DEFAULT_FEATURE_COMMANDS == R.quickbar_defaults("feature")
          and Q.DEFAULT_SKETCH_COMMANDS
          == R.quickbar_defaults("sketch")
          and Q.DEFAULT_ASSEMBLY_COMMANDS
          == R.quickbar_defaults("assembly"))
    check("g_r3_a_icon_table_from_registry",
          F.MODERN_COMMAND_ICONS == R.icon_table())
    check("g_r3_a_edit_reopen_maps_from_registry",
          G._GUIDED_EDIT_KIND == R.guided_edit_kind()
          and G._GUIDED_EDIT_COMMAND == R.guided_edit_command_label()
          and all(hasattr(G, cls)
                  for cls in R.reopen_panel_classes().values()))
    settings = open_settings()
    toggle_names = [t["object_name"] for t in R.strip_toggles()]
    check("g_r3_a_toggles_from_registry",
          settings is not None and all(
              mw.findChild(QtWidgets.QPushButton, name) is not None
              for name in toggle_names),
          "toggles=%s" % (toggle_names,))
    if settings is not None:
        settings.hide()
    check("g_r3_a_alias_migrates",
          T.parse_shown_list("Sketcher_NewSketch,Modern_Extrude",
                             "feature")
          == ["Modern_CreateSketch", "Modern_Extrude"])

    overflow = T.overflow_commands("feature")
    check("g_r3_b_pattern_mirror_loft_sweep_in_overflow",
          all(cmd in overflow for cmd in
              ("Modern_Pattern", "Modern_Mirror", "Modern_Loft",
               "Modern_Sweep")),
          "overflow=%s" % (overflow,))
    check("g_r3_b_not_in_default_shown",
          all(cmd not in T.DEFAULT_SHOWN["feature"] for cmd in
              ("Modern_Pattern", "Modern_Mirror", "Modern_Loft",
               "Modern_Sweep")))
    check("g_r3_c_strip_sketch_is_guided_command",
          strip_button("Modern_CreateSketch") is not None
          and strip_button("Sketcher_NewSketch") is None)

    doc, body, pad, pocket = _f11_block(40, 40, 1, 1)
    Gui.updateGui()
    dock_for = {"Modern_Form": "ModernFormDock",
                "Modern_Versions": "ModernVersionsDock",
                "Modern_Macros": "ModernMacrosDock"}
    for command in R.panel_commands():
        route = click_strip(command)
        if not route:
            # One retry: the More menu occasionally eats the first
            # click while the previous panel's teardown settles.
            menu = strip_more_menu()
            if menu is not None:
                menu.hide()
            Gui.updateGui()
            time.sleep(0.5)
            route = click_strip(command)
        # ASM-1: assembly panels register on the thin base, not
        # the Guided global.
        import ModernDisplayPanelBase as _PanelBase
        panel = _PanelBase.get_active_panel() or G._active_panel
        entry = R.command(command)
        check_name = "g_r3_d_open_%s" % command
        if command == "Modern_AssemblySimulation":
            # ASM-10: this fixture has no assembly (and so
            # no motion joint), so the simulation entry is
            # inactive and opens nothing -- the desired
            # gating, asserted as such (the ASM gate opens
            # it on a hinge assembly).
            check_name = \
                "g_r3_d_simulation_inactive_without_motion_joint"
            opened = (panel is None
                      and not Gui.Command.get(
                          command).isActive())
        elif command == \
                "Modern_AssemblyEnableContactSets":
            # Contact sets: this fixture has no assembly,
            # so Enable is inactive and opens nothing --
            # the desired gating, asserted as such (the
            # contact gate toggles it on an assembly).
            check_name = \
                "g_r3_d_enable_contact_inactive" \
                "_without_assembly"
            opened = (panel is None
                      and not Gui.Command.get(
                          command).isActive())
        elif command == "Modern_AssemblyBom":
            # ASM-9: this fixture has no assembly, so the BOM
            # entry is inactive and opens nothing -- the
            # desired behaviour, asserted as such (the ASM
            # gate opens it on a real assembly).
            check_name = "g_r3_d_bom_inactive_without_assembly"
            opened = (panel is None
                      and not Gui.Command.get(
                          command).isActive())
        elif entry["panel"]:
            opened = (panel is not None
                      and type(panel).__name__ == entry["panel_cls"])
        elif command in dock_for:
            dock = mw.findChild(QtWidgets.QDockWidget,
                                dock_for[command])
            opened = dock is not None and dock.isVisible()
        else:  # Modern_CreateSketch: the guided plane-pick dialog
            opened = Gui.Control.activeTaskDialog() is not None
        check(check_name, bool(route) and opened,
              "route=%s panel=%s" % (
                  route,
                  type(panel).__name__ if panel else None))
        try:
            if panel is not None:
                panel.reject()
        except Exception:
            pass
        close_any_dialog()
        for dock_name in dock_for.values():
            dock = mw.findChild(QtWidgets.QDockWidget, dock_name)
            if dock is not None:
                dock.hide()
        Gui.updateGui()
        time.sleep(0.3)
        Gui.updateGui()
    T.reset_shown("feature")
    T.reset_shown("sketch")
    close_any_dialog()
    time.sleep(0.5)


def gate_r4():
    """R-4: quick-bar customisation that works (shown-subset model
    at the cursor).  A Add… picker lists every registered command
    grouped from the registry; right-click pins Pattern to the
    feature set, picker stays open, hint tells the truth.  B Esc
    closes the picker only; right-click remove + Undo; Reset +
    Undo.  C sketch set: Ellipse pinned by left-click in the
    picker, sketch-only persistence, truthful hint.  D removing
    the last tool leaves an empty subset (Undo restores it), a
    full bar refuses another pin in plain words, and a D8-hidden
    tool cannot be pinned until its toggle is back on."""
    global doc
    import ModernDisplayQuickBar as Q
    import ModernDisplayRegistry as R
    from PySide import QtGui

    mw = Gui.getMainWindow()

    def _open_picker(bar):
        add = bar.findChild(QtWidgets.QPushButton,
                            "ModernQuickBarAdd")
        if add is None:
            return None
        QTest.mouseClick(add, QtCore.Qt.LeftButton)
        Gui.updateGui()
        QTest.qWait(500)
        Gui.updateGui()
        return bar.picker_menu()

    def _submenu(menu, title):
        if menu is None:
            return None, None
        for action in menu.actions():
            if action.menu() is not None and action.text() == title:
                return action, action.menu()
        return None, None

    def _open_submenu(menu, title):
        action, submenu = _submenu(menu, title)
        if action is None or submenu is None:
            return None
        rect = menu.actionGeometry(action)
        QTest.mouseMove(menu, rect.center())
        Gui.updateGui()
        QTest.qWait(700)
        Gui.updateGui()
        if not submenu.isVisible():
            menu.setActiveAction(action)
            QTest.keyClick(menu, QtCore.Qt.Key_Right)
            Gui.updateGui()
            QTest.qWait(500)
            Gui.updateGui()
        if not submenu.isVisible():
            action.trigger()
            Gui.updateGui()
            QTest.qWait(500)
            Gui.updateGui()
        return submenu

    def _click_picker(menu, group, command, button):
        submenu = _open_submenu(menu, group)
        if submenu is None or not submenu.isVisible():
            return False
        action = None
        for candidate in submenu.actions():
            if candidate.data() == command:
                action = candidate
        if action is None:
            return False
        rect = submenu.actionGeometry(action)
        QTest.mouseClick(submenu, button, QtCore.Qt.NoModifier,
                         rect.center())
        Gui.updateGui()
        QTest.qWait(400)
        Gui.updateGui()
        return True

    def _picker_commands(menu):
        out = []
        if menu is None:
            return out
        for action in menu.actions():
            if action.menu() is not None:
                out.extend(a.data() for a in action.menu().actions()
                           if a.data())
        return out

    def _right_click_button(button):
        if button is None:
            return False
        QtWidgets.QApplication.sendEvent(
            button,
            QtGui.QContextMenuEvent(
                QtGui.QContextMenuEvent.Mouse, QtCore.QPoint(5, 5)))
        Gui.updateGui()
        QTest.qWait(400)
        Gui.updateGui()
        return True

    def _button(bar, name):
        return bar.findChild(QtWidgets.QPushButton, name)

    # -- setup: fresh doc + sketch, default subsets -------------------
    close_any_dialog()
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    body = doc.addObject("PartDesign::Body", "Body")
    doc.recompute()
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    Gui.updateGui()
    Q.reset_commands("feature")
    Q.reset_commands("sketch")
    Q.clear_undo()
    F.set_quick_bar(True)
    F.set_versions_panel(True)
    F.set_macros_panel(True)
    F.set_form_tools(True)
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()

    # -- A: feature picker pins Pattern --------------------------------
    bar = Q.show_quick_bar(
        mw.mapToGlobal(QtCore.QPoint(500, 300)), mode="feature")
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    add = _button(bar, "ModernQuickBarAdd") if bar else None
    check("g_r4_a_add_button_present",
          bar is not None and bar.isVisible()
          and add is not None and add.isVisible())
    if bar is None:
        skip('g-r4', 'quick bar did not appear')
        return
    check("g_r4_a_feature_hint_truthful",
          "Add…" in bar.status_text()
          and "drag from the strip" not in bar.status_text(),
          "hint=%r" % bar.status_text())
    menu = _open_picker(bar)
    check("g_r4_a_picker_opens",
          menu is not None and menu.isVisible())
    picker = _picker_commands(menu)
    check("g_r4_a_picker_all_registered",
          sorted(picker) == sorted(R.command_names()),
          "picker=%d registered=%d"
          % (len(picker), len(R.command_names())))
    groups = [a.text() for a in menu.actions()
              if a.menu() is not None] if menu is not None else []
    check("g_r4_a_picker_groups",
          groups[:1] == ["Solid"]
          and "Sketch tools" in groups and "Setup" in groups,
          "groups=%s" % (groups,))
    pattern_action = bar.picker_action("Modern_Pattern")
    check("g_r4_a_pattern_unpinned_initially",
          "Modern_Pattern" not in bar.commands_shown()
          and pattern_action is not None
          and not pattern_action.isChecked())
    clicked = _click_picker(
        menu, "Solid", "Modern_Pattern", QtCore.Qt.RightButton)
    check("g_r4_a_pattern_rightclick_pins",
          clicked and "Modern_Pattern" in bar.commands_shown(),
          "shown=%s" % (bar.commands_shown(),))
    check("g_r4_a_pattern_persisted",
          "Modern_Pattern" in Q.commands_for_mode("feature"))
    check("g_r4_a_picker_stays_open",
          menu is not None and menu.isVisible())
    pattern_action = bar.picker_action("Modern_Pattern")
    check("g_r4_a_pattern_checked_in_picker",
          pattern_action is not None and pattern_action.isChecked())

    # -- B: Esc, remove + Undo, Reset + Undo ---------------------------
    QTest.keyClick(mw, QtCore.Qt.Key_Escape)
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    check("g_r4_b_esc_closes_picker_only",
          not Q.quick_bar_picker_visible() and bar.isVisible())
    _right_click_button(bar.button_for("Modern_Pattern"))
    check("g_r4_b_rightclick_removes_pattern",
          "Modern_Pattern" not in bar.commands_shown()
          and "Modern_Pattern" not in Q.commands_for_mode("feature"),
          "shown=%s" % (bar.commands_shown(),))
    undo = _button(bar, "ModernQuickBarUndo")
    check("g_r4_b_undo_visible_after_remove",
          undo is not None and undo.isVisible()
          and "Removed Pattern" in bar.status_text(),
          "status=%r" % bar.status_text())
    if undo is not None:
        QTest.mouseClick(undo, QtCore.Qt.LeftButton)
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
    check("g_r4_b_undo_restores_pattern",
          "Modern_Pattern" in bar.commands_shown()
          and "Modern_Pattern" in Q.commands_for_mode("feature"))
    reset = _button(bar, "ModernQuickBarReset")
    if reset is not None:
        QTest.mouseClick(reset, QtCore.Qt.LeftButton)
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
    check("g_r4_b_reset_restores_defaults",
          bar.commands_shown() == list(Q.DEFAULT_FEATURE_COMMANDS)
          and Q.commands_for_mode("feature")
          == list(Q.DEFAULT_FEATURE_COMMANDS))
    undo = _button(bar, "ModernQuickBarUndo")
    check("g_r4_b_undo_visible_after_reset",
          undo is not None and undo.isVisible()
          and "Reset the feature set" in bar.status_text(),
          "status=%r" % bar.status_text())
    if undo is not None:
        QTest.mouseClick(undo, QtCore.Qt.LeftButton)
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
    check("g_r4_b_undo_reset_restores_custom",
          "Modern_Pattern" in bar.commands_shown()
          and "Modern_Pattern" in Q.commands_for_mode("feature"))

    # -- C: sketch picker pins Ellipse ---------------------------------
    Q.hide_quick_bar()
    Gui.ActiveDocument.getObject(sk.Name).doubleClicked()
    Gui.updateGui()
    time.sleep(0.8)
    Gui.updateGui()
    check("g_r4_c_sketch_mode",
          poll(lambda: Q.current_mode() == "sketch", timeout=5.0),
          "mode=%s" % Q.current_mode())
    bar = Q.show_quick_bar(mw.mapToGlobal(QtCore.QPoint(500, 300)))
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    check("g_r4_c_sketch_hint_truthful",
          bar is not None and Q.quick_bar_mode() == "sketch"
          and "Add…" in bar.status_text()
          and "drag from the strip" not in bar.status_text(),
          "hint=%r" % (bar.status_text() if bar else None,))
    menu = _open_picker(bar)
    check("g_r4_c_sketch_picker_opens",
          menu is not None and menu.isVisible())
    clicked = _click_picker(
        menu, "Sketch tools", "Modern_Ellipse",
        QtCore.Qt.LeftButton)
    check("g_r4_c_ellipse_leftclick_pins",
          clicked and "Modern_Ellipse" in bar.commands_shown(),
          "shown=%s" % (bar.commands_shown(),))
    check("g_r4_c_ellipse_persisted_sketch_only",
          "Modern_Ellipse" in Q.commands_for_mode("sketch")
          and "Modern_Ellipse" not in Q.commands_for_mode("feature")
          and "Modern_Pattern" in Q.commands_for_mode("feature"))
    check("g_r4_c_picker_stays_open",
          menu is not None and menu.isVisible())
    Q.hide_quick_bar()
    close_any_dialog()
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()

    # -- D: empty subset, full bar, D8-hidden tool ---------------------
    Q.set_commands_for_mode("feature", ["Modern_Pattern"])
    Q.clear_undo()
    bar = Q.show_quick_bar(
        mw.mapToGlobal(QtCore.QPoint(500, 300)), mode="feature")
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    _right_click_button(bar.button_for("Modern_Pattern"))
    add = _button(bar, "ModernQuickBarAdd")
    check("g_r4_d_remove_last_leaves_empty",
          bar.commands_shown() == []
          and Q.commands_for_mode("feature") == []
          and add is not None and add.isVisible(),
          "shown=%s persisted=%s"
          % (bar.commands_shown(), Q.commands_for_mode("feature")))
    undo = _button(bar, "ModernQuickBarUndo")
    if undo is not None and undo.isVisible():
        QTest.mouseClick(undo, QtCore.Qt.LeftButton)
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
    check("g_r4_d_undo_restores_last",
          bar.commands_shown() == ["Modern_Pattern"]
          and Q.commands_for_mode("feature") == ["Modern_Pattern"])

    Q.set_commands_for_mode(
        "feature", list(R.command_names()[:Q.MAX_COMMANDS]))
    Q.clear_undo()
    bar = Q.show_quick_bar(
        mw.mapToGlobal(QtCore.QPoint(500, 300)), mode="feature")
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    menu = _open_picker(bar)
    clicked = _click_picker(
        menu, "Sketch", "Modern_CreateSketch",
        QtCore.Qt.LeftButton)
    check("g_r4_d_full_bar_refuses_pin",
          clicked
          and len(Q.commands_for_mode("feature")) == Q.MAX_COMMANDS
          and "Modern_CreateSketch"
          not in Q.commands_for_mode("feature")
          and "full" in bar.status_text(),
          "status=%r" % bar.status_text())
    QTest.keyClick(mw, QtCore.Qt.Key_Escape)
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()

    Q.reset_commands("feature")
    Q.clear_undo()
    F.set_versions_panel(False)
    bar = Q.show_quick_bar(
        mw.mapToGlobal(QtCore.QPoint(500, 300)), mode="feature")
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    menu = _open_picker(bar)
    clicked = _click_picker(
        menu, "History", "Modern_Versions", QtCore.Qt.LeftButton)
    versions_action = bar.picker_action("Modern_Versions")
    check("g_r4_d_d8_hidden_tool_not_pinable",
          clicked and versions_action is not None
          and not versions_action.isEnabled()
          and "Modern_Versions" not in Q.commands_for_mode("feature")
          and "off" in bar.status_text(),
          "status=%r" % bar.status_text())
    QTest.keyClick(mw, QtCore.Qt.Key_Escape)
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    F.set_versions_panel(True)
    menu = _open_picker(bar)
    versions_action = bar.picker_action("Modern_Versions")
    check("g_r4_d_d8_tool_pinable_when_on",
          menu is not None and menu.isVisible()
          and versions_action is not None
          and versions_action.isEnabled())

    Q.hide_quick_bar()
    Q.reset_commands("feature")
    Q.reset_commands("sketch")
    Q.clear_undo()
    F.set_versions_panel(True)
    F.set_quick_bar(True)
    close_any_dialog()
    time.sleep(0.5)


def gate_r5():
    """R-5: sketch palette fits + holds its tools.  A at 1920x1080
    the palette minimum height fits, the window is not forced
    taller than the screen, Finish Sketch is visible without
    scrolling (pinned below the scroll area).  B every in-context
    sketch tool has a palette button: shown subset by default, the
    rest behind More tools.  C right-click pin/unpin persists with
    visible feedback, a pinned tool launches from the palette,
    Reset restores defaults, the empty subset persists."""
    global doc
    import ModernDisplayRegistry as R
    import ModernDisplaySketch as S
    from PySide import QtGui

    mw = Gui.getMainWindow()

    def _right_click(button):
        if button is None:
            return False
        QtWidgets.QApplication.sendEvent(
            button,
            QtGui.QContextMenuEvent(
                QtGui.QContextMenuEvent.Mouse, QtCore.QPoint(5, 5)))
        Gui.updateGui()
        QTest.qWait(400)
        Gui.updateGui()
        return True

    def _tool_btn(pal, name):
        return pal.findChild(QtWidgets.QPushButton,
                             "ModernSketchTool_%s" % name)

    # -- setup: fresh doc + sketch in edit, default shown subset ------
    close_any_dialog()
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    body = doc.addObject("PartDesign::Body", "Body")
    doc.recompute()
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    rect(sk, 0, 0, 10, 10)
    doc.recompute()
    S.reset_sketch_palette_shown_tools()
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.ActiveDocument.setEdit(sk.Name)
    Gui.updateGui()
    time.sleep(1.0)
    Gui.updateGui()
    mw.resize(1920, 1080)
    Gui.updateGui()
    QTest.qWait(500)
    Gui.updateGui()
    pal = S.sketch_palette()
    if pal is not None:
        pal.tools_more_btn.setChecked(False)
        pal._refresh_tool_buttons()
        pal.scroll_area.verticalScrollBar().setValue(0)
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
    check("g_r5_a_palette_present",
          pal is not None and pal.isVisible())
    if pal is None:
        skip('g-r5', 'sketch palette did not appear')
        return
    check("g_r5_a_palette_min_height_fits",
          pal.minimumSizeHint().height() <= 400,
          "min_h=%d" % pal.minimumSizeHint().height())
    check("g_r5_a_window_fits_1080",
          mw.height() <= 1080 and mw.minimumSizeHint().height() <= 1080,
          "mw_h=%d min_h=%d" % (mw.height(),
                                mw.minimumSizeHint().height()))
    fin_pos = pal.finish_btn.mapTo(mw, QtCore.QPoint(0, 0))
    check("g_r5_a_finish_visible_without_scrolling",
          pal.finish_btn.isVisible()
          and fin_pos.y() + pal.finish_btn.height() <= mw.height()
          and pal.scroll_area.verticalScrollBar().value() == 0
          and not pal.scroll_area.isAncestorOf(pal.finish_btn),
          "finish_bottom=%d mw_h=%d"
          % (fin_pos.y() + pal.finish_btn.height(), mw.height()))
    check("g_r5_a_scroll_area_present",
          pal.scroll_area.verticalScrollBar().maximum() > 0,
          "scroll_max=%d"
          % pal.scroll_area.verticalScrollBar().maximum())

    # -- B: every tool has a button; shown subset + overflow ----------
    tools = [name for _label, name, _icon in R.sketch_palette_tools()]
    check("g_r5_b_registry_tools_27",
          len(tools) == 27 and len(set(tools)) == 27
          and R.coverage_errors() == [],
          "tools=%d coverage=%r" % (len(tools), R.coverage_errors()))
    buttons = dict((name, _tool_btn(pal, name)) for name in tools)
    check("g_r5_b_all_tool_buttons_present",
          all(btn is not None for btn in buttons.values()),
          "missing=%r" % [n for n, b in buttons.items() if b is None])
    defaults = list(R.sketch_palette_default_shown())
    visible = [name for name in tools
               if buttons[name] is not None
               and buttons[name].isVisible()]
    check("g_r5_b_shown_subset_defaults",
          sorted(visible) == sorted(defaults)
          and list(S.sketch_palette_shown_tools()) == defaults,
          "visible=%r defaults=%r" % (visible, defaults))
    check("g_r5_b_more_count_truthful",
          pal.tools_more_btn.text() == "More tools (%d)"
          % (len(tools) - len(defaults)),
          "more=%r" % pal.tools_more_btn.text())
    QTest.mouseClick(pal.tools_more_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(400)
    Gui.updateGui()
    visible = [name for name in tools
               if buttons[name] is not None
               and buttons[name].isVisible()]
    check("g_r5_b_more_reveals_all",
          sorted(visible) == sorted(tools)
          and pal.tools_more_btn.text() == "Fewer tools",
          "visible=%d of %d" % (len(visible), len(tools)))

    # -- C: pin / launch / unpin / reset / empty ----------------------
    ellipse = buttons["Modern_Ellipse"]
    pal.scroll_area.ensureWidgetVisible(ellipse)
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    _right_click(ellipse)
    check("g_r5_c_rightclick_pins_ellipse",
          "Modern_Ellipse" in S.sketch_palette_shown_tools()
          and ellipse.isVisible())
    grp = App.ParamGet(S.S8B_PARAM_GROUP)
    check("g_r5_c_pin_persisted",
          "Modern_Ellipse" in grp.GetString(
              S._SKETCH_PALETTE_TOOLS_PARAM, ""))
    check("g_r5_c_pin_feedback_visible",
          "Pinned Ellipse" in pal.tools_status.text(),
          "status=%r" % pal.tools_status.text())
    pal.scroll_area.verticalScrollBar().setValue(0)
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    QTest.mouseClick(ellipse, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    Gui.updateGui()
    check("g_r5_c_ellipse_tool_launches",
          pal.options_group.isVisible()
          and "Ellipse" in pal.options_group.title(),
          "options=%r visible=%r"
          % (pal.options_group.title(), pal.options_group.isVisible()))
    QTest.keyClick(mw, QtCore.Qt.Key_Escape)
    Gui.updateGui()
    QTest.qWait(400)
    Gui.updateGui()
    pal.scroll_area.verticalScrollBar().setValue(0)
    Gui.updateGui()
    _right_click(ellipse)
    check("g_r5_c_rightclick_unpins_ellipse",
          "Modern_Ellipse" not in S.sketch_palette_shown_tools()
          and "Unpinned Ellipse" in pal.tools_status.text(),
          "status=%r" % pal.tools_status.text())
    pal.scroll_area.ensureWidgetVisible(ellipse)
    Gui.updateGui()
    _right_click(ellipse)
    pal.scroll_area.verticalScrollBar().setValue(0)
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    QTest.mouseClick(pal.tools_reset_btn, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(400)
    Gui.updateGui()
    check("g_r5_c_reset_restores_defaults",
          list(S.sketch_palette_shown_tools()) == defaults
          and "reset" in pal.tools_status.text(),
          "shown=%r status=%r"
          % (S.sketch_palette_shown_tools(), pal.tools_status.text()))
    S.set_sketch_palette_shown_tools(())
    pal._refresh_tool_buttons()
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    check("g_r5_c_empty_subset_persists",
          S.sketch_palette_shown_tools() == ()
          and grp.GetString(S._SKETCH_PALETTE_TOOLS_PARAM, "") == "-"
          and pal.tools_empty_label.isVisible())
    S.reset_sketch_palette_shown_tools()
    pal.tools_more_btn.setChecked(False)
    pal._refresh_tool_buttons()
    Gui.updateGui()
    time.sleep(0.5)


def gate_r6():
    """R-6: panel lifecycle hardening. A all 13 panels, external
    close with a simulated timeline-poll inner commit (the abort
    is then a no-op — the C-B1 leak): feature reaped, Tip
    restored, no new objects, UndoCount = base+2 (poll commit +
    reap remove; Pattern/Mirror allow +3 when a real poll
    tick also landed — post-Tip features are poll-corrected
    while open, so their exact count is timing-dependent).
    Close method rotates closeDialog / Esc /
    Cancel. B all 13, plain external close: UndoCount = base.
    C injected construction failure + D injected showDialog
    failure leave no transaction/feature and do not brick the
    next command. E commit failure: accept refuses, dialog
    stays open, transaction state consistent, retry succeeds.
    F geometric check failure fails closed (Shell). G teardown
    steps throwing still reap + clear the global. H stale
    _active_panel ground truth. I edit-panel external close
    keeps the feature, restores the value. J Fillet extra-set
    features reap with the panel."""
    global doc

    def _fixture():
        close_any_dialog()
        for name in list(App.listDocuments()):
            App.closeDocument(name)
        Gui.updateGui()
        Gui.runCommand("Std_New")
        Gui.updateGui()
        time.sleep(0.5)
        d = App.ActiveDocument
        body = d.addObject("PartDesign::Body", "Body")
        d.recompute()
        sk = body.newObject("Sketcher::SketchObject", "Sketch")
        _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
        rect(sk, 0, 0, 10, 10)
        d.recompute()
        pad = d.addObject("PartDesign::Pad", "Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Length = 5.0
        d.recompute()
        Gui.activateWorkbench("ModernDisplayWorkbench")
        Gui.updateGui()
        time.sleep(0.3)
        return d, body, sk, pad

    def _close_panel(panel, method):
        if method == "esc":
            QTest.keyClick(panel.form, QtCore.Qt.Key_Escape)
        elif method == "cancel":
            mw = Gui.getMainWindow()
            for b in mw.findChildren(QtWidgets.QPushButton):
                if (b.isVisible()
                        and b.text().replace("&", "") == "Cancel"):
                    QTest.mouseClick(b, QtCore.Qt.LeftButton)
                    break
        else:
            Gui.Control.closeDialog()
        Gui.updateGui()
        poll(lambda: Gui.Control.activeTaskDialog() is None,
             timeout=5.0)
        Gui.updateGui()
        time.sleep(0.3)
        Gui.updateGui()

    import ModernDisplayTimeline as _Timeline

    def _open(cmd, body):
        Gui.runCommand(cmd)
        Gui.updateGui()
        poll(lambda: G._active_panel is not None, timeout=5.0)
        # Seed the timeline poll snapshot at once: Pattern /
        # Mirror features are post-Tip, so an unseeded poll tick
        # rolls the Tip forward in its own transaction while the
        # panel is open (the real C-B1 mechanism, modelled
        # explicitly by the sim below) and makes UndoCount
        # timing-dependent. Seeding isolates the lifecycle
        # assertion from poll timing.
        try:
            _Timeline.seed_poll_snapshot(body)
        except Exception:
            pass
        Gui.updateGui()
        time.sleep(0.4)
        Gui.updateGui()
        return G._active_panel

    commands = [
        "Modern_Extrude", "Modern_Revolve", "Modern_Pocket",
        "Modern_Hole", "Modern_Fillet", "Modern_Chamfer",
        "Modern_Shell", "Modern_Pattern", "Modern_Mirror",
        "Modern_Loft", "Modern_Sweep", "Modern_OffsetPlane",
        "Modern_SplitBody"]
    methods = ["close", "esc", "cancel"]

    # -- A: poll-commit sim + external close, all 13 -------------------
    for i, cmd in enumerate(commands):
        doc, body, sk, pad = _fixture()
        base_undo = doc.UndoCount
        objs0 = set(o.Name for o in doc.Objects)
        panel = _open(cmd, body)
        feat_name = panel.feature.Name if panel is not None else None
        if panel is not None:
            # Simulate the timeline poll: an inner open+commit
            # makes the panel transaction's abort a no-op.
            doc.openTransaction("poll sim")
            doc.commitTransaction()
            _close_panel(panel, methods[i % 3])
        check("g_r6_a_%s_reaped" % cmd.lower(),
              panel is not None
              and doc.getObject(feat_name) is None
              and body.Tip is not None and body.Tip.Name == "Pad"
              and (base_undo + 2 <= doc.UndoCount <= base_undo + 3
                   if cmd in ("Modern_Pattern", "Modern_Mirror")
                   else doc.UndoCount == base_undo + 2)
              and set(o.Name for o in doc.Objects) == objs0
              and G._active_panel is None
              and Gui.Control.activeTaskDialog() is None,
              "feat=%s exists=%s tip=%s undo=%s base=%s new=%r"
              % (feat_name,
                 doc.getObject(feat_name) is not None
                 if feat_name else None,
                 body.Tip.Name if body.Tip else None,
                 doc.UndoCount, base_undo,
                 sorted(set(o.Name for o in doc.Objects) - objs0)))

    # -- B: plain external close, all 13 --------------------------------
    for cmd in commands:
        doc, body, sk, pad = _fixture()
        base_undo = doc.UndoCount
        objs0 = set(o.Name for o in doc.Objects)
        panel = _open(cmd, body)
        feat_name = panel.feature.Name if panel is not None else None
        if panel is not None:
            _close_panel(panel, "close")
        check("g_r6_b_%s_clean_close" % cmd.lower(),
              panel is not None
              and doc.getObject(feat_name) is None
              and body.Tip is not None and body.Tip.Name == "Pad"
              and (base_undo <= doc.UndoCount <= base_undo + 3
                   if cmd in ("Modern_Pattern", "Modern_Mirror")
                   else doc.UndoCount == base_undo)
              and set(o.Name for o in doc.Objects) == objs0
              and G._active_panel is None
              and Gui.Control.activeTaskDialog() is None,
              "feat=%s tip=%s undo=%s base=%s"
              % (feat_name, body.Tip.Name if body.Tip else None,
                 doc.UndoCount, base_undo))

    # -- C: injected construction failure --------------------------------
    doc, body, sk, pad = _fixture()
    base_undo = doc.UndoCount
    objs0 = set(o.Name for o in doc.Objects)

    class _BoomPanel(G.GuidedExtrudePanel):
        def __init__(self, d, b, f):
            super().__init__(d, b, f)
            raise RuntimeError("injected construction failure")

    _orig_cls = G.GuidedExtrudePanel
    G.GuidedExtrudePanel = _BoomPanel
    try:
        Gui.runCommand("Modern_Extrude")
    except Exception as exc:
        log("g_r6_c runCommand raised: %r" % (exc,))
    finally:
        G.GuidedExtrudePanel = _orig_cls
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    check("g_r6_c_construction_failure_clean",
          set(o.Name for o in doc.Objects) == objs0
          and body.Tip.Name == "Pad"
          and doc.UndoCount == base_undo
          and G._active_panel is None
          and Gui.Control.activeTaskDialog() is None
          and not G.guided_panel_open(),
          "objs=%r undo=%s base=%s"
          % (sorted(set(o.Name for o in doc.Objects) - objs0),
             doc.UndoCount, base_undo))
    # The next command is not bricked by the failure.
    Gui.runCommand("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    check("g_r6_c_next_command_opens",
          panel is not None and G.guided_panel_open())
    if panel is not None:
        _close_panel(panel, "close")

    # -- D: injected showDialog failure ----------------------------------
    doc, body, sk, pad = _fixture()
    base_undo = doc.UndoCount
    doc.openTransaction("Modern Pattern")
    lp = doc.addObject("PartDesign::LinearPattern", "LinearPattern")
    body.addObject(lp)
    try:
        _Timeline.seed_poll_snapshot(body)
    except Exception:
        pass

    def _boom_show(panel):
        raise RuntimeError("injected show failure")

    launched = G._launch_panel(
        "Modern_Pattern", G.GuidedPatternPanel, doc, body, lp,
        show_dialog=_boom_show)
    Gui.updateGui()
    time.sleep(0.3)
    Gui.updateGui()
    check("g_r6_d_show_failure_clean",
          launched is None
          and doc.getObject("LinearPattern") is None
          and body.Tip.Name == "Pad"
          and doc.UndoCount == base_undo
          and G._active_panel is None
          and Gui.Control.activeTaskDialog() is None,
          "undo=%s base=%s" % (doc.UndoCount, base_undo))

    # -- E: commit failure honesty ---------------------------------------
    doc, body, sk, pad = _fixture()
    Gui.runCommand("Modern_Extrude")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    if panel is not None:
        panel.sketch = sk
        panel._subs = []
        panel._sync_feature()
        doc.recompute()
        Gui.updateGui()

        def _boom_commit():
            raise RuntimeError("injected commit failure")

        panel._commit_transaction = _boom_commit
        ret = panel.accept()
        check("g_r6_e_commit_failure_refuses",
              ret is False
              and panel._txn_open
              and not panel._accepted
              and not panel._closed
              and Gui.Control.activeTaskDialog() is not None
              and "Commit failed" in panel.status_label.text(),
              "ret=%r txn=%r status=%r"
              % (ret, panel._txn_open, panel.status_label.text()))
        del panel._commit_transaction
        ret2 = panel.accept()
        check("g_r6_e_commit_retry_succeeds",
              ret2 is True and panel._accepted
              and doc.getObject(panel.feature.Name) is not None)
        close_any_dialog()
    else:
        skip("g-r6-e", "Extrude panel did not open")

    # -- F: geometric check fails closed (Shell) --------------------------
    doc, body, sk, pad = _fixture()
    Gui.runCommand("Modern_Shell")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    if panel is not None:
        panel._faces = ["Face1"]
        panel.thickness_spin.setValue(1.0)

        def _boom_volume():
            raise RuntimeError("injected verify failure")

        panel._removed_volume = _boom_volume
        ret = panel.accept()
        check("g_r6_f_verify_failure_fails_closed",
              ret is False
              and not panel._accepted
              and Gui.Control.activeTaskDialog() is not None
              and "Could not verify" in panel.status_label.text(),
              "ret=%r status=%r"
              % (ret, panel.status_label.text()))
        _close_panel(panel, "close")
    else:
        skip("g-r6-f", "Shell panel did not open")

    # -- G: teardown steps throwing still reap -----------------------------
    doc, body, sk, pad = _fixture()
    base_undo = doc.UndoCount
    Gui.runCommand("Modern_Pattern")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    if panel is not None:
        feat_name = panel.feature.Name
        doc.openTransaction("poll sim")
        doc.commitTransaction()

        def _boom_step():
            raise RuntimeError("injected teardown failure")

        panel._hide_incanvas_input = _boom_step
        panel._remove_gap_markers = _boom_step
        panel._restore_sketch_visibility_snapshot = _boom_step
        _close_panel(panel, "close")
        check("g_r6_g_teardown_exception_safe",
              doc.getObject(feat_name) is None
              and body.Tip.Name == "Pad"
              and G._active_panel is None
              and Gui.Control.activeTaskDialog() is None)
    else:
        skip("g-r6-g", "Pattern panel did not open")

    # -- H: stale _active_panel ground truth --------------------------------
    close_any_dialog()

    class _StalePanel(object):
        _closed = False

    G._active_panel = _StalePanel()
    try:
        stale_open = G.guided_panel_open()
        stale_guard = F._delete_guard_panel_active()
    finally:
        G._active_panel = None
    check("g_r6_h_stale_panel_not_open",
          stale_open is False and stale_guard is False,
          "open=%r guard=%r" % (stale_open, stale_guard))

    # -- I: edit-panel external close keeps + restores the feature ---------
    doc, body, sk, pad = _fixture()
    base_undo = doc.UndoCount
    opened = G.open_guided_edit(pad)
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    if opened and panel is not None:
        panel.length_spin.setValue(8.0)
        panel._sync_feature()
        doc.recompute()
        Gui.updateGui()
        _close_panel(panel, "close")
        check("g_r6_i_edit_close_restores",
              doc.getObject("Pad") is not None
              and abs(pad.Shape.Volume - 500.0) < 1e-6
              and body.Tip.Name == "Pad"
              and doc.UndoCount == base_undo
              and G._active_panel is None,
              "vol=%s undo=%s base=%s"
              % (pad.Shape.Volume, doc.UndoCount, base_undo))
    else:
        skip("g-r6-i", "guided edit did not open")

    # -- J: Fillet extra-set features reap with the panel -------------------
    doc, body, sk, pad = _fixture()
    Gui.runCommand("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    if panel is not None:
        extra = panel._extra_feature(1)
        extra_name = extra.Name if extra is not None else None
        feat_name = panel.feature.Name
        doc.openTransaction("poll sim")
        doc.commitTransaction()
        _close_panel(panel, "close")
        check("g_r6_j_fillet_extras_reaped",
              extra_name is not None
              and doc.getObject(feat_name) is None
              and doc.getObject(extra_name) is None
              and body.Tip.Name == "Pad"
              and G._active_panel is None,
              "feat=%s extra=%s tip=%s"
              % (feat_name, extra_name,
                 body.Tip.Name if body.Tip else None))
    else:
        skip("g-r6-j", "Fillet panel did not open")


def gate_r7():
    """R-7: rollback-set safety (closes C-B2/C-B3). A direct
    doc.removeObject of a post-Tip feature in the set: live set +
    persisted names scrubbed by C++, read/recompute/save safe (the
    F11 micro-test, in the GUI binary). B Std_Delete with the
    DeleteGuard toggle OFF and a stock workbench active: the safety
    scrub still runs (ungated), no dialog. C drag-flip delete path
    + fail-closed flip (injected scrub failure keeps the feature).
    D Fillet extra-feature delete path + fail-closed prune. E
    Pattern mode switch (the F11 section-E repro): set holds the
    LinearPattern, switch to Circular, no dangling entry, recompute
    safe. F close/reopen heal: same persisted Uid, new live
    identity, cache misses, Tip-forward reconcile heals (the
    Versions-restore path is the same close+open mechanism).
    G fail-closed mode switch (injected scrub failure keeps the
    old feature). H undo of a delete + reconcile re-adds. I
    external write invalidates the cache, reconcile heals."""
    global doc
    import ModernDisplayTimeline as _Timeline

    def _fixture():
        close_any_dialog()
        for name in list(App.listDocuments()):
            App.closeDocument(name)
        Gui.updateGui()
        Gui.runCommand("Std_New")
        Gui.updateGui()
        time.sleep(0.5)
        d = App.ActiveDocument
        body = d.addObject("PartDesign::Body", "Body")
        d.recompute()
        sk = body.newObject("Sketcher::SketchObject", "Sketch")
        _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
        rect(sk, 0, 0, 10, 10)
        d.recompute()
        pad = d.addObject("PartDesign::Pad", "Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Length = 5.0
        d.recompute()
        sk2 = body.newObject("Sketcher::SketchObject", "Sketch2")
        _attach_sketch(sk2, _origin_plane(body, "XY_Plane"))
        rect(sk2, 2, 2, 6, 6)
        d.recompute()
        pad2 = d.addObject("PartDesign::Pad", "Pad2")
        body.addObject(pad2)
        pad2.Profile = sk2
        pad2.BaseFeature = pad
        pad2.Length = 3.0
        d.recompute()
        body.Tip = pad
        d.recompute()
        Gui.activateWorkbench("ModernDisplayWorkbench")
        Gui.updateGui()
        time.sleep(0.3)
        try:
            _Timeline.seed_poll_snapshot(body)
        except Exception:
            pass
        _Timeline.reconcile_rollback_excluded(d)
        return d, body, pad, pad2

    def _live_names(d):
        return sorted(o.Name for o in list(d.RollbackExcluded)
                      if o is not None)

    # -- A: direct removeObject (stock/scripted delete) -------------
    doc, body, pad, pad2 = _fixture()
    check("g_r7_a_setup_set_has_post_tip",
          _live_names(doc) == ["Pad2"]
          and body.Tip.Name == "Pad",
          "set=%r tip=%s" % (_live_names(doc), body.Tip.Name))
    doc.removeObject("Pad2")
    Gui.updateGui()
    check("g_r7_a_direct_delete_scrubs_live_set",
          doc.getObject("Pad2") is None and _live_names(doc) == []
          and list(doc.RollbackExcludedNames) == [],
          "set=%r names=%r" % (_live_names(doc),
                               list(doc.RollbackExcludedNames)))
    doc.recompute()
    doc.saveAs("/tmp/r7_gate_a.FCStd")
    check("g_r7_a_recompute_save_safe",
          _live_names(doc) == []
          and list(doc.RollbackExcludedNames) == []
          and _Timeline.rollback_excluded_names(doc) == [])

    # -- B: Std_Delete, guard OFF + stock workbench: scrub ungated --
    doc, body, pad, pad2 = _fixture()
    scrub_calls = []
    # R-18 slice 2: the scrub lives in ModernDisplayDeleteGuard
    # now (Cmd re-exports it), so the counting patch goes on
    # the defining module -- patching the Cmd shim name would
    # not reach the observer's call.
    import ModernDisplayDeleteGuard as _DG
    _orig_scrub = _DG._scrub_deleted_from_rollback

    def _counting_scrub(d, names):
        scrub_calls.append(sorted(names))
        return _orig_scrub(d, names)

    _DG._scrub_deleted_from_rollback = _counting_scrub
    try:
        F.set_delete_guard(False)
        Gui.activateWorkbench("PartDesignWorkbench")
        Gui.updateGui()
        time.sleep(0.5)
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(pad2)
        Gui.runCommand("Std_Delete")
        Gui.updateGui()
        time.sleep(1.0)
        Gui.updateGui()
    finally:
        _DG._scrub_deleted_from_rollback = _orig_scrub
        F.set_delete_guard(True)
        Gui.activateWorkbench("ModernDisplayWorkbench")
        Gui.updateGui()
        time.sleep(0.3)
    check("g_r7_b_stock_delete_scrub_ungated",
          doc.getObject("Pad2") is None
          and _live_names(doc) == []
          and any("Pad2" in c for c in scrub_calls),
          "set=%r scrub_calls=%r" % (_live_names(doc), scrub_calls))
    check("g_r7_b_no_dialog_guard_off_stock",
          find_delete_warning_dialog() is None)
    doc.recompute()
    check("g_r7_b_recompute_safe", _live_names(doc) == [])

    # -- C: drag-flip path + fail-closed flip ------------------------
    doc, body, pad, pad2 = _fixture()
    flipped = G._flip_drag_feature(doc, body, pad2, "Pocket", 2.0)
    Gui.updateGui()
    check("g_r7_c_drag_flip_scrubs",
          flipped is not None
          and flipped.TypeId == "PartDesign::Pocket"
          and "Pad2" not in _live_names(doc),
          "flipped=%r set=%r" % (flipped, _live_names(doc)))
    doc.recompute()
    check("g_r7_c_recompute_safe", True)
    # Fail-closed: injected scrub failure aborts the flip.
    doc, body, pad, pad2 = _fixture()
    _orig_remove = _Timeline.remove_from_rollback_excluded

    def _boom_scrub(d, feature):
        raise RuntimeError("injected scrub failure")

    _Timeline.remove_from_rollback_excluded = _boom_scrub
    try:
        flipped = G._flip_drag_feature(doc, body, pad2, "Pocket", 2.0)
    finally:
        _Timeline.remove_from_rollback_excluded = _orig_remove
    check("g_r7_c_flip_fail_closed",
          flipped is None
          and doc.getObject("Pad2") is not None
          and doc.getObject("Pad2").TypeId == "PartDesign::Pad",
          "flipped=%r" % (flipped,))

    # -- D: Fillet extra-feature path + fail-closed ------------------
    doc, body, pad, pad2 = _fixture()
    body.Tip = pad2
    doc.recompute()
    _Timeline.reconcile_rollback_excluded(doc)
    Gui.runCommand("Modern_Fillet")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    extra = panel._extra_feature(1) if panel is not None else None
    extra_name = extra.Name if extra is not None else None
    if extra is not None:
        doc.RollbackExcluded = [extra]
        _Timeline._rollback_cache_store(doc, [extra_name])
        panel._remove_extra_features()
        Gui.updateGui()
    check("g_r7_d_extra_fillet_scrubs",
          panel is not None and extra_name is not None
          and doc.getObject(extra_name) is None
          and extra_name not in _live_names(doc),
          "extra=%s set=%r" % (extra_name, _live_names(doc)))
    extra2 = panel._extra_feature(1) if panel is not None else None
    extra2_name = extra2.Name if extra2 is not None else None
    if extra2 is not None:
        _Timeline.remove_from_rollback_excluded = _boom_scrub
        try:
            panel._remove_extra_features()
        finally:
            _Timeline.remove_from_rollback_excluded = _orig_remove
    check("g_r7_d_extra_fillet_fail_closed",
          extra2_name is not None
          and doc.getObject(extra2_name) is not None
          and len(panel._extra_features) >= 1,
          "extra2=%s tracked=%r"
          % (extra2_name,
             [o.Name for o in panel._extra_features]
             if panel is not None else None))
    close_any_dialog()
    Gui.updateGui()
    time.sleep(0.3)

    # -- E: Pattern mode switch (F11 section-E repro) ----------------
    doc, body, pad, pad2 = _fixture()
    body.Tip = pad2
    doc.recompute()
    Gui.runCommand("Modern_Pattern")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    # F11 section-E state: the Tip stayed behind the panel feature
    # (poll seed race), so the feature is post-Tip and in the set.
    body.Tip = pad2
    doc.recompute()
    try:
        _Timeline.seed_poll_snapshot(body)
    except Exception:
        pass
    _Timeline.reconcile_rollback_excluded(doc)
    lin_name = panel.feature.Name if panel is not None else None
    check("g_r7_e_setup_set_has_linear",
          panel is not None and lin_name in _live_names(doc),
          "lin=%s set=%r" % (lin_name, _live_names(doc)))
    if panel is not None:
        _f11_combo_set(panel.mode_combo, "Circular")
        Gui.updateGui()
        time.sleep(0.5)
        Gui.updateGui()
    check("g_r7_e_mode_switch_no_dangling",
          panel is not None
          and panel._mode == "circ"
          and doc.getObject(lin_name) is None
          and lin_name not in _live_names(doc),
          "mode=%s set=%r"
          % (getattr(panel, "_mode", None), _live_names(doc)))
    doc.recompute()
    time.sleep(1.2)
    Gui.updateGui()
    check("g_r7_e_recompute_poll_safe",
          lin_name not in _live_names(doc)
          and _Timeline.rollback_excluded_names(doc)
          == _live_names(doc))
    close_any_dialog()
    Gui.updateGui()
    time.sleep(0.3)
    check("g_r7_e_close_reaps_clean",
          G._active_panel is None
          and Gui.Control.activeTaskDialog() is None
          and all(doc.getObject(n) is not None
                  for n in _live_names(doc)),
          "set=%r" % (_live_names(doc),))

    # -- F: close/reopen heal (same Uid, new identity) ---------------
    doc, body, pad, pad2 = _fixture()
    doc.saveAs("/tmp/r7_gate_f.FCStd")
    uid = doc.Uid
    App.closeDocument(doc.Name)
    Gui.updateGui()
    doc = App.openDocument("/tmp/r7_gate_f.FCStd")
    Gui.updateGui()
    time.sleep(0.3)
    # Cache is either absent (identity miss) or already re-derived
    # from the live set by a poll tick — never the stale pre-close
    # entry suppressing the heal (the C-B3 defect).
    check("g_r7_f_reopen_same_uid_no_stale_cache",
          doc.Uid == uid
          and _Timeline._rollback_cache_names(doc) in (None, ["Pad2"])
          and _live_names(doc) == ["Pad2"],
          "uid_same=%s cache=%r set=%r"
          % (doc.Uid == uid,
             _Timeline._rollback_cache_names(doc), _live_names(doc)))
    body = doc.getObject("Body")
    try:
        _Timeline.seed_poll_snapshot(body)
    except Exception:
        pass
    body.Tip = doc.getObject("Pad2")
    _Timeline.reconcile_rollback_excluded(doc)
    check("g_r7_f_reopen_heal_not_suppressed",
          _live_names(doc) == []
          and _Timeline.rollback_excluded_names(doc) == [],
          "set=%r" % (_live_names(doc),))

    # -- G: fail-closed mode switch ----------------------------------
    doc, body, pad, pad2 = _fixture()
    body.Tip = pad2
    doc.recompute()
    Gui.runCommand("Modern_Pattern")
    Gui.updateGui()
    time.sleep(0.5)
    Gui.updateGui()
    panel = G._active_panel
    lin_name = panel.feature.Name if panel is not None else None
    if panel is not None:
        _Timeline.remove_from_rollback_excluded = _boom_scrub
        try:
            panel._replace_feature("circ")
        finally:
            _Timeline.remove_from_rollback_excluded = _orig_remove
        Gui.updateGui()
    check("g_r7_g_replace_fail_closed",
          panel is not None
          and doc.getObject(lin_name) is not None
          and panel.feature is not None
          and panel.feature.Name == lin_name,
          "lin=%s feature=%s"
          % (lin_name,
             panel.feature.Name if panel is not None
             and panel.feature is not None else None))
    close_any_dialog()
    Gui.updateGui()
    time.sleep(0.3)

    # -- H: undo delete + reconcile re-adds --------------------------
    doc, body, pad, pad2 = _fixture()
    doc.openTransaction("Delete")
    doc.removeObject("Pad2")
    doc.commitTransaction()
    Gui.updateGui()
    check("g_r7_h_delete_scrubs",
          doc.getObject("Pad2") is None and _live_names(doc) == [])
    doc.undo()
    Gui.updateGui()
    try:
        _Timeline.seed_poll_snapshot(body)
    except Exception:
        pass
    _Timeline.reconcile_rollback_excluded(doc)
    check("g_r7_h_undo_reconcile_readds",
          doc.getObject("Pad2") is not None
          and _live_names(doc) == ["Pad2"],
          "set=%r" % (_live_names(doc),))

    # -- I: external write invalidates cache -------------------------
    doc.RollbackExcluded = []
    check("g_r7_i_external_write_invalidates",
          _Timeline._rollback_cache_names(doc) is None
          and _Timeline.rollback_excluded_names(doc) == [])
    _Timeline.reconcile_rollback_excluded(doc)
    check("g_r7_i_reconcile_heals",
          _live_names(doc) == ["Pad2"],
          "set=%r" % (_live_names(doc),))



def gate_r8():
    """R-8: Versions restore honesty + bounded history scan (closes
    C-B5, C-S4 Versions half). A dirty doc refused, file untouched.
    B guided panel open refused, file untouched. C close silently
    not happening (the stale-document vector) refused BEFORE
    checkout, file untouched, doc still open. D close raising
    refused the same way. E happy restore v1 provably reopened at
    Pad 5 / 9680, restore back to v2 allowed. F long history (130
    commits, dirty file): rows capped at the newest 100, semantic
    match scan bounded (<=100 git show), second poll cached (no
    log/show at all)."""
    global doc
    import hashlib
    import shutil
    import subprocess
    import tempfile
    import zipfile
    import ModernDisplayVersions as V

    def _git(args, cwd):
        proc = subprocess.run(args, cwd=cwd, capture_output=True,
                              text=True)
        if proc.returncode != 0:
            raise RuntimeError("git %s failed: %s"
                               % (args, proc.stderr.strip()[:200]))
        return proc.stdout.strip()

    def _md5(path):
        with open(path, "rb") as fh:
            return hashlib.md5(fh.read()).hexdigest()

    def _fixture(repo):
        close_any_dialog()
        for name in list(App.listDocuments()):
            App.closeDocument(name)
        Gui.updateGui()
        Gui.runCommand("Std_New")
        Gui.updateGui()
        time.sleep(0.5)
        d = App.ActiveDocument
        body = d.addObject("PartDesign::Body", "Body")
        d.recompute()
        sk = body.newObject("Sketcher::SketchObject", "Sketch")
        _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
        rect(sk, 0, 0, 44, 44)
        d.recompute()
        pad = d.addObject("PartDesign::Pad", "Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Length = 5.0
        d.recompute()
        path = _os.path.join(repo, "model.FCStd")
        d.saveAs(path)
        _git(["git", "add", "model.FCStd"], repo)
        _git(["git", "commit", "-qm", "v1 pad 5"], repo)
        v1 = _git(["git", "rev-parse", "HEAD"], repo)
        pad.Length = 8.0
        d.recompute()
        d.save()
        _git(["git", "add", "model.FCStd"], repo)
        _git(["git", "commit", "-qm", "v2 pad 8"], repo)
        v2 = _git(["git", "rev-parse", "HEAD"], repo)
        Gui.activateWorkbench("ModernDisplayWorkbench")
        Gui.updateGui()
        time.sleep(0.3)
        return d, body, pad, path, v1, v2

    repo = tempfile.mkdtemp(prefix="r8-gate-")
    long_repo = tempfile.mkdtemp(prefix="r8-gate-long-")
    try:
        for r in (repo, long_repo):
            _git(["git", "init", "-q"], r)
            _git(["git", "config", "user.email",
                  "r8-gate@example.local"], r)
            _git(["git", "config", "user.name", "R8 Gate"], r)
        doc, body, pad, path, v1, v2 = _fixture(repo)
        md5_v2 = _md5(path)

        # -- A: dirty doc refused, file untouched -------------------
        pad.Length = 9.0
        doc.recompute()
        new_doc, msg = V.restore_version(doc, v1)
        check("g_r8_a_dirty_refused",
              new_doc is None and "Unsaved changes" in msg
              and doc.Name in App.listDocuments()
              and abs(float(pad.Length) - 9.0) < 1e-9,
              "msg=%r" % msg)
        check("g_r8_a_dirty_file_untouched", _md5(path) == md5_v2)
        pad.Length = 8.0
        doc.recompute()
        doc.save()
        _git(["git", "checkout", "--", "model.FCStd"], repo)

        # -- B: guided panel open refused, file untouched -----------
        Gui.runCommand("Modern_Extrude")
        Gui.updateGui()
        opened = poll(lambda: G.guided_panel_open(), timeout=5.0)
        new_doc, msg = V.restore_version(doc, v1)
        check("g_r8_b_panel_open_refused",
              opened and new_doc is None and "panel" in msg.lower()
              and doc.Name in App.listDocuments(),
              "opened=%s msg=%r" % (opened, msg))
        check("g_r8_b_panel_file_untouched", _md5(path) == md5_v2)
        close_any_dialog()
        Gui.updateGui()
        poll(lambda: Gui.Control.activeTaskDialog() is None,
             timeout=5.0)
        Gui.updateGui()
        time.sleep(0.3)

        # -- C: close silently not happening refused pre-checkout ---
        real_close = App.closeDocument
        App.closeDocument = lambda name: None
        try:
            new_doc, msg = V.restore_version(doc, v1)
        finally:
            App.closeDocument = real_close
        check("g_r8_c_close_noop_refused",
              new_doc is None and "would not close" in msg
              and doc.Name in App.listDocuments()
              and abs(float(pad.Length) - 8.0) < 1e-9,
              "msg=%r" % msg)
        check("g_r8_c_close_noop_file_untouched",
              _md5(path) == md5_v2)

        # -- D: close raising refused pre-checkout ------------------
        def _boom_close(name):
            raise RuntimeError("injected close failure")
        App.closeDocument = _boom_close
        try:
            new_doc, msg = V.restore_version(doc, v1)
        finally:
            App.closeDocument = real_close
        check("g_r8_d_close_raises_refused",
              new_doc is None and "would not close" in msg
              and doc.Name in App.listDocuments(),
              "msg=%r" % msg)
        check("g_r8_d_close_raises_file_untouched",
              _md5(path) == md5_v2)

        # -- E: happy restore, provably the restored version --------
        new_doc, msg = V.restore_version(doc, v1)
        Gui.updateGui()
        rpad = new_doc.getObject("Pad") if new_doc is not None else None
        rbody = new_doc.getObject("Body") if new_doc is not None \
            else None
        check("g_r8_e_happy_restored_v1",
              new_doc is not None and msg.startswith("Restored")
              and rpad is not None
              and abs(float(rpad.Length) - 5.0) < 1e-9
              and rbody is not None
              and abs(rbody.Shape.Volume - 9680.0) < 0.5,
              "msg=%r length=%s" % (msg,
                                    rpad.Length if rpad else None))
        doc = new_doc
        new_doc, msg = V.restore_version(doc, v2)
        Gui.updateGui()
        rpad = new_doc.getObject("Pad") if new_doc is not None else None
        check("g_r8_e_restore_back_v2",
              new_doc is not None and msg.startswith("Restored")
              and rpad is not None
              and abs(float(rpad.Length) - 8.0) < 1e-9,
              "msg=%r length=%s" % (msg,
                                    rpad.Length if rpad else None))
        doc = new_doc

        # -- F: long history, dirty file: bounded + cached ----------
        doc, body, pad, path, _v1, _v2 = _fixture(long_repo)
        for i in range(129):
            with zipfile.ZipFile(path, "a") as zf:
                zf.comment = ("rev %d" % i).encode()
            _git(["git", "add", "model.FCStd"], long_repo)
            _git(["git", "commit", "-qm", "rev %d" % i], long_repo)
        pad.Length = 7.0
        doc.recompute()
        doc.save()
        counts = {}
        real_run_git = V._run_git

        def _counting(repo_arg, args, binary=False):
            counts[args[0]] = counts.get(args[0], 0) + 1
            return real_run_git(repo_arg, args, binary=binary)

        V._run_git = _counting
        try:
            rows, uncommitted, state, _reason = V.list_versions(doc)
            first_counts = dict(counts)
            counts.clear()
            rows2, uncommitted2, state2, _r2 = V.list_versions(doc)
            second_counts = dict(counts)
        finally:
            V._run_git = real_run_git
        check("g_r8_f_rows_capped",
              state == "ok" and len(rows) == V._MAX_VERSION_ROWS,
              "rows=%d" % len(rows))
        check("g_r8_f_dirty_uncommitted",
              uncommitted is True and uncommitted2 is True
              and len(rows2) == len(rows))
        check("g_r8_f_scan_bounded",
              first_counts.get("show", 0) <= V._MAX_MATCH_SCAN,
              "counts=%r" % (first_counts,))
        check("g_r8_f_poll_cached",
              second_counts.get("show", 0) == 0
              and second_counts.get("log", 0) == 0
              and second_counts.get("status", 0) == 0,
              "counts=%r" % (second_counts,))
    finally:
        shutil.rmtree(repo, ignore_errors=True)
        shutil.rmtree(long_repo, ignore_errors=True)


def gate_r9():
    """R-9: thin guided-panel base + leaf events. A the PartDesign
    base subclasses GuidedTaskPanelBase; the thin base constructs
    from a document alone (no Body/feature/profile -- an assembly
    panel can subclass it). B pick-row/status/teardown plumbing
    works on a bare thin subclass. C Guided no longer imports the
    timeline; events/panel-base are leaves; timeline services are
    registered hooks. D the scrub hook resolves dynamically (a
    replaced timeline function is honoured -- R-7 fail-closed
    injection still works) and the active registries agree."""
    import inspect
    import ModernDisplayEvents as E
    import ModernDisplayPanelBase as PB
    import ModernDisplayTimeline as T

    check("g_r9_a_partdesign_base_subclasses_thin",
          issubclass(G.GuidedPanelBase, PB.GuidedTaskPanelBase)
          and G.GuidedTaskPanelBase is PB.GuidedTaskPanelBase)
    params = list(inspect.signature(
        PB.GuidedTaskPanelBase.__init__).parameters)
    check("g_r9_a_thin_ctor_doc_only",
          params[:2] == ["self", "doc"]
          and "body" not in params and "feature" not in params,
          "params=%r" % (params,))

    class _ThinPanel(PB.GuidedTaskPanelBase):
        def _is_valid(self):
            return True

    thin = _ThinPanel(doc)
    check("g_r9_a_thin_no_body_feature_profile",
          not hasattr(thin, "body")
          and not hasattr(thin, "feature")
          and not hasattr(thin, "sketch"))
    thin._register_pick_row("faces", False)
    thin._register_pick_row("profile", True)
    thin._set_pick_row("profile")
    thin._set_pick_row("missing")
    check("g_r9_b_pick_row_plumbing",
          thin._current_pick_row == "profile"
          and thin._pick_rows == {"faces": False, "profile": True})
    thin._report_apply_error("settings could not be applied")
    blocked = thin._ok_blocked_reason()
    thin._clear_apply_error()
    check("g_r9_b_status_and_apply_block",
          blocked == "settings could not be applied"
          and thin._ok_blocked_reason() is None
          and thin._refresh_status_apply_error() is False)
    thin.reject()
    thin._teardown()
    check("g_r9_b_teardown_idempotent",
          thin._closed and thin._torn_down)
    check("g_r9_b_reject_after_teardown", thin.reject() is True)

    def _src(module):
        with open(module.__file__) as fh:
            return fh.read()

    guided_src = _src(G)
    check("g_r9_c_guided_no_timeline_import",
          "import ModernDisplayTimeline" not in guided_src
          and "from ModernDisplayTimeline" not in guided_src)
    events_src = _src(E)
    check("g_r9_c_events_leaf_no_modern_imports",
          "import ModernDisplay" not in events_src
          and "from ModernDisplay" not in events_src)
    base_src = _src(PB)
    check("g_r9_c_panelbase_no_guided_timeline_import",
          "import ModernDisplayGuided" not in base_src
          and "import ModernDisplayTimeline" not in base_src)
    check("g_r9_c_timeline_hooks_registered",
          all(E.has_hook(name) for name in (
              "scrub_rollback", "refresh_timeline",
              "seed_poll_snapshot", "roll_tip_forward")),
          "hooks=%r" % (sorted(E._HOOKS),))

    calls = []
    orig = T.remove_from_rollback_excluded
    T.remove_from_rollback_excluded = (
        lambda d, f: calls.append(f.Name) or True)
    try:
        probe_obj = doc.Objects[0] if doc.Objects else None
        ok = (E.scrub_rollback(doc, probe_obj)
              if probe_obj is not None else False)
    finally:
        T.remove_from_rollback_excluded = orig
    check("g_r9_d_scrub_hook_dynamic",
          ok is True and len(calls) == 1,
          "ok=%r calls=%r" % (ok, calls))
    check("g_r9_d_active_registry_sync",
          PB.get_active_panel() is G._active_panel,
          "base=%r guided=%r" % (PB.get_active_panel(),
                                 G._active_panel))


def gate_r10():
    """R-10: shared panel machinery + gate lint. A lint clean on
    the real tree and fires on each seeded defect class
    (duplicate def, override signature, CMake listing,
    dangerous except-pass). B duplication census: the copied
    helpers/status/snapshot bodies are gone. C shadowed-def
    fixes (Fillet setter/getter split, Pattern/Mirror force).
    D thin-base machinery: status template, pick-row table,
    snapshot field spec, visibility service."""
    import ast
    import inspect
    import os
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import lint_modern_display as Lint
    import ModernDisplayPanelBase as PB
    import ModernDisplaySketch as Sketch

    # A: lint on the real source tree. The gate may run from
    # the canonical tests dir or a corpus mirror; the product
    # modules import from the build tree, whose sibling source
    # tree carries CMakeLists.txt.
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.dirname(here),
        os.path.normpath(os.path.join(
            os.path.dirname(os.path.abspath(G.__file__)),
            "..", "..", "..", "..", "src", "Mod",
            "ModernDisplay")),
    ]
    root = None
    for cand in candidates:
        if os.path.exists(os.path.join(cand, "CMakeLists.txt")):
            root = cand
            break
    issues = Lint.lint_tree(root) if root else ["no source root"]
    check("g_r10_a_lint_real_tree_clean", issues == [],
          "root=%r issues=%r" % (root, issues[:8]))
    seeded_dup = Lint.lint_sources(
        {"seed.py": "class A:\n"
                    "    def f(self):\n        return 1\n"
                    "    def f(self):\n        return 2\n"},
        baseline={})
    check("g_r10_a_lint_seeded_duplicate_fails",
          any("duplicate definition" in i for i in seeded_dup),
          "issues=%r" % (seeded_dup,))
    seeded_sig = Lint.lint_sources(
        {"seed.py": "class A:\n"
                    "    def show(self, force=False):\n"
                    "        pass\n"
                    "class B(A):\n"
                    "    def show(self):\n"
                    "        pass\n"},
        baseline={})
    check("g_r10_a_lint_seeded_signature_fails",
          any("cannot accept" in i for i in seeded_sig),
          "issues=%r" % (seeded_sig,))
    with open(os.path.join(root, "CMakeLists.txt")) as fh:
        cmake_text = fh.read()
    existing = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d != "__pycache__"]
        for name in filenames:
            existing.add(os.path.relpath(
                os.path.join(dirpath, name), root))
    seeded_cmake = Lint.cmake_issues(
        cmake_text.replace(
            "    ModernDisplayTests/lint_modern_display.py\n",
            ""),
        existing)
    check("g_r10_a_lint_seeded_cmake_unlisted_fails",
          any("lint_modern_display.py" in i
              for i in seeded_cmake),
          "issues=%r" % (seeded_cmake,))
    seeded_danger = Lint.lint_sources(
        {"seed.py": "def f(doc):\n"
                    "    try:\n"
                    "        doc.removeObject('X')\n"
                    "    except Exception:\n"
                    "        pass\n"},
        baseline={})
    check("g_r10_a_lint_seeded_dangerous_fails",
          any("dangerous except-pass" in i
              for i in seeded_danger),
          "issues=%r" % (seeded_danger,))

    # B: duplication census on the guided module.
    with open(G.__file__) as fh:
        guided_src = fh.read()
    tree = ast.parse(guided_src)
    counts = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    counts[item.name] = counts.get(item.name, 0) + 1
    check("g_r10_b_identical_helpers_in_base",
          counts.get("_base") == 2
          and counts.get("_base_shape") == 2
          and counts.get("_base_volume") == 1
          and counts.get("_same_obj") == 1
          and counts.get("_hide_body_sketches_for_pick") == 1
          and counts.get("_sync_region_selection") == 1,
          "counts=%r" % ({k: counts.get(k) for k in (
              "_base", "_base_shape", "_base_volume",
              "_same_obj", "_hide_body_sketches_for_pick",
              "_sync_region_selection")},))
    check("g_r10_b_status_template_adopted",
          counts.get("_refresh_status", 0) == 0
          and counts.get("_render_status") == 13,
          "refresh=%r render=%r"
          % (counts.get("_refresh_status"),
             counts.get("_render_status")))
    check("g_r10_b_snapshot_field_spec_adopted",
          counts.get("_snapshot_fields") == 12
          and counts.get("_restore_params") == 1,
          "fields=%r restore=%r"
          % (counts.get("_snapshot_fields"),
             counts.get("_restore_params")))

    # C: shadowed-def / signature fixes.
    check("g_r10_c_fillet_setter_getter_split",
          "_set_feature" not in G.GuidedFilletPanel.__dict__
          and "_feature_for_set"
          in G.GuidedFilletPanel.__dict__
          and list(inspect.signature(
              G.GuidedPanelBase._set_feature).parameters)
          == ["self", "new_feature"])
    check("g_r10_c_pattern_mirror_force_param",
          "force" in inspect.signature(
              G.GuidedPatternPanel._show_solid_for_pick).parameters
          and "force" in inspect.signature(
              G.GuidedMirrorPanel._show_solid_for_pick).parameters)
    with open(Sketch.__file__) as fh:
        sketch_tree = ast.parse(fh.read())
    dup_free = True
    for node in ast.walk(sketch_tree):
        if isinstance(node, ast.ClassDef) \
                and node.name in ("DimensionValueBox",
                                  "SketchDimensionManager"):
            names = [i.name for i in node.body
                     if isinstance(i, ast.FunctionDef)]
            dup_free = dup_free and (
                names.count("eventFilter") <= 1
                and names.count("_snap_rule_suppressed") <= 1)
    check("g_r10_c_sketch_shadowed_defs_gone", dup_free)
    check("g_r10_c_dangerous_warn_helpers",
          callable(getattr(G, "_warn_dangerous_swallow", None))
          and callable(getattr(
              Sketch, "_warn_dangerous_swallow", None)))

    # D: thin-base shared machinery on a bare subclass.
    class _Thin(PB.GuidedTaskPanelBase):
        def _is_valid(self):
            return True

        def _render_status(self):
            return (["One.", "Two."],
                    lambda: "Volume: 3",
                    [self._update_ok_button])

        def _snapshot_fields(self):
            return [("combo", "mode", "combo", "A"),
                    ("spin", "n", "spin", 2, "int"),
                    ("check", "on", "check", False),
                    ("pair", "target", "target"),
                    ("list_attr", "edges", "edges")]

    thin = _Thin(doc)
    thin.status_label = QtWidgets.QLabel()
    thin.volume_label = QtWidgets.QLabel()
    thin._refresh_status()
    check("g_r10_d_status_template",
          thin.status_label.text() == "One. Two."
          and thin.volume_label.text() == "Volume: 3",
          "status=%r volume=%r"
          % (thin.status_label.text(),
             thin.volume_label.text()))
    thin._report_apply_error("blocked")
    thin._refresh_status()
    check("g_r10_d_status_blocked_wins",
          thin.status_label.text() == "blocked")
    thin._clear_apply_error()

    picks = []
    thin._register_pick_rows([
        {"name": "profile", "hide_solid": True,
         "button": "profile_btn", "prompt": "Pick a profile.",
         "on_pick": lambda t, s: picks.append((t, s))},
        ("face", False),
    ])
    thin.profile_btn = QtWidgets.QPushButton("Select")
    thin._connect_pick_row_button("profile")
    thin.profile_btn.click()
    thin._dispatch_canvas_pick("Obj", "Face1")
    check("g_r10_d_pick_row_table",
          thin._current_pick_row == "profile"
          and thin.status_label.text() == "Pick a profile."
          and picks == [("Obj", "Face1")],
          "row=%r status=%r picks=%r"
          % (thin._current_pick_row, thin.status_label.text(),
             picks))

    thin.combo = QtWidgets.QComboBox()
    thin.combo.addItems(["A", "B"])
    thin.combo.setCurrentText("B")
    thin.spin = QtWidgets.QSpinBox()
    thin.spin.setValue(4)
    thin.check = QtWidgets.QCheckBox()
    thin.check.setChecked(True)
    target_obj = doc.Objects[0] if doc.Objects else None
    thin.target = (target_obj, "Face1") if target_obj else None
    thin.edges = ["Edge1"]
    snap = thin._snapshot_params()
    thin.combo.setCurrentText("A")
    thin.spin.setValue(1)
    thin.check.setChecked(False)
    thin.target = None
    thin.edges = []
    thin._restore_params(snap)
    check("g_r10_d_snapshot_field_spec_roundtrip",
          thin.combo.currentText() == "B"
          and thin.spin.value() == 4
          and thin.check.isChecked()
          and thin.edges == ["Edge1"]
          and (target_obj is None
               or (thin.target[0].Name == target_obj.Name
                   and thin.target[1] == "Face1")),
          "snap=%r" % (snap,))

    vis_obj = target_obj
    if vis_obj is not None and vis_obj.ViewObject is not None:
        was = bool(vis_obj.ViewObject.Visibility)
        thin._hide_objects_for_pick(
            [vis_obj], thin._named_hidden_records("gate"))
        hidden = not vis_obj.ViewObject.Visibility
        thin._restore_named_hidden_for_pick("gate")
        restored = bool(vis_obj.ViewObject.Visibility) == was
    else:
        hidden = restored = False
    timer = thin._start_visibility_timer(
        "gate", 250, lambda: None, attr="_gate_timer")
    thin._stop_visibility_timer("gate", attr="_gate_timer")
    check("g_r10_d_visibility_service",
          hidden and restored and timer is not None
          and thin._gate_timer is None
          and "gate" not in thin._visibility_timers,
          "hidden=%r restored=%r" % (hidden, restored))
    thin.reject()



# ---------------------------------------------------------------- G-R11 --
def gate_r11():
    """R-11 guided-edit completion (2026-12-11 review): every guided
    kind reopens on its existing feature, shows current values,
    Cancel restores exactly (same object, Label, volume, Tip), OK
    updates the same object with the Label preserved.  Tree
    double-click routes Pattern/Mirror/Loft to the guided panel;
    timeline double-click means Edit (the Tree double-click toggle
    governs both; off restores Set Tip / stock exactly); a kind
    that cannot guided-edit announces the fallback in plain words
    (status bar + LAST_GUIDED_EDIT_FALLBACK), never silently."""
    global doc
    V = App.Vector
    Z = V(0, 0, 1)

    def vol_of(feat):
        try:
            shape = feat.Shape
            if shape is None or shape.isNull():
                return None
            if shape.ShapeType in ("Plane", "Face", "Edge"):
                return None
            return shape.Volume
        except Exception:
            return None

    def cycle(tag, feat, body, values, change, applied):
        name, label = feat.Name, feat.Label
        vol0 = vol_of(feat)
        tip0 = body.Tip.Name if body.Tip is not None else None
        opened = False
        shown = False
        try:
            opened = bool(G.open_guided_edit(feat))
            panel = G._active_panel
            if opened and panel is not None:
                shown = bool(values(panel))
                change(panel)
                Gui.updateGui()
                time.sleep(0.3)
        except Exception as exc:
            log("g_r11_%s open/change failed: %r" % (tag, exc))
        check("g_r11_%s_opens_guided" % tag, opened
              and G._active_panel is not None
              and G._active_panel.feature is feat)
        check("g_r11_%s_values_shown" % tag, shown)
        close_any_dialog()
        poll(lambda: Gui.Control.activeTaskDialog() is None,
             timeout=5.0)
        f2 = feat.Document.getObject(name)
        vol2 = vol_of(f2) if f2 is not None else None
        check("g_r11_%s_cancel_restores" % tag,
              f2 is feat and f2.Label == label
              and (vol0 is None or vol2 is None
                   or abs(vol2 - vol0) < 1e-4)
              and (body.Tip.Name if body.Tip else None) == tip0,
              "vol %s -> %s tip %s" % (vol0, vol2, tip0))
        ok_click = False
        try:
            if G.open_guided_edit(feat) and G._active_panel is not None:
                change(G._active_panel)
                Gui.updateGui()
                time.sleep(0.3)
                ok_click = click_ok()
                if not ok_click and G._active_panel is not None:
                    log("g_r11_%s OK refused: %s"
                        % (tag,
                           G._active_panel.status_label.text()))
        except Exception as exc:
            log("g_r11_%s reopen/ok failed: %r" % (tag, exc))
        poll(lambda: Gui.Control.activeTaskDialog() is None,
             timeout=5.0)
        f3 = feat.Document.getObject(name)
        check("g_r11_%s_ok_same_object" % tag,
              ok_click and f3 is feat and f3.Label == label
              and (body.Tip.Name if body.Tip else None) == tip0,
              "label=%s tip=%s" % (f3.Label if f3 else None,
                                   body.Tip.Name if body.Tip
                                   else None))
        try:
            did = bool(applied(f3)) if f3 is not None else False
        except Exception as exc:
            log("g_r11_%s applied read failed: %r" % (tag, exc))
            did = False
        check("g_r11_%s_ok_applies" % tag, did)
        close_any_dialog()

    def block(w=40, h=20, t=10):
        sk = body.newObject("Sketcher::SketchObject", "Sketch")
        _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
        rect(sk, 0, 0, w, h)
        pad = doc.addObject("PartDesign::Pad", "Pad")
        body.addObject(pad)
        pad.Profile = sk
        pad.Length = t
        doc.recompute()
        return pad

    def top_face(pad):
        for i, f in enumerate(pad.Shape.Faces):
            u0, u1, v0, v1 = f.ParameterRange
            n = f.normalAt((u0 + u1) / 2.0, (v0 + v1) / 2.0)
            if n.z > 0.999:
                return "Face%d" % (i + 1)
        return None

    def pocket_at(x, y, depth=10):
        sk = body.newObject("Sketcher::SketchObject", "SketchP")
        _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
        sk.AttachmentOffset = App.Placement(V(0, 0, 10), App.Rotation())
        rect(sk, x, y, x + 2, y + 2)
        pk = doc.addObject("PartDesign::Pocket", "Pocket")
        body.addObject(pk)
        pk.Profile = sk
        pk.Length = depth
        doc.recompute()
        return pk

    # -- existing kinds: Pad + Pocket (mid-chain Tip preserved) --
    doc, body = _fresh_doc("R11Pad")
    pad = block()
    pocket = pocket_at(2, 2, depth=5)
    body.Tip = pocket
    pad.Label = "My Pad"
    pocket.Label = "My Pocket"
    cycle("pad", pad, body,
          lambda p: abs(p.length_spin.value() - 10.0) < 1e-9,
          lambda p: p.length_spin.setValue(12.0),
          lambda f: abs(float(f.Length) - 12.0) < 1e-9)
    cycle("pocket", pocket, body,
          lambda p: abs(p.depth_spin.value() - 5.0) < 1e-9,
          lambda p: p.depth_spin.setValue(8.0),
          lambda f: abs(float(f.Length) - 8.0) < 1e-9)

    # -- Revolution + Groove --
    doc, body = _fresh_doc("R11Rev")
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XZ_Plane"))
    rect(sk, 5, 0, 15, 10)
    doc.recompute()
    rev = doc.addObject("PartDesign::Revolution", "Revolution")
    body.addObject(rev)
    rev.Profile = sk
    rev.ReferenceAxis = (_origin_plane(body, "Z_Axis"), [""])
    rev.Angle = 360.0
    doc.recompute()
    body.Tip = rev
    rev.Label = "My Revolution"
    cycle("rev", rev, body,
          lambda p: abs(p.angle_spin.value() - 360.0) < 1e-9,
          lambda p: p.angle_spin.setValue(270.0),
          lambda f: abs(float(f.Angle) - 270.0) < 1e-9)

    doc, body = _fresh_doc("R11Groove")
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    sk.addGeometry(Part.Circle(V(0, 0, 0), Z, 20), False)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    sk2 = body.newObject("Sketcher::SketchObject", "SketchG")
    _attach_sketch(sk2, _origin_plane(body, "XZ_Plane"))
    rect(sk2, 15, 2, 25, 8)
    doc.recompute()
    groove = doc.addObject("PartDesign::Groove", "Groove")
    body.addObject(groove)
    groove.Profile = sk2
    groove.ReferenceAxis = (_origin_plane(body, "Z_Axis"), [""])
    groove.Angle = 360.0
    doc.recompute()
    body.Tip = groove
    groove.Label = "My Groove"
    cycle("groove", groove, body,
          lambda p: abs(p.angle_spin.value() - 360.0) < 1e-9,
          lambda p: p.angle_spin.setValue(180.0),
          lambda f: abs(float(f.Angle) - 180.0) < 1e-9)

    # -- Hole --
    doc, body = _fresh_doc("R11Hole")
    pad = block()
    sk2 = body.newObject("Sketcher::SketchObject", "SketchH")
    sk2.AttachmentSupport = [(pad, top_face(pad))]
    sk2.MapMode = "FlatFace"
    sk2.addGeometry(Part.Point(V(20, 10, 0)), False)
    doc.recompute()
    hole = doc.addObject("PartDesign::Hole", "Hole")
    body.addObject(hole)
    hole.Profile = sk2
    hole.Diameter = 5.0
    hole.Depth = 8.0
    doc.recompute()
    body.Tip = hole
    hole.Label = "My Hole"
    cycle("hole", hole, body,
          lambda p: abs(p.diameter_spin.value() - 5.0) < 1e-9
          and abs(p.depth_spin.value() - 8.0) < 1e-9,
          lambda p: p.diameter_spin.setValue(8.0),
          lambda f: abs(float(f.Diameter) - 8.0) < 1e-9)

    # -- Fillet + Chamfer + Shell --
    for tag, typ, prop, val, new, spin in (
            ("fillet", "PartDesign::Fillet", "Radius", 2.0, 4.0,
             "radius_spin"),
            ("chamfer", "PartDesign::Chamfer", "Size", 2.0, 3.0,
             "size_spin")):
        doc, body = _fresh_doc("R11" + tag)
        pad = block(20, 20, 10)
        edge = None
        for i, e in enumerate(pad.Shape.Edges):
            a = e.valueAt(e.FirstParameter)
            b = e.valueAt(e.LastParameter)
            if abs(a.z - 10) < 1e-6 and abs(b.z - 10) < 1e-6 \
                    and abs(a.y) < 1e-6 and abs(b.y) < 1e-6:
                edge = "Edge%d" % (i + 1)
                break
        feat = doc.addObject(typ, tag.title())
        body.addObject(feat)
        feat.Base = (pad, [edge])
        setattr(feat, prop, val)
        doc.recompute()
        body.Tip = feat
        feat.Label = "My " + tag
        cycle(tag, feat, body,
              lambda p, s=spin, v=val:
                  abs(getattr(p, s).value() - v) < 1e-9,
              lambda p, s=spin, n=new: getattr(p, s).setValue(n),
              lambda f, pr=prop, n=new:
                  abs(float(getattr(f, pr)) - n) < 1e-9)

    doc, body = _fresh_doc("R11Shell")
    pad = block(20, 20, 10)
    shell = doc.addObject("PartDesign::Thickness", "Thickness")
    body.addObject(shell)
    shell.Base = (pad, [top_face(pad)])
    shell.Value = 2.0
    doc.recompute()
    body.Tip = shell
    shell.Label = "My Shell"
    cycle("shell", shell, body,
          lambda p: abs(p.thickness_spin.value() - 2.0) < 1e-9,
          lambda p: p.thickness_spin.setValue(3.0),
          lambda f: abs(float(f.Value) - 3.0) < 1e-9)

    # -- Pattern (rectangular + polar) --
    doc, body = _fresh_doc("R11Linear")
    pad = block()
    pocket = pocket_at(2, 2)
    pat = doc.addObject("PartDesign::LinearPattern", "LinearPattern")
    body.addObject(pat)
    pat.Originals = [pocket]
    pat.Direction = (_origin_plane(body, "X_Axis"), [""])
    pat.Mode = "Spacing"
    pat.Offset = 10.0
    pat.Occurrences = 3
    doc.recompute()
    body.Tip = pat
    doc.recompute()
    pat.Label = "My Pattern"
    cycle("linear", pat, body,
          lambda p: p.occurrences_spin.value() == 3
          and abs(p.size_spin.value() - 10.0) < 1e-9,
          lambda p: p.occurrences_spin.setValue(4),
          lambda f: int(f.Occurrences) == 4)

    doc, body = _fresh_doc("R11Polar")
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    _attach_sketch(sk, _origin_plane(body, "XY_Plane"))
    sk.addGeometry(Part.Circle(V(0, 0, 0), Z, 20), False)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    doc.recompute()
    pocket = pocket_at(16, -1)
    pol = doc.addObject("PartDesign::PolarPattern", "PolarPattern")
    body.addObject(pol)
    pol.Originals = [pocket]
    pol.Axis = (_origin_plane(body, "Z_Axis"), [""])
    pol.Mode = "Extent"
    pol.Angle = 360.0
    pol.Occurrences = 4
    doc.recompute()
    body.Tip = pol
    doc.recompute()
    pol.Label = "My Polar"
    cycle("polar", pol, body,
          lambda p: p.occurrences_spin.value() == 4
          and abs(p.size_spin.value() - 360.0) < 1e-9,
          lambda p: p.occurrences_spin.setValue(6),
          lambda f: int(f.Occurrences) == 6)

    # -- Mirror --
    doc, body = _fresh_doc("R11Mirror")
    pad = block()
    pocket = pocket_at(2, 9)
    mir = doc.addObject("PartDesign::Mirrored", "Mirrored")
    body.addObject(mir)
    mir.Originals = [pocket]
    mir.MirrorPlane = (_origin_plane(body, "YZ_Plane"), [""])
    doc.recompute()
    body.Tip = mir
    doc.recompute()
    mir.Label = "My Mirror"
    cycle("mirror", mir, body,
          lambda p: p._original is not None and p._plane is not None,
          lambda p: p.transform_combo.setCurrentIndex(1),
          lambda f: str(f.TransformMode) != "Features")

    # -- Loft (additive + subtractive) --
    def loft_sketch(name, z, h, cx=0, cy=0):
        s = body.newObject("Sketcher::SketchObject", name)
        _attach_sketch(s, _origin_plane(body, "XY_Plane"))
        if z:
            s.AttachmentOffset = App.Placement(V(0, 0, z),
                                               App.Rotation())
        rect(s, cx - h, cy - h, cx + h, cy + h)
        doc.recompute()
        return s

    doc, body = _fresh_doc("R11Loft")
    s1 = loft_sketch("P1", 0, 10)
    s2 = loft_sketch("P2", 30, 5)
    loft = doc.addObject("PartDesign::AdditiveLoft", "AdditiveLoft")
    body.addObject(loft)
    loft.Profile = s1
    loft.Sections = [s2]
    doc.recompute()
    body.Tip = loft
    doc.recompute()
    loft.Label = "My Loft"
    cycle("loft", loft, body,
          lambda p: len(p._profiles) == 2
          and not p.ruled_check.isChecked(),
          lambda p: p.ruled_check.setChecked(True),
          lambda f: bool(f.Ruled))

    doc, body = _fresh_doc("R11LoftCut")
    pad = block(40, 40, 10)
    s1 = loft_sketch("P1", 10, 10, 20, 20)
    s2 = loft_sketch("P2", 0, 5, 20, 20)
    loft = doc.addObject("PartDesign::SubtractiveLoft",
                         "SubtractiveLoft")
    body.addObject(loft)
    loft.Profile = s1
    loft.Sections = [s2]
    doc.recompute()
    body.Tip = loft
    doc.recompute()
    loft.Label = "My Loft Cut"
    cycle("loftcut", loft, body,
          lambda p: len(p._profiles) == 2
          and p.operation_combo.currentText() == "Cut",
          lambda p: p.ruled_check.setChecked(True),
          lambda f: bool(f.Ruled))

    # -- Sweep (additive + subtractive) --
    def sweep_fixture(cut):
        prof = body.newObject("Sketcher::SketchObject", "Prof")
        _attach_sketch(prof, _origin_plane(body, "YZ_Plane"))
        prof.addGeometry(
            Part.Circle(V(5, 5, 0) if cut else V(0, 0, 0), Z,
                        3.0 if cut else 5.0), False)
        doc.recompute()
        path = body.newObject("Sketcher::SketchObject", "Path")
        _attach_sketch(path, _origin_plane(body, "XZ_Plane"))
        if cut:
            # Path at global Y=5, through the profile centre
            # (the XZ plane normal is -Y, hence the -5 offset);
            # a path that misses the profile is refused inline
            # by the panel, OK greyed.
            path.AttachmentOffset = App.Placement(
                V(0, 0, -5), App.Rotation())
        y = 5 if cut else 0
        path.addGeometry(Part.LineSegment(V(0, y, 0), V(50, y, 0)),
                         False)
        doc.recompute()
        pipe = doc.addObject(
            "PartDesign::SubtractivePipe" if cut
            else "PartDesign::AdditivePipe",
            "SubtractivePipe" if cut else "AdditivePipe")
        body.addObject(pipe)
        pipe.Profile = prof
        pipe.Spine = (path, ["Edge1"])
        pipe.Mode = "Frenet"
        doc.recompute()
        body.Tip = pipe
        doc.recompute()
        return pipe

    doc, body = _fresh_doc("R11Sweep")
    pipe = sweep_fixture(False)
    pipe.Label = "My Sweep"
    cycle("sweep", pipe, body,
          lambda p: p._profile is not None and p._path is not None
          and p.orientation_combo.currentText() == "Perpendicular",
          lambda p: p.orientation_combo.setCurrentText("Parallel"),
          lambda f: str(f.Mode) == "Fixed")

    doc, body = _fresh_doc("R11SweepCut")
    pad = block(60, 20, 10)
    pipe = sweep_fixture(True)
    pipe.Label = "My Sweep Cut"
    cycle("sweepcut", pipe, body,
          lambda p: p._profile is not None and p._path is not None
          and p.operation_combo.currentText() == "Cut",
          lambda p: p.orientation_combo.setCurrentText("Parallel"),
          lambda f: str(f.Mode) == "Fixed")
    # Announced fallback: a stock orientation the panel cannot
    # represent must say so, not fall back silently.
    pipe.Mode = "Standard"
    doc.recompute()
    G.LAST_GUIDED_EDIT_FALLBACK = {}
    opened_std = G.open_guided_edit(pipe)
    check("g_r11_fallback_sweep_standard_announced",
          not opened_std
          and "standard dialog" in
          G.LAST_GUIDED_EDIT_FALLBACK.get("reason", "")
          and "standard dialog" in
          Gui.getMainWindow().statusBar().currentMessage(),
          "fallback=%r" % (G.LAST_GUIDED_EDIT_FALLBACK,))

    # -- Offset plane: offset / angle / along path --
    doc, body = _fresh_doc("R11Offset")
    pad = block()
    pocket = pocket_at(2, 2)
    body.Tip = pocket
    plane = body.newObject("PartDesign::Plane", "Plane")
    plane.AttachmentSupport = [(pad, top_face(pad))]
    plane.MapMode = "FlatFace"
    plane.AttachmentOffset = App.Placement(V(0, 0, -5),
                                           App.Rotation())
    doc.recompute()
    plane.Label = "My Plane"
    cycle("offset", plane, body,
          lambda p: p.method_combo.currentText()
          == "Offset from face"
          and abs(p.distance_spin.value() - 5.0 / 25.4) < 0.01,
          lambda p: p.distance_spin.setValue(0.5),
          lambda f: abs(f.AttachmentOffset.Base.z + 12.7) < 1e-6)

    doc, body = _fresh_doc("R11OffsetAngle")
    pad = block()
    plane = body.newObject("PartDesign::Plane", "Plane")
    plane.AttachmentSupport = [(pad, top_face(pad))]
    plane.MapMode = "FlatFace"
    plane.AttachmentOffset = App.Placement(
        V(0, 0, -5), App.Rotation(V(1, 0, 0), 30))
    doc.recompute()
    plane.Label = "My Angle Plane"
    cycle("offsetangle", plane, body,
          lambda p: p.method_combo.currentText() == "Plane at Angle"
          and abs(p.angle_spin.value() - 30.0) < 1e-6,
          lambda p: p.angle_spin.setValue(45.0),
          lambda f: abs(f.AttachmentOffset.Rotation.Angle
                        * 180.0 / 3.141592653589793 - 45.0) < 1e-6)

    doc, body = _fresh_doc("R11OffsetPath")
    path = body.newObject("Sketcher::SketchObject", "Path")
    _attach_sketch(path, _origin_plane(body, "XZ_Plane"))
    path.addGeometry(Part.LineSegment(V(0, 0, 0), V(50, 0, 0)),
                     False)
    doc.recompute()
    plane = body.newObject("PartDesign::Plane", "Plane")
    plane.AttachmentSupport = [(path, "Edge1")]
    plane.MapMode = "FrenetNB"
    plane.MapPathParameter = 0.5
    doc.recompute()
    plane.Label = "My Path Plane"
    cycle("offsetpath", plane, body,
          lambda p: p.method_combo.currentText()
          == "Plane Along Path"
          and abs(p.param_spin.value() - 0.5) < 1e-9,
          lambda p: p.param_spin.setValue(0.25),
          lambda f: abs(float(f.MapPathParameter) - 0.25) < 1e-9)

    # -- Split Body --
    doc, body = _fresh_doc("R11Split")
    pad = block()
    plane = body.newObject("PartDesign::Plane", "Plane")
    plane.AttachmentSupport = [(pad, top_face(pad))]
    plane.MapMode = "FlatFace"
    plane.AttachmentOffset = App.Placement(V(0, 0, -5),
                                           App.Rotation())
    doc.recompute()
    sk3 = body.newObject("Sketcher::SketchObject", "SplitProfile")
    _attach_sketch(sk3, _origin_plane(body, "XY_Plane"))
    sk3.AttachmentOffset = App.Placement(V(0, 0, 10), App.Rotation())
    rect(sk3, -1, -1, 41, 21)
    split = doc.addObject("PartDesign::Pocket", "Pocket001")
    body.addObject(split)
    split.Profile = sk3
    split.Type = "UpToFace"
    split.UpToFace = (plane, [""])
    split.Label = "Split Body"
    doc.recompute()
    body.Tip = split
    doc.recompute()
    sketches0 = len([o for o in doc.Objects
                     if o.isDerivedFrom("Sketcher::SketchObject")])
    cycle("split", split, body,
          lambda p: p._tool is not None
          and p._profile_sketch is not None,
          lambda p: p.extend_check.setChecked(True),
          lambda f: f.Profile is not None
          and len([o for o in f.Document.Objects
                   if o.isDerivedFrom("Sketcher::SketchObject")])
          == sketches0)

    # -- Tree double-click routing: Pattern / Mirror / Loft --
    doc, body = _fresh_doc("R11Tree")
    Gui.updateGui()
    time.sleep(0.5)
    pad = block()
    pocket = pocket_at(2, 9)
    pat = doc.addObject("PartDesign::LinearPattern", "LinearPattern")
    body.addObject(pat)
    pat.Originals = [pocket]
    pat.Direction = (_origin_plane(body, "X_Axis"), [""])
    pat.Mode = "Spacing"
    pat.Offset = 10.0
    pat.Occurrences = 3
    doc.recompute()
    body.Tip = pat
    doc.recompute()
    _f14_tree_double_click("LinearPattern")
    opened = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_r11_tree_pattern_guided", opened
          and G._active_panel.feature is pat)
    close_any_dialog()
    mir = doc.addObject("PartDesign::Mirrored", "Mirrored")
    body.addObject(mir)
    mir.Originals = [pocket]
    mir.MirrorPlane = (_origin_plane(body, "YZ_Plane"), [""])
    doc.recompute()
    body.Tip = mir
    doc.recompute()
    _f14_tree_double_click("Mirrored")
    opened = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_r11_tree_mirror_guided", opened
          and G._active_panel.feature is mir)
    close_any_dialog()
    s1 = loft_sketch("P1", 0, 10)
    s2 = loft_sketch("P2", 30, 5)
    loft = doc.addObject("PartDesign::AdditiveLoft", "AdditiveLoft")
    body.addObject(loft)
    loft.Profile = s1
    loft.Sections = [s2]
    doc.recompute()
    body.Tip = loft
    doc.recompute()
    _f14_tree_double_click("AdditiveLoft")
    opened = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_r11_tree_loft_guided", opened
          and G._active_panel.feature is loft)
    close_any_dialog()

    # -- Timeline double-click = Edit; Set Tip keeps its button --
    import ModernDisplayTimeline as _Timeline
    doc, body = _fresh_doc("R11Timeline")
    Gui.updateGui()
    time.sleep(0.5)
    pad = block()
    pocket = pocket_at(2, 2, depth=5)
    body.Tip = pocket
    doc.recompute()
    strip = _Timeline.timeline_strip()
    if strip is None:
        _Timeline.ensure_timeline_dock()
        strip = _Timeline.timeline_strip()
    strip.refresh()
    Gui.updateGui()
    time.sleep(0.5)

    def timeline_item(name):
        for i in range(strip.list.count()):
            item = strip.list.item(i)
            if item.data(QtCore.Qt.UserRole) == name:
                return item
        return None

    def timeline_double_click(name):
        strip.refresh()
        Gui.updateGui()
        time.sleep(0.3)
        item = timeline_item(name)
        if item is None:
            return False
        strip.list.setCurrentItem(item)
        # QTest synthetic clicks do not generate itemDoubleClicked
        # on a QListWidget (measured: two mouseClicks and
        # mouseDClick on the viewport both deliver itemClicked
        # only), so emit the widget's own double-click signal --
        # the handler, toggle read and edit routing under test
        # are the real ones.
        strip.list.itemDoubleClicked.emit(item)
        Gui.updateGui()
        time.sleep(0.8)
        return True

    timeline_double_click(pocket.Name)
    opened = poll(lambda: G._active_panel is not None, timeout=8.0)
    check("g_r11_timeline_dclick_edits", opened
          and G._active_panel.feature is pocket)
    check("g_r11_timeline_tip_unchanged_on_edit",
          body.Tip is pocket)
    close_any_dialog()
    # Set Tip button still moves the Tip.
    strip.refresh()
    item = timeline_item(pad.Name)
    if item is not None:
        strip.list.setCurrentItem(item)
    QTest.mouseClick(strip.btn_tip, QtCore.Qt.LeftButton)
    Gui.updateGui()
    time.sleep(0.8)
    check("g_r11_timeline_set_tip_button", body.Tip is pad,
          "tip=%s" % (body.Tip.Name if body.Tip else None))
    # Toggle off: timeline double-click sets the Tip again, and
    # the tree double-click is the standard dialog (F14 covers
    # the tree half; the timeline half is R-11).
    F.set_tree_double_click_guided_edit(False)
    timeline_double_click(pocket.Name)
    check("g_r11_toggle_off_timeline_sets_tip",
          body.Tip is pocket and G._active_panel is None,
          "tip=%s panel=%s" % (body.Tip.Name if body.Tip else None,
                               G._active_panel))
    F.set_tree_double_click_guided_edit(True)
    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(0.5)

    # -- Announced fallback: non-guidable + multi-original --
    doc, body = _fresh_doc("R11Box")
    box = doc.addObject("PartDesign::AdditiveBox", "Box")
    body.addObject(box)
    box.Length = 10.0
    box.Width = 10.0
    box.Height = 10.0
    doc.recompute()
    G.LAST_GUIDED_EDIT_FALLBACK = {}
    opened_box = G.open_guided_edit(box)
    check("g_r11_fallback_box_announced",
          not opened_box
          and "standard dialog" in
          G.LAST_GUIDED_EDIT_FALLBACK.get("reason", "")
          and "standard dialog" in
          Gui.getMainWindow().statusBar().currentMessage(),
          "fallback=%r" % (G.LAST_GUIDED_EDIT_FALLBACK,))

    doc, body = _fresh_doc("R11Multi")
    pad = block()
    pk1 = pocket_at(2, 2)
    pk2 = pocket_at(2, 10)
    pat = doc.addObject("PartDesign::LinearPattern", "LinearPattern")
    body.addObject(pat)
    pat.Originals = [pk1, pk2]
    pat.Direction = (_origin_plane(body, "X_Axis"), [""])
    pat.Mode = "Spacing"
    pat.Offset = 10.0
    pat.Occurrences = 3
    doc.recompute()
    body.Tip = pat
    doc.recompute()
    # R-19: several originals reopen in the guided panel (the
    # R-11 announced fallback for this case is gone).
    G.LAST_GUIDED_EDIT_FALLBACK = {}
    opened_multi = G.open_guided_edit(pat)
    _panel = G._active_panel
    check("g_r19_multi_originals_edit_opens",
          opened_multi and _panel is not None
          and [o.Name for o in _panel._originals_list()]
          == [pk1.Name, pk2.Name],
          "opened=%r fallback=%r" % (
              opened_multi, G.LAST_GUIDED_EDIT_FALLBACK))
    if _panel is not None:
        Gui.Control.closeDialog()
        QTest.qWait(800)


# The 600 s watchdog fired mid-F12 on the 2026-12-09 run (the
# verifier has 13 gates now and no longer fits in 10 minutes);
# finish() closed the documents while gate_f12 was mid-flight and
# the run segfaulted on the dead objects. 40 minutes for the 18
# gates (F18 added); f15_gates.sh runs the verifier without an
# outer timeout, so this watchdog is the bound.
QtCore.QTimer.singleShot(2400000, finish)
log("VERIFY_F0_GUI_START")
Gui.activateWorkbench("ModernDisplayWorkbench")
Gui.updateGui()
time.sleep(1)
_harness.freeze_layout()
import ModernDisplayGuided as G
import ModernDisplayCmd as F
F.set_selection_switching(False)

for _gate in (gate_r1, gate_del, gate_f13, gate_2l, gate_inc, gate_pb,
              gate_sof, gate_f2, gate_f5, gate_f6b, gate_f8, gate_f9,
              gate_f10, gate_f11, gate_f12, gate_f14, gate_f15, gate_f16,
              gate_f17, gate_f18, gate_f19, gate_r2, gate_r3, gate_r4,
              gate_r5, gate_r6, gate_r7, gate_r8, gate_r9,
              gate_r10, gate_r11):
    _rec.begin_gate(_gate.__name__)
    try:
        _gate()
    except Exception as _e:
        _rec.gate_error(_gate.__name__, _e)
    _rec.end_gate(_gate.__name__)

finish()
