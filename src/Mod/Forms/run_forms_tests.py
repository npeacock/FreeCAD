# SPDX-License-Identifier: LGPL-2.1-or-later
"""Gate runner for the Forms test suites.

Runs the two suites that cover the vendored Forms workbench and its
PartDesign integration — ``FormsTests`` and ``TestPartDesignApp`` — via
``FreeCADCmd -t`` and compares the outcome against the recorded
baseline. Exits 0 only when both suites match the baseline exactly
(same failing-test names, same failure/error counts); any deviation —
a new failure, a fixed known failure, an error — fails loudly so the
baseline has to be updated deliberately, not drifted past.

Baseline (measured 2026-12-04 on the Muninn Linux debug build,
HEAD 2e85400bbc + QuickMeasure fix; see review-fixes-2026-12-04.md):
- FormsTests: 237 ran, 4 failures, 0 errors, 15 skipped.
  The 4 failures are known failures in the vendored suite, present
  since the Piece 1 vendor (the 3 TestBRep ones) and in untouched
  vendored code (the TestCurvature one, verified failing standalone
  too — not order-dependent, not a regression from our changes):
  - FormsTests.TestBRep.BRepConversionTest.test_delete_edge_removes_crease_of_a_seam_it_hides
  - FormsTests.TestBRep.BRepConversionTest.test_match_refuses_a_support_that_depends_on_the_form
  - FormsTests.TestBRep.BRepConversionTest.test_unweld_then_weld_round_trips_two_document_forms
  - FormsTests.TestCurvature.CurvatureTest.test_support_motion_save_restore_and_undo_redo
- TestPartDesignApp: 174 ran, 0 failures, 0 errors, 0 skipped
  (includes TestFormSurface, 29 tests).

Ran/skipped counts are reported but not gated: they vary with the
platform and with legitimately added tests. The failing-test NAMES
are gated, so a newly failing test or a fixed known failure both
trip the gate.

Usage:
    python3 src/Mod/Forms/run_forms_tests.py [--freecadcmd PATH]
    FREECADCMD=... python3 src/Mod/Forms/run_forms_tests.py

The FreeCADCmd binary is found, in order, from --freecadcmd, the
FREECADCMD environment variable, and build/debug + build/release
under the repository root (with .exe on Windows).
"""

import os
import re
import subprocess
import sys

# --- Recorded baseline -----------------------------------------------------

BASELINE = {
    "FormsTests": {
        # 2026-12-05 (26.3 transplant): the 4 failures recorded on 1.1.4
        # no longer fail -- all 4 genuinely pass on 26.3 (targeted
        # re-run: ran=4, failures=0, errors=0, skipped=0). Removed from
        # the baseline deliberately, not drifted past.
        "failures": set(),
        "errors": set(),
    },
    "TestPartDesignApp": {
        "failures": set(),
        "errors": set(),
    },
}

# --- Parsing ---------------------------------------------------------------

_RAN_RE = re.compile(r"^Ran (\d+) tests? in [\d.]+s$", re.MULTILINE)
_RESULT_RE = re.compile(
    r"^(OK|FAILED)(?: \((?:failures=(\d+))?(?:, )?(?:errors=(\d+))?"
    r"(?:, )?(?:skipped=(\d+))?\))?$",
    re.MULTILINE,
)
_FAIL_RE = re.compile(r"^FAIL: \S+ \((\S+)\)", re.MULTILINE)
_ERROR_RE = re.compile(r"^ERROR: \S+ \((\S+)\)", re.MULTILINE)


def parse_output(output, suite):
    """Return (summary_dict, problems) for one suite's unittest output."""
    ran = _RAN_RE.findall(output)
    result = _RESULT_RE.search(output)
    failures = set(_FAIL_RE.findall(output))
    errors = set(_ERROR_RE.findall(output))
    summary = {
        "ran": int(ran[-1]) if ran else None,
        "failures": failures,
        "errors": errors,
        "skipped": None,
    }
    problems = []
    if result is None:
        problems.append("no OK/FAILED result line found in output")
        return summary, problems
    status, n_fail, n_err, n_skip = result.groups()
    if n_skip is not None:
        summary["skipped"] = int(n_skip)
    if status == "FAILED":
        if n_fail is not None and int(n_fail) != len(failures):
            problems.append(
                "result line says failures=%s but %d FAIL: lines found"
                % (n_fail, len(failures))
            )
        if n_err is not None and int(n_err) != len(errors):
            problems.append(
                "result line says errors=%s but %d ERROR: lines found"
                % (n_err, len(errors))
            )
    if status == "OK" and (failures or errors):
        problems.append("result line says OK but FAIL:/ERROR: lines present")
    return summary, problems


# --- Binary location --------------------------------------------------------

def find_freecadcmd(explicit):
    if explicit:
        return explicit
    env = os.environ.get("FREECADCMD")
    if env:
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
    for rel in (
        os.path.join("build", "debug", "bin", "FreeCADCmd"),
        os.path.join("build", "release", "bin", "FreeCADCmd"),
        os.path.join("build", "debug", "bin", "FreeCADCmd.exe"),
        os.path.join("build", "release", "bin", "FreeCADCmd.exe"),
    ):
        candidate = os.path.join(root, rel)
        if os.path.isfile(candidate):
            return candidate
    return None


# --- Main -------------------------------------------------------------------

def run_suite(freecadcmd, suite):
    proc = subprocess.run(
        [freecadcmd, "-t", suite],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )
    return proc.returncode, proc.stdout


def main(argv):
    freecadcmd = None
    args = list(argv[1:])
    while args:
        arg = args.pop(0)
        if arg == "--freecadcmd" and args:
            freecadcmd = args.pop(0)
        elif arg.startswith("--freecadcmd="):
            freecadcmd = arg.split("=", 1)[1]
        elif arg in ("-h", "--help"):
            print(__doc__)
            return 0
        else:
            print("run_forms_tests.py: unknown argument %r" % arg)
            return 2

    freecadcmd = find_freecadcmd(freecadcmd)
    if not freecadcmd or not os.path.isfile(freecadcmd):
        print("run_forms_tests.py: FreeCADCmd not found (use --freecadcmd)")
        return 2

    print("run_forms_tests.py: FreeCADCmd = %s" % freecadcmd)
    overall_ok = True
    for suite in ("FormsTests", "TestPartDesignApp"):
        baseline = BASELINE[suite]
        print("--- %s ---" % suite)
        returncode, output = run_suite(freecadcmd, suite)
        summary, problems = parse_output(output, suite)
        ran = summary["ran"]
        print(
            "ran=%s failures=%d errors=%d skipped=%s (exit=%d)"
            % (
                ran if ran is not None else "?",
                len(summary["failures"]),
                len(summary["errors"]),
                summary["skipped"] if summary["skipped"] is not None else "?",
                returncode,
            )
        )
        for name in sorted(summary["failures"]):
            print("  FAIL: %s" % name)
        for name in sorted(summary["errors"]):
            print("  ERROR: %s" % name)
        if problems:
            overall_ok = False
            for problem in problems:
                print("  PROBLEM: %s" % problem)
        new_failures = summary["failures"] - baseline["failures"]
        fixed = baseline["failures"] - summary["failures"]
        new_errors = summary["errors"] - baseline["errors"]
        fixed_errors = baseline["errors"] - summary["errors"]
        if new_failures:
            overall_ok = False
            for name in sorted(new_failures):
                print("  NEW FAILURE (not in baseline): %s" % name)
        if fixed:
            overall_ok = False
            for name in sorted(fixed):
                print(
                    "  BASELINE FAILURE NO LONGER FAILS: %s "
                    "(update BASELINE in run_forms_tests.py)" % name
                )
        if new_errors:
            overall_ok = False
            for name in sorted(new_errors):
                print("  NEW ERROR (not in baseline): %s" % name)
        if fixed_errors:
            overall_ok = False
            for name in sorted(fixed_errors):
                print(
                    "  BASELINE ERROR NO LONGER ERRORS: %s "
                    "(update BASELINE in run_forms_tests.py)" % name
                )
        if not (new_failures or fixed or new_errors or fixed_errors
                or problems):
            print("  matches baseline")

    print("run_forms_tests.py: %s" % ("PASS" if overall_ok else "FAIL"))
    return 0 if overall_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
