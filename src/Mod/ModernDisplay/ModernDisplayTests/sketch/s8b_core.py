# s8b_core.py — Modern Display sketch S8b headless core checks (FreeCADCmd).
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved).
#   HOME=/tmp/s8b-home build/debug/bin/FreeCADCmd /tmp/s8b_core.py
# S8b DoD (plan §S8b): every inferred action appears in the log with
# its rule (manager-level, GUI gate); Undo reverts exactly that
# action and nothing else; each decline level suppresses exactly its
# scope and no wider; No+++ survives a restart; the log is
# inspectable while sketching without leaving the sketch (GUI gate).
# This file gates the headless engine: constraint signatures +
# find-by-signature (index-shift-proof), revert_inference (exact
# revert, undoable, never-guess), the three suppression stores
# (feature set / document property incl. save-load / user parameter
# incl. a real cross-process restart read), suppression gating in
# apply_snap_inference, and the suppressed hint text.
import math
import os
import subprocess
import sys

import FreeCAD as App
import Part
import Sketcher

sys.path.insert(0, "/mnt/data8tb/freecad-dev/freecad-26.3/"
                   "build/debug/Mod/ModernDisplay")
import ModernDisplaySketch as S

FREECADCMD = ("/mnt/data8tb/freecad-dev/freecad-26.3/"
              "build/debug/bin/FreeCADCmd")
PASS = []
FAIL = []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print("CHECK %s %s %s" % ("PASS" if cond else FAIL, name, extra))


def pt_near(a, b, tol=0.05):
    try:
        return (App.Vector(a).sub(App.Vector(b))).Length <= tol
    except Exception:
        return False


def count_type(sk, ctype):
    return sum(1 for c in sk.Constraints if c.Type == ctype)


def fresh_sketch(doc, name="Sketch"):
    return doc.addObject("Sketcher::SketchObject", name)


def main():
    doc = App.newDocument("s8bcore")

    # --- fixture: line0 (0,0)-(30,0); line1 (15,-20)-(15,20);
    # circle2 centre (60,0) r10; line3 (0,40)-(40,40).
    sk = fresh_sketch(doc, "S8b")
    g0 = sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0),
                                         App.Vector(30, 0, 0)), False)
    g1 = sk.addGeometry(Part.LineSegment(App.Vector(15, -20, 0),
                                         App.Vector(15, 20, 0)), False)
    g2 = sk.addGeometry(Part.Circle(App.Vector(60, 0, 0),
                                    App.Vector(0, 0, 1), 10.0), False)
    g3 = sk.addGeometry(Part.LineSegment(App.Vector(0, 40, 0),
                                         App.Vector(40, 40, 0)), False)
    sk.solve()
    check("s8b_fixture_geos", len(sk.Geometry) == 4,
          "n=%d" % len(sk.Geometry))

    # --- signatures: apply endpoint + midpoint inferences -------------
    # New line geo 4, start on line0's end (30,0); end on line1's
    # midpoint (15,0)... use a fresh line placed by hand: geo 4
    # (30,0)-(45,0); snap its start to line0's endpoint.
    g4 = sk.addGeometry(Part.LineSegment(App.Vector(30, 0, 0),
                                         App.Vector(45, 0, 0)), False)
    snap_ep = {"rule": "snap-endpoint", "kind": "endpoint",
               "refs": {"point": (g0, 2)}}
    res_ep = S.apply_snap_inference(sk, snap_ep, g4, 1)
    check("s8b_ep_applied", len(res_ep["applied"]) == 1
          and res_ep["applied"][0]["rule"] == "infer-coincident",
          "res=%r" % (res_ep,))
    check("s8b_ep_suppressed_flag", res_ep.get("suppressed") is False)
    sigs = res_ep["applied"][0].get("signatures") or []
    check("s8b_ep_signature_recorded", len(sigs) == 1
          and sigs[0][0] == "Coincident"
          and sigs[0][1] == g4 and sigs[0][3] == g0,
          "sig=%r" % (sigs,))
    idx = res_ep["applied"][0]["indices"][0]
    check("s8b_find_by_hint",
          S.find_constraint_by_signature(sk, sigs[0], hint=idx) == idx)
    check("s8b_find_by_scan",
          S.find_constraint_by_signature(sk, sigs[0]) == idx)
    check("s8b_find_missing",
          S.find_constraint_by_signature(
              sk, ("Coincident", 99, 1, 98, 1, -2000, 0)) is None)

    # Midpoint inference on a second line: geo 5 (15,0)-(15,25),
    # start on line1's midpoint.
    g5 = sk.addGeometry(Part.LineSegment(App.Vector(15, 0, 0),
                                         App.Vector(15, 25, 0)), False)
    snap_mid = {"rule": "snap-midpoint", "kind": "midpoint",
                "refs": {"line": g1}}
    res_mid = S.apply_snap_inference(sk, snap_mid, g5, 1)
    check("s8b_mid_applied", len(res_mid["applied"]) == 1
          and res_mid["applied"][0]["rule"] == "infer-midpoint",
          "res=%r" % (res_mid,))
    n_con = len(sk.Constraints)
    check("s8b_two_inferences", n_con == 2, "n=%d" % n_con)

    # --- revert: exactly the midpoint action, nothing else ------------
    p4_before = (sk.getPoint(g4, 1), sk.getPoint(g4, 2))
    p5_before = (sk.getPoint(g5, 1), sk.getPoint(g5, 2))
    out = S.revert_inference(sk, res_mid)
    check("s8b_revert_mid_removed", out == {"removed": 1, "missing": 0},
          "out=%r" % (out,))
    check("s8b_revert_mid_only",
          count_type(sk, "Symmetric") == 0
          and count_type(sk, "Coincident") == 1,
          "n=%d" % len(sk.Constraints))
    check("s8b_revert_geometry_untouched",
          pt_near(sk.getPoint(g4, 1), p4_before[0])
          and pt_near(sk.getPoint(g4, 2), p4_before[1])
          and pt_near(sk.getPoint(g5, 1), p5_before[0])
          and pt_near(sk.getPoint(g5, 2), p5_before[1]))
    check("s8b_revert_solve_ok", sk.solve() == 0)
    # Reverting again: already gone -> missing, nothing removed.
    out2 = S.revert_inference(sk, res_mid)
    check("s8b_revert_again_noop",
          out2 == {"removed": 0, "missing": 1}, "out=%r" % (out2,))
    # The revert itself is undoable: undo restores the Midpoint.
    doc.undo()
    check("s8b_revert_is_undoable",
          count_type(sk, "Symmetric") == 1
          and len(sk.Constraints) == 2,
          "n=%d" % len(sk.Constraints))
    # res_mid's recorded signature is still valid: the undo
    # restored the very constraint it describes.
    check("s8b_restored_signature_matches",
          S.find_constraint_by_signature(
              sk, res_mid["applied"][0]["signatures"][0]) is not None)

    # --- index shift: revert A after B was removed ----------------------
    # Current constraints: [Coincident(ep, idx 0), Symmetric(mid, 1)]
    # (order may vary — find by signature, not position).
    out_a = S.revert_inference(sk, res_ep)
    check("s8b_revert_ep_removed", out_a["removed"] == 1,
          "out=%r" % (out_a,))
    # The midpoint constraint is now at index 0 (it shifted); the
    # recorded signature must still find it.
    sig_mid = res_mid["applied"][0]["signatures"][0]
    found = S.find_constraint_by_signature(sk, sig_mid)
    check("s8b_shifted_signature_finds",
          found is not None and found == 0,
          "found=%r sig=%r" % (found, sig_mid))
    out_b = S.revert_inference(sk, res_mid)
    check("s8b_revert_shifted_removed", out_b["removed"] == 1,
          "out=%r" % (out_b,))
    check("s8b_all_reverted", len(sk.Constraints) == 0,
          "n=%d" % len(sk.Constraints))

    # --- never-guess: indices without signatures are not deleted -------
    g6 = sk.addGeometry(Part.LineSegment(App.Vector(0, 50, 0),
                                         App.Vector(20, 50, 0)), False)
    idx6 = sk.addConstraint(Sketcher.Constraint("Horizontal", g6))
    sk.solve()
    fake = {"applied": [{"rule": "infer-coincident",
                         "indices": [idx6], "signatures": []}]}
    out_fake = S.revert_inference(sk, fake)
    check("s8b_never_guess", out_fake == {"removed": 0, "missing": 1}
          and len(sk.Constraints) == 1, "out=%r" % (out_fake,))
    sk.delConstraint(idx6)
    sk.solve()

    # --- suppression gating in apply_snap_inference ---------------------
    g7 = sk.addGeometry(Part.LineSegment(App.Vector(30, 0, 0),
                                         App.Vector(45, 0, 0)), False)
    res_sup = S.apply_snap_inference(
        sk, snap_ep, g7, 1,
        is_suppressed=lambda r: r == "snap-endpoint")
    check("s8b_gated_suppressed", res_sup.get("suppressed") is True
          and res_sup["applied"] == [],
          "res=%r" % (res_sup,))
    check("s8b_gated_sketch_untouched",
          len(sk.Constraints) == 0, "n=%d" % len(sk.Constraints))
    res_open = S.apply_snap_inference(
        sk, snap_ep, g7, 1,
        is_suppressed=lambda r: r == "snap-midpoint")
    check("s8b_gated_other_rule_applies",
          res_open.get("suppressed") is False
          and len(res_open["applied"]) == 1,
          "res=%r" % (res_open,))
    check("s8b_gated_applies_one", len(sk.Constraints) == 1)

    # --- hint text: suppressed vs inferred ------------------------------
    hint_open = S._s8_snap_hint_text(sk, snap_ep, suppressed=False)
    hint_sup = S._s8_snap_hint_text(sk, snap_ep, suppressed=True)
    check("s8b_hint_inferred", "inferred" in hint_open
          and "suppressed" not in hint_open, "hint=%r" % hint_open)
    check("s8b_hint_suppressed", "suppressed" in hint_sup
          and "inferred" not in hint_sup, "hint=%r" % hint_sup)

    # --- document store (No++) -------------------------------------------
    check("s8b_doc_empty_initially",
          S.doc_suppressed_rules(doc) == [])
    check("s8b_doc_suppress",
          S.doc_suppress_rule(doc, "snap-midpoint") is True)
    check("s8b_doc_listed",
          S.doc_suppressed_rules(doc) == ["snap-midpoint"])
    check("s8b_doc_scope",
          S.suppression_scope("snap-midpoint", doc=doc) == "document")
    check("s8b_doc_other_rule_free",
          S.suppression_scope("snap-endpoint", doc=doc) is None)
    check("s8b_doc_suppress_idempotent",
          S.doc_suppress_rule(doc, "snap-midpoint") is True
          and S.doc_suppressed_rules(doc) == ["snap-midpoint"])
    # Save / load round-trip: the suppression survives the part.
    path = "/tmp/s8b-core-doc.FCStd"
    try:
        os.remove(path)
    except Exception:
        pass
    doc.saveAs(path)
    App.closeDocument(doc.Name)
    doc2 = App.openDocument(path)
    check("s8b_doc_survives_reload",
          S.doc_suppressed_rules(doc2) == ["snap-midpoint"])
    check("s8b_doc_scope_after_reload",
          S.suppression_scope("snap-midpoint", doc=doc2) == "document")
    check("s8b_doc_unsuppress",
          S.doc_unsuppress_rule(doc2, "snap-midpoint") is True
          and S.doc_suppressed_rules(doc2) == [])
    check("s8b_doc_scope_after_unsuppress",
          S.suppression_scope("snap-midpoint", doc=doc2) is None)
    doc = doc2

    # --- feature (session) scope -----------------------------------------
    check("s8b_feature_scope",
          S.suppression_scope("snap-midpoint",
                              session_suppressed={"snap-midpoint"})
          == "feature")
    check("s8b_feature_empty",
          S.suppression_scope("snap-midpoint",
                              session_suppressed=set()) is None)
    S.doc_suppress_rule(doc, "snap-midpoint")
    check("s8b_scopes_both",
          S.suppression_scopes("snap-midpoint", doc=doc,
                               session_suppressed={"snap-midpoint"})
          == ["document", "feature"])
    check("s8b_scope_widest_is_document",
          S.suppression_scope("snap-midpoint", doc=doc,
                              session_suppressed={"snap-midpoint"})
          == "document")
    S.doc_unsuppress_rule(doc, "snap-midpoint")

    # --- never store (No+++) + real restart read -------------------------
    check("s8b_never_empty_initially",
          "snap-endpoint" not in S.never_suppressed_rules())
    check("s8b_never_suppress",
          S.never_suppress_rule("snap-endpoint") is True)
    check("s8b_never_listed",
          "snap-endpoint" in S.never_suppressed_rules())
    check("s8b_never_scope",
          S.suppression_scope("snap-endpoint") == "never")
    check("s8b_never_widest_over_document",
          S.suppression_scope("snap-endpoint", doc=doc,
                              session_suppressed={"snap-endpoint"})
          == "never")
    # Cross-process restart: a fresh FreeCADCmd reads the rule back.
    reader = "/tmp/s8b_param_reader.py"
    with open(reader, "w") as fh:
        fh.write("import sys\n"
                 "sys.path.insert(0, \"/mnt/data8tb/freecad-dev/"
                 "freecad-26.3/build/debug/Mod/ModernDisplay\")\n"
                 "import ModernDisplaySketch as S\n"
                 "print(\"S8B_PARAM_RESTART\", "
                 "\"snap-endpoint\" in S.never_suppressed_rules())\n")
    env = dict(os.environ)
    proc = subprocess.run([FREECADCMD, reader], env=env,
                          capture_output=True, text=True, timeout=120)
    check("s8b_never_survives_restart",
          "S8B_PARAM_RESTART True" in proc.stdout,
          "out=%r" % (proc.stdout[-300:],))
    check("s8b_never_unsuppress",
          S.never_unsuppress_rule("snap-endpoint") is True
          and "snap-endpoint" not in S.never_suppressed_rules())
    check("s8b_never_scope_after_unsuppress",
          S.suppression_scope("snap-endpoint") is None)

    try:
        App.closeDocument(doc.Name)
    except Exception:
        pass
    try:
        os.remove(path)
    except Exception:
        pass
    try:
        os.remove(reader)
    except Exception:
        pass
    print("S8B_CORE_RESULT PASS=%d FAIL=%d %s"
          % (len(PASS), len(FAIL), FAIL))


main()
