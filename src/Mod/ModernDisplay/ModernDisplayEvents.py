# SPDX-License-Identifier: LGPL-2.1-or-later
"""Leaf events/hooks for Modern Display (R-9).

This module imports nothing from Modern Display.  It exists so the
guided panels no longer import the timeline module (the old
Guided -> Timeline lazy-import edge, repeated at every call site
because a top-level import would have been one half of a cycle:
the timeline imports the guided module lazily for Edit).

The timeline registers its services here when it is imported
(workbench activation imports it before any guided command can
run).  Guided code calls the named services below and never names
the timeline module.  Registration uses late-binding callables, so
replacing a timeline function at runtime (the gates inject a
failing scrub this way) is honoured by the next hook call.

Service semantics:

* ``scrub_rollback`` is REQUIRED and fail-closed.  When no hook
  is registered (headless core helpers deleting scratch features
  before the timeline was ever imported) a direct, provable scrub
  of ``doc.RollbackExcluded`` runs instead -- same contract as the
  timeline's: return True only when the object is provably out of
  the set, raise otherwise, and the caller must not delete.
* ``refresh_timeline`` / ``seed_poll_snapshot`` /
  ``roll_tip_forward`` are optional notifications: with no hook
  registered they are no-ops returning False/None, exactly the
  old guarded-import behaviour.
"""

_HOOKS = {}


def register_hook(name, fn):
    """Register (or replace) the callable for hook ``name``."""
    _HOOKS[name] = fn


def register_hooks(mapping):
    """Register several hooks at once (timeline import)."""
    for name, fn in mapping.items():
        _HOOKS[name] = fn


def get_hook(name):
    return _HOOKS.get(name)


def has_hook(name):
    return name in _HOOKS


def call_hook(name, *args, **kwargs):
    """Call hook ``name`` if registered; return None otherwise."""
    fn = _HOOKS.get(name)
    if fn is None:
        return None
    return fn(*args, **kwargs)


def _direct_scrub_rollback(doc, obj):
    """Provable scrub with no timeline loaded (see module doc).

    Mirrors the timeline scrub's contract without its cache: read
    the live set while the object is alive, write the kept
    entries, verify by re-reading.  A write here is an external
    write as far as the timeline cache is concerned, so its
    document observer invalidates the cached set (R-7)."""
    if obj is None:
        return True
    if doc is None:
        raise RuntimeError(
            "rollback scrub: no document for %r"
            % (getattr(obj, "Name", obj),))
    try:
        name = obj.Name
    except Exception as exc:
        raise RuntimeError(
            "rollback scrub: unreadable object (%s)" % (exc,))
    try:
        has_prop = "RollbackExcluded" in list(doc.PropertiesList)
    except Exception as exc:
        raise RuntimeError(
            "rollback scrub: cannot inspect document (%s)" % (exc,))
    if not has_prop:
        return True
    try:
        current = [o for o in list(doc.RollbackExcluded)
                   if o is not None]
    except Exception as exc:
        raise RuntimeError(
            "rollback scrub: live set unreadable (%s)" % (exc,))
    kept = [o for o in current if o is not obj and o.Name != name]
    if len(kept) == len(current):
        return True
    try:
        doc.RollbackExcluded = kept
        remaining = [o.Name for o in list(doc.RollbackExcluded)
                     if o is not None]
    except Exception as exc:
        raise RuntimeError(
            "rollback scrub: write failed removing %s (%s)"
            % (name, exc))
    if name in remaining:
        raise RuntimeError(
            "rollback scrub: %s still in set after write" % (name,))
    return True


def scrub_rollback(doc, obj):
    """Scrub ``obj`` from the rollback-excluded set before it is
    deleted (F11 rule, R-7 fail-closed).  True only when provably
    out; raises otherwise -- the caller must NOT delete."""
    fn = _HOOKS.get("scrub_rollback")
    if fn is not None:
        return fn(doc, obj)
    return _direct_scrub_rollback(doc, obj)


def refresh_timeline(ensure=False):
    """Refresh the timeline strip, optionally ensuring its dock
    exists first.  No-op (None) when the timeline is not loaded."""
    return call_hook("refresh_timeline", ensure)


def seed_poll_snapshot(body):
    """Re-seed the timeline poll snapshot for ``body`` so the poll
    never treats a panel's own edits as out-of-strip edits.
    No-op when the timeline is not loaded."""
    return call_hook("seed_poll_snapshot", body)


def roll_tip_forward(doc, body, feature):
    """Roll ``body``'s Tip forward to ``feature`` and maintain the
    rollback-excluded set from the new Tip.  False (no move) when
    the timeline is not loaded or the Tip is already there."""
    result = call_hook("roll_tip_forward", doc, body, feature)
    return bool(result)
