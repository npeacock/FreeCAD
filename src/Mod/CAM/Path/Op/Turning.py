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

"""CAM Turning operation (Piece 2: op shell + profile extraction).

No toolpath kernel yet — this piece proves the op shell and the
profile extraction, nothing more (CAM-Turning-Plan.md §8 Piece 2).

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
__doc__ = "Turning operation: extract the XZ half-profile of a revolved part."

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


class ObjectTurning(PathOp.ObjectOp):
    """Proxy object for Turning operations (Piece 2: shell + profile)."""

    def opFeatures(self, obj):
        """Turning uses the diameters scaffolding plus base geometry.

        NOTE: FeatureTool is deliberately NOT set.  A turning toolbit
        has no Diameter property (verified in Piece 2 exp2: a DCMT
        toolbit raises AttributeError on .Diameter), and
        ObjectOp.execute() calls float(tool.Diameter) for any op with
        FeatureTool — so including it would make every recompute raise.
        The ToolController link is still added by initOperation (below)
        so the kernel/post (Pieces 3/5) can read the lathe tool and its
        spindle mode; with no controller attached, execute() proceeds
        and CycleTime reports "Tool Error", as for any op without a
        tool.  FeatureTool (and a Diameter concept for lathe tools) is
        a Piece 3 question, not a Piece 2 silent workaround.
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

    def opExecute(self, obj):
        """Extract the profile, verify the fingerprint, wire diameters.

        No toolpath is generated in this piece — the Path holds comment
        commands only (Piece 3 generates the roughing passes).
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
        self.commandlist.append(Path.Command("(Turning: no toolpath yet — Piece 3)"))


def SetupProperties():
    """Setup-sheet properties for the Turning op (none in Piece 2)."""
    return []


def Create(name, obj=None, parentJob=None):
    """Create(name) ... Creates and returns a Turning operation."""
    if obj is None:
        obj = FreeCAD.ActiveDocument.addObject("Path::FeaturePython", name)
    obj.Proxy = ObjectTurning(obj, name, parentJob)
    return obj
