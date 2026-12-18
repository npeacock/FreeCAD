# SPDX-License-Identifier: LGPL-2.1-or-later
"""Headless rollback-scrub leaf (R-18 slice 44).

This module imports only FreeCAD (App) and the leaf events
module (ModernDisplayEvents, which imports nothing).  It
never imports Gui, Qt, a panel module, or any other Modern
Display module, so headless code can scrub the rollback set
without pulling the panel layer in.

It hosts, verbatim, the two helpers that used to block the
removed-volume trio from leaving ModernDisplayGuided:

* ``scrub_rollback_or_warn`` -- moved verbatim out of
  ModernDisplayPanelBase (R-18 slice 44).  The scrub itself
  runs through the leaf events service, never a timeline
  import: when the timeline is loaded its registered hook
  (``remove_from_rollback_excluded``) does the removal, and
  when it is not, the events leaf runs the same provable
  direct scrub.  Fail-closed (F11 / R-7): True only when the
  object is provably out of ``doc.RollbackExcluded``; the
  caller must NOT delete on False, so a deleted object can
  never be left in the rollback set.
* ``_warn_dangerous_swallow`` -- moved verbatim out of
  ModernDisplayGuided, kept with the scrub helper so the
  warn / scrub pair has one home.

Import-home decision (deliberate, serial slice):
ModernDisplayPanelBase delegates to this leaf (its
``scrub_rollback_or_warn`` name and every panel / assembly
caller keep resolving, identical behaviour);
ModernDisplayGuidedCore imports ``_warn_dangerous_swallow``
from here and delegates its ``_scrub_rollback_or_warn`` to
this leaf, which is what lets the removed-volume trio move
verbatim into GuidedCore; ModernDisplayGuided re-exports
all five names through its shim.  Both delegates look the
leaf function up at call time, so replacing
``ModernDisplayRollback.scrub_rollback_or_warn`` is honoured
by the next panel, core, or trio scrub.  No rebound state
lives here: two functions only.
"""

import FreeCAD as App

import ModernDisplayEvents as _Events


def scrub_rollback_or_warn(doc, obj):
    """Scrub ``obj`` from the rollback set before deleting it
    (F11 rule; R-7 fail-closed, via the leaf events service).
    Returns True only when the object is provably out of the
    set -- the caller must NOT delete on False."""
    if obj is None:
        return True
    # HX-1 (c): an already-deleted object (the transaction abort
    # removed it) is provably out of the rollback set — scrubbing
    # it raised "Cannot access attribute 'Name' of deleted
    # object" as a report-view warning on every Cancel.
    try:
        _name = obj.Name
    except Exception:
        return True
    if doc is not None:
        try:
            if doc.getObject(_name) is None:
                return True
        except Exception:
            pass
    try:
        _Events.scrub_rollback(doc, obj)
        return True
    except Exception as exc:  # noqa: BLE001 - warn, abort delete
        try:
            App.Console.PrintWarning(
                "ModernDisplay: rollback scrub failed for %s (%s) "
                "-- delete aborted\n"
                % (getattr(obj, "Name", obj), exc))
        except Exception:
            pass
        return False


def _warn_dangerous_swallow(action, exc):
    """Warn instead of silently swallowing a failed delete /
    expression write (R-10 C-S5): the caller still continues
    best-effort, but the failure leaves a trail."""
    try:
        App.Console.PrintWarning(
            "ModernDisplay: %s failed (%s)\n" % (action, exc))
    except Exception:
        pass
