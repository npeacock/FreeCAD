# skh1_core.py — SK-H1 one-click sketch cleanup, headless core checks
# Canonical copy: ModernDisplayTests/sketch/ (R-1 preserved).
# (FreeCADCmd).
#   rm -f /tmp/skh1_core_done
#   HOME=/tmp/skh1-home build/debug/bin/FreeCADCmd /tmp/skh1_core.py
# SK-H1 DoD (brief §5): the bounded loop removes exactly the
# solver-reported extras (6 in 3 passes on the scoping fixture), the
# report names each removal by list number + content + which kept
# twin still holds the size, DoF never moves, geometry is
# byte-identical, a second cleanup is a no-op, per-row Undo re-adds
# exactly that constraint (tuple first, saved-object fallback),
# conflicting sketches refuse with the disagreeing pair named,
# partials are never deleted (only listed), the Pad that read
# invalid builds at the analytic volume after cleanup, the 10-pass
# cap rolls back, and the D8 toggle survives a restart.
# Fixture is the scoping fixture verbatim (sk_health_probe3.py):
# 44x44 square + circle r10 fully inside at (22,22), 14 base + 6
# extras. Expected values were measured in skh1_probe5/6, not assumed.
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
import ModernDisplaySketchCore as SCore

FREECADCMD = ("/mnt/data8tb/freecad-dev/freecad-26.3/"
              "build/debug/bin/FreeCADCmd")
MARKER = "/tmp/skh1_core_done"
RESULTS = open("/tmp/skh1_core.results", "w")
PASS = []
FAIL = []

# The scoping fixture, verbatim from sk_health_probe3.py.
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
PAD_VOLUME = (44 * 44 - math.pi * 100) * 10  # 16218.407346...


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    line = "CHECK %s %s %s" % ("PASS" if cond else FAIL, name, extra)
    print(line, flush=True)
    RESULTS.write(line + "\n")
    RESULTS.flush()


def square_circle(doc, name, cx=22, cy=22, r=10):
    sk = doc.addObject("Sketcher::SketchObject", name)
    sk.addGeometry(Part.LineSegment(App.Vector(0, 0, 0),
                                    App.Vector(44, 0, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(44, 0, 0),
                                    App.Vector(44, 44, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(44, 44, 0),
                                    App.Vector(0, 44, 0)), False)
    sk.addGeometry(Part.LineSegment(App.Vector(0, 44, 0),
                                    App.Vector(0, 0, 0)), False)
    sk.addGeometry(Part.Circle(App.Vector(cx, cy, 0),
                               App.Vector(0, 0, 1), r), False)
    return sk


def build_fixture(doc, name):
    sk = square_circle(doc, name)
    for args in BASE + EXTRAS:
        sk.addConstraint(Sketcher.Constraint(*args))
    return sk


def geom_sig(sk):
    out = []
    for g in sk.Geometry:
        if isinstance(g, Part.LineSegment):
            out.append(("L", round(g.StartPoint.x, 9),
                        round(g.StartPoint.y, 9),
                        round(g.EndPoint.x, 9), round(g.EndPoint.y, 9)))
        elif isinstance(g, Part.Circle):
            out.append(("C", round(g.Center.x, 9), round(g.Center.y, 9),
                        round(g.Radius, 9)))
        else:
            out.append((str(type(g)),))
    return out


def con_sig(sk):
    """Multiset of constraint field-signatures (order-free)."""
    out = []
    for con in sk.Constraints:
        try:
            v = float(con.Value) if con.Type in S._DIMENSIONAL_TYPES \
                else None
        except Exception:
            v = None
        out.append((str(con.Type), int(con.First), int(con.FirstPos),
                    int(con.Second), int(con.SecondPos),
                    int(con.Third), int(con.ThirdPos), v,
                    bool(con.Driving)))
    return sorted(out, key=repr)


def rec_sig(rec):
    return (rec["type"], rec["first"], rec["first_pos"],
            rec["second"], rec["second_pos"], rec["third"],
            rec["third_pos"], rec["value"], rec["driving"])


def multiset_minus(items, removed):
    items = list(items)
    for r in removed:
        try:
            items.remove(r)
        except ValueError:
            pass
    return items


def pad_volume_or_raise(pad):
    return pad.Shape.Volume


def main():
    if os.path.exists(MARKER):
        return
    open(MARKER, "w").write("skh1-core")
    doc = App.newDocument("skh1core")

    # --- fixture + loop ----------------------------------------------
    sk = build_fixture(doc, "A")
    sk.solve()
    st = S.sketch_health_state(sk)
    check("skh1_fixture", len(sk.Constraints) == 20
          and st["dof"] == 0 and st["rc"] == -2
          and st["redundant"] == [7, 10, 18]
          and not st["conflicting"] and not st["partial"]
          and not st["malformed"],
          "dof=%s rc=%s red=%s" % (st["dof"], st["rc"],
                                    st["redundant"]))
    before_geom = geom_sig(sk)
    before_cons = con_sig(sk)
    res = S.cleanup_sketch(sk)
    check("skh1_loop", res["ok"] and res["passes"] == 3
          and len(res["removed"]) == 6
          and res["dof_before"] == 0 and res["dof_after"] == 0,
          "passes=%s removed=%s" % (res["passes"], len(res["removed"])))
    check("skh1_removed_descriptions",
          [r["description"] for r in res["removed"]] == [
              "#7 Horizontal", "#10 DistanceX 44.0000 mm",
              "#18 Radius 10.0000 mm", "#15 DistanceX 44.0000 mm",
              "#16 Horizontal", "#15 DistanceX 44.0000 mm"],
          str([r["description"] for r in res["removed"]]))
    check("skh1_notes",
          [r["note"] for r in res["removed"]] == [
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
              "the other constraints together."],
          str([r["note"] for r in res["removed"]]))
    # The two "#15 DistanceX" notes differ only by the gloss.
    check("skh1_notes_disambiguated",
          res["removed"][3]["note"] != res["removed"][5]["note"]
          and "(line from (0, 0) to (44, 0))" in res["removed"][3]["note"]
          and "(line from (44, 44) to (0, 44))"
          in res["removed"][5]["note"])
    check("skh1_twin_radius",
          res["removed"][2]["twin_index"] == 10
          and res["removed"][2]["twin_description"]
          == "#10 Radius 10.0000 mm",
          "twin=%s %s" % (res["removed"][2]["twin_index"],
                           res["removed"][2]["twin_description"]))
    check("skh1_twin_none_others",
          all(r["twin_index"] is None
              for i, r in enumerate(res["removed"]) if i != 2),
          str([(i, r["twin_index"])
               for i, r in enumerate(res["removed"])]))
    check("skh1_geometry_identical", geom_sig(sk) == before_geom)
    check("skh1_only_deletes",
          multiset_minus(before_cons,
                         [rec_sig(r) for r in res["removed"]])
          == con_sig(sk),
          "final n=%d" % len(sk.Constraints))
    st_after = S.sketch_health_state(sk)
    check("skh1_clean_after", st_after["rc"] == 0
          and st_after["dof"] == 0 and not st_after["redundant"]
          and len(sk.Constraints) == 14,
          "rc=%s dof=%s n=%s" % (st_after["rc"], st_after["dof"],
                                  len(sk.Constraints)))
    res2 = S.cleanup_sketch(sk)
    check("skh1_second_noop", res2["ok"] and not res2["removed"]
          and res2["passes"] == 0
          and res2["notice"] == "Nothing to clean up.",
          "notice=%r" % res2["notice"])

    # --- readout wording ----------------------------------------------
    text, can_clean, reason = S.health_readout(sk)
    check("skh1_readout_clean",
          text == "Fully fixed — nothing in this sketch can move."
          and can_clean is False and reason == "Nothing to clean up",
          "text=%r" % text)
    sk_red = build_fixture(doc, "Ared")
    sk_red.solve()
    text, can_clean, reason = S.health_readout(sk_red)
    check("skh1_readout_redundant",
          text.startswith("This sketch is orange because 3 constraints "
                          "are extra — not because anything is broken.")
          and "Fully fixed — nothing in this sketch can move." in text
          and text.count("orange") == 1
          and can_clean is True and reason == "",
          "text=%r" % text)

    # --- re-add: tuple for every fixture record ------------------------
    for rec in res["removed"]:
        idx, method = S._readd_constraint(sk, rec)
        ok = (idx is not None
              and S._constraint_record_matches(sk, idx, rec))
        check("skh1_readd_tuple_%s" % rec["description"].replace(
            " ", "_").replace(".", "p"),
            method == "tuple" and ok, "method=%s ok=%s"
            % (method, ok))
        if idx is not None:
            sk.delConstraint(idx)
            sk.solve()
    check("skh1_readd_restores", len(sk.Constraints) == 14
          and S.sketch_health_state(sk)["rc"] == 0)

    # --- re-add: saved-object fallback (fault injection) ---------------
    rec0 = res["removed"][0]
    idx0, method0 = S._readd_constraint(sk, rec0)
    if idx0 is not None:
        sk.delConstraint(idx0)
        sk.solve()
    # R-18 slice 25: _readd_constraint lives in SketchCore,
    # so the fault injection patches the defining module,
    # not the Sketch shim name.
    orig_args = SCore._constraint_args_from_record

    def _boom(record):
        raise RuntimeError("sabotaged tuple path")

    SCore._constraint_args_from_record = _boom
    try:
        idx1, method1 = S._readd_constraint(sk, rec0)
    finally:
        SCore._constraint_args_from_record = orig_args
    ok1 = (idx1 is not None
           and S._constraint_record_matches(sk, idx1, rec0))
    check("skh1_readd_fallback", method1 == "saved-object" and ok1,
          "method=%s ok=%s" % (method1, ok1))
    if idx1 is not None:
        sk.delConstraint(idx1)
        sk.solve()

    # --- load-bearing contrast -----------------------------------------
    sk2 = square_circle(doc, "A14b")
    for args in BASE:
        sk2.addConstraint(Sketcher.Constraint(*args))
    sk2.solve()
    check("skh1_loadbearing_base", S.sketch_health_state(sk2)["dof"] == 0
          and not S.sketch_health_state(sk2)["redundant"])
    sk2.delConstraint(9)  # 0-based 9 = #10 DistanceX bottom
    sk2.solve()
    check("skh1_loadbearing_delete",
          S.sketch_health_state(sk2)["dof"] == 1,
          "dof=%s" % S.sketch_health_state(sk2)["dof"])

    # --- Pad: invalid across 3 recomputes, exact volume after ---------
    skb = build_fixture(doc, "B")
    skb.solve()
    body = doc.addObject("PartDesign::Body", "BodyB")
    body.addObject(skb)
    pad = body.newObject("PartDesign::Pad", "PadB")
    pad.Profile = skb
    pad.Length = 10.0
    invalid = 0
    for _ in range(3):
        doc.recompute()
        try:
            pad_volume_or_raise(pad)
        except Exception:
            invalid += 1
    check("skh1_pad_invalid_before", invalid == 3,
          "invalid=%d/3" % invalid)
    resb = S.cleanup_sketch(skb)
    doc.recompute()
    vol = None
    try:
        vol = pad.Shape.Volume
    except Exception as exc:
        vol = None
    check("skh1_pad_volume_after",
          resb["ok"] and vol is not None
          and abs(vol - PAD_VOLUME) < 1e-3 and pad.isValid(),
          "vol=%s expected=%s" % (vol, PAD_VOLUME))

    # --- conflict refusal: pair named, sketch untouched -----------------
    skc = square_circle(doc, "C")
    for args in BASE:
        skc.addConstraint(Sketcher.Constraint(*args))
    skc.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, 50.0))
    skc.solve()
    stc = S.sketch_health_state(skc)
    check("skh1_conflict_state", stc["rc"] == -4
          and stc["conflicting"] == [10, 15],
          "rc=%s conf=%s" % (stc["rc"], stc["conflicting"]))
    check("skh1_conflict_pair",
          S._conflict_pair(skc, stc["conflicting"]) == (10, 15))
    resc = S.cleanup_sketch(skc)
    check("skh1_conflict_refusal",
          resc["ok"] is False
          and resc["refusal"]["kind"] == "conflict"
          and "#10 DistanceX 44.0000 mm and #15 DistanceX 50.0000 mm"
          in resc["refusal"]["text"]
          and len(skc.Constraints) == 15,
          "refusal=%r" % (resc.get("refusal") or {}).get("text"))
    text, can_clean, reason = S.health_readout(skc)
    check("skh1_conflict_readout",
          "#10 DistanceX 44.0000 mm and #15 DistanceX 50.0000 mm"
          in text and can_clean is False
          and reason == "Can't clean up — 2 dimensions disagree.",
          "text=%r reason=%r" % (text, reason))

    # --- mocked states: malformed + conflict fallback + partial --------
    mock_malformed = {"rc": -5, "dof": 0, "redundant": [],
                      "conflicting": [], "partial": [],
                      "malformed": [3], "fully_constrained": False,
                      "n_constraints": 5}
    check("skh1_malformed_mock",
          S.cleanup_refusal(skc, mock_malformed) is not None
          and "broken" in S.cleanup_refusal(skc, mock_malformed),
          repr(S.cleanup_refusal(skc, mock_malformed)))
    mock_conf = {"rc": -3, "dof": 0, "redundant": [],
                 "conflicting": [2, 5], "partial": [],
                 "malformed": [], "fully_constrained": False,
                 "n_constraints": 5}
    check("skh1_conflict_mock",
          "#2 Coincident and #5 Horizontal"
          in (S.cleanup_refusal(skc, mock_conf) or ""),
          repr(S.cleanup_refusal(skc, mock_conf)))
    mock_partial = {"rc": 0, "dof": 0, "redundant": [],
                    "conflicting": [], "partial": [3],
                    "malformed": [], "fully_constrained": True,
                    "n_constraints": 5}
    text, can_clean, reason = S.health_readout_for_state(skc,
                                                         mock_partial)
    check("skh1_partial_listed",
          "partly held by another constraint — left alone." in text
          and can_clean is False,
          "text=%r" % text)

    # --- cap: max_passes=1 rolls everything back -----------------------
    sk1 = build_fixture(doc, "A1")
    sk1.solve()
    res1 = S.cleanup_sketch(sk1, max_passes=1)
    st1 = S.sketch_health_state(sk1)
    check("skh1_cap_rollback", res1["ok"] is False
          and not res1["removed"] and len(sk1.Constraints) == 20
          and st1["dof"] == 0 and st1["redundant"] == [7, 10, 18],
          "ok=%s n=%s red=%s" % (res1["ok"], len(sk1.Constraints),
                                  st1["redundant"]))

    # --- D8 toggle: in-process + across a restart ----------------------
    S.set_sketch_health_enabled(False)
    check("skh1_d8_off", S.sketch_health_enabled() is False)
    reader = "/tmp/skh1_param_reader.py"
    with open(reader, "w") as f:
        f.write("import sys\n"
                "sys.path.insert(0, \"/mnt/data8tb/freecad-dev/"
                "freecad-26.3/build/debug/Mod/ModernDisplay\")\n"
                "import ModernDisplaySketch as S\n"
                "print(\"SKH1_PARAM\", S.sketch_health_enabled(), "
                "flush=True)\n")
    env = dict(os.environ)
    proc = subprocess.run([FREECADCMD, reader], env=env,
                          capture_output=True, text=True, timeout=120)
    check("skh1_d8_restart_off", "SKH1_PARAM False" in proc.stdout,
          "out=%r" % (proc.stdout[-200:],))
    S.set_sketch_health_enabled(True)
    check("skh1_d8_on", S.sketch_health_enabled() is True)
    proc = subprocess.run([FREECADCMD, reader], env=env,
                          capture_output=True, text=True, timeout=120)
    check("skh1_d8_restart_on", "SKH1_PARAM True" in proc.stdout,
          "out=%r" % (proc.stdout[-200:],))
    try:
        os.remove(reader)
    except Exception:
        pass

    try:
        App.closeDocument(doc.Name)
    except Exception:
        pass
    print("SKH1_CORE_RESULT PASS=%d FAIL=%d %s"
          % (len(PASS), len(FAIL), FAIL), flush=True)
    RESULTS.write("SKH1_CORE_RESULT PASS=%d FAIL=%d %s\n"
                  % (len(PASS), len(FAIL), FAIL))
    RESULTS.close()


main()
