"""Regenerate check_manifest.json from a clean gate run's results.

Usage:
  python3 update_manifest.py f0_gui /tmp/.../verify_f0_gui.r1.results
  python3 update_manifest.py walkthrough /tmp/.../verify_final_walk.r1.results
  python3 update_manifest.py sketch:verify_s1_gui /path/results-or-log

The manifest records the exact multiset of check names per gate
(F0 / walkthrough) or per script (sketch).  Only regenerate from a
run you have inspected: a manifest regenerated from a broken run
would bless the breakage.  The diff this produces is the review
surface for "checks changed" in every later piece.
"""

import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "check_manifest.json")


def parse(text):
    gates = collections.OrderedDict()
    current = None
    flat = []
    for line in text.splitlines():
        m = re.match(r"GATE-START (\S+)", line)
        if m:
            current = m.group(1)
            gates.setdefault(current, [])
            continue
        m = re.match(r"CHECK (PASS|FAIL) (\S+)", line)
        if m and not m.group(2).startswith("manifest_"):
            flat.append(m.group(2))
            if current is not None:
                gates[current].append(m.group(2))
    return gates, flat


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    section, results = argv[1], argv[2]
    with open(results, encoding="utf-8", errors="replace") as fh:
        gates, flat = parse(fh.read())
    manifest = {"version": 1}
    if os.path.exists(PATH):
        with open(PATH, encoding="utf-8") as fh:
            manifest = json.load(fh)
    if section.startswith("sketch:"):
        name = section.split(":", 1)[1]
        spec = manifest.setdefault("sketch", {}).setdefault(
            "scripts", {}).setdefault(name, {})
        spec.setdefault("file", name + ".py")
        spec["checks"] = flat
        spec["total"] = len(flat)
    else:
        if not gates:
            print("no GATE-START sections in %s" % results)
            return 2
        manifest[section] = {"gates": gates,
                             "total": sum(len(v) for v in gates.values())}
    with open(PATH, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)
        fh.write("\n")
    print("manifest %s total=%d" % (section, len(flat)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
