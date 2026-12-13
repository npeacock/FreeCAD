"""Shared harness for the Modern Display GUI gates.

One recorder, one manifest check, one canvas-click implementation for
every GUI verifier in this package (F0 shapes suite, walkthrough, and
the preserved sketch gates via the external runner).

Why this exists (2026-12-11 review, R-1): the F0 suite had no
expected-check manifest, so a panel that stopped opening *reduced*
the FAIL count (61 SKIP early-returns shrank the denominator), and
its canvas clicks retried only on an empty selection, so a
wrong-kind pick (face instead of edge, exactly on a silhouette
boundary) flaked 3-10 checks per run in rotating sections.  "Green"
was a human judgement.  Now:

* every check is recorded against its gate, and ``finish()``
  compares the exact multiset of check names per gate against
  ``check_manifest.json`` -- a missing or extra check is a FAIL
  named ``manifest_<gate>`` with the differing names logged;
* SKIP is loud: ``skip()`` records a FAIL, never a silent shrink;
* ``click_at_until`` clicks until a panel-state predicate holds,
  clearing the panel pick between attempts, with perpendicular
  pixel jitter, a fresh projection per attempt, and pick
  diagnostics (selection, panel edges/faces, pixel, GL size,
  camera) logged on failure;
* ``freeze_layout`` pins the main window and disables view
  animation so projection does not drift with dock growth.

Harness only: no product behaviour, no D8 switch owed.
"""

import collections
import json
import os
import re
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

MANIFEST_NAME = "check_manifest.json"


def manifest_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        MANIFEST_NAME)


def load_manifest():
    with open(manifest_path(), "r", encoding="utf-8") as fh:
        return json.load(fh)


class GateRecorder(object):
    """Check recorder with per-gate manifest enforcement.

    ``suite`` names the manifest section (e.g. ``"f0_gui"``);
    ``marker`` is the result-line prefix the external runner parses
    (e.g. ``"VERIFY_F0_GUI_RESULT"``).
    """

    def __init__(self, suite, marker, results_path):
        self.suite = suite
        self.marker = marker
        self.results_path = results_path
        self._fh = open(results_path, "w", encoding="utf-8")
        self.passed = []
        self.failed = []
        self.current_gate = None
        self.gate_checks = collections.OrderedDict()
        self._finished = False

    # -- logging ---------------------------------------------------
    def log(self, line):
        App.Console.PrintMessage(line + "\n")
        self._fh.write(line + "\n")
        self._fh.flush()

    # -- checks ----------------------------------------------------
    def begin_gate(self, name):
        self.current_gate = name
        self.gate_checks.setdefault(name, [])
        self.log("GATE-START %s" % name)

    def end_gate(self, name=None):
        name = name or self.current_gate
        count = len(self.gate_checks.get(name, []))
        self.log("GATE-END %s checks=%d" % (name, count))
        self.current_gate = None

    def check(self, name, cond, extra=""):
        ok = bool(cond)
        (self.passed if ok else self.failed).append(name)
        if self.current_gate is not None:
            self.gate_checks.setdefault(self.current_gate, []).append(name)
        self.log("CHECK %s %s %s" % ("PASS" if ok else "FAIL", name, extra))
        return ok

    def skip(self, where, reason):
        """A section that cannot run is a FAIL, never a shrink.

        The manifest comparison in finish() then also fires on the
        checks the section never reached, so a panel that stops
        opening *increases* the FAIL count twice over.
        """
        name = "skip_" + "".join(
            ch if (ch.isalnum() or ch == "_") else "_" for ch in where)
        self.log("SKIP-LOUD %s: %s" % (where, reason))
        return self.check(name, False, "skipped: %s" % reason)

    def gate_error(self, gate, exc):
        self.log("GATE-ERROR %s: %r (continuing to the next gate)"
                 % (gate, exc))
        return self.check("gate_error_" + gate, False, repr(exc))

    # -- manifest --------------------------------------------------
    def _manifest_failures(self):
        """Compare recorded check names per gate with the manifest.

        Returns a list of (gate, missing, extra).  A manifest that
        cannot be read is itself a failure -- silently skipping the
        comparison would recreate the R-1 hole.
        """
        try:
            manifest = load_manifest()
            expected = manifest[self.suite]["gates"]
        except Exception as exc:
            self.log("MANIFEST-ERROR %s: %r" % (self.suite, exc))
            return [("<manifest>", ["<unreadable>"], [])]
        failures = []
        for gate in sorted(set(expected) | set(self.gate_checks)):
            want = collections.Counter(expected.get(gate, []))
            got = collections.Counter(self.gate_checks.get(gate, []))
            if want != got:
                missing = sorted((want - got).elements())
                extra = sorted((got - want).elements())
                failures.append((gate, missing, extra))
                self.log("MANIFEST-MISMATCH %s expected=%d got=%d "
                         "missing=%s extra=%s"
                         % (gate, sum(want.values()), sum(got.values()),
                            missing, extra))
        return failures

    def finish(self):
        if self._finished:
            return
        self._finished = True
        for gate, missing, extra in self._manifest_failures():
            name = "manifest_" + "".join(
                ch if (ch.isalnum() or ch == "_") else "_" for ch in gate)
            # Record directly: manifest FAILs are not themselves in
            # the manifest, so they must not enter gate_checks.
            self.failed.append(name)
            self.log("CHECK FAIL %s missing=%s extra=%s"
                     % (name, missing, extra))
        total = len(self.passed) + len(self.failed)
        self.log("%s PASS=%d FAIL=%d TOTAL=%d %s"
                 % (self.marker, len(self.passed), len(self.failed),
                    total, self.failed))
        self._fh.close()
        try:
            for name in list(App.listDocuments()):
                App.closeDocument(name)
        except Exception:
            pass
        QtWidgets.QApplication.instance().quit()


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


def gl_widget():
    mw = Gui.getMainWindow()
    for area in mw.findChildren(QtWidgets.QMdiArea):
        sub = area.activeSubWindow()
        if sub is not None and sub.widget() is not None:
            for w in sub.widget().findChildren(QtWidgets.QWidget):
                if w.metaObject().className() == "QOpenGLWidget":
                    return w
            return sub.widget()
    return None


def freeze_layout(width=1920, height=1080):
    """Pin the main window; disable view animation.

    Projection variance was layout variance: which docks were open
    changed the GL widget size, which moved silhouette-boundary
    picks by sub-pixels.  The gate HOME is fresh and the screen is
    fixed (xvfb 1920x1080); pinning the window here makes that
    explicit instead of incidental.
    """
    mw = Gui.getMainWindow()
    if mw is not None:
        mw.resize(width, height)
        mw.show()
    Gui.updateGui()
    QTest.qWait(300)
    Gui.updateGui()
    try:
        view = Gui.ActiveDocument.ActiveView
        if view is not None and hasattr(view, "setAnimationEnabled"):
            view.setAnimationEnabled(False)
    except Exception:
        pass
    return mw


def selection_snapshot():
    sel = []
    try:
        for so in Gui.Selection.getSelectionEx():
            for sub in so.SubElementNames:
                sel.append((so.Object.Name, sub))
    except Exception:
        pass
    return sel


def _project(point3d):
    view = Gui.ActiveDocument.ActiveView
    px = view.getPointOnViewport(point3d)
    try:
        x, y = int(px[0]), int(px[1])
    except Exception:
        x, y = int(px.x), int(px.y)
    widget = gl_widget()
    h = widget.height() if widget is not None else 1080
    w = widget.width() if widget is not None else 1920
    if w < h:
        # Portrait GL: see sketch gates to_gl_local correction.
        k = w / float(h)
        x = w / 2.0 + (x - w / 2.0) * k
        y = h / 2.0 + (y - h / 2.0) * k
    return x, h - y


def _settle_projection(point3d, timeout=3.0):
    """Wait until widget size + projection are stable across samples.

    A dock resize queued during a plain sleep is not reflected in
    getPointOnViewport; sampling with event pumping until two
    consecutive projections agree closes that hole.
    """
    end = time.time() + timeout
    last = None
    stable = 0
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(100)
        Gui.updateGui()
        widget = gl_widget()
        size = (widget.width(), widget.height()) if widget else None
        try:
            sig = (size, _project(point3d))
        except Exception:
            sig = (size, None)
        if sig == last:
            stable += 1
            if stable >= 2:
                return sig[1]
        else:
            stable = 0
            last = sig
    return last[1] if last else None


# Perpendicular-first jitter ladder (pixels).  Edge picks sit on a
# silhouette boundary; stepping across the boundary is what changes
# the resolved kind, stepping along it mostly does not.
_JITTER = [(0, 0), (2, 0), (-2, 0), (0, 2), (0, -2),
           (4, 0), (-4, 0), (0, 4), (0, -4),
           (3, 3), (-3, -3), (3, -3), (-3, 3)]


def _panel_state(panel):
    if panel is None:
        return ""
    bits = []
    for attr in ("_edges", "_faces", "_face", "_face_profile",
                 "_ref_lines", "_from_sketch"):
        if hasattr(panel, attr):
            try:
                bits.append("%s=%r" % (attr, getattr(panel, attr)))
            except Exception as exc:
                bits.append("%s=<%r>" % (attr, exc))
    return " ".join(bits)


def click_at_until(recorder, point3d, view="Top", predicate=None,
                   clear=None, panel=None, attempts=6, label=""):
    """Click a 3D point until ``predicate()`` holds.

    Unlike the old retry-on-empty click, a wrong-kind pick (face
    instead of edge) also retries: the panel pick is cleared via
    ``clear()`` (its Clear path -- a second canvas click would
    toggle), the projection is recomputed fresh, and the aim
    jitters across the boundary.  With no predicate, success is a
    non-empty selection (the old behaviour, kept for face-centre
    clicks that never flaked).

    Returns the final selection snapshot.  On failure, pick
    diagnostics land in the results file.
    """
    if predicate is None:
        predicate = lambda: bool(selection_snapshot())
    last_sel = []
    last_pixel = None
    for attempt in range(attempts):
        if attempt and clear is not None:
            try:
                clear()
            except Exception as exc:
                recorder.log("PICK-CLEAR-ERROR %s attempt=%d %r"
                             % (label, attempt, exc))
            Gui.updateGui()
            QTest.qWait(200)
        if attempt:
            # First attempt preserves the caller's selection state
            # (some gates rely on it); retries start clean so a
            # wrong-kind pick cannot satisfy the predicate stale.
            try:
                Gui.Selection.clearSelection()
            except Exception:
                pass
        v = Gui.ActiveDocument.ActiveView
        getattr(v, "view" + view)()
        v.fitAll()
        try:
            if hasattr(v, "setAnimationEnabled"):
                v.setAnimationEnabled(False)
        except Exception:
            pass
        pixel = _settle_projection(point3d)
        widget = gl_widget()
        if (widget is not None and pixel is not None
                and not (0 <= pixel[0] < widget.width()
                         and 0 <= pixel[1] < widget.height())):
            # A fit/camera transition can project far outside the
            # widget for a frame or two; never click there.
            recorder.log("PICK-DIAG %s attempt=%d pixel-out-of-bounds "
                         "point=%r pixel=%s gl=%sx%s"
                         % (label, attempt, point3d, pixel,
                            widget.width(), widget.height()))
            QTest.qWait(300)
            Gui.updateGui()
            pixel = _settle_projection(point3d)
            if not (0 <= pixel[0] < widget.width()
                    and 0 <= pixel[1] < widget.height()):
                # HX-1: fitAll frames the visible scene exactly, so
                # a silhouette-edge target can land a pixel or two
                # outside the widget (preview honesty shrank the
                # fitted bbox in the F9 hole gate).  Zoom the
                # orthographic camera out and re-project instead of
                # retrying the identical fit; the pick predicate
                # and check are unchanged.
                try:
                    cam = v.getCamera()
                    cam2 = re.sub(
                        r"(height\s+)([-+0-9.eE]+)",
                        lambda m: m.group(1) + repr(
                            float(m.group(2)) * 1.25),
                        cam, count=1)
                    if cam2 != cam:
                        v.setCamera(cam2)
                        Gui.updateGui()
                        pixel = _settle_projection(point3d)
                except Exception:
                    pass
            if not (0 <= pixel[0] < widget.width()
                    and 0 <= pixel[1] < widget.height()):
                continue
        if widget is None or pixel is None:
            recorder.log("PICK-DIAG %s attempt=%d no-widget-or-pixel "
                         "point=%r" % (label, attempt, point3d))
            continue
        dx, dy = _JITTER[min(attempt, len(_JITTER) - 1)]
        x, y = pixel[0] + dx, pixel[1] + dy
        last_pixel = (x, y)
        glob = widget.mapToGlobal(QtCore.QPoint(x, y))
        local = widget.mapFromGlobal(glob)
        QTest.mouseClick(widget, QtCore.Qt.LeftButton,
                         QtCore.Qt.NoModifier, local)
        # Panel picks are queued via QTimer.singleShot(0, ...); poll
        # the predicate through the event loop instead of sleeping.
        if poll(predicate, timeout=2.0, step=0.05):
            # Panel pick handlers are queued (QTimer.singleShot);
            # selection can satisfy the predicate before the panel
            # has processed the pick (overlay, profile, status).
            # Settle through the event loop before returning, as
            # the old click's fixed sleep did implicitly.
            QTest.qWait(400)
            Gui.updateGui()
            return selection_snapshot()
        last_sel = selection_snapshot()
        recorder.log(
            "PICK-DIAG %s attempt=%d point=%r pixel=%s jitter=%s "
            "gl=%sx%s sel=%s %s"
            % (label, attempt, point3d, last_pixel, (dx, dy),
               widget.width(), widget.height(), last_sel,
               _panel_state(panel)))
    return last_sel
