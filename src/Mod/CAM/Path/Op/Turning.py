# SPDX-License-Identifier: LGPL-2.1-or-later
#
# ***************************************************************************
# *   Copyright (c) 2026 Neal Peacock <neal@pengpod.com>                    *
# *                                                                         *
# *   This program is free software; you can redistribute it and/or modify  *
# *   it under the terms of the GNU Lesser General Public License (LGPL)    *
# *   as published by the Free Software Foundation; either version 2 of     *
# *   the License, or (at your option) any later version.                   *
# *   for detail see the LICENCE text file.                                 *
# *                                                                         *
# *   This program is distributed in the hope that it will be useful,       *
# *   but WITHOUT ANY WARRANTY; without even the implied warranty of        *
# *   MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the         *
# *   GNU Library General Public License for more details.                  *
# *                                                                         *
# *   You should have received a copy of the GNU Library General Public     *
# *   License along with this program; if not, write to the Free Software   *
# *   Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  *
# *   USA                                                                   *
# *                                                                         *
# ***************************************************************************

"""CAM Turning operation (Piece 6: op shell + profile extraction +
roughing + finishing with TNRC + facing + grooving + part-off).

The profile source is the op's standard ``Base`` geometry (faces /
edges, or the whole model when Base is empty).  At first recompute the
op records a geometric fingerprint of the resolved source geometry
(surface type, area, centre-of-mass, axis position — plan §6.1); on
every later recompute it re-resolves the source and verifies the
fingerprint.  A source that re-resolves to different geometry fails
LOUDLY (ValueError from execute, ProfileStatus =
FINGERPRINT_MISMATCH, ProfileData cleared) instead of silently
cutting the wrong profile.  Set ReRecordFingerprint to re-record
after an intentional part edit.

Piece 3 adds the roughing kernel (``plan_roughing_passes``): XZ
step-down passes from the stock profile to the part profile at the
op's depth of cut, offset by the tool-nose radius read from the
ToolController's lathe tool
(``TurningToolMixin.get_nose_radius()`` — the nose radius is a real
consumed property, never a stored-but-unread number).  The kernel is
pure Python on the extracted profile polyline: the Clipper-based
``Path.Area`` kernel was measured (see CAM-Turning-Piece3-Results.md)
and does NOT generate roughing stations — nested offsets of the
removal region pinch off (offset -6 mm yields zero wires) and emit
non-station edges — so the offsetting is built directly in the op.
Stock is a bar cylinder first; a cast profile second (same kernel, a
different stock profile input via the StockProfile property).
Emitted commands are G0/G1 with X in diameter mode and Z axial; the
programmed point is the tool nose centre (finished surface at centre
minus nose radius — the Piece 0 verifier convention).

Piece 4 adds finishing (``plan_finish_pass``) and facing
(``plan_facing_passes``).  Finishing is one pass along the part
profile with tool-nose-radius compensation: the nose centre follows
the profile offset outward by the nose radius, on the stock side of
every segment (the left of the cutting direction, free end ->
chuck end, which has the material on its right), with consecutive
offset segments joined at their line intersection.  Re-entrant
grooves are bridged along the outer envelope and reported — never
silently cut, never silently skipped (Piece 6 owns groove cutting).
The centre path is validated before any command is emitted: it must
run free end -> chuck end (z non-increasing) and every centre point
must stay >= nose radius from the whole profile, so an undercut
anywhere is a loud failure, not a shipped toolpath.  Facing is radial
step-downs at fixed Z (a special case of the Piece 3 kernel): stations
step down by one nose diameter from the stock end to the final
station exactly at face Z + nose radius.  The program order is
facing, roughing, finishing (face first, as on a real lathe).
``FinishAllowance`` leaves radial stock for the finish pass
(0 = rough to the profile); it requires ``DoFinishing``.

Piece 6 adds grooving (``plan_grooving_passes``) and part-off
(``plan_partoff_passes``) as op MODES on this op (``DoGrooving`` /
``DoPartOff``), not sub-ops — the decision with evidence is in
CAM-Turning-Piece6-Results.md §1 (the pass generation reuses the
op's profile extraction, fingerprint, stock/tool resolution and
command-emission shape; a sub-op would duplicate ~1000 lines of
opExecute to reuse ~150 lines of pass logic).  Grooving cuts each
re-entrant groove the finishing pass bridges (Piece 4's ``skipped``
list) with a grooving insert: radial plunges across the groove
width (insert-width handling: ceil(width / W) plunges, evenly
spaced so the first insert edge lands on the groove's entry wall
and the last on its exit wall) plus one axial side-wall/floor
cleanup pass at the groove floor.  The insert's programmed point
is the centre of its flat front face — NOT the turning insert's
nose centre — so the plunge stops exactly at the floor radius and
the wall pass runs exactly at it; the undercut rules (insert wider
than the groove, plunge below the floor, plunge rectangle outside
the groove walls) all fail LOUDLY.  Part-off is one radial plunge
to the axis (X 0) at a Z position, with the kerf in the bar beyond
the part end face (insert inner edge on the face, centre at
Z + W/2) — never into the part.  Both use a second ToolController
link (``GroovingToolController``) resolved the same way as the
turning tool: insert width via ``get_width()`` on the attached
tool's Proxy, nose radius via ``TurningToolMixin.get_nose_radius()``.

Piece 7 adds threading (``plan_threading_passes``) as an op MODE
(``DoThreading``), not a sub-op — same 80% bar as Piece 6: the
pass generation (~150 lines) reuses the op's fingerprint, stock
resolution and command-emission shape, and a sub-op would
duplicate the whole opExecute to own it.  Threading is
thread-MILLING with a 60 degree V-bit on the rotary axis (Makera
has no G33/G76, no spindle sync — see
CAM-Turning-Piece7-Results.md §1): each depth stage is one
helical pass at the thread pitch (16 turns per stage over 40 mm
for M20x2.5), the tip stepping down by ThreadDepthOfCut per stage
to the minor radius, with helical ramp-in/out (ThreadRampTurns
turns each) instead of a radial plunge.  The tool is a third
ToolController link (``ThreadingToolController``) holding the
V-bit; its included angle is read from the tool (CuttingEdgeAngle),
never defaulted.  Threading is PARAMETRIC: the threaded part solid
is helical, so profile extraction correctly refuses it (the
revolved section reproduces Rod-C only to 0.551%), and
threading-only mode builds the core profile from the thread
properties instead.  A ``DoRoughing`` flag (default True) is added
so threading-only mode can skip roughing — without it, roughing
would turn the thread region down to the minor diameter before
threading cut it.
"""

import json
import math

import FreeCAD
import Path
import Path.Op.Base as PathOp
import PathScripts.PathUtils as PathUtils
from PySide.QtCore import QT_TRANSLATE_NOOP

# lazily loaded modules
from lazy_loader.lazy_loader import LazyLoader

Part = LazyLoader("Part", globals(), "Part")

translate = FreeCAD.Qt.translate

__title__ = "CAM Turning Operation"
__author__ = "Neal Peacock"
__url__ = "https://www.freecad.org"
__doc__ = "Turning operation: XZ profile extraction + roughing + finishing (TNRC) + facing + grooving + part-off + threading (V-bit thread-milling)."

if False:
    Path.Log.setLevel(Path.Log.Level.DEBUG, Path.Log.thisModule())
    Path.Log.trackModule(Path.Log.thisModule())
else:
    Path.Log.setLevel(Path.Log.Level.INFO, Path.Log.thisModule())

# Fingerprint comparison tolerances (mm / mm^2 / mm^3, relative where noted).
_FP_AREA_RTOL = 1e-9
_FP_POS_ATOL = 1e-6
# Revolve-back check: extracted profile revolved about the lathe axis
# must reproduce the part volume this closely (relative).
_PROFILE_VOLUME_RTOL = 0.005


def _round_list(values, ndigits=9):
    return [round(float(v), ndigits) for v in values]


def _fingerprint_entry(ref, kind, shape):
    """Geometric fingerprint of one resolved source element."""
    entry = {"ref": ref, "kind": kind}
    if kind == "Solid":
        entry["volume"] = round(float(shape.Volume), 9)
        entry["solids"] = len(shape.Solids)
        entry["faces"] = len(shape.Faces)
        entry["com"] = _round_list(
            (shape.CenterOfMass.x, shape.CenterOfMass.y, shape.CenterOfMass.z)
        )
        bb = shape.BoundBox
        entry["bbox"] = _round_list(
            (bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax)
        )
    elif kind == "Face":
        try:
            entry["surface"] = shape.Surface.TypeId
        except Exception:
            entry["surface"] = "?"
        entry["area"] = round(float(shape.Area), 9)
        entry["com"] = _round_list(
            (shape.CenterOfMass.x, shape.CenterOfMass.y, shape.CenterOfMass.z)
        )
    elif kind == "Edge":
        try:
            entry["curve"] = shape.Curve.TypeId
        except Exception:
            entry["curve"] = "?"
        entry["length"] = round(float(shape.Length), 9)
        entry["com"] = _round_list(
            (shape.CenterOfMass.x, shape.CenterOfMass.y, shape.CenterOfMass.z)
        )
    elif kind == "Vertex":
        entry["point"] = _round_list((shape.X, shape.Y, shape.Z))
    return entry


def _fingerprints_match(stored, current):
    """Compare two fingerprint lists with tolerance (never string compare)."""
    if len(stored) != len(current):
        return False
    for old, new in zip(stored, current):
        if old.get("ref") != new.get("ref") or old.get("kind") != new.get("kind"):
            return False
        for key in ("surface", "curve"):
            if key in old or key in new:
                if old.get(key) != new.get(key):
                    return False
        for key in ("volume", "area", "length"):
            if key in old or key in new:
                o, n = float(old.get(key, 0.0)), float(new.get(key, 0.0))
                if abs(o - n) > _FP_AREA_RTOL * max(abs(o), abs(n), 1.0):
                    return False
        for key in ("com", "bbox", "point"):
            if key in old or key in new:
                o, n = old.get(key, []), new.get(key, [])
                if len(o) != len(n):
                    return False
                if any(abs(a - b) > _FP_POS_ATOL for a, b in zip(o, n)):
                    return False
        for key in ("solids", "faces"):
            if old.get(key) != new.get(key):
                return False
    return True


def extract_turning_profile(shape, axis="Z", deflection=0.01):
    """Extract the (r, z) half-profile of a revolved solid.

    Sections the solid with the plane through the lathe axis, keeps
    the +r half of the section wire, and returns the profile as a list
    of (radius, axial) points ordered by increasing axial coordinate,
    starting and ending on the axis (r == 0).  ``axis`` is the lathe
    axis in the shape's coordinates ("X", "Y" or "Z"); the profile is
    always returned in lathe coordinates (r, z-along-axis).

    Raises ValueError on anything that is not a clean single revolved
    profile — never returns a silently wrong profile.  The extracted
    profile is verified by revolving it back: the revolved volume must
    match the source solid's volume within _PROFILE_VOLUME_RTOL.
    """
    if shape is None or shape.isNull():
        raise ValueError("Turning profile extraction: no shape")
    if len(shape.Solids) != 1:
        raise ValueError(
            "Turning profile extraction: expected 1 solid, got %d"
            % len(shape.Solids)
        )
    if not shape.isValid():
        raise ValueError("Turning profile extraction: source solid is not valid")

    axis = axis.upper()
    if axis not in ("X", "Y", "Z"):
        raise ValueError("Turning profile extraction: unknown lathe axis %r" % axis)

    # Work in a canonical frame with the lathe axis on +Z.
    work = shape
    if axis != "Z":
        axis_vec = {
            "X": FreeCAD.Vector(1, 0, 0),
            "Y": FreeCAD.Vector(0, 1, 0),
        }[axis]
        rot = FreeCAD.Rotation(axis_vec, FreeCAD.Vector(0, 0, 1))
        work = shape.copy()
        work.Placement = FreeCAD.Placement(FreeCAD.Vector(0, 0, 0), rot)

    # Section with the plane y=0, which contains the (canonical) Z axis.
    wires = work.slice(FreeCAD.Vector(0, 1, 0), 0.0)
    if not wires:
        raise ValueError(
            "Turning profile extraction: section plane through the lathe "
            "axis yields no wires — is the part axis on the %s axis?" % axis
        )
    wires = sorted(wires, key=lambda w: w.Length, reverse=True)
    wire = wires[0]
    if len(wires) > 1 and wires[1].Length > 0.01 * wire.Length:
        raise ValueError(
            "Turning profile extraction: section yields %d wires "
            "(longest %.3f mm, next %.3f mm) — ambiguous profile"
            % (len(wires), wire.Length, wires[1].Length)
        )
    if not wire.isClosed():
        raise ValueError("Turning profile extraction: section wire is not closed")

    pts = wire.discretize(Deflection=deflection)
    if len(pts) > 1 and pts[0].distanceToPoint(pts[-1]) < 1e-9:
        pts = pts[:-1]
    if len(pts) < 3:
        raise ValueError("Turning profile extraction: section has too few points")

    # Find the two crossings of the cycle with the axis (x == 0).
    n = len(pts)
    crossings = []  # (edge_index, Vector)
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        if abs(p.x) < 1e-9 and abs(q.x) < 1e-9:
            continue  # edge lying on the axis — not a crossing
        if abs(p.x) < 1e-9:
            crossings.append((i, FreeCAD.Vector(0.0, 0.0, p.z)))
        elif abs(q.x) < 1e-9:
            crossings.append((i, FreeCAD.Vector(0.0, 0.0, q.z)))
        elif p.x * q.x < 0.0:
            t = -p.x / (q.x - p.x)
            crossings.append(
                (i, FreeCAD.Vector(0.0, 0.0, p.z + t * (q.z - p.z)))
            )
    # A vertex exactly on the axis is found twice (once per adjacent
    # edge); dedupe crossings that coincide.
    deduped = []
    for edge_idx, cpt in crossings:
        if not any(cpt.distanceToPoint(d[1]) < 1e-7 for d in deduped):
            deduped.append((edge_idx, cpt))
    crossings = deduped
    if len(crossings) != 2:
        raise ValueError(
            "Turning profile extraction: section crosses the lathe axis "
            "%d times (expected 2) — the part is not a simple revolved "
            "solid about the %s axis" % (len(crossings), axis)
        )

    (e0, c0), (e1, c1) = crossings[0], crossings[1]

    def _chain(from_edge, from_pt, to_edge, to_pt):
        chain = [from_pt]
        i = (from_edge + 1) % n
        while i != (to_edge + 1) % n:
            chain.append(pts[i])
            i = (i + 1) % n
        chain.append(to_pt)
        return chain

    chain_a = _chain(e0, c0, e1, c1)
    chain_b = _chain(e1, c1, e0, c0)
    candidates = []
    for chain in (chain_a, chain_b):
        xs = [p.x for p in chain]
        if min(xs) >= -1e-7 and max(xs) > 1e-6:
            candidates.append(chain)
    if len(candidates) != 1:
        raise ValueError(
            "Turning profile extraction: %d candidate half-profiles "
            "(expected 1) — section is not symmetric about the lathe axis"
            % len(candidates)
        )
    chain = candidates[0]

    profile = [(max(0.0, float(p.x)), float(p.z)) for p in chain]
    if profile[0][1] > profile[-1][1]:
        profile.reverse()
    # Dedupe consecutive points (discretize can repeat a vertex).
    deduped_profile = [profile[0]]
    for pt in profile[1:]:
        prev = deduped_profile[-1]
        if abs(pt[0] - prev[0]) > 1e-7 or abs(pt[1] - prev[1]) > 1e-7:
            deduped_profile.append(pt)
    profile = deduped_profile

    if len(profile) < 3:
        raise ValueError("Turning profile extraction: profile has too few points")
    if abs(profile[0][0]) > 1e-6 or abs(profile[-1][0]) > 1e-6:
        raise ValueError(
            "Turning profile extraction: profile does not start/end on the "
            "lathe axis (r=%.6g / %.6g)" % (profile[0][0], profile[-1][0])
        )
    if any(r < -1e-7 for r, _z in profile):
        raise ValueError("Turning profile extraction: profile has negative radius")
    zs = [z for _r, z in profile]
    if any(b < a - 1e-7 for a, b in zip(zs, zs[1:])):
        raise ValueError(
            "Turning profile extraction: profile axial coordinate is not "
            "monotonic — the part is not a function of z (undercut/re-entrant)"
        )

    # Revolve-back verification: the extracted profile must reproduce
    # the source solid's volume.
    vecs = [FreeCAD.Vector(r, 0.0, z) for r, z in profile]
    poly = Part.makePolygon(vecs)
    face = Part.Face(poly)
    solid = face.revolve(FreeCAD.Vector(0, 0, 0), FreeCAD.Vector(0, 0, 1), 360.0)
    if solid.Volume < 0:
        solid.reverse()
    vol_err = abs(solid.Volume - shape.Volume) / abs(shape.Volume)
    if vol_err > _PROFILE_VOLUME_RTOL:
        raise ValueError(
            "Turning profile extraction: revolved profile volume %.4f mm^3 "
            "differs from source solid %.4f mm^3 by %.3f%% — profile does "
            "not reproduce the part" % (solid.Volume, shape.Volume, vol_err * 100.0)
        )
    return profile


# ---------------------------------------------------------------------------
# Roughing kernel (Piece 3) — pure Python on the extracted profile polyline.
#
# A pass is one straight axial feed at a fixed nose-centre radius:
# the tool rapids in air beyond the free end of the stock, feeds in -Z
# to one nose radius past the shoulder of its run (so the nose disk
# ends exactly tangent to the shoulder plane and never enters the
# part), then retracts radially in air.  The finished surface of a
# pass is at centre radius minus nose radius, so a pass that cuts to
# radius ``c`` is programmed at centre radius ``c + rn`` and emits
# X = 2 * (c + rn) (diameter mode).
#
# Stations per axial run: from the stock radius over that run, step
# down by the depth of cut, with the final station exactly on the
# part radius (the last step may be shorter than the depth of cut).
# Runs are cut chuck-end first (increasing z), stations deepest-last
# within a run — the Piece 0 reference toolpath's order, which the
# verifier gate reproduces exactly.  A pass is dropped as redundant
# when an earlier pass already sweeps its whole volume: same feed
# start, an end at or below its end, and a cut radius at or below
# its cut (the earlier pass's flank then covers the later pass's
# flank and nose caps).  On Shaft-A this drops the Ø30 section's
# 23/21 stations — the Ø40 passes already cut to 23/21 over that
# z-range — leaving 6 passes with the identical swept volume (the
# Piece 0 reference's 8, minus 2 air passes; LibLathe's 8-of-14 air
# passes are the failure mode this avoids).
#
# A pass is BLOCKED (skipped, counted, warned — never cut) when a
# fatter run sits above it toward the free end: the straight feed from
# beyond the stock end would have to travel through that run's
# material.  Such profiles (a flange at the free end) need radial-entry
# passes, which are not Piece 3 work.  Shaft-A/B are monotonic
# (radius non-increasing toward the free end), so no pass blocks there.
# ---------------------------------------------------------------------------

# mm: radial clearance for rapids + axial overtravel past the free end.
_ROUGH_CLEARANCE = 2.0
# mm: final park position past the stock end.
_ROUGH_PARK_Z = 10.0
# mm/min: feed used when the ToolController has no feed set (a fresh
# ToolController's HorizFeed is 0 — see exp_tool2.py).
_ROUGH_DEFAULT_FEED = 200.0


def _radius_at(profile, z):
    """Part radius at axial position z (linear on tapers).

    At a shoulder z the MINIMUM of the adjacent runs is returned — the
    same tangency-safe convention as the Piece 0 verifier: a nose disk
    tangent to the shoulder plane is not misread as cutting into the
    fatter run below it.  Returns 0.0 outside the profile span.
    """
    pts = [(float(r), float(zz)) for r, zz in profile]
    if not pts:
        return 0.0
    if z < pts[0][1] - 1e-9 or z > pts[-1][1] + 1e-9:
        return 0.0
    cands = []
    for (r1, z1), (r2, z2) in zip(pts, pts[1:]):
        if abs(z2 - z1) < 1e-12:
            continue  # shoulder face: no radius at a single z
        zlo, zhi = min(z1, z2), max(z1, z2)
        if zlo - 1e-9 <= z <= zhi + 1e-9:
            t = (z - z1) / (z2 - z1)
            cands.append(r1 + t * (r2 - r1))
    if not cands:
        return 0.0
    return min(cands)


def _radius_max_at(profile, z):
    """Largest profile radius meeting axial position z.

    The counterpart of _radius_at for containment questions: at a
    shoulder z the stock radius that matters is the LARGEST adjacent
    run — the part point (25, 20) on a shoulder plane is contained in
    a cast stock that is r25 just below z=20 and r22 just above it,
    even though _radius_at (min convention) would report 22 there.
    """
    pts = [(float(r), float(zz)) for r, zz in profile]
    if not pts:
        return 0.0
    if z < pts[0][1] - 1e-9 or z > pts[-1][1] + 1e-9:
        return 0.0
    cands = []
    for (r1, z1), (r2, z2) in zip(pts, pts[1:]):
        if abs(z2 - z1) < 1e-12:
            continue
        zlo, zhi = min(z1, z2), max(z1, z2)
        if zlo - 1e-9 <= z <= zhi + 1e-9:
            t = (z - z1) / (z2 - z1)
            cands.append(r1 + t * (r2 - r1))
    if not cands:
        return 0.0
    return max(cands)


def _profile_runs(profile):
    """Axial runs of the profile: [(r_lo, r_hi, z_lo, z_hi), ...].

    One run per profile segment with axial extent (cylinder or taper);
    shoulder faces (dz == 0) are boundaries, not runs.  Runs are
    ordered by increasing z.
    """
    pts = [(float(r), float(z)) for r, z in profile]
    runs = []
    for (r1, z1), (r2, z2) in zip(pts, pts[1:]):
        if abs(z2 - z1) < 1e-9:
            continue
        if z2 > z1:
            runs.append((r1, r2, z1, z2))
        else:
            runs.append((r2, r1, z2, z1))
    return runs


def _stock_radius_at(stock, z):
    """Stock radius at axial position z.

    ``stock`` is {"radius": R, ...} for a bar (constant) or
    {"profile": [(r, z), ...], ...} for a cast profile (interpolated
    with the same min-at-shoulder convention as _radius_at).
    Returns None outside the stock's axial span.
    """
    if "profile" in stock:
        if z < stock["z_from"] - 1e-9 or z > stock["z_to"] + 1e-9:
            return None
        return _radius_at(stock["profile"], z)
    if z < stock["z_from"] - 1e-9 or z > stock["z_to"] + 1e-9:
        return None
    return float(stock["radius"])


def _stock_radius_max(stock, z_lo, z_hi):
    """Maximum stock radius over [z_lo, z_hi].

    Samples the run ends plus every stock-profile vertex inside the
    range (a piecewise-linear stock radius attains its max at a vertex
    or an end).
    """
    zs = [z_lo, z_hi]
    if "profile" in stock:
        zs.extend(
            z for _r, z in stock["profile"] if z_lo + 1e-9 < z < z_hi - 1e-9
        )
    vals = [_stock_radius_at(stock, z) for z in zs]
    vals = [v for v in vals if v is not None]
    if not vals:
        raise ValueError(
            "Turning roughing: stock does not cover axial range "
            "%.3f-%.3f mm" % (z_lo, z_hi)
        )
    return max(vals)


def plan_roughing_passes(profile, stock, depth_of_cut, nose_radius,
                         clearance=_ROUGH_CLEARANCE, finish_allowance=0.0):
    """Plan the roughing passes for one profile + stock.

    ``profile``: [(radius, z), ...] in lathe coordinates, z increasing.
    ``stock``: {"radius", "z_from", "z_to"} (bar) or {"profile",
    "z_from", "z_to"} (cast).  ``depth_of_cut`` and ``nose_radius``
    in mm (nose_radius >= 0).  ``finish_allowance`` (Piece 4) is the
    radial stock left for the finishing pass: stations stop at
    target + finish_allowance instead of at the target, so the finish
    pass has material to take off.  0 (the default) roughs to the
    profile, as in Piece 3.

    Returns (passes, blocked): ``passes`` is a list of dicts with
    cut_radius (finished surface radius), centre_radius (programmed
    nose-centre radius = cut + nose), z_start (feed start, in air
    beyond the stock end) and z_end (feed end, one nose radius past
    the run's shoulder); ``blocked`` lists the passes that were
    skipped because a fatter run sits above them (see module note).
    """
    profile = [(float(r), float(z)) for r, z in profile]
    doc = float(depth_of_cut)
    rn = float(nose_radius)
    fa = float(finish_allowance)
    if doc <= 0:
        raise ValueError("Turning roughing: depth of cut must be > 0")
    if rn < 0:
        raise ValueError("Turning roughing: nose radius must be >= 0")
    if fa < 0:
        raise ValueError("Turning roughing: finish allowance must be >= 0")
    if len(profile) < 3:
        raise ValueError("Turning roughing: profile has too few points")
    z_from = float(stock["z_from"])
    z_to = float(stock["z_to"])
    if z_to <= z_from:
        raise ValueError("Turning roughing: stock has no axial extent")
    # The stock must contain the part.  At a shoulder z the containment
    # radius is the LARGEST adjacent stock run (_radius_max_at): a part
    # point on the shoulder plane is contained if either neighbouring
    # run covers it.  (Using the min convention here would wrongly
    # reject a cast stock that steps down at a part shoulder.)
    for r, z in profile:
        if "profile" in stock:
            rs = _radius_max_at(stock["profile"], z)
        else:
            rs = _stock_radius_at(stock, z)
        if rs is None:
            raise ValueError(
                "Turning roughing: stock does not cover the part at "
                "z=%.3f mm" % z
            )
        if rs < r - 1e-6:
            raise ValueError(
                "Turning roughing: stock radius %.3f mm at z=%.3f mm is "
                "smaller than the part radius %.3f mm — the part cannot "
                "come from this stock" % (rs, z, r)
            )

    runs = _profile_runs(profile)
    # Feed start (Piece 6): just past the PART end, not the stock end.
    # With a long bar (a part-off setup) the stock extends past the
    # part; starting the feeds at the stock end would turn the bar
    # stub down to the pass radius over its whole overhang, instead
    # of the 2 mm clearance overtravel past the part face.  For the
    # stock == part cases in Pieces 3/4 this is the same value
    # (z_to == z_max), so their gates are unaffected.
    z_part_max = max(z for _r, z in profile)
    z_start = z_part_max + clearance
    passes = []
    blocked = []
    for run_index, (r_lo, r_hi, zlo, zhi) in enumerate(runs):
        target = max(r_lo, r_hi) + fa
        rs_max = _stock_radius_max(stock, zlo, zhi)
        if rs_max <= target + 1e-9:
            continue  # nothing to remove on this run (finish takes it)
        stations = []
        c = rs_max - doc
        while c > target + 1e-9:
            stations.append(c)
            c -= doc
        stations.append(target)
        for cut in stations:
            # Blocked if any run above this one is fatter than the cut
            # radius: the straight feed from beyond the stock end would
            # travel through that run's material.
            fat_above = any(
                max(o_rlo, o_rhi) > cut + 1e-9 and o_zlo >= zlo - 1e-9
                for (o_rlo, o_rhi, o_zlo, _o_zhi) in runs
                if (o_rlo, o_rhi, o_zlo, _o_zhi) != (r_lo, r_hi, zlo, zhi)
            )
            entry = {
                "cut_radius": cut,
                "centre_radius": cut + rn,
                "z_start": z_start,
                "z_end": zlo + rn,
                "z_lo": zlo,
                "z_hi": zhi,
                "run_index": run_index,
            }
            if fat_above:
                entry["reason"] = (
                    "a run above z=%.3f mm is fatter than the cut radius "
                    "%.3f mm" % (zlo, cut)
                )
                blocked.append(entry)
            else:
                passes.append(entry)
    # Drop redundant passes: a pass whose swept volume an earlier pass
    # already covers (earlier cut <= this cut, earlier end <= this end
    # — all passes share the same feed start in air beyond the stock
    # end).  Blocked passes never run, so they cover nothing.
    kept = []
    for p in passes:
        redundant = any(
            q["cut_radius"] <= p["cut_radius"] + 1e-9
            and q["z_end"] <= p["z_end"] + 1e-9
            for q in kept
        )
        if not redundant:
            kept.append(p)
    return kept, blocked


def roughing_commands(passes, stock, feed_mm_min,
                      clearance=_ROUGH_CLEARANCE):
    """Render planned passes as a Path.Command list (G0/G1, X diameter).

    Program shape (per pass): rapid in air beyond the free end, rapid
    to the pass diameter, feed to one nose radius past the shoulder,
    radial rapid retract.  The program opens and closes with a park
    move in air past the stock end.  Returns [] when there is nothing
    to rough (stock already at profile).
    """
    if not passes:
        return []
    if "profile" in stock:
        r_max = max(r for r, _z in stock["profile"])
    else:
        r_max = float(stock["radius"])
    rapid_r = r_max + clearance
    z_park = float(stock["z_to"]) + _ROUGH_PARK_Z
    feed = float(feed_mm_min)
    commands = [Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park})]
    for p in passes:
        x_diam = 2.0 * p["centre_radius"]
        commands.append(
            Path.Command("G0", {"X": 2.0 * rapid_r, "Z": p["z_start"]})
        )
        commands.append(Path.Command("G0", {"X": x_diam, "Z": p["z_start"]}))
        commands.append(
            Path.Command(
                "G1", {"X": x_diam, "Z": p["z_end"], "F": feed}
            )
        )
        commands.append(
            Path.Command("G0", {"X": 2.0 * rapid_r, "Z": p["z_end"]})
        )
    commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park}))
    return commands


# ---------------------------------------------------------------------------
# Finishing kernel (Piece 4) — one profile pass with TNRC.
#
# The tool nose centre follows the part profile offset outward by the
# nose radius, on the stock side of every segment.  The cutting
# direction is free end -> chuck end (decreasing z); traversed that
# way the outer boundary of a revolved solid has the material on its
# right, so the offset is rn to the LEFT of the direction of travel
# (the left normal of each segment).  Consecutive offset segments are
# joined at their line intersection — the sharp corner of the offset
# profile.  The path starts where the first offset segment meets the
# line tangent to the free-end face (z = z_max + rn, the tool
# approaching from the void) and ends where the last offset segment
# meets the line tangent to the chuck-end face (z = z_min + rn, the
# tool stopping tangent to the held end).
#
# Two guards run before any command is emitted (an undercut anywhere
# is a fail, not a tolerance item — plan §9 risk 3):
#   (1) the centre path must run free end -> chuck end (z
#       non-increasing) — a z increase means an offset join doubled
#       back, i.e. a feature narrower than the nose;
#   (2) every centre point must stay >= rn from the WHOLE profile
#       (the disk never overlaps the part), checked as the minimum
#       point-to-segment distance over every profile segment.
# A groove the nose cannot finish is bridged along the outer envelope
# (Piece 6's job) and reported in ``skipped`` — never silently cut,
# never silently skipped (LibLathe's silent groove skip, Piece 0.5
# §1.7, is the failure mode this avoids).
# ---------------------------------------------------------------------------

def _outer_chain(profile):
    """Outer boundary chain in cutting order (free end -> chuck end).

    The extracted profile runs chuck end -> free end along the outer
    boundary with axis points at both ends; drop the axis points and
    reverse.  The two end faces are excluded: facing owns the free
    end, the chuck end is held.
    """
    pts = [(float(r), float(z)) for r, z in profile]
    while len(pts) > 2 and abs(pts[0][0]) < 1e-9:
        pts.pop(0)
    while len(pts) > 2 and abs(pts[-1][0]) < 1e-9:
        pts.pop()
    pts.reverse()
    return pts


def _bridge_grooves(chain):
    """Bridge re-entrant grooves in the cutting-order chain.

    A groove is a maximal run entered by a radial-in segment (a
    shoulder face stepping toward the axis) that later exits by a
    radial-out segment returning to at least the entry radius.  The
    run between entry and exit is replaced by the straight envelope
    segment entry -> exit, and the groove is reported in ``skipped``
    (z range, floor radius).  A dip that never returns to its entry
    radius is a step-down toward the chuck, not a groove: it is left
    for the offset machinery, which handles it.  Returns
    (bridged_chain, skipped).
    """
    bridged = [chain[0]]
    skipped = []
    i = 0
    n = len(chain)
    while i < n - 1:
        a, b = chain[i], chain[i + 1]
        if abs(b[1] - a[1]) < 1e-9 and b[0] < a[0] - 1e-9:
            # Radial-in entry: look for a radial-out exit back to
            # at least the entry radius.
            j = None
            for k in range(i + 2, n):
                prev, cur = chain[k - 1], chain[k]
                if (
                    abs(cur[1] - prev[1]) < 1e-9
                    and cur[0] > prev[0] + 1e-9
                    and cur[0] >= a[0] - 1e-9
                ):
                    j = k
                    break
            if j is not None:
                floor_r = min(p[0] for p in chain[i + 1:j])
                skipped.append(
                    {
                        "z_from": min(chain[i][1], chain[j][1]),
                        "z_to": max(chain[i][1], chain[j][1]),
                        "floor_radius": floor_r,
                        "entry_radius": a[0],
                    }
                )
                bridged.append(chain[j])
                i = j
                continue
        bridged.append(b)
        i += 1
    return bridged, skipped


def _line_intersection(p1, p2, p3, p4):
    """Intersection of the lines p1->p2 and p3->p4, or None if parallel."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    den = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(den) < 1e-12:
        return None
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / den
    return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))


def _point_segment_distance(p, a, b):
    """Distance from point p to segment a->b (all (r, z))."""
    px, py = p
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    if length2 < 1e-18:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def plan_finish_pass(profile, nose_radius):
    """Plan the finishing centre path for one profile.

    ``profile``: [(radius, z), ...] in lathe coordinates, z increasing.
    ``nose_radius`` in mm (nose_radius >= 0).  Returns
    (centre_path, skipped): centre_path is [(radius, z), ...] of nose
    centre positions in cutting order (free end -> chuck end), and
    skipped lists the grooves bridged along the envelope (each with
    z_from / z_to / floor_radius / entry_radius).

    Raises ValueError (loud, before any command is emitted) when the
    nose cannot finish the profile: a centre path that doubles back
    in z, or a centre point closer than the nose radius to the
    profile (the disk would undercut it).
    """
    rn = float(nose_radius)
    if rn < 0:
        raise ValueError("Turning finishing: nose radius must be >= 0")
    profile = [(float(r), float(z)) for r, z in profile]
    if len(profile) < 3:
        raise ValueError("Turning finishing: profile has too few points")
    chain = _outer_chain(profile)
    chain, skipped = _bridge_grooves(chain)
    if len(chain) < 2:
        raise ValueError("Turning finishing: outer profile has too few points")

    # Offset segments: each profile segment shifted by rn along its
    # left normal (the stock side, see the module note above).
    offs = []
    for a, b in zip(chain, chain[1:]):
        dr, dz = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dr, dz)
        if length < 1e-12:
            continue
        d = (dr / length, dz / length)
        nrm = (-d[1], d[0])
        offs.append(
            (
                (a[0] + rn * nrm[0], a[1] + rn * nrm[1]),
                (b[0] + rn * nrm[0], b[1] + rn * nrm[1]),
            )
        )
    if not offs:
        raise ValueError("Turning finishing: no offset segments")

    z_max = max(z for _r, z in profile)
    z_min = min(z for _r, z in profile)
    points = []
    # Start: first offset line meets the free-end face tangent
    # (z = z_max + rn).  Parallel (first segment radial at the free
    # end) means the offset line IS that tangent: use its start.
    start = _line_intersection(
        offs[0][0], offs[0][1], (0.0, z_max + rn), (1.0, z_max + rn)
    )
    points.append(start if start is not None else offs[0][0])
    # Interior joins: intersection of consecutive offset lines.
    # Collinear consecutive segments share one offset line: the
    # shared offset endpoint is the join.
    for i in range(len(offs) - 1):
        join = _line_intersection(
            offs[i][0], offs[i][1], offs[i + 1][0], offs[i + 1][1]
        )
        points.append(join if join is not None else offs[i][1])
    # End: last offset line meets the chuck-end face tangent
    # (z = z_min + rn).  Parallel means the last segment is radial
    # at the chuck end: use its end.
    end = _line_intersection(
        offs[-1][0], offs[-1][1], (0.0, z_min + rn), (1.0, z_min + rn)
    )
    points.append(end if end is not None else offs[-1][1])
    # Dedupe consecutive points.
    deduped = [points[0]]
    for p in points[1:]:
        if math.hypot(p[0] - deduped[-1][0], p[1] - deduped[-1][1]) > 1e-9:
            deduped.append(p)
    points = deduped

    # Guard 1: the centre path runs free end -> chuck end (z
    # non-increasing).  A z increase means an offset join doubled
    # back — a feature narrower than the nose.
    for (r0, z0), (r1, z1) in zip(points, points[1:]):
        if z1 > z0 + 1e-9:
            raise ValueError(
                "Turning finishing: centre path doubles back in z "
                "(%.3f -> %.3f mm) — a feature is narrower than the "
                "%.3f mm nose radius" % (z0, z1, rn)
            )
    # Guard 2: every centre point stays >= rn from the whole profile
    # (the disk never overlaps the part).  This is the TNRC
    # correctness guard: an undercut anywhere is caught here.
    segments = list(zip(profile, profile[1:]))
    for p in points:
        dmin = min(_point_segment_distance(p, a, b) for a, b in segments)
        if dmin < rn - 1e-6:
            raise ValueError(
                "Turning finishing: nose centre (%.3f, %.3f) is %.6f mm "
                "from the profile (nose radius %.3f mm) — the tool "
                "would undercut the profile" % (p[0], p[1], dmin, rn)
            )
    return points, skipped


def finishing_commands(centre_path, stock, feed_mm_min,
                       clearance=_ROUGH_CLEARANCE):
    """Render a planned finish pass as a Path.Command list (G0/G1, X diameter).

    Rapid in air beyond the stock end, rapid to the first centre
    radius, G1 approach feed onto the profile, then one G1 per
    centre-path leg (axial feeds and radial shoulder moves), radial
    rapid retract, park.  The programmed point is the nose centre
    throughout (finished surface at centre minus nose radius).
    Returns [] when there is no centre path.
    """
    if not centre_path:
        return []
    if "profile" in stock:
        r_max = max(r for r, _z in stock["profile"])
    else:
        r_max = float(stock["radius"])
    rapid_r = r_max + clearance
    z_park = float(stock["z_to"]) + _ROUGH_PARK_Z
    z_start = float(stock["z_to"]) + clearance
    feed = float(feed_mm_min)
    r0, z0 = centre_path[0]
    commands = [Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park})]
    commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_start}))
    commands.append(Path.Command("G0", {"X": 2.0 * r0, "Z": z_start}))
    commands.append(
        Path.Command("G1", {"X": 2.0 * r0, "Z": z0, "F": feed})
    )
    for r, z in centre_path[1:]:
        commands.append(Path.Command("G1", {"X": 2.0 * r, "Z": z, "F": feed}))
    r_last, z_last = centre_path[-1]
    commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_last}))
    commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park}))
    return commands


# ---------------------------------------------------------------------------
# Facing kernel (Piece 4) — radial step-downs at fixed Z.
#
# A special case of the Piece 3 kernel with the axes swapped: where
# roughing steps down in radius with axial feeds, facing steps down in
# Z with radial feeds.  Each station is a nose-centre z; the face
# plane it cuts is z_centre - rn (stock on the +Z side, the Piece 0
# verifier's facing convention).  Stations step down by 2*rn (one
# nose diameter — the disk's reach, so no layer is left between
# passes) from the stock end (first disk top flush with the stock
# end) to the final station exactly at face Z + rn (face plane
# exactly on the part's end face).  The radial feed runs to the axis
# (X 0 — the nose centre on the axis), so the face is swept to the
# centre.  Bar stock only: a cast stock has no flat end face to step
# down from.  When the bar end is already at the face (no overhang)
# there is nothing to face.
# ---------------------------------------------------------------------------

def plan_facing_passes(stock, z_face, nose_radius):
    """Plan the facing stations for one stock + face Z.

    ``stock``: {"radius", "z_from", "z_to"} (bar) or {"profile", ...}
    (cast).  ``z_face`` is the part's end-face Z (its max z).
    Returns (stations, note): stations is the list of nose-centre z
    values, highest first; note explains an empty list (no overhang,
    or cast stock).  Raises ValueError when the bar overhangs the
    face but the nose radius is 0 — a sharp tool cannot step a facing
    pass down, so this fails loudly instead of emitting one pass and
    leaving the slice above the face.
    """
    rn = float(nose_radius)
    if "profile" in stock:
        return [], "cast stock — facing needs bar stock"
    z_to = float(stock["z_to"])
    if z_to <= float(z_face) + 1e-9:
        return [], "no overhang — bar end is already at the face"
    if rn <= 0:
        raise ValueError(
            "Turning facing: nose radius must be > 0 to step a facing "
            "pass down (got %.3f mm)" % rn
        )
    stations = []
    zc = z_to - rn  # first disk top flush with the stock end
    z_final = float(z_face) + rn  # final face plane exactly on the face
    while zc > z_final + 1e-9:
        stations.append(zc)
        zc -= 2.0 * rn
    stations.append(z_final)
    deduped = []
    for s in stations:
        if not deduped or abs(s - deduped[-1]) > 1e-9:
            deduped.append(s)
    return deduped, ""


def facing_commands(stations, stock, feed_mm_min,
                    clearance=_ROUGH_CLEARANCE):
    """Render facing stations as a Path.Command list (G0/G1, X diameter).

    Per station: rapid in air to the station z at the rapid radius,
    G1 radial feed to the axis (X 0), rapid retract.  Opens/closes
    with a park move.  Returns [] when there is nothing to face.
    """
    if not stations:
        return []
    r_max = float(stock["radius"])
    rapid_r = r_max + clearance
    z_park = float(stock["z_to"]) + _ROUGH_PARK_Z
    feed = float(feed_mm_min)
    commands = [Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park})]
    for zc in stations:
        commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": zc}))
        commands.append(
            Path.Command("G1", {"X": 0.0, "Z": zc, "F": feed})
        )
        commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": zc}))
    commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park}))
    return commands


# ---------------------------------------------------------------------------
# Grooving kernel (Piece 6) — plunge + side walls with a grooving insert.
#
# A groove is a re-entrant dip in the profile (Piece 4's _bridge_grooves
# "skipped" entry: z_from / z_to / floor_radius / entry_radius).  The
# grooving insert is a rectangular blade of width W with a flat front
# face and nose radius rn at its two front corners.  Its programmed
# point is the CENTRE OF THE FRONT FACE — not the turning insert's
# nose centre: the flat front is at the programmed radius, so a plunge
# stops exactly at the floor radius and a wall pass runs exactly at
# it.  (The Piece 0 verifier models this with its rectangular-insert
# tool: a radial plunge removes [z_c - W/2, z_c + W/2] x [r_floor,
# r_entry], an axial wall pass removes [r_floor, R] over the swept
# z-interval expanded by W/2 at each end.  The nose-radius corner arcs
# are ignored by that model: the unremoved fillets are ~0.92 mm^3 per
# floor corner at rn 0.2, ~1.8 mm^3 for a groove — 0.09% of the
# Shaft-B groove volume, inside the D6 bar.)
#
# Plunge stations: n = ceil(groove width / W), evenly spaced so the
# first insert edge lands exactly on the groove's entry wall (z_from)
# and the last exactly on its exit wall (z_to).  Each plunge is a
# radial feed at fixed z_centre from entry radius + clearance down to
# the floor radius.  The side-wall / floor cleanup is one axial feed
# at the floor radius from z_to - W/2 to z_from + W/2 (toward the
# chuck), which dresses both walls and wipes the floor — including
# the ridges the corner arcs leave between adjacent plunges.  It is
# skipped when the groove is exactly one insert wide (the plunge
# already covers it edge to edge).
#
# Undercut rules — every one fails LOUDLY (ValueError), never a
# silently wrong groove:
#   (1) insert wider than the groove: the insert cannot enter without
#       cutting the walls;
#   (2) plunge below the floor radius: the plunge stops exactly at
#       the floor (asserted, not assumed);
#   (3) plunge rectangle outside the groove walls: the station
#       placement keeps every insert edge inside [z_from, z_to]
#       (asserted per plunge).
# ---------------------------------------------------------------------------

def plan_grooving_passes(grooves, insert_width, nose_radius,
                         clearance=_ROUGH_CLEARANCE):
    """Plan the grooving passes for the profile's grooves.

    ``grooves``: the _bridge_grooves "skipped" list (each with
    z_from / z_to / floor_radius / entry_radius).  ``insert_width``
    (W) and ``nose_radius`` (rn) come from the grooving insert.
    Returns (plunges, walls): plunges is a list of dicts with
    z_centre (insert centre), r_start (feed start, entry + clearance)
    and r_end (floor radius); walls is a list of dicts with r_front
    (floor radius) and z_from / z_to (the wall traverse, chuck-ward).
    """
    width = float(insert_width)
    rn = float(nose_radius)
    if width <= 0:
        raise ValueError(
            "Turning grooving: insert width must be > 0 (got %.3f mm)"
            % width
        )
    if rn < 0:
        raise ValueError(
            "Turning grooving: nose radius must be >= 0 (got %.3f mm)"
            % rn
        )
    plunges = []
    walls = []
    for groove in grooves:
        z_from = float(groove["z_from"])
        z_to = float(groove["z_to"])
        floor_r = float(groove["floor_radius"])
        entry_r = float(groove["entry_radius"])
        gwidth = z_to - z_from
        if gwidth <= 0:
            raise ValueError(
                "Turning grooving: groove at z %.3f-%.3f mm has no width"
                % (z_from, z_to)
            )
        if entry_r <= floor_r:
            raise ValueError(
                "Turning grooving: groove at z %.3f-%.3f mm has floor "
                "radius %.3f mm at or above its entry radius %.3f mm — "
                "not a groove" % (z_from, z_to, floor_r, entry_r)
            )
        if width > gwidth + 1e-9:
            raise ValueError(
                "Turning grooving: insert width %.3f mm is wider than "
                "the groove at z %.3f-%.3f mm (%.3f mm) — the insert "
                "cannot enter without cutting the groove walls"
                % (width, z_from, z_to, gwidth)
            )
        n = int(math.ceil(gwidth / width - 1e-9))
        if n == 1:
            centres = [(z_from + z_to) / 2.0]
        else:
            step = (gwidth - width) / (n - 1)
            centres = [z_from + width / 2.0 + i * step for i in range(n)]
        for zc in centres:
            # Undercut rule (3): the insert's edges stay inside the
            # groove walls.
            if zc - width / 2.0 < z_from - 1e-9:
                raise ValueError(
                    "Turning grooving: plunge at z %.3f mm would cut "
                    "past the groove wall at z %.3f mm"
                    % (zc, z_from)
                )
            if zc + width / 2.0 > z_to + 1e-9:
                raise ValueError(
                    "Turning grooving: plunge at z %.3f mm would cut "
                    "past the groove wall at z %.3f mm"
                    % (zc, z_to)
                )
            plunges.append(
                {
                    "z_centre": zc,
                    "r_start": entry_r + clearance,
                    "r_end": floor_r,
                    "groove_z_from": z_from,
                    "groove_z_to": z_to,
                }
            )
        # Side-wall / floor cleanup: one axial feed at the floor
        # radius, from the last plunge centre to the first (toward
        # the chuck).  Skipped when the groove is exactly one insert
        # wide — the plunge already covers it edge to edge.
        if z_to - width / 2.0 > z_from + width / 2.0 + 1e-9:
            walls.append(
                {
                    "r_front": floor_r,
                    "z_from": z_to - width / 2.0,
                    "z_to": z_from + width / 2.0,
                    "groove_z_from": z_from,
                    "groove_z_to": z_to,
                }
            )
    return plunges, walls


def grooving_commands(plunges, walls, stock, feed_mm_min,
                      clearance=_ROUGH_CLEARANCE):
    """Render grooving plunges + wall passes as Path.Commands (G0/G1).

    Per plunge: rapid in air at the rapid radius to the plunge z,
    radial rapid to the feed start, G1 plunge to the floor radius,
    radial rapid retract.  Each wall pass follows its groove's last
    plunge (the insert is already at the floor at the wall pass's
    start z): one G1 axial feed at the floor radius to the other
    wall, then a radial rapid retract.  Opens/closes with a park
    move.  The programmed point is the insert's front-face centre
    throughout (X in diameter mode).  Returns [] when there is
    nothing to groove.
    """
    if not plunges and not walls:
        return []
    if "profile" in stock:
        r_max = max(r for r, _z in stock["profile"])
    else:
        r_max = float(stock["radius"])
    rapid_r = r_max + clearance
    z_park = float(stock["z_to"]) + _ROUGH_PARK_Z
    feed = float(feed_mm_min)
    commands = [Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park})]
    # Wall passes are keyed by groove: a wall pass runs right after
    # its groove's plunges, while the insert is at the floor.
    walls_by_groove = {}
    for w in walls:
        key = (w["groove_z_from"], w["groove_z_to"])
        walls_by_groove.setdefault(key, []).append(w)
    done_walls = set()
    for p in plunges:
        zc = p["z_centre"]
        commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": zc}))
        commands.append(
            Path.Command("G0", {"X": 2.0 * p["r_start"], "Z": zc})
        )
        commands.append(
            Path.Command(
                "G1", {"X": 2.0 * p["r_end"], "Z": zc, "F": feed}
            )
        )
        commands.append(
            Path.Command("G0", {"X": 2.0 * rapid_r, "Z": zc})
        )
        key = (p["groove_z_from"], p["groove_z_to"])
        if key in walls_by_groove and key not in done_walls:
            # Only after the LAST plunge of this groove: the wall
            # pass starts at the last plunge's centre, which is the
            # last plunge emitted for the groove.  (Plunges for one
            # groove are consecutive and ordered chuck-ward last, so
            # the wall pass belongs after the final one.)
            last_centre = max(
                q["z_centre"] for q in plunges
                if (q["groove_z_from"], q["groove_z_to"]) == key
            )
            if abs(zc - last_centre) < 1e-9:
                for w in walls_by_groove[key]:
                    # Re-enter to the floor at the wall pass start z.
                    commands.append(
                        Path.Command("G0", {"X": 2.0 * rapid_r, "Z": w["z_from"]})
                    )
                    commands.append(
                        Path.Command(
                            "G0", {"X": 2.0 * w["r_front"], "Z": w["z_from"]}
                        )
                    )
                    commands.append(
                        Path.Command(
                            "G1",
                            {"X": 2.0 * w["r_front"], "Z": w["z_to"], "F": feed},
                        )
                    )
                    commands.append(
                        Path.Command(
                            "G0", {"X": 2.0 * rapid_r, "Z": w["z_to"]}
                        )
                    )
                done_walls.add(key)
    commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park}))
    return commands


# ---------------------------------------------------------------------------
# Part-off kernel (Piece 6) — one plunge to the centre at a Z position.
#
# The part is separated from the bar by a single radial plunge with
# the grooving/parting insert, from the stock surface to the axis
# (X 0).  The kerf sits in the BAR, beyond the part end face: the
# insert's inner edge is on the part-off Z, its centre at Z + W/2,
# so the part face itself is never cut.  The plunge stops exactly
# at the centre — short of it leaves the part attached (a fail the
# gate catches twice: the kerf volume is short, and the OCCT cut of
# the stock still yields one solid).  Rules (loud failures):
#   (1) the kerf must start at or beyond the part end face — cutting
#       inside the part span would slice the part, not separate it;
#   (2) the kerf must fit inside the bar — if there is no bar beyond
#       the part-off position there is nothing to part from.
# ---------------------------------------------------------------------------

def plan_partoff_passes(stock, part_off_z, part_z_max, insert_width,
                        nose_radius, clearance=_ROUGH_CLEARANCE):
    """Plan the part-off plunge for one stock + part-off Z.

    Returns (pass_dict, note): pass_dict has z_centre (insert centre),
    z_kerf_from / z_kerf_to (the kerf in the bar), r_start (feed
    start, stock surface + clearance) and r_end (0.0 — the axis).
    """
    width = float(insert_width)
    rn = float(nose_radius)
    if width <= 0:
        raise ValueError(
            "Turning part-off: insert width must be > 0 (got %.3f mm)"
            % width
        )
    if rn < 0:
        raise ValueError(
            "Turning part-off: nose radius must be >= 0 (got %.3f mm)"
            % rn
        )
    z_off = float(part_off_z)
    z_to = float(stock["z_to"])
    z_from = float(stock["z_from"])
    if z_off < float(part_z_max) - 1e-9:
        raise ValueError(
            "Turning part-off: part-off Z %.3f mm is inside the part "
            "(part ends at z %.3f mm) — the kerf would slice the part, "
            "not separate it" % (z_off, part_z_max)
        )
    if z_off < z_from - 1e-9:
        raise ValueError(
            "Turning part-off: part-off Z %.3f mm is before the stock "
            "start (z %.3f mm)" % (z_off, z_from)
        )
    if z_off + width > z_to + 1e-9:
        raise ValueError(
            "Turning part-off: the kerf (z %.3f-%.3f mm) runs past the "
            "bar end (z %.3f mm) — there is no bar beyond the part to "
            "part from" % (z_off, z_off + width, z_to)
        )
    if "profile" in stock:
        r_stock = _stock_radius_at(stock, z_off + width / 2.0)
        if r_stock is None:
            raise ValueError(
                "Turning part-off: stock does not cover z %.3f mm"
                % (z_off + width / 2.0)
            )
    else:
        r_stock = float(stock["radius"])
    return (
        {
            "z_centre": z_off + width / 2.0,
            "z_kerf_from": z_off,
            "z_kerf_to": z_off + width,
            "r_start": r_stock + clearance,
            "r_end": 0.0,
        },
        "",
    )


def partoff_commands(pass_dict, stock, feed_mm_min,
                     clearance=_ROUGH_CLEARANCE):
    """Render the part-off plunge as Path.Commands (G0/G1, X diameter).

    Rapid in air at the rapid radius to the plunge z, radial rapid
    to the feed start, G1 plunge to the axis (X 0), radial rapid
    retract, park.  Returns [] when there is no pass.
    """
    if not pass_dict:
        return []
    if "profile" in stock:
        r_max = max(r for r, _z in stock["profile"])
    else:
        r_max = float(stock["radius"])
    rapid_r = r_max + clearance
    z_park = float(stock["z_to"]) + _ROUGH_PARK_Z
    zc = pass_dict["z_centre"]
    feed = float(feed_mm_min)
    return [
        Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park}),
        Path.Command("G0", {"X": 2.0 * rapid_r, "Z": zc}),
        Path.Command("G0", {"X": 2.0 * pass_dict["r_start"], "Z": zc}),
        Path.Command(
            "G1", {"X": 0.0, "Z": zc, "F": feed}
        ),
        Path.Command("G0", {"X": 2.0 * rapid_r, "Z": zc}),
        Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park}),
    ]


# ---------------------------------------------------------------------------
# Threading kernel (Piece 7) — external thread, thread-milled with a
# V-bit on the rotary axis (Makera: no G33/G76, no spindle sync).
#
# DESIGN (see CAM-Turning-Piece7-Results.md §1 for the evidence):
# a thread mill cannot cut this thread — its V teeth lie in planes
# containing the (vertical) tool axis, while the thread's V must lie
# in a plane containing the (horizontal) workpiece axis, and the two
# axes are perpendicular on the Makera, so a thread mill's V is
# rotated 90 degrees from the thread's V.  A conical V-bit is a
# solid of revolution whose cross-section in ANY plane through its
# axis is the V — including the thread's axial (X-Z) plane — so it
# cuts the true V groove.  The 60 degree V-bit is the shipped Makera
# bit (toolbit://60degree_Vbit, CuttingEdgeAngle 60, TipDiameter
# 0.1 mm); its flanks sit at 30 degrees from radial, exactly the
# ISO metric flank angle, so its groove fits INSIDE the analytic
# groove everywhere (corpus triangle flanks 39.13 degrees, ISO
# flanks 30 degrees) and never gouges — it leaves material, a
# uniform +0.415 mm of ridge width against the ISO form, which the
# gate measures.  A flat endmill cannot cut this thread at all: its
# rectangular groove is wider than the analytic V groove near the
# root at every diameter, so it gouges the ridge flanks.
#
# Each depth stage is ONE helical pass: the V-bit tip follows the
# thread helix (2.5 mm of axial travel per 360 degrees of A) from
# z_from to z_to — 40 mm / 2.5 mm = 16 turns per stage (the
# corpus's "16 passes per depth stage").  The tip radius steps
# down by ThreadDepthOfCut per stage (0.4 mm: tips 9.6, 9.2, 8.8,
# 8.465) and lands exactly on the minor radius on the last stage.
# Entry/exit are helical RAMPS, not radial plunges: the tip
# descends from above the bar surface to the stage tip over
# ThreadRampTurns turns (2 turns, 5 mm) at the thread start, and
# rises back over 2 turns at the end.  A radial plunge would cut a
# full-circumference notch at one angle only (a plunge with A fixed
# cuts a dent, not a groove) and would need the workpiece to spin
# a full turn at depth to clear it; the ramp is a proper helical
# motion, stays inside the analytic groove everywhere (it only ever
# removes material the full-depth groove also removes), and leaves
# the first/last turns shallow — a real thread runout, measured by
# the verifier as uncovered material, never a gouge.
#
# The programmed point is the V-bit TIP (a point — the 0.1 mm tip
# flat is modelled as a point; the 0.05 mm tip radius is noted in
# the results, not modelled).  The kernel is controller-agnostic
# lathe G0/G1 (X in diameter mode, Z axial); the Makera post
# translates the helical legs to X + A at the thread pitch (Piece 7
# post work) and refuses mixed turning+threading programs (one tool
# per program — a mixed program would need a mid-program tool
# change the post does not do).
#
# Threading is PARAMETRIC, not profile-derived: the threaded part
# solid is helical, so extract_turning_profile correctly REFUSES
# it (the revolved section reproduces the Rod-C solid only to
# 0.551% — Piece 7 probe) and threading-only mode builds the core
# profile from the thread properties instead (minor radius over the
# stock span).  The thread parameters are the op properties, and
# the gate — not the op — verifies them against the corpus part.
# ---------------------------------------------------------------------------

def plan_threading_passes(pitch, major_r, minor_r, z_from, z_to,
                          depth_of_cut, tool_angle_deg, ramp_turns,
                          stock_radius):
    """Plan the threading depth stages for one external thread.

    ``pitch`` (mm per turn), ``major_r`` / ``minor_r`` (crest / root
    radii), ``z_from`` / ``z_to`` (thread span, axial), ``depth_of_cut``
    (radial depth per stage), ``tool_angle_deg`` (V-bit included
    angle), ``ramp_turns`` (helical ramp-in/out length, in turns),
    ``stock_radius`` (bar radius at the thread — must equal the major
    radius: the thread is cut into a bar turned to the major
    diameter).  Returns (stages, note): stages is a list of dicts
    with tip_radius (V-bit tip radius for the stage), z_from / z_to
    (thread span), ramp_len (mm) and r_start (tip radius at the ramp
    start, above the bar surface).
    """
    pitch = float(pitch)
    major_r = float(major_r)
    minor_r = float(minor_r)
    z_from = float(z_from)
    z_to = float(z_to)
    doc = float(depth_of_cut)
    angle = float(tool_angle_deg)
    ramp_turns = int(ramp_turns)
    stock_r = float(stock_radius)
    if pitch <= 0:
        raise ValueError(
            "Turning threading: thread pitch must be > 0 (got %.3f mm)"
            % pitch
        )
    if major_r <= minor_r:
        raise ValueError(
            "Turning threading: major radius %.3f mm must be larger "
            "than the minor radius %.3f mm" % (major_r, minor_r)
        )
    depth = major_r - minor_r
    if doc <= 0:
        raise ValueError(
            "Turning threading: depth of cut must be > 0 (got %.3f mm)"
            % doc
        )
    if not 0.0 < angle < 180.0:
        raise ValueError(
            "Turning threading: V-bit angle must be between 0 and 180 "
            "degrees (got %.3f)" % angle
        )
    # The V groove's width at the major surface must be narrower
    # than the pitch, or adjacent turns destroy each other: the
    # groove would swallow the ridge between turns and no thread
    # would remain.  (60 deg bit on M20x2.5: 2 x 1.535 x tan(30) =
    # 1.773 mm < 2.5 mm — the ridge survives, 0.727 mm wide at the
    # crest.  A 90 deg bit gives 3.070 mm > 2.5 mm and is refused.)
    groove_width = 2.0 * depth * math.tan(math.radians(angle) / 2.0)
    if groove_width >= pitch - 1e-9:
        raise ValueError(
            "Turning threading: V-bit angle %.1f deg cuts a groove "
            "%.3f mm wide at the major surface, wider than the pitch "
            "%.3f mm — adjacent turns would destroy the ridge; use a "
            "narrower V-bit" % (angle, groove_width, pitch)
        )
    if z_to <= z_from:
        raise ValueError(
            "Turning threading: thread span z %.3f-%.3f mm has no "
            "length" % (z_from, z_to)
        )
    if ramp_turns < 1:
        raise ValueError(
            "Turning threading: ramp length must be at least 1 turn "
            "(got %d)" % ramp_turns
        )
    ramp_len = ramp_turns * pitch
    if 2.0 * ramp_len > (z_to - z_from) + 1e-9:
        raise ValueError(
            "Turning threading: ramp-in + ramp-out (%d turns = %.3f "
            "mm each) overlap on a %.3f mm thread — shorten the ramps"
            % (ramp_turns, ramp_len, z_to - z_from)
        )
    if abs(stock_r - major_r) > 0.01:
        raise ValueError(
            "Turning threading: bar radius %.3f mm is not the thread "
            "major radius %.3f mm — turn the bar to the major diameter "
            "first (roughing), then thread it" % (stock_r, major_r)
        )
    n_stages = int(math.ceil(depth / doc - 1e-9))
    stages = []
    for k in range(1, n_stages + 1):
        if k < n_stages:
            tip = major_r - k * doc
        else:
            tip = minor_r  # last stage lands exactly on the minor radius
        stages.append(
            {
                "tip_radius": tip,
                "z_from": z_from,
                "z_to": z_to,
                "ramp_len": ramp_len,
                "r_start": stock_r + _ROUGH_CLEARANCE,
            }
        )
    return stages, ""


def threading_commands(stages, stock, feed_mm_min,
                       clearance=_ROUGH_CLEARANCE):
    """Render threading stages as Path.Commands (G0/G1, X diameter).

    Per stage: rapid in air at the rapid radius to the thread start,
    G1 helical ramp-in (tip descends from above the surface to the
    stage tip over ramp_len), G1 helical pass at the stage tip to
    the ramp-out start, G1 helical ramp-out (tip rises back above
    the surface), radial rapid retract.  Opens/closes with a park
    move.  The programmed point is the V-bit TIP throughout (X in
    diameter mode).  Returns [] when there are no stages.
    """
    if not stages:
        return []
    if "profile" in stock:
        r_max = max(r for r, _z in stock["profile"])
    else:
        r_max = float(stock["radius"])
    rapid_r = r_max + clearance
    z_park = float(stock["z_to"]) + _ROUGH_PARK_Z
    feed = float(feed_mm_min)
    commands = [Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park})]
    for stage in stages:
        tip = float(stage["tip_radius"])
        z_from = float(stage["z_from"])
        z_to = float(stage["z_to"])
        ramp_len = float(stage["ramp_len"])
        r_start = float(stage["r_start"])
        commands.append(
            Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_from})
        )
        # Ramp-in: slanted G1 (radius and Z both change) — the Makera
        # post translates it as a helical descent at the thread pitch.
        commands.append(
            Path.Command(
                "G1",
                {"X": 2.0 * tip, "Z": z_from + ramp_len, "F": feed},
            )
        )
        # Helical pass at the stage tip.
        commands.append(
            Path.Command(
                "G1",
                {"X": 2.0 * tip, "Z": z_to - ramp_len, "F": feed},
            )
        )
        # Ramp-out: slanted G1 back above the surface.
        commands.append(
            Path.Command(
                "G1",
                {"X": 2.0 * r_start, "Z": z_to, "F": feed},
            )
        )
        commands.append(
            Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_to})
        )
    commands.append(Path.Command("G0", {"X": 2.0 * rapid_r, "Z": z_park}))
    return commands


def preview_plan_summary(profile, stock, tools, params):
    """Preview the planned passes for the CURRENT profile — cheap.

    Pure function: no document, no recompute, no property writes. The
    Piece 10 task panel calls it from the panel's current widget values
    so the pass plan can be shown before Apply; the op's own recompute
    (opExecute) remains the only path that emits Path.Commands. Preview
    runs the same plan_* functions opExecute runs, on the same cached
    profile — but it plans only (no command emission, no OCCT work
    beyond the groove bridge), so it is recompute-cheap by
    construction: a full recompute per mouse move (the Design456
    failure mode from item 3) is never needed, and the panel never
    calls this on valueChanged — only on the explicit Preview button.

    profile: [(radius, z), ...] in lathe coordinates, z increasing
      (the op's cached ProfileData, parsed — never re-extracted here).
    stock: the _resolve_stock dict (bar {"radius", "z_from", "z_to"}
      or cast {"profile", "z_from", "z_to"}).
    tools: {"turning": {"nose_radius": rn} | None,
            "grooving": {"width": w, "nose_radius": rn} | None,
            "threading": {"angle_deg": a} | None}
      — the resolved tool parameters, or None when that controller is
      not attached.  A missing tool is reported, never defaulted.
    params: plain values mirroring the op properties — depth_of_cut,
      finish_allowance, do_facing / do_roughing / do_finishing /
      do_grooving / do_partoff / do_threading, part_off_z (0 = part
      end face), thread_pitch / thread_major_diameter /
      thread_minor_diameter / thread_z_from / thread_z_to /
      thread_depth_of_cut / thread_ramp_turns.
    Returns a list of one line per section, in program order
    (facing, roughing, finishing, grooving, part-off, threading).
    A section that cannot be planned reports its error as text
    instead of raising, so one bad mode does not hide the others.
    """
    lines = []
    if not profile or len(profile) < 2:
        return ["No profile extracted yet - apply once to extract, then preview."]
    turning = (tools or {}).get("turning")
    grooving_tool = (tools or {}).get("grooving")
    threading_tool = (tools or {}).get("threading")
    p = params or {}
    doc = float(p.get("depth_of_cut", 2.0))
    allowance = float(p.get("finish_allowance", 0.0))
    z_max = max(z for _r, z in profile)

    def _fail(section, exc):
        lines.append("%s: cannot plan - %s" % (section, exc))

    # Facing.
    if not p.get("do_facing", True):
        lines.append("Facing: off")
    elif turning is None:
        lines.append("Facing: needs a turning tool - select a tool controller")
    else:
        try:
            stations, note = plan_facing_passes(
                stock, z_max, turning["nose_radius"]
            )
            if stations:
                lines.append(
                    "Facing: %d passes, face Z=%.3f mm, stations Z %.3f-%.3f mm"
                    % (len(stations), z_max, stations[0], stations[-1])
                )
            else:
                lines.append("Facing: skipped - %s" % note)
        except ValueError as exc:
            _fail("Facing", exc)

    # Roughing.
    if not p.get("do_roughing", True):
        lines.append("Roughing: off")
    elif turning is None:
        lines.append("Roughing: needs a turning tool - select a tool controller")
    elif doc <= 0:
        lines.append(
            "Roughing: cannot plan - DepthOfCut must be > 0 (got %.3f mm)" % doc
        )
    else:
        try:
            passes, blocked = plan_roughing_passes(
                profile, stock, doc, turning["nose_radius"],
                finish_allowance=allowance,
            )
            # cut_radius is the target PROFILE radius; the emitted X
            # is the nose centre, one nose radius outside it.
            deepest = min(q["cut_radius"] for q in passes) if passes else 0.0
            deepest_x = (
                2.0 * (deepest + turning["nose_radius"]) if passes else 0.0
            )
            lines.append(
                "Roughing: %d passes, depth of cut %.3f mm, deepest X %.3f mm%s"
                % (
                    len(passes),
                    doc,
                    deepest_x,
                    (", %d blocked" % len(blocked)) if blocked else "",
                )
            )
        except ValueError as exc:
            _fail("Roughing", exc)

    # Finishing.
    if not p.get("do_finishing", True):
        lines.append("Finishing: off")
    elif turning is None:
        lines.append("Finishing: needs a turning tool - select a tool controller")
    else:
        try:
            centre_path, skipped = plan_finish_pass(
                profile, turning["nose_radius"]
            )
            lines.append(
                "Finishing: %d moves%s"
                % (
                    len(centre_path),
                    (
                        ", %d %s bridged"
                        % (len(skipped), "groove" if len(skipped) == 1 else "grooves")
                    )
                    if skipped
                    else "",
                )
            )
        except ValueError as exc:
            _fail("Finishing", exc)

    # Grooving.
    _bridged, grooves = _bridge_grooves(_outer_chain(profile))
    if not grooves:
        lines.append("Grooving: no grooves in profile")
    elif not p.get("do_grooving", True):
        lines.append(
            "Grooving: off - %d %s left uncut"
            % (len(grooves), "groove" if len(grooves) == 1 else "grooves")
        )
    elif grooving_tool is None:
        lines.append(
            "Grooving: %d %s need a grooving insert - select a grooving "
            "tool controller" % (len(grooves), "groove" if len(grooves) == 1 else "grooves")
        )
    else:
        try:
            plunges, walls = plan_grooving_passes(
                grooves, grooving_tool["width"], grooving_tool["nose_radius"]
            )
            lines.append(
                "Grooving: %d %s, %d plunges + %d wall passes, insert "
                "width %.3f mm"
                % (
                    len(grooves),
                    "groove" if len(grooves) == 1 else "grooves",
                    len(plunges),
                    len(walls),
                    grooving_tool["width"],
                )
            )
        except ValueError as exc:
            _fail("Grooving", exc)

    # Part-off.
    if not p.get("do_partoff", False):
        lines.append("Part-off: off")
    elif grooving_tool is None:
        lines.append("Part-off: needs a grooving insert - select a grooving tool controller")
    else:
        z_off = float(p.get("part_off_z", 0.0))
        if z_off <= 0:
            z_off = z_max
        try:
            partoff, _note = plan_partoff_passes(
                stock, z_off, z_max,
                grooving_tool["width"], grooving_tool["nose_radius"],
            )
            lines.append(
                "Part-off: plunge to X 0.0 at Z %.3f mm, kerf %.3f-%.3f mm"
                % (z_off, partoff["z_kerf_from"], partoff["z_kerf_to"])
            )
        except ValueError as exc:
            _fail("Part-off", exc)

    # Threading.
    if not p.get("do_threading", False):
        lines.append("Threading: off")
    elif threading_tool is None:
        lines.append("Threading: needs a V-bit - select a threading tool controller")
    else:
        try:
            pitch = float(p.get("thread_pitch", 2.5))
            major_r = float(p.get("thread_major_diameter", 20.0)) / 2.0
            minor_r = float(p.get("thread_minor_diameter", 16.93)) / 2.0
            z_from = float(p.get("thread_z_from", 10.0))
            z_to = float(p.get("thread_z_to", 50.0))
            thread_doc = float(p.get("thread_depth_of_cut", 0.4))
            ramp_turns = int(p.get("thread_ramp_turns", 2))
            if "profile" in stock:
                stock_r = _stock_radius_max(stock, z_from, z_to)
            else:
                stock_r = float(stock["radius"])
            if z_from < float(stock["z_from"]) - 1e-9 or z_to > float(
                stock["z_to"]
            ) + 1e-9:
                raise ValueError(
                    "thread span z %.3f-%.3f mm lies outside the bar "
                    "(z %.3f-%.3f mm)"
                    % (z_from, z_to, float(stock["z_from"]), float(stock["z_to"]))
                )
            stages, _note = plan_threading_passes(
                pitch, major_r, minor_r, z_from, z_to, thread_doc,
                threading_tool["angle_deg"], ramp_turns, stock_r,
            )
            turns = (z_to - z_from) / pitch
            lines.append(
                "Threading: %d stages, pitch %.3f mm, %.0f turns per stage, "
                "V-bit %.1f deg, minor radius %.3f mm"
                % (len(stages), pitch, turns, threading_tool["angle_deg"], minor_r)
            )
        except ValueError as exc:
            _fail("Threading", exc)

    return lines



class ObjectTurning(PathOp.ObjectOp):
    """Proxy object for Turning operations (Piece 2: shell + profile)."""

    def opFeatures(self, obj):
        """Turning uses the diameters scaffolding plus base geometry.

        NOTE (Piece 3 decision — FeatureTool stays OFF, recorded
        explicitly, no fake Diameter): a turning toolbit has no
        Diameter property (verified Piece 2 exp2 and Piece 3
        exp_tool.py: a DCMT toolbit raises AttributeError on
        .Diameter), and ObjectOp.execute() calls
        float(tool.Diameter) for any op with FeatureTool — so
        including it would make every recompute raise.  There is no
        honest Diameter to give a lathe insert: the ISO inscribed
        circle (6.35 mm on a DCMT0702) is a real quantity, but it is
        NOT a rotary-tool diameter — execute() uses Diameter as the
        cutter radius (self.radius = Diameter/2, OpToolDiameter) and
        downstream code (rest machining, cycle time) would treat the
        insert as a 6.35 mm endmill.  Aliasing the inscribed circle,
        the nose diameter (2*rn) or the shank width to Diameter would
        all be silently wrong in exactly that way.  So the op keeps
        the bare ToolController link (added in initOperation) and
        opExecute resolves the tool from it directly: nose radius via
        TurningToolMixin.get_nose_radius() on the attached tool's
        Proxy (verified Piece 3 exp_tool2.py: getTool() returns the
        attached FeaturePython document object, and the accessor
        lives on its Proxy), feeds and spindle mode from the
        ToolController itself.  CycleTime still works — it reads
        obj.ToolController directly (Base.py getCycleTimeEstimate),
        not the FeatureTool path.  If upstream ever adds a real
        lathe Diameter concept, revisit — do not invent one here.
        """
        return (
            PathOp.FeatureDiameters
            | PathOp.FeatureBaseFaces
            | PathOp.FeatureBaseEdges
        )

    @classmethod
    def opPropertyEnumerations(cls, dataType="data"):
        enums = super().opPropertyEnumerations(dataType=dataType)
        enums.extend(
            [
                ("LatheAxis", ["Z", "X", "Y"]),
                ("StockType", ["Bar", "CastProfile"]),
            ]
        )
        return enums

    def initOperation(self, obj):
        """Create the turning-specific properties."""
        obj.addProperty(
            "App::PropertyEnumeration",
            "LatheAxis",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Lathe axis in the part coordinates (Z is the corpus axis)",
            ),
        )
        obj.addProperty(
            "App::PropertyEnumeration",
            "StockType",
            "Stock",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Bar: cylindrical bar stock (diameter + length). "
                "CastProfile: stock from a cast profile shape (Piece 3).",
            ),
        )
        obj.addProperty(
            "App::PropertyDistance",
            "StockDiameter",
            "Stock",
            QT_TRANSLATE_NOOP("App::Property", "Bar stock diameter"),
        )
        obj.addProperty(
            "App::PropertyDistance",
            "StockLength",
            "Stock",
            QT_TRANSLATE_NOOP("App::Property", "Bar stock length along the lathe axis"),
        )
        obj.addProperty(
            "App::PropertyDistance",
            "DepthOfCut",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Radial depth of cut per roughing pass (Piece 3)",
            ),
        )
        obj.DepthOfCut = 2.0
        obj.addProperty(
            "App::PropertyBool",
            "DoRoughing",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Emit the roughing step-down passes (Piece 3). Turn "
                "off for threading-only mode (Piece 7): roughing "
                "would turn the thread region down to the minor "
                "diameter before threading cut it.",
            ),
        )
        obj.DoRoughing = True
        obj.addProperty(
            "App::PropertyDistance",
            "FinishAllowance",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Radial stock left by roughing for the finishing pass "
                "(Piece 4; 0 = rough to the profile). Requires DoFinishing.",
            ),
        )
        obj.FinishAllowance = 0.0
        obj.addProperty(
            "App::PropertyBool",
            "DoFinishing",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Emit the finishing profile pass with tool-nose-radius "
                "compensation (Piece 4)",
            ),
        )
        obj.DoFinishing = True
        obj.addProperty(
            "App::PropertyBool",
            "DoFacing",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Emit the facing pass when the bar overhangs the part "
                "end (Piece 4)",
            ),
        )
        obj.DoFacing = True
        obj.addProperty(
            "App::PropertyBool",
            "DoGrooving",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Cut the profile's grooves with the grooving insert "
                "(Piece 6). Needs GroovingToolController when the "
                "profile has grooves; no grooves means no grooving "
                "moves.",
            ),
        )
        obj.DoGrooving = True
        obj.addProperty(
            "App::PropertyBool",
            "DoPartOff",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Part the finished part off the bar with the "
                "grooving/parting insert (Piece 6). Needs "
                "GroovingToolController and bar beyond the part-off "
                "position; off by default.",
            ),
        )
        obj.DoPartOff = False
        obj.addProperty(
            "App::PropertyDistance",
            "PartOffZ",
            "Turning",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Part-off face Z (the kerf sits in the bar beyond "
                "this face). 0 = the part end face (Piece 6).",
            ),
        )
        obj.PartOffZ = 0.0
        obj.addProperty(
            "App::PropertyBool",
            "DoThreading",
            "Threading",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Cut an external thread by thread-milling with a "
                "V-bit on the rotary axis (Piece 7). Needs "
                "ThreadingToolController with a V-bit; runs last, "
                "after part-off. Makera has no G33/G76 — the thread "
                "is a helix at the thread pitch, not a synchronised "
                "lathe pass.",
            ),
        )
        obj.DoThreading = False
        obj.addProperty(
            "App::PropertyDistance",
            "ThreadPitch",
            "Threading",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Thread pitch in mm per turn (M20x2.5: 2.5). One "
                "helical pass per depth stage covers "
                "(ThreadZTo - ThreadZFrom) / pitch turns.",
            ),
        )
        obj.ThreadPitch = 2.5
        obj.addProperty(
            "App::PropertyDistance",
            "ThreadMajorDiameter",
            "Threading",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Thread major (crest) diameter. The bar must already "
                "be turned to this diameter — threading cuts into a "
                "bar at the major diameter, it does not turn it down.",
            ),
        )
        obj.ThreadMajorDiameter = 20.0
        obj.addProperty(
            "App::PropertyDistance",
            "ThreadMinorDiameter",
            "Threading",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Thread minor (root) diameter. The last depth stage "
                "lands exactly on this diameter.",
            ),
        )
        obj.ThreadMinorDiameter = 16.93
        obj.addProperty(
            "App::PropertyDistance",
            "ThreadZFrom",
            "Threading",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Thread start (axial Z, chuck end z=0).",
            ),
        )
        obj.ThreadZFrom = 10.0
        obj.addProperty(
            "App::PropertyDistance",
            "ThreadZTo",
            "Threading",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Thread end (axial Z).",
            ),
        )
        obj.ThreadZTo = 50.0
        obj.addProperty(
            "App::PropertyDistance",
            "ThreadDepthOfCut",
            "Threading",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Radial depth per threading stage (V-bit tip step-down "
                "per helical pass).",
            ),
        )
        obj.ThreadDepthOfCut = 0.4
        obj.addProperty(
            "App::PropertyInteger",
            "ThreadRampTurns",
            "Threading",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Helical ramp-in/out length in turns at each end of "
                "the thread (the tip descends from above the bar "
                "surface to the stage tip over this many turns, and "
                "rises back at the end).",
            ),
        )
        obj.ThreadRampTurns = 2
        obj.addProperty(
            "App::PropertyLinkSub",
            "StockProfile",
            "Stock",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Cast stock profile source (only used when StockType is CastProfile)",
            ),
        )
        # ToolController link without FeatureTool — see opFeatures note.
        obj.addProperty(
            "App::PropertyLink",
            "ToolController",
            "Path",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Tool controller with the lathe tool (nose radius, spindle mode)",
            ),
        )
        obj.addProperty(
            "App::PropertyLink",
            "GroovingToolController",
            "Path",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Tool controller with the grooving/parting insert "
                "(insert width, nose radius). Needed when DoGrooving "
                "is on and the profile has grooves, or when DoPartOff "
                "is on (Piece 6).",
            ),
        )
        obj.addProperty(
            "App::PropertyLink",
            "ThreadingToolController",
            "Path",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Tool controller with the V-bit for threading "
                "(CuttingEdgeAngle, tip diameter). Needed when "
                "DoThreading is on (Piece 7).",
            ),
        )
        obj.addProperty(
            "App::PropertyString",
            "ProfileFingerprint",
            "Profile",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Geometric fingerprint of the profile source at record time "
                "(JSON). Recompute verifies the source still matches it.",
            ),
        )
        obj.addProperty(
            "App::PropertyString",
            "ProfileData",
            "Profile",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Extracted half-profile as JSON [[radius, z], ...] "
                "(lathe coordinates, r in mm, z along the lathe axis).",
            ),
        )
        obj.addProperty(
            "App::PropertyString",
            "ProfileStatus",
            "Profile",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "Profile extraction status: OK, NO_SOURCE, "
                "FINGERPRINT_MISMATCH, EXTRACTION_FAILED, NOT_EXTRACTED.",
            ),
        )
        obj.addProperty(
            "App::PropertyBool",
            "ReRecordFingerprint",
            "Profile",
            QT_TRANSLATE_NOOP(
                "App::Property",
                "On the next recompute, re-record the fingerprint instead "
                "of failing on a mismatch (use after an intentional part edit).",
            ),
        )
        obj.ProfileStatus = "NOT_EXTRACTED"
        obj.ReRecordFingerprint = False
        for prop in ("ProfileFingerprint", "ProfileData", "ProfileStatus"):
            obj.setEditorMode(prop, 1)  # read-only

    def opSetDefaultValues(self, obj, job):
        """Stock + diameter defaults, and default Base to the whole model.

        Defaulting Base matters beyond convenience: an op with an empty
        Base has no document-graph edge to the part, so editing the
        part would NOT touch the op and the fingerprint check would
        never run — the op would keep a stale profile silently.  With
        Base defaulted to all faces of the model objects the op depends
        on the part, edits touch it, and recompute re-verifies the
        fingerprint.
        """
        model = list(getattr(self, "model", None) or [])
        if model and not list(getattr(obj, "Base", []) or []):
            # NOTE: a whole-object entry cannot be stored here — the
            # LinkSubList property drops entries with an empty
            # subelement list on assignment (verified Piece 2, dbg2:
            # [(part, [])] reads back as []).  So the default is all
            # faces of each model object: real document-graph edges
            # (edits touch the op) and the fingerprint pins every face.
            entries = []
            for m in model:
                shape = getattr(m, "Shape", None)
                if shape is None or shape.isNull() or not shape.Faces:
                    continue
                entries.append(
                    (m, ["Face%d" % (i + 1) for i in range(len(shape.Faces))])
                )
            if entries:
                obj.Base = entries
        if not model:
            return
        try:
            mins = [float("inf")] * 3
            maxs = [float("-inf")] * 3
            for m in model:
                shape = getattr(m, "Shape", None)
                if shape is None or shape.isNull():
                    continue
                b = shape.BoundBox
                for i, (lo, hi) in enumerate(
                    ((b.XMin, b.XMax), (b.YMin, b.YMax), (b.ZMin, b.ZMax))
                ):
                    mins[i] = min(mins[i], lo)
                    maxs[i] = max(maxs[i], hi)
            if mins[0] == float("inf"):
                return
            (xmin, ymin, zmin), (xmax, ymax, zmax) = mins, maxs
        except Exception:
            return
        axis = str(getattr(obj, "LatheAxis", "Z"))
        if axis == "X":
            length = xmax - xmin
            diameter = 2.0 * max(abs(ymin), abs(ymax), abs(zmin), abs(zmax))
        elif axis == "Y":
            length = ymax - ymin
            diameter = 2.0 * max(abs(xmin), abs(xmax), abs(zmin), abs(zmax))
        else:
            length = zmax - zmin
            diameter = 2.0 * max(abs(xmin), abs(xmax), abs(ymin), abs(ymax))
        if diameter > 0:
            obj.StockDiameter = diameter
            obj.MaxDiameter = diameter
        if length > 0:
            obj.StockLength = length
        obj.MinDiameter = 0

    # -- profile source resolution + fingerprint -------------------------

    def sanitizeBase(self, obj):
        """Extend the base sanitizeBase to missing element names.

        Finding (Piece 2): Shape.getElement() raises IndexError (not
        Part.OCCError) for a subelement name that no longer exists
        (e.g. Face4 on a solid that now has 3 faces — the TNP case).
        The base implementation only catches Part.OCCError, so the
        IndexError propagates out of execute() before opExecute runs,
        leaving the op Invalid with a stale OK ProfileStatus.  Catch
        it here, clear Base per the base contract, and let opExecute
        report the failure with the right status.  (Fixing this in
        Path.Op.Base itself would touch every op — a later piece.)
        """
        try:
            return super().sanitizeBase(obj)
        except IndexError:
            Path.Log.error(
                "%s - stale base geometry detected (element name no "
                "longer exists) - clearing." % obj.Label
            )
            obj.Base = []
            return True

    def _resolve_source(self, obj):
        """Resolve the profile source to [(ref, kind, shape, owner)].

        Base entries are (object, [subelements]); an empty subelement
        list means the whole object.  An empty Base means the whole
        Job model.  ``shape`` is the referenced subelement (or the
        whole shape); ``owner`` is the owning solid shape the profile
        is sectioned from.  Raises ValueError if a referenced
        subelement no longer resolves — that is a loud failure, never
        a silent skip.
        """
        resolved = []
        base = list(getattr(obj, "Base", []) or [])
        if base:
            entries = base
        else:
            model = getattr(self, "model", None) or []
            entries = [(m, []) for m in model]
        for base_obj, subs in entries:
            if base_obj is None:
                continue
            shape = getattr(base_obj, "Shape", None)
            if shape is None or shape.isNull():
                raise ValueError(
                    "Turning profile source %r has no shape" % (base_obj.Name,)
                )
            if not subs:
                resolved.append((base_obj.Name, "Solid", shape, shape))
            else:
                for sub in subs:
                    try:
                        sub_shape = shape.getElement(sub)
                    except Exception as exc:
                        raise ValueError(
                            "Turning profile source %s.%s no longer "
                            "resolves (%r) — the part topology changed; "
                            "re-select the profile source" % (base_obj.Name, sub, exc)
                        )
                    if sub.startswith("Face"):
                        kind = "Face"
                    elif sub.startswith("Edge"):
                        kind = "Edge"
                    elif sub.startswith("Vertex"):
                        kind = "Vertex"
                    else:
                        kind = "Solid"
                    resolved.append(
                        ("%s.%s" % (base_obj.Name, sub), kind, sub_shape, shape)
                    )
        return resolved

    def _source_shape(self, resolved):
        """The single solid the profile is extracted from.

        Face/edge references contribute their owning solid; the
        fingerprint (not the extraction) is what pins the exact
        faces/edges, so a face that moves is still caught.
        """
        solids = []
        for _ref, _kind, _shape, owner in resolved:
            for solid in owner.Solids:
                if all(solid.distToShape(s)[0] > 1e-7 for s in solids):
                    solids.append(solid)
        if len(solids) != 1:
            raise ValueError(
                "Turning profile extraction: expected 1 solid, got %d"
                % len(solids)
            )
        return solids[0]

    def _resolve_stock(self, obj, profile):
        """Resolve the stock to the kernel's stock dict (bar or cast).

        Bar: radius from StockDiameter, axial span from the profile
        (extended to StockLength when the bar is longer than the
        part).  CastProfile: extract the profile of the linked stock
        solid with the same extractor as the part (so a non-revolved
        stock fails loudly the same way).  Raises ValueError when the
        stock cannot contain the part — never a silently short bar.
        """
        stock_type = str(getattr(obj, "StockType", "Bar"))
        z_min = min(z for _r, z in profile)
        z_max = max(z for _r, z in profile)
        if stock_type == "CastProfile":
            # StockProfile is a PropertyLinkSub: a single
            # (object, [subelements]) tuple, NOT a list of entries
            # (assigning a list raises "Expect input sequence of
            # size 2" — found by dbg_cast.py).
            raw = getattr(obj, "StockProfile", None)
            entries = []
            if raw is not None:
                if isinstance(raw, tuple) and len(raw) == 2:
                    link_obj, subs = raw
                    if link_obj is not None:
                        entries = [(link_obj, list(subs))]
                else:
                    entries = list(raw)
            if not entries:
                raise ValueError(
                    "Turning: StockType is CastProfile but no "
                    "StockProfile is linked"
                )
            solids = []
            for link_obj, subs in entries:
                if link_obj is None:
                    continue
                shape = getattr(link_obj, "Shape", None)
                if shape is None or shape.isNull():
                    raise ValueError(
                        "Turning: StockProfile %r has no shape"
                        % (link_obj.Name,)
                    )
                if subs:
                    owner = shape
                else:
                    owner = shape
                for solid in owner.Solids:
                    if all(
                        solid.distToShape(s)[0] > 1e-7 for s in solids
                    ):
                        solids.append(solid)
            if len(solids) != 1:
                raise ValueError(
                    "Turning: StockProfile must resolve to 1 solid, "
                    "got %d" % len(solids)
                )
            cast = extract_turning_profile(
                solids[0], axis=str(getattr(obj, "LatheAxis", "Z"))
            )
            cz_min = min(z for _r, z in cast)
            cz_max = max(z for _r, z in cast)
            if cz_min > z_min + 1e-9 or cz_max < z_max - 1e-9:
                raise ValueError(
                    "Turning: cast stock spans z %.3f-%.3f mm but the "
                    "part spans z %.3f-%.3f mm — the stock must cover "
                    "the part" % (cz_min, cz_max, z_min, z_max)
                )
            return {"profile": cast, "z_from": cz_min, "z_to": cz_max}
        # Bar stock.
        radius = float(obj.StockDiameter.Value) / 2.0
        length = float(obj.StockLength.Value)
        if radius <= 0:
            raise ValueError(
                "Turning: StockDiameter must be > 0 for bar stock"
            )
        if length > 0 and length < (z_max - z_min) - 1e-9:
            raise ValueError(
                "Turning: bar stock length %.3f mm is shorter than the "
                "part (%.3f mm)" % (length, z_max - z_min)
            )
        z_to = z_min + length if length > 0 else z_max
        r_max = max(r for r, _z in profile)
        if radius < r_max - 1e-9:
            raise ValueError(
                "Turning: bar stock radius %.3f mm is smaller than the "
                "part's largest radius %.3f mm" % (radius, r_max)
            )
        return {"radius": radius, "z_from": z_min, "z_to": z_to}

    def _resolve_tool(self, obj):
        """Resolve the lathe tool from the bare ToolController link.

        Returns None when no ToolController is attached (the op then
        extracts the profile but emits no toolpath — the same
        no-tool behaviour as the base class).  Raises ValueError when
        a controller is attached but its tool has no nose radius
        (e.g. a milling toolbit on a turning op): cutting with an
        unknown nose radius would be silently wrong, so this fails
        loudly instead.  The nose radius is read ONLY through
        TurningToolMixin.get_nose_radius() on the attached tool's
        Proxy (falling back to the tool document object's NoseRadius
        property, which the mixin itself reads) — never invented,
        never defaulted.
        """
        tc = getattr(obj, "ToolController", None)
        if tc is None or getattr(tc, "ToolNumber", 0) == 0:
            return None
        try:
            tool_doc = tc.Proxy.getTool(tc)
        except Exception as exc:
            raise ValueError(
                "Turning: cannot resolve the tool from ToolController "
                "%r (%r)" % (tc.Name, exc)
            )
        if tool_doc is None:
            raise ValueError(
                "Turning: ToolController %r has no tool attached"
                % (tc.Name,)
            )
        nose = None
        proxy = getattr(tool_doc, "Proxy", None)
        if proxy is not None and hasattr(proxy, "get_nose_radius"):
            nose = proxy.get_nose_radius()
        elif hasattr(tool_doc, "NoseRadius"):
            nose = tool_doc.NoseRadius
        if nose is None:
            raise ValueError(
                "Turning: tool %r has no nose radius — a turning op "
                "needs a lathe insert (TurningToolMixin."
                "get_nose_radius); a milling tool cannot be used here"
                % (tool_doc.Name,)
            )
        rn = float(nose.Value) if hasattr(nose, "Value") else float(nose)
        if rn < 0:
            raise ValueError(
                "Turning: tool %r has a negative nose radius %.3f mm"
                % (tool_doc.Name, rn)
            )
        feed = _ROUGH_DEFAULT_FEED
        try:
            hfeed = tc.HorizFeed.getValueAs("mm/min")
        except Exception:
            hfeed = 0.0
        if hfeed > 0:
            feed = hfeed
        return {"nose_radius": rn, "feed_mm_min": feed, "tool": tool_doc}

    def _resolve_grooving_tool(self, obj):
        """Resolve the grooving/parting insert from GroovingToolController.

        Returns None when no GroovingToolController is attached (the
        caller decides whether that is an error: grooving with grooves
        present, or part-off, need it — grooving with no grooves does
        not).  Raises ValueError when a controller is attached but
        its tool has no insert width (e.g. a turning insert used as
        a grooving tool) or no nose radius: cutting a groove with an
        unknown width would be silently wrong, so this fails loudly
        instead.  The width is read ONLY through
        ToolBitGroovingInsert.get_width() on the attached tool's Proxy
        (falling back to the tool document object's Width property,
        which the model reads) — never invented, never defaulted.
        """
        tc = getattr(obj, "GroovingToolController", None)
        if tc is None or getattr(tc, "ToolNumber", 0) == 0:
            return None
        try:
            tool_doc = tc.Proxy.getTool(tc)
        except Exception as exc:
            raise ValueError(
                "Turning: cannot resolve the grooving tool from "
                "GroovingToolController %r (%r)" % (tc.Name, exc)
            )
        if tool_doc is None:
            raise ValueError(
                "Turning: GroovingToolController %r has no tool attached"
                % (tc.Name,)
            )
        width = None
        proxy = getattr(tool_doc, "Proxy", None)
        if proxy is not None and hasattr(proxy, "get_width"):
            width = proxy.get_width()
        elif hasattr(tool_doc, "Width"):
            width = tool_doc.Width
        if width is None:
            raise ValueError(
                "Turning: tool %r has no insert width — a grooving / "
                "part-off op needs a grooving insert "
                "(ToolBitGroovingInsert.get_width); a turning insert "
                "cannot be used here" % (tool_doc.Name,)
            )
        w = float(width.Value) if hasattr(width, "Value") else float(width)
        if w <= 0:
            raise ValueError(
                "Turning: tool %r has an insert width of %.3f mm"
                % (tool_doc.Name, w)
            )
        nose = None
        if proxy is not None and hasattr(proxy, "get_nose_radius"):
            nose = proxy.get_nose_radius()
        elif hasattr(tool_doc, "NoseRadius"):
            nose = tool_doc.NoseRadius
        if nose is None:
            raise ValueError(
                "Turning: grooving tool %r has no nose radius"
                % (tool_doc.Name,)
            )
        rn = float(nose.Value) if hasattr(nose, "Value") else float(nose)
        if rn < 0:
            raise ValueError(
                "Turning: grooving tool %r has a negative nose radius "
                "%.3f mm" % (tool_doc.Name, rn)
            )
        feed = _ROUGH_DEFAULT_FEED
        try:
            hfeed = tc.HorizFeed.getValueAs("mm/min")
        except Exception:
            hfeed = 0.0
        if hfeed > 0:
            feed = hfeed
        return {"width": w, "nose_radius": rn, "feed_mm_min": feed,
                "tool": tool_doc}

    def _resolve_threading_tool(self, obj):
        """Resolve the threading V-bit from ThreadingToolController.

        Returns None when no ThreadingToolController is attached (the
        caller decides whether that is an error: threading needs it).
        Raises ValueError when a controller is attached but its tool
        has no cutting-edge angle (e.g. a turning insert or an
        endmill used as a threading tool) or its tip is too blunt:
        threading with an unknown V angle would be silently wrong,
        so this fails loudly instead.  The angle is read ONLY from
        the attached V-bit tool (CuttingEdgeAngle property, or a
        get_cutting_edge_angle() Proxy method when one exists) —
        never invented, never defaulted.  The tip must be near-sharp
        (TipDiameter <= 0.2 mm): the tip flat is the groove's root
        flat, and a blunt tip overcuts the root the model assumes is
        a point.
        """
        tc = getattr(obj, "ThreadingToolController", None)
        if tc is None or getattr(tc, "ToolNumber", 0) == 0:
            return None
        try:
            tool_doc = tc.Proxy.getTool(tc)
        except Exception as exc:
            raise ValueError(
                "Turning: cannot resolve the threading tool from "
                "ThreadingToolController %r (%r)" % (tc.Name, exc)
            )
        if tool_doc is None:
            raise ValueError(
                "Turning: ThreadingToolController %r has no tool "
                "attached" % (tc.Name,)
            )
        angle = None
        proxy = getattr(tool_doc, "Proxy", None)
        if proxy is not None and hasattr(
            proxy, "get_cutting_edge_angle"
        ):
            angle = proxy.get_cutting_edge_angle()
        elif hasattr(tool_doc, "CuttingEdgeAngle"):
            angle = tool_doc.CuttingEdgeAngle
        if angle is None:
            raise ValueError(
                "Turning: tool %r has no cutting-edge angle — a "
                "threading op needs a V-bit (CuttingEdgeAngle); a "
                "turning insert or an endmill cannot be used here"
                % (tool_doc.Name,)
            )
        ang = float(angle.Value) if hasattr(angle, "Value") else float(angle)
        if not 0.0 < ang < 180.0:
            raise ValueError(
                "Turning: tool %r has a cutting-edge angle of %.3f "
                "degrees" % (tool_doc.Name, ang)
            )
        tip_d = 0.0
        if hasattr(tool_doc, "TipDiameter"):
            tip_raw = tool_doc.TipDiameter
            tip_d = (
                float(tip_raw.Value)
                if hasattr(tip_raw, "Value")
                else float(tip_raw)
            )
        if tip_d > 0.2:
            raise ValueError(
                "Turning: tool %r has a tip diameter of %.3f mm — the "
                "V-bit tip must be near-sharp (<= 0.2 mm) for "
                "threading, or the groove root is overcut"
                % (tool_doc.Name, tip_d)
            )
        feed = _ROUGH_DEFAULT_FEED
        try:
            hfeed = tc.HorizFeed.getValueAs("mm/min")
        except Exception:
            hfeed = 0.0
        if hfeed > 0:
            feed = hfeed
        return {"angle_deg": ang, "tip_diameter": tip_d,
                "feed_mm_min": feed, "tool": tool_doc}

    def opExecute(self, obj):
        """Extract the profile, verify the fingerprint, wire diameters.

        Piece 6: then generate facing + roughing + finishing +
        grooving + part-off from the profile + stock + tools (see
        plan_facing_passes, plan_roughing_passes, plan_finish_pass,
        plan_grooving_passes, plan_partoff_passes), in that order.
        Piece 7 adds threading last (plan_threading_passes).  With
        no ToolController attached the profile is still extracted
        and the op recomputes cleanly, but no cutting moves are
        emitted (same no-tool behaviour as the base class); with a
        controller whose tool has no nose radius, recompute fails
        loudly.  Grooving needs a GroovingToolController when the
        profile has grooves; part-off needs one whenever it is on;
        threading needs a ThreadingToolController with a V-bit.
        Threading-only mode (DoThreading on, every other mode off)
        does NOT extract the profile: a threaded part solid is
        helical, and extraction correctly refuses it, so the core
        profile is built from the thread properties instead — and
        no turning tool is needed, so the no-tool early return does
        not apply either.
        """
        try:
            resolved = self._resolve_source(obj)
        except ValueError as exc:
            # Set the failure state BEFORE raising: a raise out of
            # execute() leaves the object Invalid, but the status
            # properties would otherwise keep their stale OK values.
            obj.ProfileStatus = "EXTRACTION_FAILED"
            obj.ProfileData = ""
            Path.Log.error(str(exc))
            raise
        if not resolved:
            obj.ProfileStatus = "NO_SOURCE"
            obj.ProfileData = ""
            Path.Log.error(
                translate(
                    "CAM",
                    "Turning: no profile source — add the part to the Job "
                    "model or select base geometry.",
                )
            )
            return

        fingerprint = [
            _fingerprint_entry(ref, kind, shape) for ref, kind, shape, _o in resolved
        ]
        stored_raw = getattr(obj, "ProfileFingerprint", "") or ""
        if stored_raw:
            try:
                stored = json.loads(stored_raw)
            except Exception:
                stored = None
        else:
            stored = None
        if stored is None:
            obj.ProfileFingerprint = json.dumps(fingerprint)
        elif getattr(obj, "ReRecordFingerprint", False):
            obj.ProfileFingerprint = json.dumps(fingerprint)
            obj.ReRecordFingerprint = False
            Path.Log.info("Turning: fingerprint re-recorded after intentional edit")
        elif not _fingerprints_match(stored, fingerprint):
            obj.ProfileStatus = "FINGERPRINT_MISMATCH"
            obj.ProfileData = ""
            msg = (
                "Turning: profile source geometry changed since the "
                "fingerprint was recorded (stored %s, now %s). The op "
                "refuses to cut a possibly-wrong profile — set "
                "ReRecordFingerprint and recompute if the edit was "
                "intentional."
                % (json.dumps(stored), json.dumps(fingerprint))
            )
            Path.Log.error(msg)
            raise ValueError(msg)

        # Mode flags, read once up front: the threading-only branch
        # below and the tool-resolution branch both depend on them.
        do_roughing = bool(getattr(obj, "DoRoughing", True))
        do_finishing = bool(getattr(obj, "DoFinishing", True))
        do_facing = bool(getattr(obj, "DoFacing", True))
        do_grooving = bool(getattr(obj, "DoGrooving", True))
        do_partoff = bool(getattr(obj, "DoPartOff", False))
        do_threading = bool(getattr(obj, "DoThreading", False))
        threading_only = do_threading and not (
            do_roughing or do_facing or do_finishing or do_grooving
            or do_partoff
        )

        if threading_only:
            # Piece 7: the threaded part solid is helical, so profile
            # extraction correctly refuses it (the revolved section
            # reproduces Rod-C only to 0.551% — the extraction guard
            # doing its job).  Threading is parametric: the core
            # profile comes from the thread properties, not from
            # sectioning the solid.  The core is the minor-diameter
            # cylinder over the STOCK span (the unthreaded ends are
            # at the major diameter, but the core profile is the
            # minor cylinder the thread is cut into — it matches the
            # corpus expected.json profile).  The fingerprint above
            # still guards the source, and _resolve_stock below
            # still validates the bar against this profile.
            minor_prop = getattr(obj, "ThreadMinorDiameter", None)
            major_prop = getattr(obj, "ThreadMajorDiameter", None)
            zto_prop = getattr(obj, "ThreadZTo", None)
            stock_len_prop = getattr(obj, "StockLength", None)
            minor_r = (
                float(minor_prop.Value) / 2.0 if minor_prop is not None
                else 0.0
            )
            major_r = (
                float(major_prop.Value) / 2.0 if major_prop is not None
                else 0.0
            )
            z_to = float(zto_prop.Value) if zto_prop is not None else 0.0
            stock_len = (
                float(stock_len_prop.Value)
                if stock_len_prop is not None else 0.0
            )
            z_end = stock_len if stock_len > 0 else z_to
            if minor_r <= 0 or major_r <= minor_r or z_end <= 0:
                raise ValueError(
                    "Turning: threading-only mode needs the thread "
                    "properties set (ThreadMajorDiameter %.3f mm, "
                    "ThreadMinorDiameter %.3f mm, ThreadZTo %.3f mm)"
                    % (2.0 * major_r, 2.0 * minor_r, z_to)
                )
            profile = [(minor_r, 0.0), (minor_r, z_end)]
            obj.ProfileData = json.dumps(profile)
            obj.MinDiameter = 2.0 * minor_r
            obj.MaxDiameter = 2.0 * major_r
            obj.ProfileStatus = "OK"
            self.commandlist.append(
                Path.Command(
                    "(Turning: threading-only, core profile from "
                    "thread properties, diameters %.3f-%.3f mm)"
                    % (obj.MinDiameter.Value, obj.MaxDiameter.Value)
                )
            )
        else:
            try:
                shape = self._source_shape(resolved)
                profile = extract_turning_profile(shape, axis=str(obj.LatheAxis))
            except ValueError as exc:
                obj.ProfileStatus = "EXTRACTION_FAILED"
                obj.ProfileData = ""
                Path.Log.error(str(exc))
                raise

            obj.ProfileData = json.dumps(profile)
            radii = [r for r, _z in profile if r > 1e-9]
            if radii:
                obj.MinDiameter = 2.0 * min(radii)
                obj.MaxDiameter = 2.0 * max(radii)
            obj.ProfileStatus = "OK"
            self.commandlist.append(
                Path.Command(
                    "(Turning: profile extracted, %d points, diameters %.3f-%.3f mm)"
                    % (len(profile), obj.MinDiameter.Value, obj.MaxDiameter.Value)
                )
            )

        # --- Piece 4: facing + roughing + finishing ---
        # Program order is facing, roughing, finishing (face first,
        # as on a real lathe — the facing pass establishes the end
        # face the other passes reference).
        try:
            stock = self._resolve_stock(obj, profile)
        except ValueError as exc:
            Path.Log.error(str(exc))
            raise
        if threading_only:
            # No turning tool is needed: threading uses the V-bit
            # (resolved in the threading block below), and the
            # no-tool early return must not swallow the threading
            # passes.
            tool = None
        else:
            try:
                tool = self._resolve_tool(obj)
            except ValueError as exc:
                Path.Log.error(str(exc))
                raise
            if tool is None:
                Path.Log.error(
                    "Turning: no ToolController selected — profile "
                    "extracted, no toolpath generated"
                )
                self.commandlist.append(
                    Path.Command("(Turning: no tool controller — no toolpath)")
                )
                return
        doc_prop = getattr(obj, "DepthOfCut", None)
        depth_of_cut = (
            float(doc_prop.Value) if doc_prop is not None else 2.0
        )
        if do_roughing and depth_of_cut <= 0:
            raise ValueError(
                "Turning: DepthOfCut must be > 0 (got %.3f mm)"
                % depth_of_cut
            )
        if do_partoff and do_facing:
            # Facing removes the whole bar overhang past the part end
            # face — the very bar the part-off plunge needs.  The two
            # cannot run together on a bar that overhangs the part;
            # with no overhang there is no bar to part from either.
            # (In a part-off setup the bar end is raw stock for the
            # next part, never faced — so turn DoFacing off.)
            z_max = max(z for _r, z in profile)
            if float(stock["z_to"]) > z_max + 1e-9:
                raise ValueError(
                    "Turning: DoFacing and DoPartOff cannot both run "
                    "when the bar overhangs the part end (bar to z "
                    "%.3f mm, part to z %.3f mm) — facing would remove "
                    "the bar the part-off needs; turn DoFacing off"
                    % (float(stock["z_to"]), z_max)
                )
        fa_prop = getattr(obj, "FinishAllowance", None)
        finish_allowance = float(fa_prop.Value) if fa_prop is not None else 0.0
        if finish_allowance < 0:
            raise ValueError(
                "Turning: FinishAllowance must be >= 0 (got %.3f mm)"
                % finish_allowance
            )
        if finish_allowance > 0 and not do_finishing:
            raise ValueError(
                "Turning: FinishAllowance %.3f mm is set but DoFinishing "
                "is off — the left stock would never be removed"
                % finish_allowance
            )
        # Facing.
        if do_facing:
            z_face = max(z for _r, z in profile)
            try:
                stations, face_note = plan_facing_passes(
                    stock, z_face, tool["nose_radius"]
                )
            except ValueError as exc:
                Path.Log.error(str(exc))
                raise
            if stations:
                self.commandlist.append(
                    Path.Command(
                        "(Turning: facing, %d passes, face Z=%.3f mm, "
                        "nose radius %.3f mm)"
                        % (len(stations), z_face, tool["nose_radius"])
                    )
                )
                self.commandlist.extend(
                    facing_commands(stations, stock, tool["feed_mm_min"])
                )
            else:
                self.commandlist.append(
                    Path.Command("(Turning: facing skipped — %s)" % face_note)
                )
        # Roughing (Piece 7: skipped when DoRoughing is off — a
        # threading-only op must not turn the thread region down to
        # the minor diameter before threading cuts it).
        if do_roughing:
            passes, blocked = plan_roughing_passes(
                profile, stock, depth_of_cut, tool["nose_radius"],
                finish_allowance=finish_allowance,
            )
            self.commandlist.append(
                Path.Command(
                    "(Turning: roughing, %d passes, depth of cut %.3f mm, "
                    "nose radius %.3f mm%s%s)"
                    % (
                        len(passes),
                        depth_of_cut,
                        tool["nose_radius"],
                        (", finish allowance %.3f mm" % finish_allowance)
                        if finish_allowance > 0
                        else "",
                        (", %d blocked" % len(blocked)) if blocked else "",
                    )
                )
            )
            self.commandlist.extend(
                roughing_commands(passes, stock, tool["feed_mm_min"])
            )
            for entry in blocked:
                Path.Log.warning(
                    "Turning: roughing pass skipped (blocked): cut radius "
                    "%.3f mm at z %.3f-%.3f mm — %s"
                    % (
                        entry["cut_radius"],
                        entry["z_lo"],
                        entry["z_hi"],
                        entry.get("reason", ""),
                    )
                )
        # Finishing.
        if do_finishing:
            try:
                centre_path, skipped = plan_finish_pass(
                    profile, tool["nose_radius"]
                )
            except ValueError as exc:
                Path.Log.error(str(exc))
                raise
            for entry in skipped:
                Path.Log.warning(
                    "Turning: finishing bridged a groove (z %.3f-%.3f mm, "
                    "floor radius %.3f mm) — groove cutting is Piece 6"
                    % (entry["z_from"], entry["z_to"], entry["floor_radius"])
                )
            self.commandlist.append(
                Path.Command(
                    "(Turning: finishing, %d points, nose radius %.3f mm%s)"
                    % (
                        len(centre_path),
                        tool["nose_radius"],
                        # NOTE: no parentheses inside a Path.Command
                        # comment — the parser silently drops a nested
                        # "(" (first found as "groove(s)" -> "grooves)").
                        (", %d %s bridged"
                         % (len(skipped),
                            "groove" if len(skipped) == 1 else "grooves"))
                        if skipped
                        else "",
                    )
                )
            )
            self.commandlist.extend(
                finishing_commands(
                    centre_path, stock, tool["feed_mm_min"]
                )
            )
        # --- Piece 6: grooving + part-off (last, as on a real lathe) ---
        # The groove list comes from the same bridge the finishing
        # pass uses, computed here so grooving works with finishing
        # off too.
        _bridged, grooves = _bridge_grooves(_outer_chain(profile))
        if do_grooving:
            if grooves:
                try:
                    gtool = self._resolve_grooving_tool(obj)
                except ValueError as exc:
                    Path.Log.error(str(exc))
                    raise
                if gtool is None:
                    raise ValueError(
                        "Turning: the profile has %d %s but no "
                        "GroovingToolController is attached — attach "
                        "the grooving insert or turn DoGrooving off"
                        % (len(grooves),
                           "groove" if len(grooves) == 1 else "grooves")
                    )
                try:
                    plunges, walls = plan_grooving_passes(
                        grooves, gtool["width"], gtool["nose_radius"]
                    )
                except ValueError as exc:
                    Path.Log.error(str(exc))
                    raise
                self.commandlist.append(
                    Path.Command(
                        "(Turning: grooving, %d %s, %d plunges, insert "
                        "width %.3f mm, nose radius %.3f mm)"
                        % (
                            len(grooves),
                            "groove" if len(grooves) == 1 else "grooves",
                            len(plunges),
                            gtool["width"],
                            gtool["nose_radius"],
                        )
                    )
                )
                self.commandlist.extend(
                    grooving_commands(
                        plunges, walls, stock, gtool["feed_mm_min"]
                    )
                )
            else:
                self.commandlist.append(
                    Path.Command(
                        "(Turning: grooving skipped — no grooves in profile)"
                    )
                )
        elif grooves:
            self.commandlist.append(
                Path.Command(
                    "(Turning: grooving off — %d %s left uncut)"
                    % (len(grooves),
                       "groove" if len(grooves) == 1 else "grooves")
                )
            )
        if do_partoff:
            try:
                gtool = self._resolve_grooving_tool(obj)
            except ValueError as exc:
                Path.Log.error(str(exc))
                raise
            if gtool is None:
                raise ValueError(
                    "Turning: DoPartOff is on but no "
                    "GroovingToolController is attached — attach the "
                    "parting insert or turn DoPartOff off"
                )
            z_off_prop = getattr(obj, "PartOffZ", None)
            z_off = float(z_off_prop.Value) if z_off_prop is not None else 0.0
            if z_off <= 0:
                z_off = max(z for _r, z in profile)
            try:
                partoff, _note = plan_partoff_passes(
                    stock, z_off, max(z for _r, z in profile),
                    gtool["width"], gtool["nose_radius"],
                )
            except ValueError as exc:
                Path.Log.error(str(exc))
                raise
            self.commandlist.append(
                Path.Command(
                    "(Turning: part-off, Z=%.3f mm, kerf %.3f-%.3f mm, "
                    "insert width %.3f mm)"
                    % (
                        z_off,
                        partoff["z_kerf_from"],
                        partoff["z_kerf_to"],
                        gtool["width"],
                    )
                )
            )
            self.commandlist.extend(
                partoff_commands(partoff, stock, gtool["feed_mm_min"])
            )
        # --- Piece 7: threading (last, as on a real lathe) ---
        if do_threading:
            try:
                ttool = self._resolve_threading_tool(obj)
            except ValueError as exc:
                Path.Log.error(str(exc))
                raise
            if ttool is None:
                raise ValueError(
                    "Turning: DoThreading is on but no "
                    "ThreadingToolController is attached — attach the "
                    "V-bit or turn DoThreading off"
                )
            pitch = float(getattr(obj, "ThreadPitch").Value)
            major_r = float(getattr(obj, "ThreadMajorDiameter").Value) / 2.0
            minor_r = float(getattr(obj, "ThreadMinorDiameter").Value) / 2.0
            z_from = float(getattr(obj, "ThreadZFrom").Value)
            z_to = float(getattr(obj, "ThreadZTo").Value)
            thread_doc = float(getattr(obj, "ThreadDepthOfCut").Value)
            ramp_turns = int(getattr(obj, "ThreadRampTurns"))
            if "profile" in stock:
                try:
                    stock_r = _stock_radius_max(stock, z_from, z_to)
                except ValueError:
                    raise ValueError(
                        "Turning: cast stock does not cover the thread "
                        "span z %.3f-%.3f mm" % (z_from, z_to)
                    )
            else:
                stock_r = float(stock["radius"])
            if z_from < float(stock["z_from"]) - 1e-9 or z_to > float(
                stock["z_to"]
            ) + 1e-9:
                raise ValueError(
                    "Turning: thread span z %.3f-%.3f mm lies outside "
                    "the bar (z %.3f-%.3f mm)"
                    % (
                        z_from,
                        z_to,
                        float(stock["z_from"]),
                        float(stock["z_to"]),
                    )
                )
            try:
                stages, _note = plan_threading_passes(
                    pitch, major_r, minor_r, z_from, z_to, thread_doc,
                    ttool["angle_deg"], ramp_turns, stock_r,
                )
            except ValueError as exc:
                Path.Log.error(str(exc))
                raise
            turns = (z_to - z_from) / pitch
            self.commandlist.append(
                Path.Command(
                    "(Turning: threading, %d stages, pitch %.3f mm, "
                    "%.0f turns per stage, V-bit %.1f deg, minor "
                    "radius %.3f mm)"
                    % (
                        len(stages),
                        pitch,
                        turns,
                        ttool["angle_deg"],
                        minor_r,
                    )
                )
            )
            self.commandlist.extend(
                threading_commands(stages, stock, ttool["feed_mm_min"])
            )


def SetupProperties():
    """Setup-sheet properties for the Turning op (none in Piece 2)."""
    return []


def Create(name, obj=None, parentJob=None):
    """Create(name) ... Creates and returns a Turning operation."""
    if obj is None:
        obj = FreeCAD.ActiveDocument.addObject("Path::FeaturePython", name)
    obj.Proxy = ObjectTurning(obj, name, parentJob)
    return obj
