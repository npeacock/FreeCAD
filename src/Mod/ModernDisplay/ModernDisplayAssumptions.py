# SPDX-License-Identifier: LGPL-2.1-or-later
"""Assumption-log engine (R-14, extracted from the sketch S8b log).

Leaf module: imports nothing at all, so nothing here can create a
dependency cycle (the registry / events leaf pattern).  Callers pass
the document / application objects the suppression stores need; this
module never reaches for them itself.

The engine owns the parts every assumption log shares:

* the decline levels and their plain-words labels (sketch S8b:
  once / this feature / this part / never again);
* the document-scope (No++) and settings-scope (No+++) suppression
  stores, and scope resolution across never / document / feature;
* ``AssumptionLog`` -- one operation's log: entries in order, each
  with a rule id, a plain-words note, an optional revert callable,
  per-entry Undo and decline (No+, scoped to this operation), and
  the operation-scope suppression set.  Closing the log lifts every
  operation-scope suppression; nothing here is global-silent.

What stays with the caller: what an inference *does* (adding a
sketch constraint, choosing Join, expanding a tangent chain) and
how reverting it works.  The log only records, dedupes, supersedes,
reverts through the caller's callable, and suppresses.

Guided panels use the feature scope only (Undo + No+): a guided
inference is a choice inside one panel operation, so declining it
for the part or forever would outlive the choice it declined.  The
sketch log keeps all four levels, backed by the stores below.
"""

# ---------------------------------------------------------------------------
# Decline levels (S8b)
# ---------------------------------------------------------------------------

LEVELS = ("once", "feature", "document", "never")
LEVEL_LABELS = {
    "once": "this one only",
    "feature": "this feature",
    "document": "this part",
    "never": "never again",
}

DOC_PROP = "ModernSuppressedRules"
PARAM_GROUP = "User parameter:BaseApp/Preferences/Mod/ModernDisplay"
PARAM_KEY = "SuppressedRules"


# ---------------------------------------------------------------------------
# Suppression stores (document No++ / settings No+++)
# ---------------------------------------------------------------------------

def doc_suppressed_rules(doc):
    """The document-level (No++) suppressed rules, [] when the
    document has no such property yet. Never raises."""
    try:
        if doc is None:
            return []
        return [str(r) for r in (doc.ModernSuppressedRules or [])]
    except Exception:
        return []


def doc_suppress_rule(doc, rule):
    """Add ``rule`` to the document's No++ list (creating the
    string-list property lazily). Returns True when the rule is
    now suppressed at document scope. The property saves with the
    document, so the suppression survives a reload of the part."""
    if doc is None:
        return False
    try:
        rules = doc_suppressed_rules(doc)
        if rule in rules:
            return True
        try:
            doc.addProperty("App::PropertyStringList",
                            DOC_PROP, "ModernDisplay",
                            "Modern sketch: rules the user declined "
                            "for this part (S8b No++).")
        except Exception:
            pass
        doc.ModernSuppressedRules = rules + [rule]
        return rule in doc_suppressed_rules(doc)
    except Exception:
        return False


def doc_unsuppress_rule(doc, rule):
    """Remove ``rule`` from the document's No++ list. Returns True
    when the rule is no longer suppressed at document scope."""
    if doc is None:
        return True
    try:
        rules = doc_suppressed_rules(doc)
        if rule not in rules:
            return True
        doc.ModernSuppressedRules = [r for r in rules if r != rule]
        return rule not in doc_suppressed_rules(doc)
    except Exception:
        return False


def never_suppressed_rules(app):
    """The never-again (No+++) rules from the user parameters --
    one comma-separated string, so the list is enumerable without
    probing the parameter tree. Never raises."""
    try:
        grp = app.ParamGet(PARAM_GROUP)
        raw = grp.GetString(PARAM_KEY, "")
        return [r for r in (s.strip() for s in raw.split(",")) if r]
    except Exception:
        return []


def never_suppress_rule(app, rule):
    """Add ``rule`` to the never-again list and flush the user
    parameters to disk (a crash before the normal exit flush must
    not lose a 'never again'). Returns True when the rule is now
    suppressed at never scope."""
    try:
        rules = never_suppressed_rules(app)
        if rule not in rules:
            grp = app.ParamGet(PARAM_GROUP)
            grp.SetString(PARAM_KEY, ",".join(rules + [rule]))
            try:
                app.saveParameter()
            except Exception:
                pass
        return rule in never_suppressed_rules(app)
    except Exception:
        return False


def never_unsuppress_rule(app, rule):
    """Remove ``rule`` from the never-again list (flushed). Returns
    True when the rule is no longer suppressed at never scope."""
    try:
        rules = never_suppressed_rules(app)
        if rule not in rules:
            return True
        grp = app.ParamGet(PARAM_GROUP)
        grp.SetString(PARAM_KEY, ",".join(
            [r for r in rules if r != rule]))
        try:
            app.saveParameter()
        except Exception:
            pass
        return rule not in never_suppressed_rules(app)
    except Exception:
        return False


def suppression_scopes(app, rule, doc=None, session_suppressed=None):
    """The scopes suppressing ``rule`` right now, widest first:
    subset of ["never", "document", "feature"]."""
    scopes = []
    try:
        if rule in never_suppressed_rules(app):
            scopes.append("never")
    except Exception:
        pass
    try:
        if doc is not None and rule in doc_suppressed_rules(doc):
            scopes.append("document")
    except Exception:
        pass
    try:
        if session_suppressed is not None \
                and rule in session_suppressed:
            scopes.append("feature")
    except Exception:
        pass
    return scopes


def suppression_scope(app, rule, doc=None, session_suppressed=None):
    """The widest scope suppressing ``rule``, or None."""
    scopes = suppression_scopes(app, rule, doc=doc,
                                session_suppressed=session_suppressed)
    return scopes[0] if scopes else None


# ---------------------------------------------------------------------------
# One operation's log
# ---------------------------------------------------------------------------

class AssumptionLog(object):
    """The assumption log for one operation (one guided panel, one
    sketch session).

    Entries are dicts: ``id``, ``rule``, ``note`` (plain words),
    ``status`` ("active" / "undone" / "declined-feature" /
    "superseded" / caller-set), plus caller fields.  ``record``
    dedupes on (rule, key): recording the same assumption again
    while it is still active returns the existing entry instead of
    spamming the log (a status refresh re-derives the same auto
    operation many times).  A *different* key for the same rule
    supersedes the earlier active entry -- the panel changed its
    mind, and only the current assumption is undoable.

    Undo and decline both run the entry's revert callable first:
    a decline never leaves the assumption in place.  Decline adds
    the rule to this operation's suppression set (No+); the set is
    cleared by ``close()`` when the operation closes, so the
    suppression lifts and the next operation infers again.  A
    suppressed rule records nothing -- the caller checks
    ``is_suppressed`` before inferring, or ``record`` refuses.
    """

    def __init__(self):
        self.entries = []
        self.suppressed = set()
        self.closed = False
        self._seq = 0

    # -- recording ---------------------------------------------------
    def record(self, rule, note, key=None, undo=None,
               suppress_rule=None, supersede=True, **fields):
        """Record one assumption; the entry, or None when the rule
        is suppressed for this operation or the log is closed.
        ``undo`` is the revert callable (no arguments); ``key``
        distinguishes assumptions of the same rule (the chosen
        operation, the picked edge); ``suppress_rule`` names the
        rule a decline suppresses when it differs from ``rule``
        (declining a linked-sketch row suppresses further offers).
        """
        if self.closed or rule in self.suppressed:
            return None
        for entry in self.entries:
            if entry.get("status") == "active" \
                    and entry.get("rule") == rule \
                    and entry.get("key") == key:
                return entry
        if supersede:
            for entry in self.entries:
                if entry.get("status") == "active" \
                        and entry.get("rule") == rule:
                    entry["status"] = "superseded"
        self._seq += 1
        entry = {"id": self._seq, "rule": rule, "key": key,
                 "note": note, "status": "active",
                 "undo": undo,
                 "suppress_rule": suppress_rule or rule}
        entry.update(fields)
        self.entries.append(entry)
        return entry

    def find(self, entry_id):
        """The entry with ``entry_id``, or None."""
        for entry in self.entries:
            if entry.get("id") == entry_id:
                return entry
        return None

    def active_entries(self):
        return [e for e in self.entries
                if e.get("status") == "active"]

    # -- suppression (No+, this operation only) ----------------------
    def is_suppressed(self, rule):
        return rule in self.suppressed

    def suppress(self, rule):
        self.suppressed.add(rule)

    def unsuppress(self, rule):
        """Lift one operation-scope suppression (Allow again)."""
        self.suppressed.discard(rule)
        return rule not in self.suppressed

    def suppressed_rules(self):
        return sorted(self.suppressed)

    # -- Undo / decline ------------------------------------------------
    def _revert(self, entry):
        undo = entry.get("undo")
        if undo is None:
            return True
        try:
            undo()
            return True
        except Exception:
            return False

    def undo_entry(self, entry_id):
        """Revert one assumption only; the rule stays on. True
        when the entry was active and its revert ran."""
        entry = self.find(entry_id)
        if entry is None or entry.get("status") != "active":
            return False
        ok = self._revert(entry)
        entry["status"] = "undone"
        return ok

    def decline_entry(self, entry_id):
        """Decline one assumption for this operation (No+): revert
        it first, then suppress its rule until the operation
        closes. True when the entry was active."""
        entry = self.find(entry_id)
        if entry is None or entry.get("status") != "active":
            return False
        self._revert(entry)
        self.suppressed.add(entry.get("suppress_rule")
                            or entry.get("rule"))
        entry["status"] = "declined-feature"
        on_decline = entry.get("on_decline")
        if on_decline is not None:
            try:
                on_decline()
            except Exception:
                pass
        return True

    def mark(self, entry_id, status):
        """Set an entry's status without reverting (the offer was
        accepted, the profile was cleared by hand, ...)."""
        entry = self.find(entry_id)
        if entry is None:
            return False
        entry["status"] = status
        return True

    def close(self):
        """The operation closed: suppressions lift. Entries stay
        readable for inspection; nothing new records."""
        self.suppressed = set()
        self.closed = True

    def reset(self):
        """A fresh operation on the same log object (sketch
        session begin): entries and suppressions cleared."""
        self.entries = []
        self.suppressed = set()
        self.closed = False
        self._seq = 0
