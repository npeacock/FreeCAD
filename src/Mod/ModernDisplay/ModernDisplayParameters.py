# SPDX-License-Identifier: LGPL-2.1-or-later
"""One parameter engine for Modern Display (R-16).

Leaf module: imports ``FreeCAD`` (App layer) and the standard
library only -- no Gui, no other Modern Display module -- so the
sketch dimension tools, the guided feature panels and the
assembly joint panel can all import it at module level without a
dependency cycle, and it stays importable headless
(FreeCADCmd).  Before R-16 the engine lived in three diverged
copies: the sketch module owned the VarSet parameters and the
dimension binding, the guided module re-implemented the unit
check, the invalid scan and the feature binding, and the
assembly panel reached both through lazy imports.  The copies
disagreed about what a refusal leaves behind; this module is
the single statement of the semantics every surface shares:

* Named user parameters live in a stock ``App::VarSet`` --
  the one named ``Parameters`` when present, otherwise the
  document's VarSet (a stock-created one), created on demand
  only when adding.  Expressions always qualify a bare
  parameter name with the VarSet's *actual* internal name, so
  the fallback VarSet works instead of producing references
  to a ``Parameters`` object that does not exist.
* Typed text: a leading ``=`` marks an expression
  (``=width * 2``); a bare parameter name alone is the same.
  Bad expressions fail loud, naming the parameter, before
  anything is written (validated with ``evalExpression`` --
  ``setExpression`` itself never raises, probe 2026-12-07).
* One unit check: a length result (or a plain number) fits a
  length value, an angle result (or a plain number) fits an
  angle value, a plain number only fits a count or a unitless
  value, and a count must be whole.  Anything else -- a
  mismatched unit, a yes/no result, a value that is not a
  finite number, an unknown target unit, a result whose unit
  cannot be read -- refuses.  The check never fails open:
  the stock engine does not refuse a unit mismatch on a
  feature property (probe 2026-12-09), so this check is what
  keeps a bad binding from silently becoming a wrong value.
* Restore on refuse, judged by newly-invalid diff: a write
  (parameter value/expression, dimension binding, feature
  binding, joint drive/limit binding) that leaves an object
  invalid *that was not invalid before* is undone -- the old
  value, the old expression, or no expression -- and refuses
  naming what went invalid.  An object that was already
  invalid does not block an unrelated edit, and a write that
  repairs an invalid object succeeds.  When the restore
  itself fails, the refusal says so instead of claiming the
  old state is back.
* Delete refuses while anything references the parameter --
  qualified (``Parameters.width``), by label
  (``<<Parameters>>.width``), or a sibling parameter's own
  expression (stored unqualified on the VarSet) -- naming
  the referrers.  Rename rewrites referencing expressions
  (stock ``renameProperty``); a rename that leaves something
  newly invalid is renamed back and refuses.

Callers own the transaction.  Sketch- and feature-specific
value access (a constraint datum, a dotted property path) is
passed in as read/write callables; everything else -- name
normalisation, validation, the invalid diff, restore -- is
here, once.
"""

import math
import re as _re

import FreeCAD as App


PARAMETERS_OBJECT_NAME = "Parameters"
PARAMETERS_GROUP = "Parameters"
PARAMETER_UNITS = ("mm", "deg", "")
# Every unit a value can be bound as: parameter units plus the
# occurrence count feature fields use.
BINDING_UNITS = ("mm", "deg", "count", "")
_PARAMETER_NAME_RE = _re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_PARAMETER_TOKEN_RE = _re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

_PARAMETER_PROPERTY_TYPES = {
    "mm": "App::PropertyLength",
    "deg": "App::PropertyAngle",
    "": "App::PropertyFloat",
}

_UNIT_WORDS = {
    "mm": "millimetres",
    "deg": "degrees",
    "count": "a whole-number count",
    "": "a plain number with no unit",
}


def _warn(action, exc):
    """Warn instead of silently swallowing a failed expression
    write (R-10): the caller still refuses/restores best-effort,
    but the failure leaves a trail."""
    try:
        App.Console.PrintWarning(
            "ModernDisplay: %s failed (%s)\n" % (action, exc))
    except Exception:
        pass


def expression_is_shaped(text):
    """True when typed text is expression-shaped, not a plain value.

    A leading "=" marks an expression; a bare identifier alone is a
    parameter name. Used by the dimension box so expression text is
    not red-marked as an unparsable number — the commit path resolves
    it (and fails loud there when the name does not exist).
    """
    try:
        txt = str(text).strip()
    except Exception:
        return False
    if not txt:
        return False
    if txt.startswith("="):
        return True
    return _PARAMETER_NAME_RE.match(txt) is not None


def get_parameters_object(doc, create=False):
    """The document's VarSet ("Parameters"), or None.

    Prefers the VarSet actually named "Parameters"; falls back to any
    VarSet in the document (a stock-created one); creates one only
    when ``create`` is set. The caller owns the transaction.
    """
    if doc is None:
        return None
    try:
        objects = list(doc.Objects)
    except Exception:
        return None
    for obj in objects:
        try:
            if obj.Name == PARAMETERS_OBJECT_NAME \
                    and obj.TypeId == "App::VarSet":
                return obj
        except Exception:
            continue
    for obj in objects:
        try:
            if obj.TypeId == "App::VarSet":
                return obj
        except Exception:
            continue
    if not create:
        return None
    try:
        vs = doc.addObject("App::VarSet", PARAMETERS_OBJECT_NAME)
    except Exception:
        return None
    try:
        vs.Label = PARAMETERS_OBJECT_NAME
    except Exception:
        pass
    return vs


def parameters_object_name(doc):
    """Internal name expressions must qualify parameter names
    with: the actual VarSet's name, or "Parameters" when the
    document has none yet (the name one would be created with)."""
    vs = get_parameters_object(doc)
    if vs is not None:
        try:
            return str(vs.Name)
        except Exception:
            pass
    return PARAMETERS_OBJECT_NAME


def _parameter_unit_of(vs, name):
    """("mm" | "deg" | "", type) for a VarSet property, or None."""
    try:
        tid = vs.getTypeIdOfProperty(name)
    except Exception:
        return None
    if tid == "App::PropertyLength":
        return ("mm", "length")
    if tid == "App::PropertyAngle":
        return ("deg", "angle")
    if tid == "App::PropertyFloat":
        return ("", "number")
    return None


def list_parameters(doc):
    """[{name, value, unit, type, expression, comment}] for the doc.

    Only properties in the "Parameters" group count — the VarSet's
    built-ins (Label, Visibility, ExpressionEngine) are not user
    parameters. Sorted by name.
    """
    vs = get_parameters_object(doc)
    if vs is None:
        return []
    try:
        engine = dict(vs.ExpressionEngine or [])
    except Exception:
        engine = {}
    out = []
    try:
        names = list(vs.PropertiesList)
    except Exception:
        return []
    for name in sorted(names):
        try:
            if vs.getGroupOfProperty(name) != PARAMETERS_GROUP:
                continue
        except Exception:
            continue
        unit_of = _parameter_unit_of(vs, name)
        if unit_of is None:
            continue
        unit, ptype = unit_of
        try:
            raw = getattr(vs, name)
        except Exception:
            continue
        try:
            value = float(raw.Value) if hasattr(raw, "Value") \
                else float(raw)
        except Exception:
            continue
        try:
            comment = vs.getDocumentationOfProperty(name) or ""
        except Exception:
            comment = ""
        out.append({"name": name, "value": value, "unit": unit,
                    "type": ptype, "expression": engine.get(name, ""),
                    "comment": comment})
    return out


def is_valid_parameter_name(name):
    """A parameter name is a plain identifier (no spaces, no digits first)."""
    try:
        return _PARAMETER_NAME_RE.match(str(name)) is not None
    except Exception:
        return False


def _finite_float(value, what):
    """``value`` as a finite float, or ValueError naming ``what``."""
    if isinstance(value, bool):
        raise ValueError("%s is a yes/no result, not a number"
                         % (what,))
    try:
        number = float(value)
    except Exception:
        raise ValueError("%s did not evaluate to a number" % (what,))
    if not math.isfinite(number):
        raise ValueError(
            "%s evaluates to %s, which is not a usable value"
            % (what, number))
    return number


def _set_parameter_property_value(vs, name, unit, value):
    """Assign a plain float to a VarSet property (length/angle/float)."""
    number = _finite_float(value, "parameter '%s'" % (name,))
    try:
        setattr(vs, name, number)
    except Exception as exc:
        raise ValueError("could not set parameter '%s': %s"
                         % (name, exc))


def invalid_object_names(doc):
    """Names of objects whose State contains "Invalid"."""
    out = []
    if doc is None:
        return out
    try:
        objects = list(doc.Objects)
    except Exception:
        return out
    for obj in objects:
        try:
            if "Invalid" in (obj.State or []):
                out.append(obj.Name)
        except Exception:
            continue
    return out


def _newly_invalid(doc, before):
    """Sorted names invalid now that were not in ``before``."""
    return sorted(set(invalid_object_names(doc)) - set(before))


def _recompute(doc):
    try:
        doc.recompute()
    except Exception:
        pass


def normalize_expression(text, doc):
    """User-typed expression text -> the engine form.

    Strips a leading "="; bare parameter names become
    "<VarSet>.<name>" with the document's actual VarSet name
    ("Parameters.width" in the usual case). Names already
    qualified (preceded by ".") are left alone, so
    "=Parameters.width * 2" is unchanged and "=width * 2"
    becomes "Parameters.width * 2". Raises ValueError on
    empty text.
    """
    try:
        txt = str(text).strip()
    except Exception:
        raise ValueError("empty expression")
    if txt.startswith("="):
        txt = txt[1:].strip()
    if not txt:
        raise ValueError("empty expression")
    try:
        known = {p["name"] for p in list_parameters(doc)} \
            if doc is not None else set()
    except Exception:
        known = set()
    prefix = parameters_object_name(doc)

    def _sub(match):
        word = match.group(0)
        start = match.start()
        if start > 0 and txt[start - 1] == ".":
            return word
        if word in known:
            return prefix + "." + word
        return word

    return _PARAMETER_TOKEN_RE.sub(_sub, txt)


def display_expression(expression, doc):
    """Engine-form expression -> the user form ("Parameters.width" -> "width").

    Only names that are parameters of this document are shortened,
    under the VarSet's actual name or its label form.
    """
    try:
        txt = str(expression)
    except Exception:
        return ""
    if not txt:
        return ""
    try:
        known = {p["name"] for p in list_parameters(doc)} \
            if doc is not None else set()
    except Exception:
        known = set()
    if not known:
        return txt
    vs = get_parameters_object(doc)
    prefixes = []
    if vs is not None:
        try:
            prefixes.append(_re.escape(str(vs.Name)))
        except Exception:
            pass
        try:
            label = str(vs.Label)
            if label:
                prefixes.append(r"<<%s>>" % _re.escape(label))
        except Exception:
            pass
    if not prefixes:
        prefixes = [_re.escape(PARAMETERS_OBJECT_NAME)]

    def _sub(match):
        name = match.group(1)
        if name in known:
            return name
        return match.group(0)

    for prefix in prefixes:
        txt = _re.sub(prefix + r"\.([A-Za-z_][A-Za-z0-9_]*)",
                      _sub, txt)
    return txt


def expression_value(result, unit, expression, subject=None):
    """Float value of an evalExpression result, with the unit check.

    ``unit`` is the target value's unit: "mm" (length), "deg"
    (angle), "count" (a whole-number occurrence count) or ""
    (unitless). A matching-unit result or a plain number (taken
    as the target unit) is accepted; a count must also be whole.
    ``subject`` names the target in the refusal ("parameter
    'width'"); without it the refusal names the value kind.
    Anything else raises ValueError -- never a silent wrong
    value (see the module docstring).
    """
    what = "expression %r" % (expression,)
    if unit not in BINDING_UNITS:
        raise ValueError(
            "%s cannot bind here: %r is not a unit a value can "
            "be bound as" % (what, unit))
    if isinstance(result, bool):
        raise ValueError(
            "%s is a yes/no result, not a number" % (what,))
    if isinstance(result, (int, float)):
        value = _finite_float(result, what)
    else:
        try:
            qty = result.Value
        except Exception:
            raise ValueError(
                "%s did not evaluate to a number" % (what,))
        try:
            result_unit = result.Unit
        except Exception:
            raise ValueError(
                "%s evaluated to a value whose unit cannot be "
                "checked, so it was not used" % (what,))
        try:
            if unit == "mm":
                ok = result_unit == App.Units.Unit("mm") \
                    or result_unit == App.Units.Unit("")
            elif unit == "deg":
                ok = result_unit == App.Units.Unit("deg") \
                    or result_unit == App.Units.Unit("")
            else:  # count / unitless: plain numbers only
                ok = result_unit == App.Units.Unit("")
        except Exception:
            raise ValueError(
                "%s evaluated to a value whose unit cannot be "
                "checked, so it was not used" % (what,))
        if not ok:
            needs = ("needs %s" % _UNIT_WORDS[unit])
            if subject:
                raise ValueError(
                    "%s for %s evaluates to %s, but %s %s"
                    % (what, subject, result_unit, subject, needs))
            raise ValueError(
                "%s evaluates to %s, but this value %s"
                % (what, result_unit, needs))
        value = _finite_float(qty, what)
    if unit == "count":
        if abs(value - round(value)) > 1e-9:
            raise ValueError(
                "%s evaluates to %s, but an occurrence count "
                "must be a whole number" % (what, value))
        return int(round(value))
    return value


def validate_expression(obj, expression, unit, subject=None):
    """(normalized, value) for typed ``expression`` against ``obj``.

    Normalises (bare parameter names qualify), evaluates with
    ``evalExpression`` -- a missing parameter raises ValueError
    naming it -- and applies the one unit check. Nothing is
    written.
    """
    doc = getattr(obj, "Document", None)
    normalized = normalize_expression(expression, doc)
    try:
        result = obj.evalExpression(normalized)
    except Exception as exc:
        if subject:
            raise ValueError(
                "expression %r for %s failed: %s"
                % (expression, subject, exc))
        raise ValueError("expression %r failed: %s"
                         % (expression, exc))
    return normalized, expression_value(
        result, unit, expression, subject=subject)


def bound_expression(obj, path):
    """The expression bound to ``obj`` at ``path``, or None.

    Stock stores a sub-path binding with a leading dot
    (".AttachmentOffset.Base.z", probe 2026-12-09) while a
    plain property is stored bare -- both spellings are checked.
    """
    if obj is None:
        return None
    try:
        engine = obj.ExpressionEngine or []
    except Exception:
        return None
    for entry_path, expr in engine:
        try:
            if entry_path == path or entry_path == "." + path:
                return expr
        except Exception:
            continue
    return None


def property_path_value(obj, path):
    """The current (evaluated) value of a property path, as a float.

    Dotted paths walk attributes ("Offset2.Base.z" reads the
    Placement's z in mm). Raises ValueError when the path does not
    resolve to a number.
    """
    try:
        current = obj
        for part in str(path).split("."):
            current = getattr(current, part)
    except Exception as exc:
        raise ValueError(
            "could not read %r on %s: %s"
            % (path, getattr(obj, "Name", "?"), exc))
    try:
        return float(current.Value) if hasattr(current, "Value") \
            else float(current)
    except Exception:
        raise ValueError(
            "%r on %s did not read as a number"
            % (path, getattr(obj, "Name", "?")))


def set_property_path_value(obj, path, value):
    """Set a property path to a static value, preserving siblings.

    A plain property is a setattr. A placement sub-path
    ("AttachmentOffset.Base.z", "Offset2.Base.z") rebuilds the
    Placement with just that Base component replaced, so the
    other components and the rotation survive the write.
    """
    parts = str(path).split(".")
    if len(parts) == 1:
        try:
            setattr(obj, parts[0], float(value))
        except Exception as exc:
            raise ValueError("could not set %r: %s" % (path, exc))
        return
    if len(parts) == 3 and parts[1] == "Base" \
            and parts[2] in ("x", "y", "z"):
        try:
            placement = getattr(obj, parts[0])
            base = placement.Base
            coords = {"x": base.x, "y": base.y, "z": base.z}
            coords[parts[2]] = float(value)
            setattr(obj, parts[0], App.Placement(
                App.Vector(coords["x"], coords["y"], coords["z"]),
                placement.Rotation))
        except Exception as exc:
            raise ValueError("could not set %r: %s" % (path, exc))
        return
    raise ValueError("unsupported dotted path %r" % (path,))


def _restore_binding(obj, path, old_expr, old_value, write_value):
    """Put a binding back after a refused write. Returns None
    when the old state is restored, else a plain-words note
    saying what could not be restored."""
    problems = []
    try:
        obj.setExpression(path, old_expr)
    except Exception as exc:  # noqa: BLE001 - reported, not hidden
        _warn("setExpression", exc)
        problems.append("the old binding could not be put back "
                        "(%s)" % (exc,))
    if old_expr is None and old_value is not None \
            and write_value is not None:
        try:
            write_value(old_value)
        except Exception as exc:  # noqa: BLE001 - reported
            problems.append("the old value could not be put "
                            "back (%s)" % (exc,))
    _recompute(getattr(obj, "Document", None))
    if not problems:
        # Verify, do not assume: the binding in the engine must
        # be the one that was there before the refused write.
        try:
            now = bound_expression(obj, path)
        except Exception:
            now = old_expr
        if now != old_expr:
            problems.append(
                "the binding now reads %r instead of %r"
                % (now, old_expr))
    return "; ".join(problems) if problems else None


def bind_to_expression(obj, path, expression, unit,
                       read_value=None, write_value=None,
                       subject=None):
    """Bind ``obj``'s ``path`` to typed ``expression``.

    Validated before anything is written (a bad name or a unit
    mismatch raises ValueError naming the parameter, nothing
    written). On a recompute that leaves something newly
    invalid the old binding/value is restored and ValueError
    names the expression and what went invalid; a restore
    failure is stated in the refusal. Returns the evaluated
    value. The caller owns the transaction.

    ``read_value``/``write_value`` access the static value at
    ``path`` (a constraint datum, a dotted property); without
    them only the binding itself is restored.
    """
    if obj is None:
        raise ValueError("nothing to bind")
    normalized, value = validate_expression(
        obj, expression, unit, subject=subject)
    old_expr = bound_expression(obj, path)
    old_value = None
    if read_value is not None:
        try:
            old_value = read_value()
        except Exception:
            old_value = None
    doc = getattr(obj, "Document", None)
    before = invalid_object_names(doc)
    obj.setExpression(path, normalized)
    _recompute(doc)
    newly = _newly_invalid(doc, before)
    if newly:
        problem = _restore_binding(
            obj, path, old_expr, old_value, write_value)
        message = (
            "expression %r did not recompute for %s (left %s "
            "invalid) — %s"
            % (expression, subject or path, ", ".join(newly),
               "the old binding was restored"
               if old_expr is not None and problem is None
               else "the binding was removed"
               if problem is None
               else "restore failed: " + problem))
        raise ValueError(message)
    return value


def unbind(obj, path, read_value=None, write_value=None,
           subject=None):
    """Clear ``obj``'s binding at ``path``, keeping its value.

    The value keeps its current evaluated number as a plain
    static value. Returns the value, or the current value when
    there was no binding. A clear or value write that fails
    raises ValueError -- the caller must not go on believing
    the value is unbound when the engine still owns it (a
    plain write would then be silently ignored on recompute).
    The caller owns the transaction.
    """
    if obj is None:
        return None
    value = None
    if read_value is not None:
        try:
            value = read_value()
        except Exception:
            value = None
    if bound_expression(obj, path) is None:
        return value
    try:
        obj.setExpression(path, None)
    except Exception as exc:
        _warn("setExpression", exc)
        raise ValueError(
            "could not clear the binding on %s (%s) — it is "
            "still bound" % (subject or path, exc))
    if bound_expression(obj, path) is not None:
        raise ValueError(
            "could not clear the binding on %s — it is still "
            "bound" % (subject or path,))
    if value is not None and write_value is not None:
        try:
            write_value(value)
        except Exception as exc:
            raise ValueError(
                "the binding on %s was cleared, but its value "
                "could not be kept as a plain value (%s)"
                % (subject or path, exc))
    _recompute(getattr(obj, "Document", None))
    return value


def _parameter_entry(doc, name):
    for entry in list_parameters(doc):
        if entry["name"] == name:
            return entry
    return None


def add_parameter(doc, name, value, unit="mm", expression=None,
                  comment=""):
    """Add a user parameter; returns its list_parameters() dict.

    ``expression`` (user text, "=" optional) makes the parameter
    itself expression-driven; otherwise ``value`` is the static
    value. A bad name, a duplicate, a bad expression, or a
    recompute that leaves something newly invalid raises
    ValueError naming the parameter — a failed add removes the
    property again, so the document is left as it was.
    The caller owns the transaction.
    """
    if not is_valid_parameter_name(name):
        raise ValueError(
            "'%s' is not a valid parameter name — use letters, "
            "digits and _, not starting with a digit" % (name,))
    if unit not in PARAMETER_UNITS:
        raise ValueError("unknown unit %r for parameter '%s'"
                         % (unit, name))
    vs = get_parameters_object(doc, create=True)
    if vs is None:
        raise ValueError(
            "could not create the Parameters object for '%s'" % name)
    if name in (vs.PropertiesList or []):
        raise ValueError("parameter '%s' already exists" % name)
    expr_text = None
    if expression is not None and str(expression).strip() != "":
        expr_text, _value = validate_expression(
            vs, expression, unit,
            subject="parameter '%s'" % (name,))
    elif value is not None:
        _finite_float(value, "parameter '%s'" % (name,))
    before = invalid_object_names(doc)
    try:
        vs.addProperty(_PARAMETER_PROPERTY_TYPES[unit], name,
                       PARAMETERS_GROUP, comment or "")
    except Exception as exc:
        raise ValueError("could not add parameter '%s': %s"
                         % (name, exc))

    def _remove_again():
        try:
            vs.removeProperty(name)
        except Exception as exc:  # noqa: BLE001 - reported
            _warn("removeProperty", exc)
            _recompute(doc)
            return ("the new parameter could not be removed "
                    "again (%s)" % (exc,))
        _recompute(doc)
        return None

    try:
        if expr_text is not None:
            vs.setExpression(name, expr_text)
        else:
            _set_parameter_property_value(vs, name, unit, value)
        doc.recompute()
    except Exception as exc:
        problem = _remove_again()
        if isinstance(exc, ValueError) and problem is None:
            raise
        raise ValueError(
            "could not add parameter '%s': %s%s"
            % (name, exc,
               ("; " + problem) if problem else ""))
    newly = _newly_invalid(doc, before)
    if newly:
        problem = _remove_again()
        raise ValueError(
            "parameter '%s' did not recompute (left %s "
            "invalid) — %s"
            % (name, ", ".join(newly),
               problem or "it was not added"))
    entry = _parameter_entry(doc, name)
    if entry is None:
        raise ValueError("parameter '%s' was not added" % name)
    return entry


def set_parameter_value(doc, name, value):
    """Set a parameter's static value and rebuild the document.

    Refuses when the parameter is expression-driven (edit the
    expression instead — a plain set would be silently overwritten
    on recompute, probe 2026-12-07). A rebuild that leaves
    something newly invalid restores the old value and raises
    ValueError naming the parameter and what went invalid; an
    object that was already invalid does not block the edit.
    Returns the new value. The caller owns the transaction.
    """
    vs = get_parameters_object(doc)
    if vs is None:
        raise ValueError("no Parameters object in this document")
    entry = _parameter_entry(doc, name)
    if entry is None:
        raise ValueError("no parameter '%s'" % name)
    if entry["expression"]:
        raise ValueError(
            "parameter '%s' is driven by the expression %r — edit "
            "the expression instead of its value"
            % (name, entry["expression"]))
    number = _finite_float(value, "parameter '%s'" % (name,))
    old = entry["value"]
    before = invalid_object_names(doc)
    _set_parameter_property_value(vs, name, entry["unit"], number)
    _recompute(doc)
    newly = _newly_invalid(doc, before)
    if newly:
        problem = None
        try:
            _set_parameter_property_value(
                vs, name, entry["unit"], old)
        except Exception as exc:  # noqa: BLE001 - reported
            problem = ("the old value could not be put back "
                       "(%s)" % (exc,))
        _recompute(doc)
        raise ValueError(
            "setting '%s' to %s left %s invalid — %s"
            % (name, value, ", ".join(newly),
               problem or "the old value %s was restored" % (old,)))
    return number


def set_parameter_expression(doc, name, expression):
    """Set (or clear) a parameter's expression and rebuild.

    An empty expression clears the binding and keeps the current
    value. A bad expression raises ValueError naming the parameter
    before anything is written; a rebuild that leaves something
    newly invalid restores the old expression and value (a
    restore failure is stated, not hidden). Returns the
    parameter's dict. The caller owns the transaction.
    """
    vs = get_parameters_object(doc)
    if vs is None:
        raise ValueError("no Parameters object in this document")
    entry = _parameter_entry(doc, name)
    if entry is None:
        raise ValueError("no parameter '%s'" % name)
    old_expr = entry["expression"]
    old_value = entry["value"]
    expr_text = None
    if expression is not None and str(expression).strip() != "":
        expr_text, _value = validate_expression(
            vs, expression, entry["unit"],
            subject="parameter '%s'" % (name,))

    def _restore():
        try:
            vs.setExpression(name, old_expr if old_expr else None)
            if not old_expr:
                _set_parameter_property_value(
                    vs, name, entry["unit"], old_value)
        except Exception as exc:  # noqa: BLE001 - reported
            _warn("setExpression", exc)
            _recompute(doc)
            return ("the old expression could not be put back "
                    "(%s)" % (exc,))
        _recompute(doc)
        return None

    before = invalid_object_names(doc)
    try:
        vs.setExpression(name, expr_text)
        if expr_text is None:
            _set_parameter_property_value(
                vs, name, entry["unit"], old_value)
        doc.recompute()
    except Exception as exc:
        problem = _restore()
        if isinstance(exc, ValueError) and problem is None:
            raise
        raise ValueError(
            "could not set the expression for '%s': %s%s"
            % (name, exc, ("; " + problem) if problem else ""))
    newly = _newly_invalid(doc, before)
    if newly:
        problem = _restore()
        raise ValueError(
            "expression %r for '%s' left %s invalid — %s"
            % (expression, name, ", ".join(newly),
               problem or "the old expression was restored"))
    entry = _parameter_entry(doc, name)
    if entry is None:
        raise ValueError("parameter '%s' was not updated" % name)
    return entry


def rename_parameter(doc, old_name, new_name):
    """Rename a parameter; stock rewrites referencing expressions.

    Raises ValueError on a bad or duplicate new name. A rename
    that leaves something newly invalid is renamed back and
    refuses. Returns the parameter's dict under its new name.
    The caller owns the transaction.
    """
    if not is_valid_parameter_name(new_name):
        raise ValueError(
            "'%s' is not a valid parameter name — use letters, "
            "digits and _, not starting with a digit" % (new_name,))
    vs = get_parameters_object(doc)
    if vs is None:
        raise ValueError("no Parameters object in this document")
    if _parameter_entry(doc, old_name) is None:
        raise ValueError("no parameter '%s'" % old_name)
    if new_name in (vs.PropertiesList or []):
        raise ValueError("parameter '%s' already exists" % new_name)
    before = invalid_object_names(doc)
    try:
        vs.renameProperty(old_name, new_name)
    except Exception as exc:
        raise ValueError("could not rename '%s' to '%s': %s"
                         % (old_name, new_name, exc))
    _recompute(doc)
    newly = _newly_invalid(doc, before)
    if newly:
        problem = None
        try:
            vs.renameProperty(new_name, old_name)
        except Exception as exc:  # noqa: BLE001 - reported
            problem = ("it could not be renamed back (%s)"
                       % (exc,))
        _recompute(doc)
        raise ValueError(
            "renaming '%s' to '%s' left %s invalid — %s"
            % (old_name, new_name, ", ".join(newly),
               problem or "the old name was restored"))
    entry = _parameter_entry(doc, new_name)
    if entry is None:
        raise ValueError("parameter '%s' was not renamed" % old_name)
    return entry


def find_parameter_references(doc, name):
    """[(object Name, expression path)] referencing a parameter.

    Every form a reference can take is matched: qualified with
    the VarSet's actual name ("Parameters.width"), by label
    ("<<Parameters>>.width"), and a sibling parameter's own
    expression on the VarSet itself, which stock stores
    unqualified ("width * 2"). A parameter's own expression
    referencing itself is not a reference from elsewhere.
    """
    if doc is None:
        return []
    vs = get_parameters_object(doc)
    patterns = []
    if vs is not None:
        try:
            patterns.append(_re.compile(
                r"(?<![\w.])%s\.%s(?![\w])"
                % (_re.escape(str(vs.Name)), _re.escape(name))))
        except Exception:
            pass
        try:
            label = str(vs.Label)
            if label:
                patterns.append(_re.compile(
                    r"<<%s>>\.%s(?![\w])"
                    % (_re.escape(label), _re.escape(name))))
        except Exception:
            pass
    if not patterns:
        patterns.append(_re.compile(
            r"(?<![\w.])%s\.%s(?![\w])"
            % (_re.escape(PARAMETERS_OBJECT_NAME),
               _re.escape(name))))
    sibling = _re.compile(
        r"(?<![\w.])%s(?![\w])" % _re.escape(name))
    refs = []
    try:
        objects = list(doc.Objects)
    except Exception:
        return []
    for obj in objects:
        try:
            engine = obj.ExpressionEngine or []
        except Exception:
            continue
        for path, expr in engine:
            try:
                text = str(expr)
                if any(p.search(text) for p in patterns):
                    refs.append((obj.Name, str(path)))
                elif vs is not None and obj is vs \
                        and str(path) != name \
                        and sibling.search(text):
                    refs.append((obj.Name, str(path)))
            except Exception:
                continue
    return refs


def delete_parameter(doc, name):
    """Delete a parameter — refuses when anything references it.

    The refusal names the referring objects, so the user can unbind
    them first. A delete that leaves something newly invalid
    puts the parameter back and refuses. Returns True.
    The caller owns the transaction.
    """
    vs = get_parameters_object(doc)
    if vs is None:
        raise ValueError("no Parameters object in this document")
    if _parameter_entry(doc, name) is None:
        raise ValueError("no parameter '%s'" % name)
    refs = find_parameter_references(doc, name)
    if refs:
        who = ", ".join("%s (%s)" % (obj, path) for obj, path in refs)
        raise ValueError(
            "parameter '%s' is used by %s — remove those bindings "
            "first" % (name, who))
    entry = _parameter_entry(doc, name)
    before = invalid_object_names(doc)
    try:
        vs.removeProperty(name)
    except Exception as exc:
        raise ValueError("could not delete parameter '%s': %s"
                         % (name, exc))
    _recompute(doc)
    newly = _newly_invalid(doc, before)
    if newly:
        problem = None
        if entry is not None:
            try:
                vs.addProperty(
                    _PARAMETER_PROPERTY_TYPES[entry["unit"]],
                    name, PARAMETERS_GROUP,
                    entry["comment"] or "")
                if entry["expression"]:
                    vs.setExpression(name, entry["expression"])
                else:
                    _set_parameter_property_value(
                        vs, name, entry["unit"], entry["value"])
            except Exception as exc:  # noqa: BLE001 - reported
                problem = ("it could not be put back (%s)"
                           % (exc,))
            _recompute(doc)
        raise ValueError(
            "deleting '%s' left %s invalid — %s"
            % (name, ", ".join(newly),
               problem or "the parameter was put back"))
    return True
