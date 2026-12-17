# SPDX-License-Identifier: LGPL-2.1-or-later
"""Gate lint for Modern Display (R-10).

Pure-stdlib static checks that catch the defect classes the
2026-12-11 review found by hand:

* duplicate definitions in one module/class body (the second
  silently shadows the first -- A-S2);
* override signatures that cannot accept the base signature's
  calls (a missing parameter is a latent TypeError -- A-S2);
* CMake source listing: every Python file listed exactly once,
  every listed file present, the sketch-test set included in
  the all-sources set and installed (A-S2);
* user-visible strings carrying internal codes, command ids,
  type ids, raw property names, or "stock" vocabulary (R-12);
* ``except: pass`` around commit/abort/delete/expression calls
  (C-S5).  Delete/expression failures warn at the call site;
  the remaining transaction sites are mostly defensive
  commit/abort-if-open calls, so they are ratcheted: the census
  below pins the existing sites by file/context/call and any
  new (or stale) site fails the lint.

Run standalone: ``python3 lint_modern_display.py [mod_root]``.
The F0 GUI gate imports it and also seeds each defect class to
prove the lint fires.
"""

import ast
import collections
import os
import re
import sys

DANGEROUS_CALLS = ("commitTransaction", "abortTransaction",
                   "removeObject", "setExpression")

# Intentional signature differences, with the reason.  Key:
# (file, class, method).
SIGNATURE_ALLOWLIST = {
    ("ModernDisplayGuided.py", "GuidedPanelBase", "__init__"):
        "PartDesign panel constructor (doc, body, feature) "
        "intentionally extends the thin base's doc-only "
        "constructor; panels are constructed by name, never "
        "through the base signature.",
}

# C-S5 ratchet: existing dangerous-swallow sites, keyed by
# "context|calls" per file.  Fixing a site means deleting its
# entry here; adding one fails until it is justified here.
DANGEROUS_BASELINE = {
    "ModernDisplayGuided.py": {
        "GuidedHolePanel._create_face_sketch|abortTransaction": 1,
        "GuidedHolePanel._end_centre_drag|abortTransaction": 1,
        "GuidedHolePanel._end_centre_drag|commitTransaction": 1,
        "GuidedHolePanel._ensure_from_sketch|abortTransaction": 1,
        "GuidedPanelBase._move_feature_to_new_body|abortTransaction+removeObject+removeObject+removeObject": 1,
        "GuidedPanelBase._on_new_sketch|abortTransaction": 1,
        "GuidedPanelBase._try_plane_pick|abortTransaction": 1,
        "_DragFaceManager._end_drag|abortTransaction+commitTransaction": 1,
        "_DragFaceManager._on_overlay_commit|abortTransaction": 1,
        "_DragFaceManager._on_overlay_commit|abortTransaction+commitTransaction": 1,
        "_cleanup_failed_launch|abortTransaction": 1,
        "_launch_panel|abortTransaction": 2
    },
    "ModernDisplaySketch.py": {
        "CreateSketchPickDialog._finish_pick|abortTransaction": 1,
        "SketchDimensionManager._apply_constraint_picks|abortTransaction": 1,
        "SketchDimensionManager._apply_parameter_dialog|abortTransaction": 2,
        "SketchDimensionManager._apply_pending_exact|abortTransaction": 3,
        "SketchDimensionManager._apply_pending_snap_inferences|abortTransaction": 1,
        "SketchDimensionManager._apply_pending_snap_inferences|commitTransaction": 1,
        "SketchDimensionManager._commit_circpattern|abortTransaction": 1,
        "SketchDimensionManager._commit_circpattern|commitTransaction": 1,
        "SketchDimensionManager._commit_copy|abortTransaction": 1,
        "SketchDimensionManager._commit_copy|commitTransaction": 1,
        "SketchDimensionManager._commit_corner|abortTransaction": 1,
        "SketchDimensionManager._commit_corner|commitTransaction": 1,
        "SketchDimensionManager._commit_dimension|abortTransaction": 1,
        "SketchDimensionManager._commit_mirror|abortTransaction": 1,
        "SketchDimensionManager._commit_mirror|commitTransaction": 1,
        "SketchDimensionManager._commit_move_drag|abortTransaction": 1,
        "SketchDimensionManager._commit_move_drag|commitTransaction": 1,
        "SketchDimensionManager._commit_move|abortTransaction": 1,
        "SketchDimensionManager._commit_move|commitTransaction": 1,
        "SketchDimensionManager._commit_offset|abortTransaction": 1,
        "SketchDimensionManager._commit_offset|commitTransaction": 1,
        "SketchDimensionManager._commit_rectpattern|abortTransaction": 1,
        "SketchDimensionManager._commit_rectpattern|commitTransaction": 1,
        "SketchDimensionManager._commit_scale|abortTransaction": 1,
        "SketchDimensionManager._commit_scale|commitTransaction": 1,
        "SketchDimensionManager._create_break_click|abortTransaction": 1,
        "SketchDimensionManager._create_break_click|commitTransaction": 1,
        "SketchDimensionManager._create_centreline_click|commitTransaction": 1,
        "SketchDimensionManager._create_extend_click|abortTransaction": 1,
        "SketchDimensionManager._create_extend_click|commitTransaction": 1,
        "SketchDimensionManager._create_midline_click|commitTransaction": 1,
        "SketchDimensionManager._create_point_click|commitTransaction": 1,
        "SketchDimensionManager._create_trim_click|abortTransaction": 1,
        "SketchDimensionManager._create_trim_click|commitTransaction": 1,
        "SketchDimensionManager._end_handle_drag|commitTransaction": 1,
        "SketchDimensionManager._end_move_drag|abortTransaction+commitTransaction": 1,
        "SketchDimensionManager._end_trim_drag|abortTransaction+commitTransaction": 1,
        "SketchDimensionManager._finish_spline|commitTransaction": 1,
        "SketchDimensionManager._on_create_variant_changed|abortTransaction": 1,
        "SketchDimensionManager._on_parameter_delete|abortTransaction": 1,
        "SketchDimensionManager._place_arc|commitTransaction": 1,
        "SketchDimensionManager._place_circle|commitTransaction": 1,
        "SketchDimensionManager._place_ellipse|commitTransaction": 1,
        "SketchDimensionManager._place_polygon|commitTransaction": 1,
        "SketchDimensionManager._place_rectangle|commitTransaction": 1,
        "SketchDimensionManager._place_slot|commitTransaction": 1,
        "SketchDimensionManager._place_text|commitTransaction": 1,
        "SketchDimensionManager.cancel_create_tool|commitTransaction": 1,
        "SketchDimensionManager.undo_cleanup|abortTransaction": 1,
        "SketchDimensionManager.undo_cleanup|commitTransaction": 1,
        "SketchPalette._apply_hidden_categories|commitTransaction": 2,
        "SketchPalette._on_visibility_toggled|commitTransaction": 1
    },
    # R-18 slice 23: revert_inference moved verbatim from
    # ModernDisplaySketch.py; its baseline entry follows it.
    # R-18 slice 25: cleanup_sketch likewise.
    "ModernDisplaySketchCore.py": {
        "revert_inference|commitTransaction": 2,
        "cleanup_sketch|abortTransaction": 1,
        "cleanup_sketch|commitTransaction": 1
    }
}


def _decorator_names(node):
    names = []
    for dec in node.decorator_list:
        if isinstance(dec, ast.Name):
            names.append(dec.id)
        elif isinstance(dec, ast.Attribute):
            names.append(dec.attr)
        elif isinstance(dec, ast.Call):
            func = dec.func
            names.append(getattr(func, "attr", None)
                         or getattr(func, "id", None))
    return names


def duplicate_definitions(source, filename):
    """Duplicate direct definitions in module/class bodies."""
    issues = []
    tree = ast.parse(source, filename)

    def check(body, where):
        seen = {}
        for node in body:
            if not isinstance(node, (ast.FunctionDef,
                                     ast.AsyncFunctionDef)):
                continue
            decs = _decorator_names(node)
            if "overload" in decs:
                continue
            kind = "def"
            if "setter" in decs:
                kind = "setter"
            elif "deleter" in decs:
                kind = "deleter"
            key = (node.name, kind)
            if key in seen:
                issues.append(
                    "%s:%d duplicate definition %s.%s "
                    "(first at line %d; the second shadows it)"
                    % (filename, node.lineno, where, node.name,
                       seen[key]))
            else:
                seen[key] = node.lineno

    check(tree.body, "<module>")
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            check(node.body, node.name)
    return issues


def _classes(sources):
    """{(file, class): (node, methods)} plus name index."""
    classes = {}
    by_name = collections.defaultdict(list)
    for filename, source in sources.items():
        tree = ast.parse(source, filename)
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                methods = {}
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef,
                                         ast.AsyncFunctionDef)):
                        methods[item.name] = item
                classes[(filename, node.name)] = (node, methods)
                by_name[node.name].append((filename, node.name))
    return classes, by_name


def _signature(node):
    args = node.args
    positional = list(getattr(args, "posonlyargs", [])) \
        + list(args.args)
    defaults = [None] * (len(positional) - len(args.defaults)) \
        + list(args.defaults)
    return {
        "positional": [a.arg for a in positional],
        "required": sum(1 for d in defaults if d is None),
        "vararg": args.vararg is not None,
        "kwonly": [a.arg for a in args.kwonlyargs],
        "kwargs": args.kwarg is not None,
    }


def _signature_compatible(base, override):
    """True when every call the base signature accepts is also
    accepted by the override (self/cls excluded by caller)."""
    if override["required"] > base["required"]:
        return False
    if not override["vararg"] and not base["vararg"]:
        if len(override["positional"]) < len(base["positional"]):
            return False
    if base["vararg"] and not override["vararg"]:
        return False
    if not override["kwargs"]:
        # Keyword-only names must survive; positional-or-keyword
        # parameters may be renamed (the A-S2 defect is a missing
        # parameter, caught by the count checks above).
        override_names = set(override["positional"]) \
            | set(override["kwonly"])
        if not set(base["kwonly"]).issubset(override_names):
            return False
        if base["kwargs"]:
            return False
    return True


def signature_issues(sources):
    """Overrides that cannot accept their base's calls."""
    issues = []
    classes, by_name = _classes(sources)

    def resolve(filename, base_name):
        candidates = by_name.get(base_name, [])
        for cand in candidates:
            if cand[0] == filename:
                return cand
        return candidates[0] if len(candidates) == 1 else None

    def ancestors(key, seen=None):
        seen = seen or set()
        node, _methods = classes[key]
        for base in node.bases:
            name = getattr(base, "attr", None) \
                or getattr(base, "id", None)
            if not name:
                continue
            cand = resolve(key[0], name)
            if cand is None or cand in seen:
                continue
            seen.add(cand)
            yield cand
            yield from ancestors(cand, seen)

    for key, (node, methods) in sorted(classes.items()):
        filename, class_name = key
        for method_name, method in sorted(methods.items()):
            if (filename, class_name, method_name) \
                    in SIGNATURE_ALLOWLIST:
                continue
            for anc_key in ancestors(key):
                _anc_node, anc_methods = classes[anc_key]
                if method_name not in anc_methods:
                    continue
                base_sig = _signature(anc_methods[method_name])
                over_sig = _signature(method)
                # Drop self/cls from both.
                for sig in (base_sig, over_sig):
                    if sig["positional"]:
                        sig["positional"] = sig["positional"][1:]
                        sig["required"] = max(
                            0, sig["required"] - 1)
                if not _signature_compatible(base_sig, over_sig):
                    issues.append(
                        "%s:%d %s.%s signature %s cannot accept "
                        "base %s.%s signature %s"
                        % (filename, method.lineno, class_name,
                           method_name, over_sig, anc_key[1],
                           method_name, base_sig))
                break
    return issues


def _cmake_sets(cmake_text):
    sets = {}
    for match in re.finditer(
            r"SET\((\w+)\s*(.*?)\)", cmake_text, re.S):
        name, body = match.group(1), match.group(2)
        entries = []
        for token in body.split():
            token = token.strip()
            if token and not token.startswith("#"):
                entries.append(token)
        sets[name] = entries
    return sets


def cmake_issues(cmake_text, existing_files):
    """CMake listing: complete, exact, sketch set wired in."""
    issues = []
    sets = _cmake_sets(cmake_text)
    listed = []
    for var in ("ModernDisplay_SRCS",
                "ModernDisplay_Test_SRCS",
                "ModernDisplay_TestSketch_SRCS"):
        if var not in sets:
            issues.append("CMakeLists.txt: %s is not defined"
                          % var)
            continue
        listed.extend(sets[var])
    counts = collections.Counter(listed)
    for entry, count in sorted(counts.items()):
        if count > 1:
            issues.append(
                "CMakeLists.txt: %s listed %d times"
                % (entry, count))
        if entry not in existing_files:
            issues.append(
                "CMakeLists.txt: listed file %s does not exist"
                % entry)
    for entry in sorted(existing_files):
        if entry.endswith(".py") and entry not in counts:
            issues.append(
                "CMakeLists.txt: %s exists but is not listed"
                % entry)
    all_srcs = sets.get("ModernDisplay_All_SRCS", [])
    if "${ModernDisplay_TestSketch_SRCS}" not in all_srcs:
        issues.append(
            "CMakeLists.txt: ModernDisplay_All_SRCS does not "
            "include ${ModernDisplay_TestSketch_SRCS}")
    if not re.search(
            r"INSTALL\(\s*FILES\s+"
            r"\$\{ModernDisplay_TestSketch_SRCS\}\s+"
            r"DESTINATION\s+Mod/ModernDisplay/"
            r"ModernDisplayTests/sketch\s*\)",
            cmake_text, re.S):
        issues.append(
            "CMakeLists.txt: sketch tests are not installed "
            "(${ModernDisplay_TestSketch_SRCS} missing from "
            "the sketch INSTALL block)")
    return issues


def dangerous_swallows(source, filename):
    """Counter of except-pass sites around dangerous calls,
    keyed "context|calls" (nested scopes excluded)."""
    tree = ast.parse(source, filename)
    parents = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node

    def context(node):
        names = []
        while node in parents:
            node = parents[node]
            if isinstance(node, (ast.FunctionDef,
                                 ast.AsyncFunctionDef,
                                 ast.ClassDef)):
                names.append(node.name)
        return ".".join(reversed(names)) or "<module>"

    found = collections.Counter()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Try):
            continue
        if len(node.handlers) != 1:
            continue
        handler = node.handlers[0]
        if len(handler.body) != 1 \
                or not isinstance(handler.body[0], ast.Pass):
            continue
        calls = []
        stack = list(node.body)
        while stack:
            item = stack.pop()
            if isinstance(item, (ast.FunctionDef,
                                 ast.AsyncFunctionDef,
                                 ast.Lambda, ast.ClassDef)):
                continue
            if isinstance(item, ast.Call):
                func = item.func
                name = getattr(func, "attr", None) \
                    or getattr(func, "id", None)
                if name in DANGEROUS_CALLS:
                    calls.append(name)
            stack.extend(ast.iter_child_nodes(item))
        if calls:
            found["%s|%s" % (context(node),
                             "+".join(sorted(calls)))] += 1
    return found


def dangerous_issues(sources, baseline=None):
    if baseline is None:
        baseline = DANGEROUS_BASELINE
    issues = []
    for filename, source in sorted(sources.items()):
        found = dangerous_swallows(source, filename)
        allowed = collections.Counter(
            baseline.get(filename, {}))
        for key in sorted(set(found) | set(allowed)):
            if found[key] > allowed[key]:
                issues.append(
                    "%s: %d new dangerous except-pass site(s) "
                    "at %s (baseline %d) -- warn, handle, or "
                    "justify in the lint baseline"
                    % (filename, found[key] - allowed[key], key,
                       allowed[key]))
            elif found[key] < allowed[key]:
                issues.append(
                    "%s: stale lint baseline at %s (found %d, "
                    "baseline %d) -- delete the fixed entry"
                    % (filename, key, found[key], allowed[key]))
    return issues



# R-12: words that must never reach a panel, strip, menu, tooltip,
# status bar, dialog, timeline, palette, or quick bar.  Internal
# logs (console Print*), docstrings, comments, and bare internal
# identifiers (command names, type ids used as values) are not
# user text and are excluded; a sentence carrying one of these is.
_USER_STRING_FORBIDDEN = (
    (re.compile(r"\bstock\b", re.I), '"stock" vocabulary'),
    (re.compile(r"\bC-(?:SH|ASM|SK)\d+\b"), "internal piece code"),
    (re.compile(r"\bModern(?:Display)?_[A-Z]"), "command id"),
    (re.compile(r"\b[A-Za-z][A-Za-z0-9]*::[A-Za-z]"), "type id"),
    (re.compile(r"\b(?:ShapeBinder|UpToFace|TransformMode|"
                r"SideType|BaseFeature|TypeId|InternalFace\d*)\b"),
     "raw property/internal name"),
    (re.compile(r"\bemulat\w*\b", re.I), "emulation label"),
    (re.compile(r"\bApp (?:piece|work)\b"), "internal work label"),
)

_CONSOLE_CALLS = ("PrintWarning", "PrintMessage", "PrintError",
                  "PrintLog")


def user_string_issues(sources):
    """Sentence-like strings (outside docstrings and console
    logs) carrying forbidden internal vocabulary (R-12)."""
    issues = []
    for filename, source in sorted(sources.items()):
        if "ModernDisplayTests" in filename.replace("\\", "/"):
            continue
        tree = ast.parse(source, filename)
        parents = {}
        for node in ast.walk(tree):
            for child in ast.iter_child_nodes(node):
                parents[child] = node
        docstrings = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef,
                                 ast.FunctionDef,
                                 ast.AsyncFunctionDef)) \
                    and node.body \
                    and isinstance(node.body[0], ast.Expr) \
                    and isinstance(node.body[0].value,
                                   ast.Constant):
                docstrings.add(id(node.body[0].value))

        def in_console(node):
            while node in parents:
                node = parents[node]
                if isinstance(node, ast.Call):
                    name = getattr(node.func, "attr", None) \
                        or getattr(node.func, "id", None)
                    if name in _CONSOLE_CALLS:
                        return True
                if isinstance(node, ast.Raise):
                    return True  # internal exception text
            return False

        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant) \
                    or not isinstance(node.value, str) \
                    or id(node) in docstrings:
                continue
            text = node.value
            if " " not in text.strip():
                continue  # bare identifier/value, not user prose
            if in_console(node):
                continue
            for pattern, label in _USER_STRING_FORBIDDEN:
                if pattern.search(text):
                    issues.append(
                        "%s:%d user string carries %s: %r"
                        % (filename, node.lineno, label,
                           text[:90]))
                    break
    return issues

def lint_sources(sources, cmake_text=None, existing_files=None,
                 baseline=None):
    """All lint issues for {relpath: source} (+ CMake)."""
    issues = []
    for filename, source in sorted(sources.items()):
        issues.extend(duplicate_definitions(source, filename))
    issues.extend(signature_issues(sources))
    issues.extend(user_string_issues(sources))
    issues.extend(dangerous_issues(sources, baseline))
    if cmake_text is not None:
        if existing_files is None:
            existing_files = set(sources)
        issues.extend(cmake_issues(cmake_text, existing_files))
    return issues


def lint_tree(root):
    """Lint a ModernDisplay source tree on disk."""
    sources = {}
    existing = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames
                       if d != "__pycache__"]
        for name in filenames:
            rel = os.path.relpath(
                os.path.join(dirpath, name), root)
            existing.add(rel)
            if name.endswith(".py"):
                with open(os.path.join(dirpath, name),
                          encoding="utf-8") as handle:
                    sources[rel] = handle.read()
    cmake_path = os.path.join(root, "CMakeLists.txt")
    cmake_text = None
    if os.path.exists(cmake_path):
        with open(cmake_path, encoding="utf-8") as handle:
            cmake_text = handle.read()
    return lint_sources(sources, cmake_text, existing)


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    root = argv[0] if argv else os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))
    issues = lint_tree(root)
    for issue in issues:
        print(issue)
    print("lint_modern_display: %d issue(s)" % len(issues))
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
