"""External runner for the Modern Display GUI gates.

Runs each verifier in its own FreeCAD GUI process (xvfb, fresh
HOME), then checks the result marker AND the recorded check names
against check_manifest.json.  A script that crashes, times out,
produces no marker, or executes fewer/more checks than the
manifest is a loud failure here even if its own PASS count looks
fine -- that is the R-1 gate-trust contract.

Usage:
  python3 run_gui_gates.py --freecad build/debug/bin/FreeCAD \
      [--suite f0|walkthrough|sketch|sketch-all|r2|r4|asm0|hx1|r12|r13|r14|r15|r16|r17|r18|r19|all] [--only NAME] \
      [--repeat N] [--timeout SECONDS] [--log-dir DIR]

Exit code 0 only when every selected script is green and
manifest-exact on every repeat.
"""

import argparse
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))

SUITES = {
    "f0": [("verify_f0_gui", "verify_f0_gui.py", "f0_gui")],
    "walkthrough": [("verify_final_walk", "verify_final_walk.py",
                     "walkthrough")],
    # R-2 cross-restart: same script twice against one shared
    # HOME (pin in process 1, verify in process 2).
    "r2": [("verify_r2_restart_pin", "verify_r2_restart.py",
            "r2_restart_pin"),
           ("verify_r2_restart_check", "verify_r2_restart.py",
            "r2_restart_check")],
    # R-4 cross-restart: same shared-HOME pattern for the quick
    # bar's per-mode shown subsets (pin via Add… picker in
    # process 1, verify on the bar in process 2).
    "r4": [("verify_r4_restart_pin", "verify_r4_restart.py",
            "r4_restart_pin"),
           ("verify_r4_restart_check", "verify_r4_restart.py",
            "r4_restart_check")],
    # ASM-0 assembly baseline: desired-behaviour checks with an
    # exact known-failing set in the manifest (flips per ASM
    # piece); any change better or worse is loud.
    "asm0": [("verify_asm0_gui", "verify_asm0_gui.py", "asm0_gui")],
    # HX-1 hands-on defect gates (2026-12-12 video sequence).
    "hx1": [("verify_hx1_gui", "verify_hx1_gui.py", "hx1_gui")],
    "r12": [("verify_r12_gui", "verify_r12_gui.py", "r12_gui")],
    # R-13 settings home + first-run teaching, plus the
    # cross-restart shown-flag gate (shared HOME, two phases).
    "r13": [("verify_r13_gui", "verify_r13_gui.py", "r13_gui"),
            ("verify_r13_restart_first", "verify_r13_restart.py",
             "r13_restart_first"),
            ("verify_r13_restart_second", "verify_r13_restart.py",
             "r13_restart_second")],
    # R-14 assumption log for guided panels.
    "r14": [("verify_r14_gui", "verify_r14_gui.py", "r14_gui")],
    # R-15 transaction safety sweep.
    "r15": [("verify_r15_gui", "verify_r15_gui.py", "r15_gui")],
    # R-16 one parameter engine.
    "r16": [("verify_r16_gui", "verify_r16_gui.py", "r16_gui")],
    # R-17 seam tidy.
    "r17": [("verify_r17_gui", "verify_r17_gui.py", "r17_gui")],
    # R-18 file splits, slices 1-44 (packs, delete guard +
    # toggles, then selection, then the Gui command classes
    # + _show_dialog (slice 43), out of Cmd behind shims; then
    # the Guided F12/F8/F7 headless cluster, the Piece 2
    # revolve core, the sketch helpers, the document/Body
    # helpers, the close-gaps helper, the guided Pocket
    # core helpers, the guided pattern / mirror core
    # helpers, the guided offset-plane helpers, the
    # guided split cluster, the hole thread table and
    # the guided Hole core helpers and the hole
    # presets + multi-thickness pair and the profile /
    # tool core helpers and the Loft / Sweep core
    # helpers and the Fillet / Chamfer / Shell
    # tangent-chain and closed-loop helpers and
    # the Fillet / Chamfer / Shell face / base
    # helpers and create functions and the
    # edit-snapshot helpers-first subset plus
    # midplane pair and the removed-volume trio
    # + warn / scrub pair (slice 44, final; warn /
    # scrub implementation in the new headless
    # ModernDisplayRollback leaf) out
    # of Guided;
    # then the S6 spline headless
    # core, the HX-1 sketch-contrast cluster, the core
    # status / plane-pick / grid+snap cluster, the S2
    # dimension parse/spec cluster, the dimension
    # apply/edit/driving engine, the S10 modify cluster,
    # the S11 offset/fillet/chamfer cluster and the S12
    # mirror/patterns/move/scale/copy cluster, the S7
    # constraint engine, the S8 snap/inference engine,
    # the S5 ellipse/slot/polygon/text create cluster,
    # the S3 live-box values cluster, the constraint
    # grey-out cluster, the tangent-arc helpers, the
    # S3 create cluster, the S4 circles/arcs cluster, the
    # S4 live-box values cluster, the S8b assumption-log
    # cluster, the parameters / drag cluster and the
    # SK-H1 sketch-health cleanup cluster, the
    # plane-entries helper and the S14 visibility
    # helpers-first subset (slice 41; slice_active /
    # set_slice stay in Sketch) out of Sketch).
    "r18": [("verify_r18_gui", "verify_r18_gui.py", "r18_gui")],
    # R-19 panel option parity.
    "r19": [("verify_r19_gui", "verify_r19_gui.py", "r19_gui")],
    # UI-1 modern chrome shell (default-off takeover).
    "ui1": [("verify_ui1_gui", "verify_ui1_gui.py", "ui1_gui")],
    # UI-2 ribbon sizing and panel collapse.
    "ui2": [("verify_ui2_gui", "verify_ui2_gui.py", "ui2_gui")],
    # UI-3 application bar.
    "ui3": [("verify_ui3_gui", "verify_ui3_gui.py", "ui3_gui")],
    # UI-4 browser completeness.
    "ui4": [("verify_ui4_gui", "verify_ui4_gui.py", "ui4_gui")],
    # UI-5 view cube and navigation bar.
    "ui5": [("verify_ui5_gui", "verify_ui5_gui.py", "ui5_gui")],
    # UI-6 contextual Sketch tab.
    "ui6": [("verify_ui6_gui", "verify_ui6_gui.py", "ui6_gui")],
    # UI-7 marking menu.
    "ui7": [("verify_ui7_gui", "verify_ui7_gui.py", "ui7_gui")],
    # UI-8 dialog placement and panel chrome.
    "ui8": [("verify_ui8_gui", "verify_ui8_gui.py", "ui8_gui")],
    # UI-9 drawn-by-us tool icons.
    "ui9": [("verify_ui9_gui", "verify_ui9_gui.py", "ui9_gui")],
    # UI-10 remaining tabs' tools.
    "ui10": [("verify_ui10_gui", "verify_ui10_gui.py",
              "ui10_gui")],
    # UI-11 assembly environment chrome.
    "ui11": [("verify_ui11_gui", "verify_ui11_gui.py",
              "ui11_gui")],
    "ui12": [("verify_ui12_gui", "verify_ui12_gui.py",
              "ui12_gui")],
    # Press Pull ribbon tool (shared marking-menu path).
    "presspull": [("verify_presspull_gui",
                   "verify_presspull_gui.py",
                   "presspull_gui")],
    # Q-ASM1 separate-file default for new components.
    "qasm1": [("verify_qasm1_gui", "verify_qasm1_gui.py",
               "qasm1_gui")],
    # Contact sets: stop-at-contact drive/drag, persistence,
    # D8 off = UI-11 exactly.
    "contact": [("verify_contact_gui",
                 "verify_contact_gui.py", "contact_gui")],
    # Configurations: named variants table, switching,
    # persistence, D8 off = disabled Configure exactly.
    "config": [("verify_config_gui",
                "verify_config_gui.py", "config_gui")],
    # Hands-on chrome fixes: banner, cube, timeline,
    # application bar, body eye, at 1920 and 1366.
    "handson": [("verify_handson_gui",
                 "verify_handson_gui.py", "handson_gui")],
}

# Restart suites share one HOME per suite per repeat; the phase
# travels in the named environment variable.
RESTART_SUITES = {
    "r2_restart": "MODERN_R2_PHASE",
    "r4_restart": "MODERN_R4_PHASE",
    "r13_restart": "MODERN_R13_PHASE",
}


def restart_spec(section):
    """(home key, phase env var) for a restart section, or None."""
    for prefix, env_name in RESTART_SUITES.items():
        if section.startswith(prefix + "_"):
            return prefix, env_name
    return None


def load_manifest():
    with open(os.path.join(HERE, "check_manifest.json"),
              encoding="utf-8") as fh:
        return json.load(fh)


def sketch_scripts(manifest, trusted_only=True):
    out = []
    for name, spec in sorted(manifest.get("sketch", {})
                             .get("scripts", {}).items()):
        if trusted_only and not spec.get("trusted"):
            continue
        out.append((name, os.path.join("sketch", spec["file"]),
                    "sketch:" + name))
    return out


def sketch_spec(manifest, section):
    if section.startswith("sketch:"):
        return manifest["sketch"]["scripts"][section.split(":", 1)[1]]
    # Non-sketch sections may also carry an exact known-failing
    # baseline (ASM-0); the same ratchet applies.
    spec = manifest.get(section, {})
    return spec if isinstance(spec, dict) else {}


def expected_names(manifest, section):
    if section.startswith("sketch:"):
        spec = manifest["sketch"]["scripts"][section.split(":", 1)[1]]
        return list(spec.get("checks", []))
    names = []
    for gate in manifest[section]["gates"].values():
        names.extend(gate)
    return names


def parse_results(text):
    checks = []
    failing = []
    marker = None
    for line in text.splitlines():
        m = re.match(r"CHECK (PASS|FAIL) (\S+)", line)
        if m and not m.group(2).startswith("manifest_"):
            checks.append(m.group(2))
            if m.group(1) == "FAIL":
                failing.append(m.group(2))
        m = re.search(r"(VERIFY_\S+_RESULT|VERIFY_\S+_DONE|"
                      r"S\w+_RESULT|SKH1_\S+)\b.*PASS=(\d+).*FAIL=(\d+)",
                      line)
        if m:
            marker = (m.group(1), int(m.group(2)), int(m.group(3)))
        m = re.search(r"\b(\d+)/(\d+) PASS\b", line)
        if m and marker is None:
            marker = ("count", int(m.group(1)),
                      int(m.group(2)) - int(m.group(1)))
    return checks, failing, marker


def run_one(freecad, name, relpath, section, manifest, timeout,
            log_dir, repeat_idx, home=None, extra_env=None):
    spec = sketch_spec(manifest, section)
    known = spec.get("known_failing")
    if known and known.get("timeout"):
        timeout = min(timeout, known["timeout"])
    script = os.path.join(HERE, relpath)
    own_home = home is None
    if own_home:
        home = tempfile.mkdtemp(prefix="modern-gate-home-")
    results = os.path.join(
        log_dir, "%s.r%d.results" % (name, repeat_idx))
    log_path = os.path.join(
        log_dir, "%s.r%d.log" % (name, repeat_idx))
    env = dict(os.environ)
    env["HOME"] = home
    env["MODERN_GATE_RESULTS"] = results
    if extra_env:
        env.update(extra_env)
    cmd = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24",
           freecad, script]
    started = time.time()
    timed_out = False
    with open(log_path, "w", encoding="utf-8") as log_fh:
        try:
            proc = subprocess.run(cmd, stdout=log_fh,
                                  stderr=subprocess.STDOUT,
                                  env=env, timeout=timeout)
            exit_code = proc.returncode
        except subprocess.TimeoutExpired:
            timed_out = True
            exit_code = None
    elapsed = time.time() - started
    # Results file is authoritative; the log duplicates CHECK
    # lines via console echo, so parsing both double-counts.
    text = ""
    for path in (results, log_path):
        if os.path.exists(path) and os.path.getsize(path):
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            break
    checks, failing, marker = parse_results(text)
    want = expected_names(manifest, section)
    problems = []
    if known:
        # Known-failing preserved gate: the exact recorded failure
        # state is required.  Any change -- better or worse -- is a
        # loud failure here until triage updates the manifest.
        if known.get("timeout"):
            if not timed_out:
                problems.append("expected known hang, completed")
        elif timed_out:
            problems.append("timeout after %ds" % timeout)
        if known.get("pass") is None:
            if marker is not None:
                problems.append("expected no marker, got %s" % (marker,))
        elif marker is None:
            problems.append("no result marker")
        elif (marker[1], marker[2]) != (known["pass"], known["fail"]):
            problems.append("known-failing counts changed "
                            "expected PASS=%d FAIL=%d got %s"
                            % (known["pass"], known["fail"], marker))
        if sorted(failing) != sorted(known.get("failing", [])):
            problems.append("known-failing checks changed "
                            "expected=%s got=%s"
                            % (known.get("failing", []), sorted(failing)))
    else:
        if timed_out:
            problems.append("timeout after %ds" % timeout)
        if marker is None:
            problems.append("no result marker")
        elif marker[2] != 0:
            problems.append("FAIL=%d" % marker[2])
    if want:
        if collections.Counter(checks) != collections.Counter(want):
            missing = sorted((collections.Counter(want)
                              - collections.Counter(checks)).elements())
            extra = sorted((collections.Counter(checks)
                            - collections.Counter(want)).elements())
            problems.append("manifest mismatch expected=%d got=%d "
                            "missing=%s extra=%s"
                            % (len(want), len(checks), missing, extra))
    elif not checks:
        problems.append("no checks recorded and no manifest entry")
    status = ("KNOWN-FAIL" if known and not problems
              else "PASS" if not problems else "FAIL")
    print("%s %s repeat=%d checks=%d marker=%s elapsed=%.1fs %s"
          % (status, name, repeat_idx, len(checks), marker, elapsed,
             "; ".join(problems)), flush=True)
    if own_home:
        shutil.rmtree(home, ignore_errors=True)
    return not problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--freecad", required=True,
                    help="path to the FreeCAD GUI binary")
    ap.add_argument("--suite", default="all",
                    choices=["f0", "walkthrough", "sketch", "sketch-all",
                         "r2", "r4", "asm0", "hx1", "r12", "r13",
                         "r14", "r15", "r16", "r17", "r18", "r19", "ui1", "ui2",
                         "ui3", "ui4", "ui5", "ui6", "ui7", "ui8", "ui9",
                         "ui10", "ui11", "ui12", "presspull", "qasm1",
                         "contact", "config", "handson", "all"])
    ap.add_argument("--only", default=None,
                    help="run only the named script")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=2400)
    ap.add_argument("--log-dir", default="/tmp/modern-display-gates")
    args = ap.parse_args(argv)

    manifest = load_manifest()
    selected = []
    if args.suite in ("f0", "all"):
        selected += SUITES["f0"]
    if args.suite in ("walkthrough", "all"):
        selected += SUITES["walkthrough"]
    if args.suite in ("sketch", "all"):
        selected += sketch_scripts(manifest, trusted_only=True)
    if args.suite == "sketch-all":
        selected += sketch_scripts(manifest, trusted_only=False)
    if args.suite in ("r2", "all"):
        selected += SUITES["r2"]
    if args.suite in ("r4", "all"):
        selected += SUITES["r4"]
    if args.suite in ("asm0", "all"):
        selected += SUITES["asm0"]
    if args.suite in ("hx1", "all"):
        selected += SUITES["hx1"]
    if args.suite in ("r12", "all"):
        selected += SUITES["r12"]
    if args.suite in ("r13", "all"):
        selected += SUITES["r13"]
    if args.suite in ("r14", "all"):
        selected += SUITES["r14"]
    if args.suite in ("r15", "all"):
        selected += SUITES["r15"]
    if args.suite in ("r16", "all"):
        selected += SUITES["r16"]
    if args.suite in ("r17", "all"):
        selected += SUITES["r17"]
    if args.suite in ("r18", "all"):
        selected += SUITES["r18"]
    if args.suite in ("r19", "all"):
        selected += SUITES["r19"]
    if args.suite in ("ui1", "all"):
        selected += SUITES["ui1"]
    if args.suite in ("ui2", "all"):
        selected += SUITES["ui2"]
    if args.suite in ("ui3", "all"):
        selected += SUITES["ui3"]
    if args.suite in ("ui4", "all"):
        selected += SUITES["ui4"]
    if args.suite in ("ui5", "all"):
        selected += SUITES["ui5"]
    if args.suite in ("ui6", "all"):
        selected += SUITES["ui6"]
    if args.suite in ("ui7", "all"):
        selected += SUITES["ui7"]
    if args.suite in ("ui8", "all"):
        selected += SUITES["ui8"]
    if args.suite in ("ui9", "all"):
        selected += SUITES["ui9"]
    if args.suite in ("ui10", "all"):
        selected += SUITES["ui10"]
    if args.suite in ("ui11", "all"):
        selected += SUITES["ui11"]
    if args.suite in ("ui12", "all"):
        selected += SUITES["ui12"]
    if args.suite in ("presspull", "all"):
        selected += SUITES["presspull"]
    if args.suite in ("qasm1", "all"):
        selected += SUITES["qasm1"]
    if args.suite in ("contact", "all"):
        selected += SUITES["contact"]
    if args.suite in ("config", "all"):
        selected += SUITES["config"]
    if args.suite in ("handson", "all"):
        selected += SUITES["handson"]
    if args.only:
        pool = (SUITES["f0"] + SUITES["walkthrough"]
                + SUITES["r2"] + SUITES["r4"] + SUITES["asm0"]
                + SUITES["hx1"] + SUITES["r12"] + SUITES["r13"]
                + SUITES["r14"] + SUITES["r15"] + SUITES["r16"]
                + SUITES["r17"] + SUITES["r18"] + SUITES["r19"]
                + SUITES["ui1"] + SUITES["ui2"] + SUITES["ui3"]
                + SUITES["ui4"] + SUITES["ui5"] + SUITES["ui6"]
                + SUITES["ui7"] + SUITES["ui8"] + SUITES["ui9"]
                + SUITES["ui10"] + SUITES["ui11"] + SUITES["ui12"]
                + SUITES["presspull"] + SUITES["qasm1"]
                + SUITES["contact"] + SUITES["config"]
                + SUITES["handson"]
                + sketch_scripts(manifest, trusted_only=False))
        selected = [s for s in pool if s[0] == args.only]
    if not selected:
        print("FAIL no scripts selected")
        return 2
    os.makedirs(args.log_dir, exist_ok=True)
    ok = True
    for repeat_idx in range(1, args.repeat + 1):
        # Restart-suite phases share one HOME per suite per
        # repeat: pin in the first process, verify after a real
        # restart in the second.  Everything else gets a fresh
        # HOME.
        restart_homes = {}
        try:
            for name, relpath, section in selected:
                spec = restart_spec(section)
                if spec is not None:
                    home_key, env_name = spec
                    if home_key not in restart_homes:
                        restart_homes[home_key] = tempfile.mkdtemp(
                            prefix="modern-gate-%s-home-" % home_key)
                    phase = section.rsplit("_", 1)[1]
                    passed = run_one(
                        args.freecad, name, relpath, section,
                        manifest, args.timeout, args.log_dir,
                        repeat_idx, home=restart_homes[home_key],
                        extra_env={env_name: phase})
                else:
                    passed = run_one(
                        args.freecad, name, relpath, section,
                        manifest, args.timeout, args.log_dir,
                        repeat_idx)
                if not passed:
                    ok = False
        finally:
            for home in restart_homes.values():
                shutil.rmtree(home, ignore_errors=True)
    print("MODERN_GUI_GATES %s scripts=%d repeat=%d"
          % ("PASS" if ok else "FAIL", len(selected), args.repeat))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
