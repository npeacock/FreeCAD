# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay Macros & automation (F16) — Gui-layer Python only.

A Macros panel that surfaces the fork's headless scripting the way a
power feature surfaces in a normal panel, not a developer tool: it
records the guided-panel sequence just performed as a named Python
macro ("Extrude 5 mm, Fillet 2 mm"), replays it on the current model
or a fresh one, and shows the console output inline when it runs. The
pitch is concrete: a bracket family made repeatedly becomes one
button instead of twenty clicks, and the same macro runs headless on
Muninn overnight for a batch of variants. No new App work — the
console, macro recording, and FreeCADCmd all exist in stock; the clone
only wires them into the Modern Display UI and records guided-panel
actions.

How recording works: there is no action log in the guided panels (the
plan's "panels already log internally" premise was checked and is
false — the hook is part of this piece). The single choke point is
``GuidedPanelBase.accept()`` — every panel's accept() runs through it
(all nine accept() overrides call super().accept()). On OK, the
recorder snapshots the just-committed feature(s) by DIFFING the live
feature against a fresh default feature of the same TypeId: only the
properties the panel actually wrote are recorded. The snapshot is
generic — it works for all 13 panels with no per-panel code, except
the multi-set Fillet panel, which records one action per set.

The recorded macro is a plain .FCMacro Python file in the stock macro
directory (``App.ConfigGet("UserMacroPath")``), so it also appears in
the stock macro tooling. It is a straight script (no ``__main__``
guard — under FreeCADCmd ``__name__`` is the file's module name, not
"__main__", probe f16_probe3): it runs on exec/import, takes its
document from a pre-bound ``doc`` global when the runner provides one
(GUI replay), else from ``App.ActiveDocument`` (headless). Each action
prints one line with the rebuilt volume; a missing object, a name
that already exists, or an invalid feature stops the run with an error
naming it.

R-15 transaction safety: replay is atomic. The generated script wraps
every action in ONE document transaction (FreeCAD transactions do not
nest — an inner open commits the outer, probed), sets the Body Tip
explicitly after each solid feature (``body.addObject`` does not
advance the Tip for a Transformed feature), and aborts on any failure,
so a macro that fails on action 3 leaves actions 1-2 unapplied and a
retry does not collide with half-applied names. ``replay_macro`` adds
the same guarantee for macro files recorded before R-15 (no
transaction of their own): it opens a transaction around the exec and,
on failure, aborts, verify-removes any object the run created
(scrubbing the rollback set first), and restores every Body Tip.
Success is exactly one undo step either way.

Headless-safe core: only ``FreeCAD as App`` at module level (plus
stdlib); Qt is imported lazily inside the UI functions, so the corpus
case can import this module under FreeCADCmd.

Probed facts this file relies on (probes f16_probe1/2/3, 26.3 binary):
- The stock macro directory is ``App.ConfigGet("UserMacroPath")``
  (the ``MacroPath`` user parameter is empty by default).
- ``body.addObject(feat)`` sets ``body.Tip`` to the new feature and
  sets ``BaseFeature`` to the previous Tip before any recompute, so a
  replayed chain re-establishes itself — but the macro still writes
  ``BaseFeature`` explicitly, so replay is correct even when the
  target body's Tip is something else.
- Property diff of a Pad (Length 5) vs a fresh Pad: only Length and
  Profile differ among the settable properties. Noise that must be
  excluded: Shape / AddSubShape / PreviewShape / SuppressedShape /
  ShapeMaterial (computed shapes), Visibility (view state), Direction
  (ReadOnly — the computed profile normal), ``_Body`` /
  ``_ElementMapVersion`` (underscore-prefixed internals). A Fillet
  diff is Base (LinkSub: feature + edges) + Radius; BaseFeature is
  Hidden, not ReadOnly, so it is recorded.
- Write order matters on replay (F8 rule, re-proven by f16_probe3):
  writing SideType BEFORE Midplane resets SideType to "One side"
  (a 5+3 mm two-sided Pad replays as one-sided 5 mm, vol 500); writing
  Midplane first and SideType last replays exactly (vol 800, z -3..5).
  HX-1 (c): replay now drops Midplane entirely when SideType is
  recorded — SideType alone carries the state and writing the
  deprecated Midplane made stock warn on replay.  The code
  generator writes links first, scalars next, SideType last, and
  expressions after all values.
- ``__name__`` under FreeCADCmd is the script's module name, never
  "__main__" — a macro file must be a straight script.

Limits of v1 (stated in the macro header and the panel status):
- Sketch creation is NOT recorded — the profile sketches must already
  exist by name in the target document (a missing one fails loud,
  naming it). Recording sketch operations is a follow-up (Deferred
  Backlog, C-macro item).
- Replay refuses when an action's feature name already exists in the
  target document — replay onto a fresh document (or delete the
  existing features first). Duplicating a feature set in the same
  document is a follow-up.
- Parameter expressions are recorded as expressions (``setExpression``
  after the values), so the parameter set (e.g. the ``Parameters``
  VarSet) must exist in the target document.
"""

import io
import os
import re
import sys

import FreeCAD as App

try:
    import FreeCADGui as Gui
except Exception:
    Gui = None


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------


class MacrosError(Exception):
    """A recording / replay failure with a plain-words message."""


# ---------------------------------------------------------------------------
# Snapshot: feature -> action dict (the recording mechanism)
# ---------------------------------------------------------------------------

# Properties never recorded: computed shapes, view state, the computed
# profile normal, the feature Placement (derived from the Body /
# attachment — datum planes record AttachmentOffset instead), and any
# underscore-prefixed internal.
_SKIP_NAMES = frozenset([
    "Shape", "AddSubShape", "PreviewShape", "SuppressedShape",
    "ShapeMaterial", "Visibility", "Direction", "Placement",
    "ExpressionEngine",
])

# Property statuses that mark a value computed / transient / read-only
# (Direction is ReadOnly, PreviewShape is Hidden+Transient+Output).
_SKIP_STATUSES = frozenset(["ReadOnly", "Transient", "Output", "NoModify"])

_MISSING = object()


def _is_shape_value(value):
    """True for a Part TopoShape or a Material — recompute noise, never
    a driving property (belt and braces beside _SKIP_NAMES)."""
    try:
        if hasattr(value, "ShapeType"):
            return True
    except Exception:
        pass
    try:
        if type(value).__name__ == "Material":
            return True
    except Exception:
        pass
    return False


def _values_equal(left, right):
    """Same-driving-value test for the diff: repr equality, with a
    float tolerance so a 1-ULP wobble never reads as a change."""
    if type(left) is not type(right):
        return repr(left) == repr(right)
    if isinstance(left, float):
        return abs(left - right) < 1e-9
    return repr(left) == repr(right)


def _serialize_value(value):
    """A property value -> a JSON-able (kind, data) pair. Raises
    MacrosError for a value type the macro writer cannot emit — the
    recorder then refuses the step loudly instead of dropping it
    silently (D6)."""
    if value is None:
        return ("none", None)
    if isinstance(value, bool):
        return ("bool", value)
    if isinstance(value, (int, float)):
        return ("number", value)
    if isinstance(value, str):
        return ("string", value)
    name = type(value).__name__
    if name == "Quantity":
        # str(Quantity) is "5.0 mm" / "90.0 deg" — the short unit is
        # the second word (str(Unit) is the long "Unit: mm (...)"
        # form, which would bloat the macro comment).
        text = str(value)
        unit = text.split(" ", 1)[1] if " " in text else ""
        return ("quantity", float(value), unit)
    if name == "Vector":
        return ("vector", [float(value.x), float(value.y), float(value.z)])
    if name == "Placement":
        pos = value.Base
        rot = value.Rotation
        quat = rot.Q
        return ("placement", [[float(pos.x), float(pos.y), float(pos.z)],
                              [float(quat[0]), float(quat[1]),
                               float(quat[2]), float(quat[3])]])
    if hasattr(value, "Name") and hasattr(value, "TypeId"):
        return ("link", value.Name)
    if isinstance(value, tuple) and len(value) == 2:
        obj, subs = value
        if obj is None:
            return ("none", None)
        if hasattr(obj, "Name") and isinstance(subs, list):
            return ("linksub", [obj.Name, [str(s) for s in subs]])
    if isinstance(value, list):
        if not value:
            return ("emptylist", None)
        if all(hasattr(v, "Name") and hasattr(v, "TypeId")
               for v in value):
            return ("linklist", [v.Name for v in value])
        if all(isinstance(v, tuple) and len(v) == 2
               and hasattr(v[0], "Name") and isinstance(v[1], list)
               for v in value):
            return ("linksublist",
                    [[v[0].Name, [str(s) for s in v[1]]] for v in value])
        if all(isinstance(v, str) for v in value):
            return ("strlist", list(value))
        if all(isinstance(v, (int, float)) and not isinstance(v, bool)
               for v in value):
            return ("numlist", list(value))
    raise MacrosError("value of type %r cannot be recorded"
                      % type(value).__name__)


def _default_feature(type_id):
    """A fresh default feature of ``type_id`` in a scratch document,
    or None when one cannot be created (the snapshot then records all
    settable properties instead of the diff)."""
    try:
        doc = App.newDocument("MacroSnapshot")
        try:
            return doc.addObject(type_id, "Default")
        except Exception:
            App.closeDocument(doc.Name)
            return None
    except Exception:
        return None


def _body_name_of(feat):
    """Name of the Body containing ``feat``, or None."""
    try:
        parent = feat.getParentGeoFeatureGroup()
        if parent is not None:
            return parent.Name
    except Exception:
        pass
    return None


def _action_title(kind, type_id, props, expressions):
    """The human title of a recorded action, e.g. "Extrude 5 mm" /
    "Fillet R2 mm". Falls back to the kind + the short type name."""
    short = type_id.split("::")[-1]
    kind_label = {
        "extrude": "Extrude", "pocket": "Pocket", "revolve": "Revolve",
        "hole": "Hole", "fillet": "Fillet", "chamfer": "Chamfer",
        "shell": "Shell", "pattern": "Pattern", "mirror": "Mirror",
        "loft": "Loft", "sweep": "Sweep", "offsetplane": "Offset plane",
        "splitbody": "Split body",
    }.get(kind or "", short)

    def _num(prop):
        ser = props.get(prop)
        if ser is None:
            return None
        if ser[0] == "number":
            return ser[1]
        if ser[0] == "quantity":
            return ser[1]
        return None

    def _text(prop):
        ser = props.get(prop)
        if ser is not None and ser[0] == "string":
            return ser[1]
        return None

    if kind == "extrude" or kind == "pocket":
        length = _num("Length")
        if _text("Type") == "UpToFace":
            return "%s up to face" % kind_label
        if _text("Type") == "UpToFirst":
            return "%s up to first" % kind_label
        if _text("Type") in ("ThroughAll", "UpToLast"):
            return "%s through all" % kind_label
        if length is not None:
            return "%s %s mm" % (kind_label, _fmt_num(length))
    if kind == "revolve":
        angle = _num("Angle")
        if angle is not None:
            return "%s %s deg" % (kind_label, _fmt_num(angle))
    if kind == "fillet":
        radius = _num("Radius")
        if radius is not None:
            return "%s R%s mm" % (kind_label, _fmt_num(radius))
    if kind == "chamfer":
        size = _num("Size")
        if size is not None:
            return "%s %s mm" % (kind_label, _fmt_num(size))
    if kind == "hole":
        dia = _num("Diameter")
        if dia is not None:
            return "%s dia %s mm" % (kind_label, _fmt_num(dia))
    if kind == "shell":
        thick = _num("Thickness")
        if thick is not None:
            return "%s %s mm" % (kind_label, _fmt_num(thick))
    if kind == "pattern":
        occ = _num("Occurrences")
        if occ is not None:
            return "%s x%s" % (kind_label, _fmt_num(occ))
    if kind == "offsetplane":
        off = props.get("AttachmentOffset")
        if off is not None and off[0] == "placement":
            z = off[1][0][2]
            if abs(z) > 1e-9:
                return "%s %s mm" % (kind_label, _fmt_num(z))
    return "%s (%s)" % (kind_label, short)


def _fmt_num(value):
    """A driving value as the user would say it: 5, not 5.0."""
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return "%g" % value


def snapshot_feature(feat, kind=None, body=None):
    """Snapshot a committed feature as a recordable action dict.

    The diff is against a fresh default feature of the same TypeId, so
    only the properties the panel actually wrote are recorded. Raises
    MacrosError when a written property cannot be serialized (the
    recorder refuses the step instead of dropping it silently)."""
    default = _default_feature(feat.TypeId)
    props = {}
    prop_order = {}
    try:
        for index, name in enumerate(feat.PropertiesList):
            if name.startswith("_") or name in _SKIP_NAMES:
                continue
            try:
                status = feat.getPropertyStatus(name) or []
            except Exception:
                status = []
            if any(s in _SKIP_STATUSES for s in status):
                continue
            try:
                value = getattr(feat, name)
            except Exception:
                continue
            if _is_shape_value(value):
                continue
            if default is not None:
                try:
                    default_value = getattr(default, name)
                except Exception:
                    default_value = _MISSING
                if (default_value is not _MISSING
                        and _values_equal(value, default_value)):
                    continue
            try:
                props[name] = _serialize_value(value)
            except MacrosError:
                raise MacrosError(
                    "property %r of %s cannot be recorded"
                    % (name, feat.Name))
            prop_order[name] = index
    finally:
        if default is not None:
            try:
                App.closeDocument(default.Document.Name)
            except Exception:
                pass
    expressions = []
    try:
        for path, expr in (feat.ExpressionEngine or []):
            expressions.append([str(path), str(expr)])
    except Exception:
        pass
    body_name = None
    if body is not None:
        try:
            body_name = body.Name
        except Exception:
            body_name = None
    if body_name is None:
        body_name = _body_name_of(feat)
    volume = None
    try:
        volume = float(feat.Shape.Volume)
    except Exception:
        volume = None
    action = {
        "kind": kind or "feature",
        "type": feat.TypeId,
        "name": feat.Name,
        "label": feat.Label,
        "body": body_name,
        "props": props,
        "prop_order": prop_order,
        "expressions": expressions,
        "volume": volume,
    }
    action["title"] = _action_title(kind, feat.TypeId, props, expressions)
    return action


def action_required_objects(action):
    """Object names the action needs in the target document (profile,
    links, body) — listed in the macro header so a replay failure is
    diagnosable before it happens."""
    names = []
    if action.get("body"):
        names.append(action["body"])
    for _name, ser in action.get("props", {}).items():
        kind = ser[0]
        if kind == "link":
            names.append(ser[1])
        elif kind == "linksub":
            names.append(ser[1][0])
        elif kind == "linksublist":
            names.extend(item[0] for item in ser[1])
        elif kind == "linklist":
            names.extend(ser[1])
    seen = []
    for name in names:
        if name is not None and name not in seen:
            seen.append(name)
    return seen


# ---------------------------------------------------------------------------
# Code generation: action dicts -> a .FCMacro file
# ---------------------------------------------------------------------------


def _code_for_value(ser):
    """A serialized value -> a Python source fragment. Names resolve
    through ``_get(name)`` (the macro's own resolver, which fails loud
    on a missing object)."""
    kind = ser[0]
    if kind == "none":
        return "None"
    if kind == "bool":
        return "True" if ser[1] else "False"
    if kind == "number":
        return repr(ser[1])
    if kind == "string":
        return repr(ser[1])
    if kind == "quantity":
        return repr(ser[1])
    if kind == "vector":
        x, y, z = ser[1]
        return "App.Vector(%r, %r, %r)" % (x, y, z)
    if kind == "placement":
        pos, quat = ser[1]
        return ("App.Placement(App.Vector(%r, %r, %r), "
                "App.Rotation(%r, %r, %r, %r))"
                % (pos[0], pos[1], pos[2],
                   quat[0], quat[1], quat[2], quat[3]))
    if kind == "link":
        return "_get(%r)" % ser[1]
    if kind == "linksub":
        name, subs = ser[1]
        return "(_get(%r), %r)" % (name, subs)
    if kind == "linksublist":
        parts = ["(_get(%r), %r)" % (name, subs)
                 for name, subs in ser[1]]
        return "[%s]" % ", ".join(parts)
    if kind == "linklist":
        return "[%s]" % ", ".join("_get(%r)" % n for n in ser[1])
    if kind in ("strlist", "numlist"):
        return repr(ser[1])
    if kind == "emptylist":
        return "[]"
    raise MacrosError("cannot emit code for value kind %r" % kind)


def _ordered_props(action):
    """Recorded properties in replay write order: BaseFeature first
    (the chain), then other links, then scalars in PropertiesList
    order, SideType last, expressions after all values.  HX-1 (c):
    Midplane is dropped when SideType is recorded (deprecated
    alias; writing it warns and can reset SideType)."""
    props = dict(action.get("props", {}))
    if "SideType" in props:
        props.pop("Midplane", None)
    order = action.get("prop_order", {})

    def _key(item):
        name, ser = item
        if name == "BaseFeature":
            group = 0
        elif ser[0] in ("link", "linksub", "linksublist", "linklist"):
            group = 1
        elif name == "SideType":
            group = 3
        else:
            group = 2
        return (group, order.get(name, 9999))

    return sorted(props.items(), key=_key)


def _var_name(action, taken):
    """A unique Python variable name for the action's feature."""
    base = re.sub(r"[^A-Za-z0-9_]", "_", action["name"]).lower()
    if not base or base[0].isdigit():
        base = "feat_" + base
    name = "_" + base
    count = 2
    while name in taken:
        name = "_%s%d" % (base, count)
        count += 1
    taken.add(name)
    return name


def render_macro(name, actions, source_label=None):
    """Render the recorded actions as a .FCMacro source string."""
    import datetime
    lines = []
    lines.append("# %s.FCMacro — recorded by Modern Display (Macros)" % name)
    lines.append("# Recorded %s from document %r: %d action%s."
                 % (datetime.date.today().isoformat(),
                    source_label or "?",
                    len(actions), "" if len(actions) == 1 else "s"))
    lines.append("# macro-actions: %d" % len(actions))
    needed = []
    created = set(action["name"] for action in actions)
    for action in actions:
        for obj_name in action_required_objects(action):
            # Objects the macro itself creates (an earlier action's
            # feature, e.g. the Pad a Fillet's Base names) are not
            # preconditions — only objects that must already exist.
            if obj_name not in needed and obj_name not in created:
                needed.append(obj_name)
    if needed:
        lines.append("# Replay: open the target document first — it must "
                     "contain these objects by name: %s."
                     % ", ".join(needed))
    else:
        lines.append("# Replay: open the target document first, then run "
                     "this file.")
    lines.append("# Then run this file (Macros > Replay in the Modern "
                 "Display strip, or headless: build the target document "
                 "in a small driver script and exec this file — see the "
                 "SH-18 corpus case for a working driver).")
    lines.append("# Each action prints one line with the rebuilt volume. "
                 "A missing object, a name that already exists, or an "
                 "invalid feature stops the run with an error naming it.")
    lines.append("# The whole replay is one transaction: a failure "
                 "rolls every action back, and one Undo removes a "
                 "successful replay.")
    lines.append("# NOTE: sketch creation is not recorded (v1) — the "
                 "profile sketches must already exist in the target "
                 "document. Parameter expressions (if any) need their "
                 "parameter set to exist too.")
    lines.append("import FreeCAD as App")
    lines.append("")
    lines.append("# The runner may pre-bind `doc` (GUI replay does); a "
                 "plain run takes the active document.")
    lines.append("try:")
    lines.append("    doc")
    lines.append("except NameError:")
    lines.append("    doc = App.ActiveDocument")
    lines.append("if doc is None:")
    lines.append("    raise RuntimeError(\"Macros: no active document — "
                 "open the target document first.\")")
    lines.append("")
    lines.append("_SOLID_TYPE = %r" % "PartDesign::Feature")
    lines.append("")
    lines.append("def _get(_name):")
    lines.append("    _obj = doc.getObject(_name)")
    lines.append("    if _obj is None:")
    lines.append("        raise RuntimeError(\"Macros: target document has "
                 "no object named %r (needed by this macro).\" % _name)")
    lines.append("    return _obj")
    lines.append("")
    lines.append("doc.openTransaction(%r)"
                 % ("Macro %s" % name))
    lines.append("try:")
    taken = set()
    for index, action in enumerate(actions):
        var = _var_name(action, taken)
        title = action.get("title", action["name"])
        # R-15: actions run indented inside the one transaction.
        def _emit(text):
            lines.append("    " + text if text else "")
        _emit("# --- Action %d: %s (%s %r) ---"
              % (index + 1, title, action["type"], action["name"]))
        if action.get("volume") is not None:
            _emit("# recorded volume: %.2f mm^3" % action["volume"])
        _emit("if doc.getObject(%r) is not None:" % action["name"])
        _emit("    raise RuntimeError(%s)"
              % repr("Macros: object %r already exists — replay "
                     "onto a fresh document, or delete the "
                     "existing features first." % action["name"]))
        _emit("%s = doc.addObject(%r, %r)"
              % (var, action["type"], action["name"]))
        if action.get("body"):
            _emit("_body = _get(%r)" % action["body"])
            _emit("_body.addObject(%s)" % var)
        if action.get("label") and action["label"] != action["name"]:
            _emit("%s.Label = %r" % (var, action["label"]))
        for prop_name, ser in _ordered_props(action):
            code = _code_for_value(ser)
            comment = ""
            if ser[0] == "quantity":
                comment = "  # %s" % ser[2]
            _emit("%s.%s = %s%s" % (var, prop_name, code, comment))
        for path, expr in action.get("expressions", []):
            _emit("%s.setExpression(%r, %r)" % (var, path, expr))
        if action.get("body"):
            # R-15 explicit Tip: body.addObject advances the Tip
            # for a solid feature but NOT for a Transformed one
            # (pattern/mirror — probed), and a datum must never
            # become the Tip. PartDesign::Feature is exactly the
            # solid set (a datum plane is not derived from it).
            _emit("if %s.isDerivedFrom(_SOLID_TYPE):" % var)
            _emit("    _body.Tip = %s" % var)
        _emit("doc.recompute()")
        _emit("if not %s.isValid():" % var)
        _emit("    raise RuntimeError(%s)"
              % repr("Macros: %r is invalid after replay (%s)."
                     % (action["name"], title)))
        _emit("print(%r + \" -> %%.2f mm^3\" %% %s.Shape.Volume)"
              % ("%s: %s" % (action["name"], title), var))
        _emit("")
    lines.append("except BaseException:")
    lines.append("    doc.abortTransaction()")
    lines.append("    raise")
    lines.append("doc.commitTransaction()")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Macro files: directory, list, save, replay
# ---------------------------------------------------------------------------


def macro_dir():
    """The stock macro directory (probe f16_probe1)."""
    try:
        path = App.ConfigGet("UserMacroPath")
    except Exception:
        path = ""
    if not path:
        path = os.path.expanduser("~/.local/share/FreeCAD/Macro")
    return path


def macro_file_path(name, directory=None):
    """The file path for a macro name (sanitized, .FCMacro)."""
    clean = re.sub(r"[^A-Za-z0-9 _\-]", "", name or "").strip()
    clean = clean.replace(" ", "_") or "Macro"
    directory = directory or macro_dir()
    return os.path.join(directory, clean + ".FCMacro")


def list_macros(directory=None):
    """Saved macros newest-first: {name, path, actions} — actions is
    the count from the file header, or None for a macro not recorded
    here (e.g. a hand-written one)."""
    directory = directory or macro_dir()
    rows = []
    if not os.path.isdir(directory):
        return rows
    for filename in sorted(os.listdir(directory)):
        if not filename.endswith(".FCMacro"):
            continue
        path = os.path.join(directory, filename)
        count = None
        try:
            with open(path, "r") as handle:
                for line in handle:
                    if line.startswith("# macro-actions:"):
                        try:
                            count = int(line.split(":", 1)[1].strip())
                        except Exception:
                            count = None
                        break
                    if not line.startswith("#"):
                        break
        except Exception:
            count = None
        rows.append({"name": filename[:-len(".FCMacro")],
                     "path": path, "actions": count})
    rows.sort(key=lambda row: os.path.getmtime(row["path"]),
              reverse=True)
    return rows


def save_macro(name, actions, directory=None, source_label=None):
    """Write the recorded actions as a macro file. Never overwrites
    silently: a colliding name gets _2, _3, ... Returns the path."""
    directory = directory or macro_dir()
    try:
        os.makedirs(directory, exist_ok=True)
    except Exception as exc:
        raise MacrosError("cannot create the macro directory %r (%s)"
                          % (directory, exc))
    base = macro_file_path(name, directory)
    path = base
    count = 2
    while os.path.exists(path):
        stem = base[:-len(".FCMacro")]
        path = "%s_%d.FCMacro" % (stem, count)
        count += 1
    try:
        with open(path, "w") as handle:
            handle.write(render_macro(name, actions, source_label))
    except Exception as exc:
        raise MacrosError("cannot write the macro file %r (%s)"
                          % (path, exc))
    return path


def _replay_snapshot(doc):
    """(object names, {body name: tip name}) before a replay — the
    state a failed replay must restore exactly (R-15)."""
    names = set()
    tips = {}
    for obj in list(doc.Objects):
        try:
            names.add(obj.Name)
        except Exception:
            continue
        try:
            if obj.isDerivedFrom("PartDesign::Body"):
                tip = obj.Tip
                tips[obj.Name] = tip.Name if tip is not None else None
        except Exception:
            pass
    return names, tips


def _rollback_replay(doc, before_names, before_tips):
    """Undo a failed replay's partial work (R-15): abort the open
    transaction, verify-remove every object the run created
    (scrubbing the rollback set first, fail-closed per object — the
    reap standard), restore every Body Tip, recompute. A macro
    recorded since R-15 aborts its own transaction, so the abort
    here is a no-op and nothing survives to remove; a pre-R-15 or
    hand-written macro that committed as it went is cleaned up by
    the verify-remove. Never raises; returns the names removed."""
    try:
        doc.abortTransaction()
    except Exception as exc:
        App.Console.PrintWarning(
            "Modern macros: rollback abort failed (%s) — "
            "verify-removing created objects anyway.\n" % exc)
    removed = []
    try:
        survivors = [obj for obj in list(doc.Objects)
                     if obj.Name not in before_names]
    except Exception:
        survivors = []
    for obj in reversed(survivors):
        name = obj.Name
        try:
            import ModernDisplayTimeline as _Timeline
            _Timeline.remove_from_rollback_excluded(doc, obj)
        except Exception as exc:
            # Fail-closed: an unprovable scrub keeps the object and
            # says so, rather than deleting it unscrubbed.
            App.Console.PrintWarning(
                "Modern macros: rollback kept %s — its rollback-set "
                "scrub failed (%s). Delete it by hand.\n"
                % (name, exc))
            continue
        try:
            doc.removeObject(name)
            removed.append(name)
        except Exception as exc:
            App.Console.PrintWarning(
                "Modern macros: rollback could not remove %s (%s).\n"
                % (name, exc))
    for body_name, tip_name in before_tips.items():
        try:
            body = doc.getObject(body_name)
            if body is None:
                continue
            tip = doc.getObject(tip_name) if tip_name else None
            current = body.Tip
            if (current.Name if current is not None else None) \
                    != tip_name:
                body.Tip = tip
        except Exception:
            pass
    try:
        doc.recompute()
    except Exception:
        pass
    return removed


def replay_macro(path, doc):
    """Replay a macro file on ``doc`` atomically (R-15). Returns
    (ok, output_text) — the output is the macro's own printed lines
    plus any error, so the caller can show it inline. The file runs
    with ``doc`` pre-bound, inside one transaction: a failure on any
    action rolls the whole replay back (no half-applied model, no
    name collisions on retry), and a success is one undo step. The
    caller must not replay while a guided panel transaction is open
    (transactions do not nest — opening one commits the panel's);
    the panel checks that before calling."""
    if doc is None:
        return (False, "ERROR: no document — open the target "
                       "document first.\n")
    try:
        with open(path, "r") as handle:
            source = handle.read()
    except Exception as exc:
        return (False, "ERROR: cannot read %r (%s)\n" % (path, exc))
    before_names, before_tips = _replay_snapshot(doc)
    buffer = io.StringIO()
    glob = {"__name__": "macros_replay", "doc": doc}
    old_out, old_err = sys.stdout, sys.stderr
    try:
        sys.stdout, sys.stderr = buffer, buffer
        doc.openTransaction("Macro replay")
        try:
            exec(compile(source, path, "exec"), glob)
        except BaseException:
            _rollback_replay(doc, before_names, before_tips)
            raise
        doc.commitTransaction()
    except Exception as exc:
        return (False, buffer.getvalue() + "ERROR: %s\n"
                "The replay was rolled back — the document is "
                "unchanged.\n" % exc)
    finally:
        sys.stdout, sys.stderr = old_out, old_err
    return (True, buffer.getvalue())


# ---------------------------------------------------------------------------
# Recorder: the in-memory session behind the panel
# ---------------------------------------------------------------------------

_RECORDER = {
    "active": False,
    "name": None,
    "actions": [],
    "incomplete": None,
    "source_doc": None,
}


def is_recording():
    return bool(_RECORDER["active"])


def recording_name():
    return _RECORDER["name"]


def recorded_actions():
    return list(_RECORDER["actions"])


def recording_incomplete():
    """The reason the session is incomplete (a step that could not be
    recorded), or None."""
    return _RECORDER["incomplete"]


def start_recording(name=None):
    """Begin a recording session. The name defaults to "Macro N". Any
    previous session's actions are discarded (a new Record always
    starts fresh — the old macro is already a file if it was saved)."""
    if not name:
        existing = list_macros()
        name = "Macro %d" % (len(existing) + 1)
    _RECORDER["active"] = True
    _RECORDER["name"] = name
    _RECORDER["actions"] = []
    _RECORDER["incomplete"] = None
    try:
        doc = App.ActiveDocument
        _RECORDER["source_doc"] = doc.Label if doc is not None else None
    except Exception:
        _RECORDER["source_doc"] = None
    App.Console.PrintMessage(
        "Modern macros: recording started (%s).\n" % name)
    return name


def record_action(action):
    """Append one recorded action (a no-op while not recording)."""
    if not _RECORDER["active"]:
        return False
    _RECORDER["actions"].append(action)
    App.Console.PrintMessage(
        "Modern macros: recorded %s.\n" % action.get("title", "?"))
    return True


def record_panel_accept(panel):
    """The GuidedPanelBase.accept() hook (F16): snapshot the panel's
    just-committed feature(s) into the active recording. Create path
    only — an edit re-applies params to an existing feature and must
    not record a create. Returns True when an action was recorded."""
    if not _RECORDER["active"]:
        return False
    if getattr(panel, "_is_edit", False):
        return False
    try:
        features = panel._recorded_features()
    except Exception:
        features = [getattr(panel, "feature", None)]
    recorded = False
    for feat in features:
        if feat is None:
            continue
        try:
            action = snapshot_feature(
                feat,
                kind=getattr(panel, "_panel_kind", None),
                body=getattr(panel, "body", None))
        except MacrosError as exc:
            _RECORDER["incomplete"] = str(exc)
            App.Console.PrintWarning(
                "Modern macros: could not record this step (%s) — "
                "the macro will be incomplete.\n" % exc)
            continue
        record_action(action)
        recorded = True
    return recorded


def cancel_recording():
    """Stop recording and discard the session (the D8 off-switch uses
    this — off restores the pre-F16 behaviour, which is no recording
    at all). Returns the discarded action count."""
    count = len(_RECORDER["actions"])
    _RECORDER["active"] = False
    _RECORDER["name"] = None
    _RECORDER["actions"] = []
    _RECORDER["incomplete"] = None
    _RECORDER["source_doc"] = None
    if count:
        App.Console.PrintWarning(
            "Modern macros: recording stopped — %d recorded action%s "
            "discarded (not saved).\n"
            % (count, "" if count == 1 else "s"))
    return count


def stop_recording(directory=None):
    """Stop recording and save the macro. Returns (path, message) —
    path is None when nothing was recorded (an empty session saves no
    file)."""
    name = _RECORDER["name"] or "Macro"
    actions = list(_RECORDER["actions"])
    incomplete = _RECORDER["incomplete"]
    source = _RECORDER["source_doc"]
    _RECORDER["active"] = False
    _RECORDER["name"] = None
    _RECORDER["actions"] = []
    _RECORDER["incomplete"] = None
    _RECORDER["source_doc"] = None
    if not actions:
        return (None, "Nothing recorded — no macro saved.")
    path = save_macro(name, actions, directory=directory,
                      source_label=source)
    message = "Saved %s (%d action%s)." % (
        os.path.basename(path), len(actions),
        "" if len(actions) == 1 else "s")
    if incomplete:
        message += " Incomplete: %s" % incomplete
    App.Console.PrintMessage("Modern macros: %s\n" % message)
    return (path, message)


# ---------------------------------------------------------------------------
# UI: Macros panel (Qt imported lazily — the module imports headless)
# ---------------------------------------------------------------------------

_MACROS_DOCK_OBJECT_NAME = "ModernMacrosDock"
_MACROS_DOCK_TITLE = "Modern Macros"


def _qt():
    import FreeCADGui as GuiQt
    from PySide import QtWidgets, QtCore
    return QtWidgets, QtCore


class MacrosPanel(object):
    """The Macros panel widget (built lazily; see build())."""

    def __init__(self):
        self._widget = None
        self._status = None
        self._name_field = None
        self._record_btn = None
        self._list = None
        self._replay_btn = None
        self._output = None
        self._last_note = None

    def build(self):
        QtWidgets, QtCore = _qt()
        if self._widget is not None:
            return self._widget
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(widget)
        layout.setContentsMargins(6, 6, 6, 6)
        self._status = QtWidgets.QLabel("Macros")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)
        name_row = QtWidgets.QHBoxLayout()
        name_row.addWidget(QtWidgets.QLabel("Name:"))
        self._name_field = QtWidgets.QLineEdit(widget)
        self._name_field.setPlaceholderText("Macro name")
        self._name_field.setText("Macro %d" % (len(list_macros()) + 1))
        name_row.addWidget(self._name_field, 1)
        self._record_btn = QtWidgets.QPushButton("Record", widget)
        self._record_btn.setToolTip(
            "Record the guided-panel steps you perform next as a "
            "named macro. Stop saves it as a Python macro file.")
        self._record_btn.clicked.connect(self._on_record_clicked)
        name_row.addWidget(self._record_btn)
        layout.addLayout(name_row)
        self._list = QtWidgets.QListWidget(widget)
        self._list.setSelectionMode(
            QtWidgets.QAbstractItemView.SingleSelection)
        self._list.itemSelectionChanged.connect(self._sync_buttons)
        layout.addWidget(self._list, 1)
        btn_row = QtWidgets.QHBoxLayout()
        self._replay_btn = QtWidgets.QPushButton("Replay", widget)
        self._replay_btn.setToolTip(
            "Replay the selected macro on the active document.")
        self._replay_btn.clicked.connect(self._on_replay)
        refresh_btn = QtWidgets.QPushButton("Refresh", widget)
        refresh_btn.clicked.connect(self.refresh)
        btn_row.addWidget(self._replay_btn)
        btn_row.addStretch(1)
        btn_row.addWidget(refresh_btn)
        layout.addLayout(btn_row)
        self._reason = QtWidgets.QLabel("", widget)
        self._reason.setObjectName("ModernMacrosReason")
        self._reason.setWordWrap(True)
        layout.addWidget(self._reason)
        self._output = QtWidgets.QTextEdit(widget)
        self._output.setReadOnly(True)
        self._output.setFontFamily("monospace")
        self._output.setPlaceholderText(
            "Console output from the last replay appears here.")
        layout.addWidget(self._output, 1)
        self._widget = widget
        self._sync_buttons()
        self.refresh()
        return widget

    def _sync_buttons(self):
        enabled = self._list is not None and bool(
            self._list.selectedItems())
        if self._replay_btn is not None:
            self._replay_btn.setEnabled(enabled)
        reason = getattr(self, "_reason", None)
        if reason is not None:
            reason.setText(
                "" if enabled else
                "Replay is not applicable until a macro is "
                "selected in the list.")

    def _set_status(self, text):
        if self._status is not None:
            import ModernDisplayPanelBase as _PanelBase
            self._status.setText(_PanelBase.plain_user_text(text))

    def _set_note(self, text):
        """The list status — set only when it actually changed, so an
        action message (Saved ..., Replay failed ...) is not clobbered
        by the next refresh (the F15 poll-clobber lesson)."""
        if text != self._last_note:
            self._last_note = text
            self._set_status(text)

    def refresh(self):
        """Rebuild the macro list from the macro directory."""
        if self._widget is None:
            return
        QtWidgets, QtCore = _qt()
        try:
            rows = list_macros()
        except Exception as exc:
            self._set_status("Could not list macros: %s" % exc)
            return
        selected = None
        if self._list is not None and self._list.selectedItems():
            selected = self._list.selectedItems()[0].data(
                QtCore.Qt.UserRole)
        self._list.clear()
        for row in rows:
            if row["actions"] is None:
                text = "%s  (not recorded here)" % row["name"]
            else:
                text = "%s  (%d action%s)" % (
                    row["name"], row["actions"],
                    "" if row["actions"] == 1 else "s")
            item = QtWidgets.QListWidgetItem(text)
            item.setData(QtCore.Qt.UserRole, row["path"])
            item.setToolTip(row["path"])
            self._list.addItem(item)
        if selected is not None:
            for index in range(self._list.count()):
                if self._list.item(index).data(QtCore.Qt.UserRole) \
                        == selected:
                    self._list.setCurrentRow(index)
                    break
        if is_recording():
            self._set_note("Recording %s — %d step%s so far."
                           % (recording_name(),
                              len(recorded_actions()),
                              "" if len(recorded_actions()) == 1
                              else "s"))
            if self._record_btn is not None:
                self._record_btn.setText("Stop and save")
        else:
            self._set_note("%d macro%s in %s"
                           % (len(rows), "" if len(rows) == 1 else "s",
                              macro_dir()))
            if self._record_btn is not None:
                self._record_btn.setText("Record")
        self._sync_buttons()

    def _selected_path(self):
        if self._list is None:
            return None
        items = self._list.selectedItems()
        if not items:
            return None
        QtWidgets, QtCore = _qt()
        return items[0].data(QtCore.Qt.UserRole)

    def _on_record_clicked(self):
        if is_recording():
            try:
                _path, message = stop_recording()
            except MacrosError as exc:
                self._set_status(str(exc))
                return
            self._set_status(message)
            self.refresh()
            return
        name = ""
        if self._name_field is not None:
            name = self._name_field.text().strip()
        start_recording(name or None)
        if self._name_field is not None:
            self._name_field.setText(recording_name())
        self.refresh()

    def _on_replay(self):
        path = self._selected_path()
        if not path:
            return
        doc = App.ActiveDocument
        if doc is None:
            self._set_status(
                "No active document — open the target document first.")
            return
        # R-15: replay opens a transaction; transactions do not
        # nest, so replaying over an open guided panel would
        # commit the panel's uncommitted feature. Refuse plainly.
        try:
            import ModernDisplayPanelBase as _PanelBase
            panel_open = _PanelBase.guided_task_panel_open()
        except Exception:
            panel_open = False
        if panel_open:
            self._set_status(
                "Close the open feature panel first — a replay "
                "cannot run over its uncommitted work.")
            return
        try:
            ok, output = replay_macro(path, doc)
        except Exception as exc:
            ok, output = False, "ERROR: %s\n" % exc
        if self._output is not None:
            self._output.setPlainText(output)
        if ok:
            self._set_status("Replayed %s."
                             % os.path.basename(path))
        else:
            self._set_status("Replay failed — see the output below.")
        self.refresh()


_PANEL = MacrosPanel()


def macros_panel():
    """The singleton panel (builds its widget on first use)."""
    return _PANEL


def macros_dock():
    """The Macros dock widget, or None when absent / headless."""
    if Gui is None:
        return None
    QtWidgets, QtCore = _qt()
    main = Gui.getMainWindow()
    if main is None:
        return None
    return main.findChild(QtWidgets.QDockWidget,
                          _MACROS_DOCK_OBJECT_NAME)


def ensure_macros_dock():
    """Create (or raise) the bottom Macros dock, tabbed with the
    timeline strip when it exists. Returns the dock or None."""
    if Gui is None:
        return None
    QtWidgets, QtCore = _qt()
    main = Gui.getMainWindow()
    if main is None:
        return None
    dock = macros_dock()
    if dock is None:
        dock = QtWidgets.QDockWidget(_MACROS_DOCK_TITLE, main)
        dock.setObjectName(_MACROS_DOCK_OBJECT_NAME)
        dock.setAllowedAreas(QtCore.Qt.BottomDockWidgetArea)
        panel = macros_panel()
        dock.setWidget(panel.build())
        main.addDockWidget(QtCore.Qt.BottomDockWidgetArea, dock)
        timeline = main.findChild(QtWidgets.QDockWidget, "ModernTimeline")
        if timeline is not None:
            main.tabifyDockWidget(timeline, dock)
    dock.show()
    dock.raise_()
    macros_panel().refresh()
    return dock


def hide_macros_dock():
    """Close the Macros dock (used by the D8 off-switch)."""
    dock = macros_dock()
    if dock is not None:
        dock.close()


class MacrosCommand(object):
    """Modern_Macros — open / raise the Macros panel."""

    def GetResources(self):
        return {
            "MenuText": "Macros",
            "ToolTip": "Record guided-panel steps as a named macro and "
                       "replay them, in the GUI or headless",
        }

    def IsActive(self):
        try:
            import ModernDisplayCmd as Cmd
            return Cmd.macros_enabled()
        except Exception:
            return True

    def Activated(self):
        ensure_macros_dock()
