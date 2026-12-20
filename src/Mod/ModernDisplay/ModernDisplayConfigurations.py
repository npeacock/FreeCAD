# SPDX-License-Identifier: LGPL-2.1-or-later
"""Configurations: named variants of one design (owner's
pick 2026-12-19).

A document can hold named configurations.  One table:
columns are configurations, rows are every named parameter
in the document's parameter table (the one parameter
engine in ``ModernDisplayParameters`` -- length in
millimetres, angle in degrees, plain number; a cell is a
plain value with its unit or an expression starting with
``=``) and every solid feature in the document (a cell is
Included or Suppressed).  Exactly one configuration is
active; the model shows the active one.

Semantics, stated once here:

* Switching first captures the current model (parameter
  values and expressions, feature suppression) into the
  outgoing active configuration, so edits made while a
  configuration was active belong to it; then the target
  configuration's cells are applied and the document
  recomputes.  The switch reports in plain words what
  changed and what failed -- never silent.  A rebuild
  that leaves something newly invalid restores the exact
  pre-switch model and active configuration and refuses,
  naming what went invalid (the parameter engine's
  restore rule).
* Rows are never silently dropped.  A parameter or
  feature that no longer exists keeps its row, marked as
  gone, cells shown; switching reports that row as
  failed and applies the rest.  A gone row leaves only
  through an explicit remove.  A parameter or feature
  added after configurations exist joins the table with
  its current state in every configuration, so switching
  never surprises.
* Suppressing the original of a pattern or mirror is
  refused with the known reason (the core would silently
  leave every copy unchanged); the cell is unchanged.
* Storage is one JSON document property on the document's
  parameter object (created on demand when the first
  configuration is made, exactly as adding a parameter
  creates it), so the table saves and reloads with the
  file and undoes with the model.  Documents without
  configurations behave unchanged; nothing is created
  until the user makes a configuration.
* The D8 "Configurations" switch (default ON within the
  modern chrome; the chrome itself stays default OFF)
  gates the whole surface: off restores the earlier
  honest-disabled Configure tools exactly, the commands
  go inactive, the browser marker disappears, and stored
  tables are left untouched.

Layering: Gui-layer Python in the Modern Display
workbench.  Imports the App layer, the leaf parameter
engine, the panel base, the leaf registry, and the
timeline module's suppression guard (which imports only
the App layer at module level).  No new upward
dependency, no cycle: nothing imported here imports this
module; the chrome reads the active configuration name
through a call-time import.
"""

import json
import math
import re

import FreeCAD as App

import ModernDisplayPanelBase as _PanelBase
import ModernDisplayParameters as _Parameters
import ModernDisplayRegistry as _Registry
import ModernDisplayTimeline as _Timeline

try:
    import FreeCADGui as Gui
except Exception:  # noqa: BLE001 - FreeCADCmd has no Gui
    Gui = None

try:
    from PySide import QtCore, QtWidgets
except Exception:  # noqa: BLE001 - headless
    QtCore = None
    QtWidgets = None


CONFIGURATIONS_PROP = "ModernConfigurations"
_PARAM_GROUP = _Registry.PARAM_GROUP

_UNIT_WORDS = {
    "mm": "millimetres",
    "deg": "degrees",
    "": "a plain number with no unit",
}

# A plain cell value: a number, optionally with its unit.
_PLAIN_CELL_RE = re.compile(
    r"^([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)"
    r"\s*(mm|deg)?$")


def configurations_feature_enabled():
    """The D8 "Configurations" switch, default ON.  Off
    hides the feature surface (the Configure panel returns
    to its earlier disabled entries) and stops switching;
    tables stored in documents are left untouched."""
    try:
        return bool(App.ParamGet(_PARAM_GROUP).GetBool(
            _Registry.toggle(
                "modern_chrome_configurations")["param"],
            True))
    except Exception:
        return True


# ---------------------------------------------------------------------------
# Table storage
# ---------------------------------------------------------------------------

def _empty_table():
    return {"active": "", "configurations": []}


def _clean_table(data):
    """A stored table dict, normalised; never raises.
    Malformed entries are kept visible where possible --
    a configuration with no readable name still shows,
    under a plain fallback name, rather than vanishing."""
    table = _empty_table()
    if not isinstance(data, dict):
        return table
    seen = set()
    for entry in data.get("configurations") or []:
        if not isinstance(entry, dict):
            continue
        name = str(entry.get("name") or "").strip()
        if not name:
            name = "Configuration"
        base = name
        number = 2
        while name in seen:
            name = "%s %d" % (base, number)
            number += 1
        seen.add(name)
        parameters = {}
        raw = entry.get("parameters")
        if isinstance(raw, dict):
            for key, value in raw.items():
                if isinstance(key, str) and key:
                    parameters[key] = str(value)
        features = {}
        raw = entry.get("features")
        if isinstance(raw, dict):
            for key, value in raw.items():
                if isinstance(key, str) and key:
                    features[key] = bool(value)
        table["configurations"].append({
            "name": name,
            "parameters": parameters,
            "features": features,
        })
    active = str(data.get("active") or "")
    names = [entry["name"]
             for entry in table["configurations"]]
    table["active"] = active if active in names else (
        names[0] if names else "")
    return table


def configuration_table(doc):
    """The stored table for ``doc``:
    {"active": name, "configurations": [{name, parameters,
    features}]}.  Empty when the document has none; never
    raises and never creates anything."""
    vs = _Parameters.get_parameters_object(doc)
    if vs is None:
        return _empty_table()
    raw = getattr(vs, CONFIGURATIONS_PROP, "") or ""
    try:
        data = json.loads(raw) if raw else {}
    except Exception:
        return _empty_table()
    return _clean_table(data)


def has_configurations(doc):
    return bool(configuration_table(doc)["configurations"])


def active_configuration_name(doc):
    """The active configuration's name, or "" when the
    document has no configurations."""
    return configuration_table(doc)["active"]


def _ensure_storage(doc):
    """The parameter object carrying the table, created on
    demand (the caller owns the transaction).  None when
    it cannot be created or written."""
    vs = _Parameters.get_parameters_object(doc, create=True)
    if vs is None:
        return None
    if CONFIGURATIONS_PROP not in (vs.PropertiesList or []):
        try:
            vs.addProperty(
                "App::PropertyString", CONFIGURATIONS_PROP,
                "Configurations",
                "Configurations in this design: named "
                "variants, each with its own parameter "
                "values and included or suppressed "
                "features. The active configuration is "
                "the one the model shows.")
        except Exception as exc:  # noqa: BLE001 - reported
            App.Console.PrintWarning(
                "Modern Configurations: could not store "
                "configurations (%s)\n" % (exc,))
            return None
    return vs


def _store_table(doc, table):
    """Write ``table`` (the caller owns the transaction).
    An empty table stores as no configurations.  Returns
    the stored table, or None when storage failed."""
    vs = _ensure_storage(doc)
    if vs is None:
        return None
    clean = _clean_table(table)
    try:
        setattr(vs, CONFIGURATIONS_PROP,
                json.dumps(clean)
                if clean["configurations"] else "")
    except Exception as exc:  # noqa: BLE001 - reported
        App.Console.PrintWarning(
            "Modern Configurations: could not write "
            "configurations (%s)\n" % (exc,))
        return None
    return clean


def _configuration(table, name):
    for entry in table["configurations"]:
        if entry["name"] == name:
            return entry
    return None


# ---------------------------------------------------------------------------
# Rows: parameters and solid features
# ---------------------------------------------------------------------------

def solid_features(doc):
    """Every solid feature in the document, body by body in
    history order (sketches and datums are not rows)."""
    out = []
    seen = set()
    if doc is None:
        return out
    for obj in doc.Objects:
        try:
            if obj.TypeId != "PartDesign::Body":
                continue
        except Exception:
            continue
        for feature in _Timeline.body_features(obj):
            if feature.Name not in seen:
                seen.add(feature.Name)
                out.append(feature)
    for obj in doc.Objects:
        if obj.Name in seen:
            continue
        try:
            if obj.isDerivedFrom("PartDesign::Feature") \
                    and hasattr(obj, "Suppressed"):
                seen.add(obj.Name)
                out.append(obj)
        except Exception:
            continue
    return out


def _format_value(value, unit):
    text = "%g" % float(value)
    return "%s %s" % (text, unit) if unit else text


def current_parameter_cell(doc, entry):
    """The cell text for a parameter's current state: its
    expression when it has one, else value with unit."""
    if entry.get("expression"):
        return "=" + _Parameters.display_expression(
            entry["expression"], doc)
    return _format_value(entry["value"], entry["unit"])


def capture_current(doc, entry):
    """Write the model's current parameter cells and
    feature suppression into configuration ``entry``
    (in memory; gone rows keep their stored cells)."""
    for parameter in _Parameters.list_parameters(doc):
        entry["parameters"][parameter["name"]] = \
            current_parameter_cell(doc, parameter)
    for feature in solid_features(doc):
        entry["features"][feature.Name] = bool(
            getattr(feature, "Suppressed", False))


def sync_rows(doc, table):
    """Join rows added since the table was stored: a new
    parameter or feature enters every configuration with
    its current state.  Returns the joined row labels."""
    joined = []
    parameters = _Parameters.list_parameters(doc)
    features = solid_features(doc)
    for parameter in parameters:
        if any(parameter["name"] not in entry["parameters"]
               for entry in table["configurations"]):
            joined.append("parameter %s" % parameter["name"])
    for feature in features:
        if any(feature.Name not in entry["features"]
               for entry in table["configurations"]):
            joined.append("feature %s" % feature.Label)
    for entry in table["configurations"]:
        for parameter in parameters:
            entry["parameters"].setdefault(
                parameter["name"],
                current_parameter_cell(doc, parameter))
        for feature in features:
            entry["features"].setdefault(
                feature.Name,
                bool(getattr(feature, "Suppressed", False)))
    return joined


def table_rows(doc, table):
    """Ordered row descriptors for the panel and reports:
    parameters (then gone parameters), features (then gone
    features).  Each: {kind, name, label, unit, gone}."""
    rows = []
    parameters = _Parameters.list_parameters(doc)
    known = set()
    for parameter in parameters:
        known.add(parameter["name"])
        unit = parameter["unit"]
        rows.append({
            "kind": "parameter",
            "name": parameter["name"],
            "label": "%s (%s)" % (
                parameter["name"], unit or "plain number"),
            "unit": unit,
            "gone": False,
        })
    gone_parameters = set()
    for entry in table["configurations"]:
        gone_parameters.update(
            name for name in entry["parameters"]
            if name not in known)
    for name in sorted(gone_parameters):
        rows.append({
            "kind": "parameter", "name": name,
            "label": "%s (gone)" % name, "unit": "",
            "gone": True,
        })
    features = solid_features(doc)
    known_features = set()
    labels = {}
    for feature in features:
        labels.setdefault(feature.Label, []).append(feature)
    for feature in features:
        known_features.add(feature.Name)
        label = feature.Label
        if len(labels.get(label, [])) > 1:
            body = _Timeline.parent_body(feature)
            if body is not None:
                label = "%s (%s)" % (label, body.Label)
        rows.append({
            "kind": "feature", "name": feature.Name,
            "label": label, "unit": "", "gone": False,
        })
    gone_features = set()
    for entry in table["configurations"]:
        gone_features.update(
            name for name in entry["features"]
            if name not in known_features)
    for name in sorted(gone_features):
        rows.append({
            "kind": "feature", "name": name,
            "label": "%s (gone)" % name, "unit": "",
            "gone": True,
        })
    return rows


# ---------------------------------------------------------------------------
# Cells
# ---------------------------------------------------------------------------

def parse_parameter_cell(doc, name, unit, text):
    """Validate typed cell ``text`` for parameter ``name``.

    Returns ("value", float, stored_text) or
    ("expression", normalized, stored_text).  Raises
    ValueError in plain words; nothing is written.  A bad
    expression, a unit that does not fit, or an
    unsupported unit refuses -- the caller leaves the cell
    unchanged."""
    txt = str(text).strip()
    if not txt:
        raise ValueError(
            "The cell for %s is empty -- type a value%s, or "
            "an expression starting with =."
            % (name, " in %s" % _UNIT_WORDS[unit]
               if unit else ""))
    match = _PLAIN_CELL_RE.match(txt)
    if match is not None and not txt.startswith("="):
        value = float(match.group(1))
        cell_unit = match.group(2) or ""
        if cell_unit and cell_unit != unit:
            raise ValueError(
                "%s is measured in %s, so %r does not fit "
                "-- type a value in %s, or an expression."
                % (name, _UNIT_WORDS[unit], txt,
                   _UNIT_WORDS[unit]))
        if not math.isfinite(value):
            raise ValueError(
                "%r for %s is not a usable value."
                % (txt, name))
        return ("value", value, _format_value(value, unit))
    if _PLAIN_CELL_RE.match(txt.replace(" ", "")) is None \
            and not _Parameters.expression_is_shaped(txt) \
            and not any(ch in txt for ch in "+-*/()"):
        raise ValueError(
            "%r for %s is not a value or an expression -- "
            "type a value%s, or an expression starting "
            "with =, like =width * 2. Supported units are "
            "mm and deg."
            % (txt, name,
               " in %s" % _UNIT_WORDS[unit] if unit else ""))
    vs = _Parameters.get_parameters_object(doc)
    if vs is None:
        raise ValueError(
            "There is no parameter table in this document, "
            "so %s cannot hold an expression." % name)
    normalized, _value = _Parameters.validate_expression(
        vs, txt, unit, subject="parameter '%s'" % name)
    stored = "=" + _Parameters.display_expression(
        normalized, doc)
    return ("expression", normalized, stored)


def _parameter_entry(doc, name):
    for entry in _Parameters.list_parameters(doc):
        if entry["name"] == name:
            return entry
    return None


def _write_parameter(doc, name, parsed):
    """Write one parsed cell to the parameter, no
    recompute (the caller batches and judges)."""
    vs = _Parameters.get_parameters_object(doc)
    kind, payload, _stored = parsed
    if kind == "expression":
        vs.setExpression(name, payload)
    else:
        # A plain value replaces any expression the
        # parameter had: clear first, then set, so the
        # value is not silently overwritten on recompute.
        if _Parameters.bound_expression(vs, name):
            vs.setExpression(name, None)
        setattr(vs, name, float(payload))


def _model_snapshot(doc):
    """(parameters, features): parameter name ->
    (value, expression), feature name -> suppressed."""
    parameters = {}
    for entry in _Parameters.list_parameters(doc):
        parameters[entry["name"]] = (
            entry["value"], entry["expression"])
    features = {}
    for feature in solid_features(doc):
        features[feature.Name] = bool(
            getattr(feature, "Suppressed", False))
    return parameters, features


def _restore_model(doc, snapshot):
    """Put a snapshot back and recompute.  Returns a
    plain-words problem, or None."""
    parameters, features = snapshot
    vs = _Parameters.get_parameters_object(doc)
    problems = []
    if vs is not None:
        for name, (value, expression) in parameters.items():
            try:
                if expression:
                    vs.setExpression(name, expression)
                else:
                    if _Parameters.bound_expression(vs, name):
                        vs.setExpression(name, None)
                    setattr(vs, name, float(value))
            except Exception as exc:  # noqa: BLE001 - said
                problems.append("%s (%s)" % (name, exc))
    for name, suppressed in features.items():
        feature = doc.getObject(name)
        if feature is None:
            continue
        try:
            feature.Suppressed = bool(suppressed)
        except Exception as exc:  # noqa: BLE001 - said
            problems.append("%s (%s)" % (feature.Label, exc))
    try:
        doc.recompute()
    except Exception:
        pass
    if problems:
        return ("the earlier state could not be fully put "
                "back (%s)" % "; ".join(problems))
    return None


def _invalid_labels(doc, names):
    labels = []
    for name in names:
        obj = doc.getObject(name)
        labels.append(obj.Label if obj is not None else name)
    return labels


# ---------------------------------------------------------------------------
# Switching
# ---------------------------------------------------------------------------

def switch_configuration(doc, name):
    """Make configuration ``name`` active.  The caller
    owns the transaction.

    Captures the current model into the outgoing active
    configuration, applies the target cells, recomputes,
    and returns a report dict {ok, changed, failed,
    message}.  Rows that cannot apply (gone, a patterned
    original asked to suppress, an expression that no
    longer validates) are named in ``failed`` and the
    rest still applies.  A rebuild that leaves something
    newly invalid restores the exact pre-switch state and
    refuses (``ok`` False)."""
    table = configuration_table(doc)
    target = _configuration(table, name)
    if target is None:
        return {"ok": False, "changed": [], "failed": [],
                "message": (
                    "There is no configuration called %s "
                    "in this design." % name)}
    if not configurations_feature_enabled():
        return {"ok": False, "changed": [], "failed": [],
                "message": (
                    "Configurations are turned off in "
                    "Settings -- turn Configurations on "
                    "there to switch.")}
    joined = sync_rows(doc, table)
    outgoing = _configuration(table, table["active"])
    snapshot = _model_snapshot(doc)
    before_invalid = _Parameters.invalid_object_names(doc)
    if outgoing is not None and outgoing is not target:
        capture_current(doc, outgoing)
    # Re-read the target after capture/sync (same dict).
    target = _configuration(table, name)
    changed = []
    failed = []
    parameters = dict(
        (entry["name"], entry)
        for entry in _Parameters.list_parameters(doc))
    features = dict(
        (feature.Name, feature)
        for feature in solid_features(doc))
    # Plain values and suppression first, expressions
    # after: an expression is then validated against the
    # target's plain values, not the outgoing ones.
    expression_cells = []
    for row_name in sorted(target["parameters"]):
        cell = target["parameters"][row_name]
        entry = parameters.get(row_name)
        if entry is None:
            failed.append(
                "parameter %s is gone, so its cell (%s) "
                "was not applied" % (row_name, cell))
            continue
        try:
            parsed = parse_parameter_cell(
                doc, row_name, entry["unit"], cell)
        except ValueError as exc:
            failed.append(str(exc))
            continue
        if parsed[0] == "expression":
            expression_cells.append((row_name, entry, cell))
            continue
        old_cell = current_parameter_cell(doc, entry)
        try:
            _write_parameter(doc, row_name, parsed)
        except Exception as exc:  # noqa: BLE001 - said
            failed.append(
                "parameter %s could not be set (%s)"
                % (row_name, exc))
            continue
        if old_cell != parsed[2]:
            changed.append(
                "%s: %s -> %s"
                % (row_name, old_cell, parsed[2]))
    for row_name in sorted(target["features"]):
        suppressed = bool(target["features"][row_name])
        feature = features.get(row_name)
        if feature is None:
            failed.append(
                "feature %s is gone, so its cell (%s) was "
                "not applied"
                % (row_name,
                   "Suppressed" if suppressed
                   else "Included"))
            continue
        if suppressed and not bool(
                getattr(feature, "Suppressed", False)):
            reason = _Timeline.suppress_blocked_reason(
                feature, doc)
            if reason is not None:
                failed.append(
                    "%s stays included: %s"
                    % (feature.Label, reason))
                continue
        if bool(getattr(feature, "Suppressed", False)) \
                != suppressed:
            try:
                feature.Suppressed = suppressed
            except Exception as exc:  # noqa: BLE001
                failed.append(
                    "%s could not be %s (%s)"
                    % (feature.Label,
                       "suppressed" if suppressed
                       else "included", exc))
                continue
            changed.append(
                "%s: %s"
                % (feature.Label,
                   "suppressed" if suppressed
                   else "included again"))
    for row_name, entry, cell in expression_cells:
        try:
            parsed = parse_parameter_cell(
                doc, row_name, entry["unit"], cell)
        except ValueError as exc:
            failed.append(str(exc))
            continue
        old_entry = _parameter_entry(doc, row_name)
        old_cell = current_parameter_cell(doc, old_entry) \
            if old_entry is not None else ""
        try:
            _write_parameter(doc, row_name, parsed)
        except Exception as exc:  # noqa: BLE001 - said
            failed.append(
                "parameter %s could not be set (%s)"
                % (row_name, exc))
            continue
        if old_cell != parsed[2]:
            changed.append(
                "%s: %s -> %s"
                % (row_name, old_cell, parsed[2]))
    table["active"] = name
    stored = _store_table(doc, table)
    if stored is None:
        problem = _restore_model(doc, snapshot)
        return {"ok": False, "changed": [], "failed": failed,
                "message": (
                    "Switching to %s failed: the "
                    "configuration table could not be "
                    "stored%s."
                    % (name,
                       "; " + problem if problem
                       else "; the model was put back"))}
    try:
        doc.recompute()
    except Exception:
        pass
    newly = sorted(
        set(_Parameters.invalid_object_names(doc))
        - set(before_invalid))
    if newly:
        problem = _restore_model(doc, snapshot)
        # Restore the pre-switch table exactly (active and
        # cells): the switch did not happen.
        restored_table = configuration_table(doc)
        restored_table["active"] = (
            outgoing["name"] if outgoing is not None
            else name)
        if outgoing is not None:
            capture_current(doc, _configuration(
                restored_table, outgoing["name"]))
        _store_table(doc, restored_table)
        try:
            doc.recompute()
        except Exception:
            pass
        return {"ok": False, "changed": [], "failed": failed,
                "message": (
                    "Switching to %s was refused: the "
                    "rebuild left %s with an error, so %s. "
                    "Fix the %s cells and switch again."
                    % (name,
                       ", ".join(_invalid_labels(
                           doc, newly)),
                       problem or (
                           "the model and the active "
                           "configuration were put back "
                           "exactly"),
                       name))}
    parts = []
    if changed:
        parts.append(
            "Now showing %s. Changed: %s."
            % (name, "; ".join(changed)))
    else:
        parts.append(
            "Now showing %s. Nothing needed to change."
            % name)
    if joined:
        parts.append(
            "Joined the table with its current state in "
            "every configuration: %s."
            % ", ".join(joined))
    if failed:
        parts.append(
            "Not applied: %s." % "; ".join(failed))
    return {"ok": True, "changed": changed,
            "failed": failed, "message": " ".join(parts)}


# ---------------------------------------------------------------------------
# Create / rename / duplicate / delete / edit
# ---------------------------------------------------------------------------

def _check_new_name(table, name, keep=None):
    name = str(name or "").strip()
    if not name:
        raise ValueError(
            "Every configuration needs a name -- type one.")
    for entry in table["configurations"]:
        if entry["name"] == name and entry["name"] != keep:
            raise ValueError(
                "Two configurations cannot both be called "
                "%s -- choose another name." % name)
    return name


def create_configuration(doc, name):
    """Create a configuration capturing the current model
    and make it active.  The caller owns the transaction.
    Returns the stored table; raises ValueError in plain
    words."""
    table = configuration_table(doc)
    name = _check_new_name(table, name)
    sync_rows(doc, table)
    outgoing = _configuration(table, table["active"])
    if outgoing is not None:
        capture_current(doc, outgoing)
    entry = {"name": name, "parameters": {}, "features": {}}
    capture_current(doc, entry)
    # Gone rows join the new configuration with the
    # outgoing configuration's cells, never dropped.
    if outgoing is not None:
        for key, value in outgoing["parameters"].items():
            entry["parameters"].setdefault(key, value)
        for key, value in outgoing["features"].items():
            entry["features"].setdefault(key, value)
    table["configurations"].append(entry)
    table["active"] = name
    stored = _store_table(doc, table)
    if stored is None:
        raise ValueError(
            "The configuration table could not be stored, "
            "so %s was not created." % name)
    return stored


def rename_configuration(doc, old_name, new_name):
    table = configuration_table(doc)
    entry = _configuration(table, old_name)
    if entry is None:
        raise ValueError(
            "There is no configuration called %s."
            % old_name)
    new_name = _check_new_name(table, new_name,
                               keep=old_name)
    entry["name"] = new_name
    if table["active"] == old_name:
        table["active"] = new_name
    stored = _store_table(doc, table)
    if stored is None:
        raise ValueError(
            "The configuration table could not be stored, "
            "so the rename did not happen.")
    return stored


def duplicate_configuration(doc, name, new_name=None):
    """Copy a configuration's cells under a new name.  The
    active configuration does not change."""
    table = configuration_table(doc)
    entry = _configuration(table, name)
    if entry is None:
        raise ValueError(
            "There is no configuration called %s." % name)
    if new_name is None:
        new_name = "%s copy" % name
        number = 2
        names = [item["name"]
                 for item in table["configurations"]]
        while new_name in names:
            new_name = "%s copy %d" % (name, number)
            number += 1
    new_name = _check_new_name(table, new_name)
    sync_rows(doc, table)
    entry = _configuration(table, name)
    table["configurations"].append({
        "name": new_name,
        "parameters": dict(entry["parameters"]),
        "features": dict(entry["features"]),
    })
    stored = _store_table(doc, table)
    if stored is None:
        raise ValueError(
            "The configuration table could not be stored, "
            "so %s was not duplicated." % name)
    return stored


def delete_configuration(doc, name):
    """Delete a configuration.  Deleting the active one
    while others exist refuses; deleting the only one
    removes the table and leaves the model as it stands."""
    table = configuration_table(doc)
    entry = _configuration(table, name)
    if entry is None:
        raise ValueError(
            "There is no configuration called %s." % name)
    if table["active"] == name \
            and len(table["configurations"]) > 1:
        raise ValueError(
            "%s is the active configuration -- switch to "
            "another configuration first, then delete %s."
            % (name, name))
    table["configurations"] = [
        item for item in table["configurations"]
        if item["name"] != name]
    if not table["configurations"]:
        table["active"] = ""
    stored = _store_table(doc, table)
    if stored is None:
        raise ValueError(
            "The configuration table could not be stored, "
            "so %s was not deleted." % name)
    return stored


def set_parameter_cell(doc, config_name, row_name, text):
    """Edit one parameter cell.  Validated before anything
    is written; a bad cell raises ValueError and the cell
    is unchanged.  Editing the active configuration also
    applies to the model at once, with the engine's
    restore-on-newly-invalid rule.  The caller owns the
    transaction.  Returns the stored cell text."""
    table = configuration_table(doc)
    entry = _configuration(table, config_name)
    if entry is None:
        raise ValueError(
            "There is no configuration called %s."
            % config_name)
    parameter = _parameter_entry(doc, row_name)
    if parameter is None:
        raise ValueError(
            "Parameter %s is gone, so its cell cannot be "
            "edited -- remove the gone row, or bring the "
            "parameter back." % row_name)
    parsed = parse_parameter_cell(
        doc, row_name, parameter["unit"], text)
    sync_rows(doc, table)
    entry = _configuration(table, config_name)
    if table["active"] == config_name:
        snapshot = _model_snapshot(doc)
        before_invalid = _Parameters.invalid_object_names(
            doc)
        try:
            _write_parameter(doc, row_name, parsed)
            doc.recompute()
        except Exception as exc:  # noqa: BLE001 - said
            problem = _restore_model(doc, snapshot)
            raise ValueError(
                "Setting %s to %s failed (%s)%s. The cell "
                "is unchanged."
                % (row_name, parsed[2], exc,
                   "; " + problem if problem else ""))
        newly = sorted(
            set(_Parameters.invalid_object_names(doc))
            - set(before_invalid))
        if newly:
            problem = _restore_model(doc, snapshot)
            raise ValueError(
                "Setting %s to %s left %s with an error, "
                "so %s. The cell is unchanged."
                % (row_name, parsed[2],
                   ", ".join(_invalid_labels(doc, newly)),
                   problem or "the earlier value was "
                   "put back"))
    entry["parameters"][row_name] = parsed[2]
    if _store_table(doc, table) is None:
        raise ValueError(
            "The configuration table could not be stored, "
            "so the cell is unchanged.")
    return parsed[2]


def set_feature_cell(doc, config_name, row_name, suppressed):
    """Edit one feature cell (Included/Suppressed).
    Suppressing a patterned or mirrored original refuses
    with the known reason, cell unchanged.  Editing the
    active configuration applies at once.  The caller
    owns the transaction."""
    table = configuration_table(doc)
    entry = _configuration(table, config_name)
    if entry is None:
        raise ValueError(
            "There is no configuration called %s."
            % config_name)
    feature = doc.getObject(row_name)
    if feature is None or feature not in solid_features(doc):
        raise ValueError(
            "Feature %s is gone, so its cell cannot be "
            "edited -- remove the gone row, or bring the "
            "feature back." % row_name)
    suppressed = bool(suppressed)
    if suppressed:
        reason = _Timeline.suppress_blocked_reason(
            feature, doc)
        if reason is not None:
            raise ValueError(
                "%s cannot be suppressed in %s: %s The "
                "cell is unchanged."
                % (feature.Label, config_name, reason))
    sync_rows(doc, table)
    entry = _configuration(table, config_name)
    if table["active"] == config_name and bool(
            getattr(feature, "Suppressed", False)) \
            != suppressed:
        snapshot = _model_snapshot(doc)
        before_invalid = _Parameters.invalid_object_names(
            doc)
        try:
            feature.Suppressed = suppressed
            doc.recompute()
        except Exception as exc:  # noqa: BLE001 - said
            problem = _restore_model(doc, snapshot)
            raise ValueError(
                "%s could not be %s (%s)%s. The cell is "
                "unchanged."
                % (feature.Label,
                   "suppressed" if suppressed
                   else "included", exc,
                   "; " + problem if problem else ""))
        newly = sorted(
            set(_Parameters.invalid_object_names(doc))
            - set(before_invalid))
        if newly:
            problem = _restore_model(doc, snapshot)
            raise ValueError(
                "%s %s left %s with an error, so %s. The "
                "cell is unchanged."
                % ("Suppressing" if suppressed
                   else "Including", feature.Label,
                   ", ".join(_invalid_labels(doc, newly)),
                   problem or "the earlier state was "
                   "put back"))
    entry["features"][row_name] = suppressed
    if _store_table(doc, table) is None:
        raise ValueError(
            "The configuration table could not be stored, "
            "so the cell is unchanged.")
    return suppressed


def remove_gone_row(doc, kind, row_name):
    """Remove a row whose parameter or feature no longer
    exists -- the only way a row leaves the table."""
    table = configuration_table(doc)
    if kind == "parameter":
        if _parameter_entry(doc, row_name) is not None:
            raise ValueError(
                "Parameter %s still exists, so its row "
                "stays -- only gone rows can be removed."
                % row_name)
        for entry in table["configurations"]:
            entry["parameters"].pop(row_name, None)
    else:
        if doc.getObject(row_name) is not None:
            raise ValueError(
                "Feature %s still exists, so its row "
                "stays -- only gone rows can be removed."
                % row_name)
        for entry in table["configurations"]:
            entry["features"].pop(row_name, None)
    stored = _store_table(doc, table)
    if stored is None:
        raise ValueError(
            "The configuration table could not be stored, "
            "so the row was not removed.")
    return stored


# ---------------------------------------------------------------------------
# Guided panel
# ---------------------------------------------------------------------------

_LIMITS_TEXT = (
    "Rows are every named parameter (length in mm, angle "
    "in deg, or a plain number; a cell is a value or an "
    "expression starting with =) and every solid feature "
    "(Included or Suppressed). Sketches, datums and "
    "assembly joints are not rows. The original of a "
    "pattern or mirror cannot be suppressed. Switching "
    "first saves the current model into the active "
    "configuration. Edits preview live; Cancel restores "
    "everything exactly.")


class GuidedConfigurationsPanel(
        _PanelBase.GuidedTaskPanelBase):
    """The configuration table: columns are configurations,
    rows are parameters and solid features.

    Edits preview live inside the panel transaction (an
    active-configuration cell applies to the model at
    once; switching applies the target configuration);
    Cancel / X restores the exact pre-panel table and
    model.  OK commits."""

    _title = "Configuration Table"
    _form_name = "ModernConfigurationsPanel"
    _status_name = "ModernConfigurationsStatus"

    def __init__(self, doc,
                 command_name="Configuration Table",
                 panel_kind="configurations",
                 focus="table"):
        super().__init__(doc, command_name=command_name,
                         panel_kind=panel_kind)
        self._focus = focus
        self._refusal = None
        self._report = ""
        self._refreshing = False
        self._selected = ""
        # Exact pre-panel state, restored on Cancel.  The
        # table JSON is restored as text so a document
        # without configurations returns to having none
        # (no storage property is left behind by a cancel
        # when none existed -- the abort covers creation,
        # and _undo_preview covers an external commit).
        vs = _Parameters.get_parameters_object(doc)
        self._original_json = (
            getattr(vs, CONFIGURATIONS_PROP, "")
            if vs is not None else "")
        self._original_had_storage = bool(
            vs is not None
            and CONFIGURATIONS_PROP
            in (vs.PropertiesList or []))
        self._original_model = _model_snapshot(doc)
        self._switching_suspended = \
            _PanelBase.suspend_selection_switching()
        self._build_form()
        table = configuration_table(doc)
        self._selected = table["active"]
        self._refresh_all()
        self._arm_form_destroyed_hook()

    # -- form ---------------------------------------------------------
    def _build_form(self):
        form = QtWidgets.QWidget()
        form.setObjectName(self._form_name)
        layout = QtWidgets.QVBoxLayout(form)
        title = QtWidgets.QLabel(
            "<b>Configuration Table</b>")
        layout.addWidget(title)
        intro = QtWidgets.QLabel(
            "Named variants of this design. The active "
            "configuration is the one the model shows; "
            "switching applies that column's parameter "
            "values and included or suppressed features. "
            "Nothing is committed until OK.")
        intro.setWordWrap(True)
        layout.addWidget(intro)
        row = QtWidgets.QHBoxLayout()
        self.new_btn = QtWidgets.QPushButton(
            "New configuration")
        self.new_btn.setObjectName(
            "ModernConfigurationsNew")
        self.new_btn.clicked.connect(
            lambda _c=False: self._new_configuration())
        row.addWidget(self.new_btn)
        self.duplicate_btn = QtWidgets.QPushButton(
            "Duplicate")
        self.duplicate_btn.setObjectName(
            "ModernConfigurationsDuplicate")
        self.duplicate_btn.clicked.connect(
            lambda _c=False: self._duplicate())
        row.addWidget(self.duplicate_btn)
        self.delete_btn = QtWidgets.QPushButton("Delete")
        self.delete_btn.setObjectName(
            "ModernConfigurationsDelete")
        self.delete_btn.clicked.connect(
            lambda _c=False: self._delete())
        row.addWidget(self.delete_btn)
        row.addStretch(1)
        layout.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Name"))
        self.name_edit = QtWidgets.QLineEdit()
        self.name_edit.setObjectName(
            "ModernConfigurationsName")
        self.name_edit.editingFinished.connect(
            self._rename)
        row.addWidget(self.name_edit, 1)
        self.switch_btn = QtWidgets.QPushButton(
            "Make active")
        self.switch_btn.setObjectName(
            "ModernConfigurationsSwitch")
        self.switch_btn.setToolTip(
            "Switch the model to the selected "
            "configuration. The current model is first "
            "saved into the active configuration.")
        self.switch_btn.clicked.connect(
            lambda _c=False: self._switch())
        row.addWidget(self.switch_btn)
        layout.addLayout(row)
        self.table_widget = QtWidgets.QTableWidget()
        self.table_widget.setObjectName(
            "ModernConfigurationsTable")
        self.table_widget.itemChanged.connect(
            self._on_cell_changed)
        self.table_widget.currentCellChanged.connect(
            self._on_current_cell)
        layout.addWidget(self.table_widget, 1)
        row = QtWidgets.QHBoxLayout()
        self.remove_row_btn = QtWidgets.QPushButton(
            "Remove gone row")
        self.remove_row_btn.setObjectName(
            "ModernConfigurationsRemoveRow")
        self.remove_row_btn.setToolTip(
            "Remove the selected row whose parameter or "
            "feature no longer exists. Rows are never "
            "dropped silently; this is the only way one "
            "leaves.")
        self.remove_row_btn.clicked.connect(
            lambda _c=False: self._remove_gone_row())
        row.addWidget(self.remove_row_btn)
        row.addStretch(1)
        layout.addLayout(row)
        limits = QtWidgets.QLabel(_LIMITS_TEXT)
        limits.setObjectName("ModernConfigurationsLimits")
        limits.setWordWrap(True)
        layout.addWidget(limits)
        self.status_label = QtWidgets.QLabel("")
        self.status_label.setObjectName(self._status_name)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)
        self.form = form

    # -- state ----------------------------------------------------------
    def _table(self):
        return configuration_table(self.doc)

    def _selected_entry(self, table=None):
        table = table or self._table()
        return _configuration(table, self._selected)

    def _validation(self):
        table = self._table()
        if not table["configurations"]:
            return [], (
                "No configurations yet. New configuration "
                "captures the model as it stands (%d "
                "parameter(s), %d solid feature(s)) as the "
                "first variant."
                % (len(_Parameters.list_parameters(
                    self.doc)),
                   len(solid_features(self.doc))))
        rows = table_rows(self.doc, table)
        gone = [row["label"] for row in rows if row["gone"]]
        summary = (
            "Active: %s. %d configuration(s), %d row(s). "
            "OK saves the table and the model as shown."
            % (table["active"],
               len(table["configurations"]), len(rows)))
        if gone:
            summary += (
                " Gone rows kept, not dropped: %s -- "
                "switching reports them as not applied; "
                "Remove gone row deletes one for good."
                % ", ".join(gone))
        return [], summary

    def _is_valid(self):
        return not self._validation()[0]

    def _render_status(self):
        messages, summary = self._validation()
        parts = []
        if self._refusal:
            parts.append(self._refusal)
        if self._report:
            parts.append(self._report)
        parts.extend(messages)
        if summary:
            parts.append(summary)
        return ([" ".join(parts)] if parts else [],
                None, [self._update_ok_button])

    def _refresh_all(self):
        self._refresh_table()
        self._refresh_status()
        self._update_ok_button()

    def _refresh_table(self):
        table = self._table()
        names = [entry["name"]
                 for entry in table["configurations"]]
        if self._selected not in names:
            self._selected = table["active"]
        rows = table_rows(self.doc, table)
        widget = self.table_widget
        self._refreshing = True
        try:
            widget.clear()
            widget.setRowCount(len(rows))
            widget.setColumnCount(len(names))
            headers = []
            for name in names:
                headers.append(
                    "%s (active)" % name
                    if name == table["active"] else name)
            widget.setHorizontalHeaderLabels(headers)
            widget.setVerticalHeaderLabels(
                [row["label"] for row in rows])
            for column, entry in enumerate(
                    table["configurations"]):
                for row_index, row in enumerate(rows):
                    if row["kind"] == "parameter":
                        text = entry["parameters"].get(
                            row["name"], "")
                        item = QtWidgets.QTableWidgetItem(
                            text)
                        if row["gone"]:
                            item.setFlags(
                                item.flags()
                                & ~QtCore.Qt.ItemIsEditable)
                            item.setToolTip(
                                "This parameter no longer "
                                "exists. Its row is kept "
                                "until you remove it; "
                                "switching reports it as "
                                "not applied.")
                        else:
                            item.setToolTip(
                                "Value in %s, or an "
                                "expression starting "
                                "with =."
                                % _UNIT_WORDS[row["unit"]])
                    else:
                        suppressed = bool(
                            entry["features"].get(
                                row["name"], False))
                        item = QtWidgets.QTableWidgetItem(
                            "Suppressed" if suppressed
                            else "Included")
                        item.setFlags(
                            item.flags()
                            & ~QtCore.Qt.ItemIsEditable)
                        item.setCheckState(
                            QtCore.Qt.Checked
                            if not suppressed
                            else QtCore.Qt.Unchecked)
                        if row["gone"]:
                            item.setFlags(
                                item.flags()
                                & ~QtCore.Qt.ItemIsEnabled)
                            item.setToolTip(
                                "This feature no longer "
                                "exists. Its row is kept "
                                "until you remove it; "
                                "switching reports it as "
                                "not applied.")
                        else:
                            item.setToolTip(
                                "Ticked: the feature is "
                                "included in %s. Unticked: "
                                "suppressed."
                                % entry["name"])
                    item.setData(
                        QtCore.Qt.UserRole,
                        (row["kind"], row["name"],
                         entry["name"]))
                    if entry["name"] == table["active"]:
                        font = item.font()
                        font.setBold(True)
                        item.setFont(font)
                    widget.setItem(row_index, column, item)
            widget.resizeColumnsToContents()
            widget.verticalHeader().setFixedWidth(86)
            for column in range(widget.columnCount()):
                if widget.columnWidth(column) > 88:
                    widget.setColumnWidth(column, 88)
            widget.resizeRowsToContents()
            if names and rows:
                column = names.index(self._selected) \
                    if self._selected in names else 0
                widget.setCurrentCell(0, column)
            self.name_edit.setText(self._selected)
            self.name_edit.setEnabled(bool(names))
            self.duplicate_btn.setEnabled(bool(names))
            self.delete_btn.setEnabled(bool(names))
            self.switch_btn.setEnabled(
                bool(names)
                and self._selected != table["active"])
            self._refresh_remove_button()
        finally:
            self._refreshing = False

    def _refresh_remove_button(self):
        table = self._table()
        rows = table_rows(self.doc, table)
        row_index = self.table_widget.currentRow()
        gone = (0 <= row_index < len(rows)
                and rows[row_index]["gone"])
        self.remove_row_btn.setEnabled(bool(gone))

    def _on_current_cell(self, row, column, _prow, _pcol):
        if self._refreshing or column < 0:
            return
        table = self._table()
        names = [entry["name"]
                 for entry in table["configurations"]]
        if 0 <= column < len(names):
            self._selected = names[column]
            self.name_edit.setText(self._selected)
            self.switch_btn.setEnabled(
                self._selected != table["active"])
        self._refresh_remove_button()

    # -- edits ------------------------------------------------------------
    def _fail(self, message):
        self._refusal = message
        self._report = ""
        self._refresh_all()
        _PanelBase.show_visible_message(message)

    def _new_configuration(self):
        table = self._table()
        names = [entry["name"]
                 for entry in table["configurations"]]
        number = len(names) + 1
        name = "Configuration %d" % number \
            if names else "Default"
        while name in names:
            number += 1
            name = "Configuration %d" % number
        try:
            create_configuration(self.doc, name)
        except ValueError as exc:
            return self._fail(str(exc))
        self._selected = name
        self._refusal = None
        self._report = (
            "Created %s from the model as it stands; it "
            "is now the active configuration. Rename it "
            "above, edit its cells, or switch back."
            % name)
        self._refresh_all()

    def _duplicate(self):
        if not self._selected:
            return
        try:
            stored = duplicate_configuration(
                self.doc, self._selected)
        except ValueError as exc:
            return self._fail(str(exc))
        self._selected = stored["configurations"][-1]["name"]
        self._refusal = None
        self._report = (
            "Duplicated as %s. The active configuration "
            "did not change; edit the copy's cells, then "
            "Make active to switch to it."
            % self._selected)
        self._refresh_all()

    def _delete(self):
        if not self._selected:
            return
        name = self._selected
        only = len(self._table()["configurations"]) == 1
        try:
            delete_configuration(self.doc, name)
        except ValueError as exc:
            return self._fail(str(exc))
        self._selected = self._table()["active"]
        self._refusal = None
        self._report = (
            "Deleted %s%s."
            % (name,
               "; the table is gone and the model is "
               "exactly as it stood" if only else ""))
        self._refresh_all()

    def _rename(self):
        if self._refreshing or not self._selected:
            return
        new_name = self.name_edit.text().strip()
        if new_name == self._selected:
            return
        try:
            rename_configuration(
                self.doc, self._selected, new_name)
        except ValueError as exc:
            return self._fail(str(exc))
        self._refusal = None
        self._report = "Renamed to %s." % new_name
        self._selected = new_name
        self._refresh_all()

    def _switch(self):
        if not self._selected:
            return
        report = switch_configuration(
            self.doc, self._selected)
        self._refusal = None if report["ok"] \
            else report["message"]
        self._report = report["message"] \
            if report["ok"] else ""
        self._refresh_all()
        _PanelBase.show_visible_message(report["message"])

    def _on_cell_changed(self, item):
        if self._refreshing or item is None:
            return
        data = item.data(QtCore.Qt.UserRole)
        if not data:
            return
        kind, row_name, config_name = data
        try:
            if kind == "parameter":
                stored = set_parameter_cell(
                    self.doc, config_name, row_name,
                    item.text())
                self._report = (
                    "%s in %s is now %s%s."
                    % (row_name, config_name, stored,
                       " (applied to the model)"
                       if config_name
                       == self._table()["active"]
                       else ""))
            else:
                suppressed = (
                    item.checkState()
                    != QtCore.Qt.Checked)
                set_feature_cell(
                    self.doc, config_name, row_name,
                    suppressed)
                feature = self.doc.getObject(row_name)
                label = feature.Label if feature \
                    is not None else row_name
                self._report = (
                    "%s is %s in %s%s."
                    % (label,
                       "suppressed" if suppressed
                       else "included", config_name,
                       " (applied to the model)"
                       if config_name
                       == self._table()["active"]
                       else ""))
        except ValueError as exc:
            return self._fail(str(exc))
        self._refusal = None
        self._refresh_all()

    def _remove_gone_row(self):
        table = self._table()
        rows = table_rows(self.doc, table)
        row_index = self.table_widget.currentRow()
        if not (0 <= row_index < len(rows)):
            return
        row = rows[row_index]
        try:
            remove_gone_row(
                self.doc, row["kind"], row["name"])
        except ValueError as exc:
            return self._fail(str(exc))
        self._refusal = None
        self._report = (
            "Removed the gone row %s from every "
            "configuration." % row["label"])
        self._refresh_all()

    # -- accept / reap ------------------------------------------------------
    def _undo_preview(self):
        """Restore the exact pre-panel table and model
        (Cancel / X / external close)."""
        vs = _Parameters.get_parameters_object(self.doc)
        if vs is not None and CONFIGURATIONS_PROP in (
                vs.PropertiesList or []):
            try:
                setattr(vs, CONFIGURATIONS_PROP,
                        self._original_json)
            except Exception as exc:  # noqa: BLE001
                App.Console.PrintWarning(
                    "Modern Configurations: could not "
                    "restore the table on cancel (%s)\n"
                    % (exc,))
        problem = _restore_model(
            self.doc, self._original_model)
        if problem:
            App.Console.PrintWarning(
                "Modern Configurations: cancel restore: "
                "%s\n" % (problem,))

    def accept(self):
        if self._closed:
            return False
        messages, _summary = self._validation()
        if messages:
            self._refusal = " ".join(messages)
            self._refresh_all()
            return False
        if not self._commit_open_transaction_or_refuse():
            return False
        self._accepted = True
        self._teardown()
        return True

    def _reap_uncommitted(self):
        if getattr(self, "_reaped", False):
            return
        self._reaped = True
        if getattr(self, "_accepted", False):
            return
        if getattr(self, "_txn_open", False):
            try:
                self._abort_transaction()
            except Exception as exc:  # noqa: BLE001
                App.Console.PrintWarning(
                    "Modern Configurations: abort failed "
                    "(%s)\n" % (exc,))
            self._txn_open = False
        # Belt and braces for an externally committed or
        # closed transaction: table and model go back to
        # exactly what they were when the panel opened.
        self._undo_preview()


# ---------------------------------------------------------------------------
# Launch + commands
# ---------------------------------------------------------------------------

def _sketch_in_edit(doc):
    if Gui is None:
        return None
    try:
        gui_doc = Gui.getDocument(doc.Name)
        in_edit = gui_doc.getInEdit() \
            if gui_doc is not None else None
        obj = getattr(in_edit, "Object", None)
        if obj is not None and obj.isDerivedFrom(
                "Sketcher::SketchObject"):
            return obj
    except Exception:
        pass
    return None


def launch_configurations_panel(doc=None, show_dialog=None,
                                focus="table"):
    """Open the guided configuration table panel, guarded:
    a construction or show failure aborts the transaction
    and leaves nothing stranded."""
    if not configurations_feature_enabled():
        _PanelBase.visible_refusal(
            "Configurations are turned off in Settings -- "
            "turn Configurations on there to use them.")
        return None
    if Gui is None:
        return None
    doc = doc or App.ActiveDocument
    if doc is None:
        _PanelBase.visible_refusal(
            "No document is open -- open or create one "
            "first.")
        return None
    if Gui.Control.activeDialog():
        _PanelBase.visible_refusal(
            "Another panel is open -- finish or cancel it "
            "first.")
        return None
    sketch = _sketch_in_edit(doc)
    if sketch is not None:
        _PanelBase.visible_refusal(
            "Finish sketch %s first -- configurations "
            "switch the whole design, so they wait until "
            "the sketch is closed." % sketch.Label)
        return None
    if show_dialog is None:
        show_dialog = Gui.Control.showDialog
    command_name = (
        "Configure Component" if focus == "active"
        else "Configuration Table")
    doc.openTransaction("Modern " + command_name)
    panel = GuidedConfigurationsPanel.__new__(
        GuidedConfigurationsPanel)
    try:
        panel.__init__(
            doc, command_name=command_name,
            panel_kind=("configure_component"
                        if focus == "active"
                        else "configuration_table"),
            focus=focus)
    except Exception as exc:  # noqa: BLE001 - report
        _PanelBase.visible_refusal(
            "That panel could not be opened (%s)." % exc)
        torn = False
        try:
            if getattr(panel, "doc", None) is not None:
                panel._teardown()
                torn = True
        except Exception as teardown_exc:  # noqa: BLE001
            App.Console.PrintWarning(
                "Modern Configurations: teardown after "
                "panel failure also failed (%s)\n"
                % (teardown_exc,))
        if not torn:
            try:
                doc.abortTransaction()
            except Exception as abort_exc:  # noqa: BLE001
                App.Console.PrintWarning(
                    "Modern Configurations: abort after "
                    "panel failure also failed (%s)\n"
                    % (abort_exc,))
        _PanelBase.clear_active_panel(panel)
        return None
    _PanelBase.set_active_panel(panel)
    try:
        show_dialog(panel)
    except Exception as exc:  # noqa: BLE001 - report
        _PanelBase.visible_refusal(
            "That panel could not be opened (%s)." % exc)
        try:
            panel._teardown()
        except Exception as teardown_exc:  # noqa: BLE001
            App.Console.PrintWarning(
                "Modern Configurations: teardown after "
                "panel failure also failed (%s)\n"
                % (teardown_exc,))
            try:
                doc.abortTransaction()
            except Exception as abort_exc:  # noqa: BLE001
                App.Console.PrintWarning(
                    "Modern Configurations: abort after "
                    "panel failure also failed (%s)\n"
                    % (abort_exc,))
        _PanelBase.clear_active_panel(panel)
        return None
    try:
        QtCore.QTimer.singleShot(0, panel._update_ok_button)
    except Exception:
        pass
    return panel


class ConfigureComponentCommand(object):
    """Modern_ConfigureComponent -- the configuration
    table, opened on the active configuration.  Inactive
    while the D8 Configurations switch is off."""

    def GetResources(self):
        return {
            "MenuText": "Configure component",
            "ToolTip": (
                "Named variants of this design: switch "
                "the active configuration, or edit its "
                "parameter values and included or "
                "suppressed features in the table"),
            "Pixmap": "PartDesign_Body",
        }

    def IsActive(self):
        return bool(
            configurations_feature_enabled()
            and App.ActiveDocument is not None
            and Gui is not None
            and not Gui.Control.activeDialog())

    def Activated(self):
        launch_configurations_panel(focus="active")


class ConfigurationTableCommand(object):
    """Modern_ConfigurationTable -- the configuration
    table panel.  Inactive while the D8 Configurations
    switch is off."""

    def GetResources(self):
        return {
            "MenuText": "Configuration table",
            "ToolTip": (
                "The table of configurations: columns "
                "are named variants, rows are parameters "
                "and solid features; switch, create, "
                "rename, duplicate and delete variants"),
            "Pixmap": "PartDesign_Body",
        }

    def IsActive(self):
        return bool(
            configurations_feature_enabled()
            and App.ActiveDocument is not None
            and Gui is not None
            and not Gui.Control.activeDialog())

    def Activated(self):
        launch_configurations_panel(focus="table")
