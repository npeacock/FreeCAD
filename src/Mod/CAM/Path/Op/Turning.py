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

"""CAM Turning operation (Piece 3: op shell + profile extraction + roughing).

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
__doc__ = "Turning operation: XZ profile extraction + roughing kernel."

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
                         clearance=_ROUGH_CLEARANCE):
    """Plan the roughing passes for one profile + stock.

    ``profile``: [(radius, z), ...] in lathe coordinates, z increasing.
    ``stock``: {"radius", "z_from", "z_to"} (bar) or {"profile",
    "z_from", "z_to"} (cast).  ``depth_of_cut`` and ``nose_radius``
    in mm (nose_radius >= 0).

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
    if doc <= 0:
        raise ValueError("Turning roughing: depth of cut must be > 0")
    if rn < 0:
        raise ValueError("Turning roughing: nose radius must be >= 0")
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
    z_start = z_to + clearance
    passes = []
    blocked = []
    for run_index, (r_lo, r_hi, zlo, zhi) in enumerate(runs):
        target = max(r_lo, r_hi)
        rs_max = _stock_radius_max(stock, zlo, zhi)
        if rs_max <= target + 1e-9:
            continue  # nothing to remove on this run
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

    def opExecute(self, obj):
        """Extract the profile, verify the fingerprint, wire diameters.

        Piece 3: then generate the roughing toolpath from the profile
        + stock + tool (see plan_roughing_passes).  With no
        ToolController attached the profile is still extracted and
        the op recomputes cleanly, but no cutting moves are emitted
        (same no-tool behaviour as the base class); with a controller
        whose tool has no nose radius, recompute fails loudly.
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

        # --- Piece 3: roughing kernel ---
        try:
            stock = self._resolve_stock(obj, profile)
        except ValueError as exc:
            Path.Log.error(str(exc))
            raise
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
        if depth_of_cut <= 0:
            raise ValueError(
                "Turning: DepthOfCut must be > 0 (got %.3f mm)"
                % depth_of_cut
            )
        passes, blocked = plan_roughing_passes(
            profile, stock, depth_of_cut, tool["nose_radius"]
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
        self.commandlist.append(
            Path.Command(
                "(Turning: roughing, %d passes, depth of cut %.3f mm, "
                "nose radius %.3f mm%s)"
                % (
                    len(passes),
                    depth_of_cut,
                    tool["nose_radius"],
                    (", %d blocked" % len(blocked)) if blocked else "",
                )
            )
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
