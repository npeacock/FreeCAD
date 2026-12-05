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

"""Unit tests for the CAM Turning operation (Pieces 2 + 3 + 4).

Piece 2 covers: profile extraction exact on the Shaft-A / Shaft-B
analytic profiles (0.01 mm), diameter + stock wiring, fingerprint
re-resolution (unchanged OK / edited part fails loudly /
re-record recovers), and loud failure on a non-revolved part.
The headless gate (cam-turning-piece2/gate_piece2.py) additionally
covers the LatheAxis X case, face references, and the sketch-dimension
edit; those live there because they need corpus files / Sketcher.

Piece 3 covers: roughing-pass planning on the analytic Shaft-A
profile (stations, nose-centre offset, shoulder end positions,
redundancy filter: 6 passes, not the reference's 8),
depth-of-cut 2 -> 1 mm (6 -> 10 passes), bar vs cast stock (a cast
profile equal to the bar plans identically; a stepped cast plans
one pass per run), blocked passes on a flanged profile, loud failure
when the stock is smaller than the part, the op-level toolpath
(G1 X/Z values, no tool -> no cutting moves, milling tool -> Invalid).
The D1 verifier gate lives in gate_piece3.py (Piece 0 verifier over
the op's actual Path.Command output).

Piece 4 covers: the finishing centre path (TNRC offset polyline,
exact centre points on Shaft-A, on-profile distance check, groove
bridging on Shaft-B, loud failure on a feature narrower than the
nose), the facing stations (step-down by one nose diameter, final
face plane exactly on the part end, no-overhang and cast no-ops),
the finish allowance (roughing stops short, finishing takes it off),
and the op-level toolpath (roughing + finishing + facing sections,
split by the section comments).  The D1/D2 verifier gates live in
gate_piece4.py.

Piece 6 covers: the grooving planner (plunge stations from the
insert width, wall pass, undercut rules) and the part-off planner
(kerf in the bar beyond the part face, plunge to the axis), plus
the op-level toolpath (grooving + part-off sections, grooving-tool
resolution via get_width, loud failures for a missing/wrong
grooving tool, facing + part-off incompatibility, part-off with no
bar).  The D6 verifier gates live in gate_piece6.py.

Piece 7 covers: the threading planner (depth stages by
ThreadDepthOfCut, last stage exactly on the minor radius, helical
ramp-in/out, loud validations: pitch, diameters, V-bit angle vs
groove width, ramp overlap, bar at the major diameter) and the
threading commands (per stage: ramp-in, helix, ramp-out, all G1 at
the V-bit tip), plus the op-level threading-only path (the core
profile from the thread properties on a helical solid the extractor
refuses, no V-bit / wrong tool fail loudly, DoRoughing False skips
roughing).  The D7 gate (pitch, pass count, profile, volume,
Makera post) lives in gate_piece7.py.
"""

import json
import math

import FreeCAD
import Part
import Path.Main.Job as PathJob
import Path.Op.Turning as PathTurning
import Path.Tool.Controller as PathToolController
from CAMTests.PathTestUtils import PathTestBase
from Path.Tool.camassets import cam_assets

SHAFT_A = [(0, 0), (25, 0), (25, 20), (20, 20), (20, 60),
           (15, 60), (15, 100), (0, 100)]
SHAFT_B = [(0, 0), (25, 0), (25, 20), (20, 20), (20, 45), (17, 45),
           (17, 51), (20, 51), (20, 60), (15, 60), (15, 100), (0, 100)]


def revolve_profile(profile, axis="Z"):
    """Revolve an (r, z) half-profile about the given axis into a solid."""
    if axis == "Z":
        vecs = [FreeCAD.Vector(r, 0.0, z) for (r, z) in profile]
        ax = FreeCAD.Vector(0, 0, 1)
    elif axis == "X":
        vecs = [FreeCAD.Vector(z, r, 0.0) for (r, z) in profile]
        ax = FreeCAD.Vector(1, 0, 0)
    else:
        raise ValueError(axis)
    solid = Part.Face(Part.makePolygon(vecs)).revolve(
        FreeCAD.Vector(0, 0, 0), ax, 360.0
    )
    if solid.Volume < 0:
        solid.reverse()
    return solid


def assert_profile(testcase, got_json, want):
    got = [tuple(p) for p in json.loads(got_json)] if got_json else []
    testcase.assertEqual(len(got), len(want))
    for (gr, gz), (wr, wz) in zip(got, want):
        testcase.assertRoughly(gr, wr, 0.01)
        testcase.assertRoughly(gz, wz, 0.01)


class TestPathTurning(PathTestBase):
    """Unit tests for the Turning operation."""

    def setUp(self):
        self.doc = FreeCAD.newDocument("TestPathTurning")

    def tearDown(self):
        FreeCAD.closeDocument(self.doc.Name)

    def _make_op(self, profile, axis="Z"):
        part = self.doc.addObject("Part::Feature", "Part")
        part.Shape = revolve_profile(profile, axis)
        job = PathJob.Create("Job", [part], None)
        self.doc.recompute()
        op = PathTurning.Create("Turning", parentJob=job)
        if axis != "Z":
            op.LatheAxis = axis
        self.doc.recompute()
        return part, job, op

    def _make_op_with_tool(self, profile, axis="Z", depth_of_cut=2.0,
                            toolbit="toolbit://DCMT070208_Roughing",
                            do_roughing=True, do_finishing=True, do_facing=True,
                            finish_allowance=0.0, do_grooving=True,
                            do_partoff=False, grooving_toolbit=None,
                            part_off_z=0.0, stock_length=None):
        part, job, op = self._make_op(profile, axis)
        tool = cam_assets.get(toolbit).attach_to_doc(doc=self.doc)
        tc = PathToolController.Create("TC: Test", tool, 14)
        # Feeds are PropertySpeed (mm/s): 200 mm/min feed, 1000 mm/min rapid.
        tc.HorizFeed = 200.0 / 60.0
        tc.VertFeed = 200.0 / 60.0
        tc.HorizRapid = 1000.0 / 60.0
        tc.VertRapid = 1000.0 / 60.0
        op.ToolController = tc
        if depth_of_cut != 2.0:
            op.DepthOfCut = depth_of_cut
        op.DoRoughing = do_roughing
        op.DoFinishing = do_finishing
        op.DoFacing = do_facing
        if finish_allowance != 0.0:
            op.FinishAllowance = finish_allowance
        op.DoGrooving = do_grooving
        op.DoPartOff = do_partoff
        if grooving_toolbit is not None:
            gtool = cam_assets.get(grooving_toolbit).attach_to_doc(doc=self.doc)
            gtc = PathToolController.Create("TC: Grooving", gtool, 15)
            gtc.HorizFeed = 200.0 / 60.0
            gtc.VertFeed = 200.0 / 60.0
            gtc.HorizRapid = 1000.0 / 60.0
            gtc.VertRapid = 1000.0 / 60.0
            op.GroovingToolController = gtc
        if part_off_z != 0.0:
            op.PartOffZ = part_off_z
        if stock_length is not None:
            op.StockLength = stock_length
        self.doc.recompute()
        return part, job, op, tc

    def _g1_moves(self, op):
        """(X diameter, Z) of every G1 move in the op's Path."""
        out = []
        for cmd in op.Path.Commands:
            if cmd.Name == "G1":
                out.append((cmd.Parameters["X"], cmd.Parameters["Z"]))
        return out

    def _sections(self, op):
        """Split the op's G1 moves into facing/roughing/finishing lists.

        Sections are delimited by the "(Turning: <section>, ...)"
        comment commands, which the op emits BEFORE each section's
        commands.  Returns {"facing": [...], "roughing": [...],
        "finishing": [...], "grooving": [...], "part-off": [...],
        "threading": [...]} of (X diameter, Z) tuples.
        """
        sections = {"facing": [], "roughing": [], "finishing": [],
                    "grooving": [], "part-off": [], "threading": []}
        current = None
        for cmd in op.Path.Commands:
            if cmd.Name in ("G0", "G1"):
                if cmd.Name == "G1" and current in sections:
                    sections[current].append(
                        (cmd.Parameters["X"], cmd.Parameters["Z"])
                    )
            else:
                text = cmd.toGCode()
                for key in sections:
                    if "(Turning: %s" % key in text:
                        current = key
        return sections

    # -- Piece 3: roughing kernel (pure-function planning) ---------------

    def testPlanShaftADoc2(self):
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        passes, blocked = PathTurning.plan_roughing_passes(
            SHAFT_A, stock, 2.0, 0.8
        )
        self.assertEqual(blocked, [])
        # 8 stations minus the 2 the D40 passes already cover (D30's
        # 23/21): same swept volume, no air passes.
        self.assertEqual(len(passes), 6)
        self.assertEqual(
            [p["cut_radius"] for p in passes],
            [23.0, 21.0, 20.0, 19.0, 17.0, 15.0],
        )
        for p in passes:
            self.assertRoughly(p["centre_radius"], p["cut_radius"] + 0.8, 1e-9)
            self.assertRoughly(p["z_start"], 102.0, 1e-9)
        self.assertEqual(
            [p["z_end"] for p in passes],
            [20.8, 20.8, 20.8, 60.8, 60.8, 60.8],
        )

    def testPlanShaftADoc1(self):
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        passes, blocked = PathTurning.plan_roughing_passes(
            SHAFT_A, stock, 1.0, 0.8
        )
        self.assertEqual(blocked, [])
        # 15 stations minus the 5 the D40 passes already cover.
        self.assertEqual(len(passes), 10)
        self.assertEqual(
            [p["cut_radius"] for p in passes],
            [24.0, 23.0, 22.0, 21.0, 20.0,
             19.0, 18.0, 17.0, 16.0, 15.0],
        )

    def testPlanCastBarEquivalent(self):
        # A cast profile that IS the bar must plan identically to bar stock.
        cast = [(0, 0), (25, 0), (25, 100), (0, 100)]
        stock_bar = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        stock_cast = {"profile": cast, "z_from": 0.0, "z_to": 100.0}
        p_bar, b_bar = PathTurning.plan_roughing_passes(
            SHAFT_A, stock_bar, 2.0, 0.8
        )
        p_cast, b_cast = PathTurning.plan_roughing_passes(
            SHAFT_A, stock_cast, 2.0, 0.8
        )
        self.assertEqual(b_cast, [])
        self.assertEqual(
            [(p["cut_radius"], p["z_end"]) for p in p_cast],
            [(p["cut_radius"], p["z_end"]) for p in p_bar],
        )

    def testPlanCastStepped(self):
        # Stepped cast stock, close to the part: one pass per run.
        cast = [(0, 0), (25, 0), (25, 20), (22, 20), (22, 60),
                (17, 60), (17, 100), (0, 100)]
        stock = {"profile": cast, "z_from": 0.0, "z_to": 100.0}
        passes, blocked = PathTurning.plan_roughing_passes(
            SHAFT_A, stock, 2.0, 0.8
        )
        self.assertEqual(blocked, [])
        self.assertEqual(len(passes), 2)
        self.assertEqual(
            [p["cut_radius"] for p in passes], [20.0, 15.0]
        )

    def testPlanBlockedFlange(self):
        # A flange at the free end (fatter run above) blocks the passes
        # below it: they are counted, not cut.
        flange = [(0, 0), (20, 0), (20, 40), (25, 40), (25, 100), (0, 100)]
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        passes, blocked = PathTurning.plan_roughing_passes(
            flange, stock, 2.0, 0.8
        )
        self.assertEqual(passes, [])
        self.assertEqual(
            [b["cut_radius"] for b in blocked], [23.0, 21.0, 20.0]
        )

    def testPlanStockSmallerThanPartFails(self):
        stock = {"radius": 19.0, "z_from": 0.0, "z_to": 100.0}
        self.assertRaises(
            ValueError,
            PathTurning.plan_roughing_passes, SHAFT_A, stock, 2.0, 0.8,
        )

    # -- Piece 3: op-level roughing --------------------------------------

    def testOpRoughingShaftA(self):
        # Roughing-kernel test: finishing/facing off, so the G1 list
        # is the roughing passes alone (Piece 3 numbers, unchanged).
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, do_finishing=False, do_facing=False
        )
        self.assertEqual(op.ProfileStatus, "OK")
        moves = self._g1_moves(op)
        self.assertEqual(len(moves), 6)
        for (x, _z), want_x in zip(
            moves, [47.6, 43.6, 41.6, 39.6, 35.6, 31.6]
        ):
            self.assertRoughly(x, want_x, 1e-9)
        for (_x, z), want_z in zip(
            moves, [20.8, 20.8, 20.8, 60.8, 60.8, 60.8]
        ):
            self.assertRoughly(z, want_z, 1e-9)
        # The nose radius is read from the tool, not assumed: 0.8 mm.
        self.assertRoughly(op.DepthOfCut.Value, 2.0, 1e-9)
        self.assertNotEqual(op.CycleTime, "Tool Error")

    def testOpDepthOfCutChange(self):
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, depth_of_cut=1.0, do_finishing=False, do_facing=False
        )
        self.assertEqual(len(self._g1_moves(op)), 10)

    def testOpNoToolControllerNoToolpath(self):
        # Piece 2 behaviour preserved: profile extracts, op stays valid,
        # no cutting moves are emitted without a tool.
        _part, _job, op = self._make_op(SHAFT_A)
        self.assertEqual(op.ProfileStatus, "OK")
        self.assertEqual(self._g1_moves(op), [])

    def testOpMillingToolFailsLoudly(self):
        # A milling toolbit has no nose radius: loud failure, not a
        # silently wrong toolpath.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, toolbit="toolbit://5mm_Endmill"
        )
        self.assertIn("Invalid", op.State)

    def testExtractShaftA(self):
        _part, _job, op = self._make_op(SHAFT_A)
        self.assertEqual(op.ProfileStatus, "OK")
        assert_profile(self, op.ProfileData, SHAFT_A)
        self.assertRoughly(op.MinDiameter.Value, 30.0, 0.01)
        self.assertRoughly(op.MaxDiameter.Value, 50.0, 0.01)
        self.assertRoughly(op.StockDiameter.Value, 50.0, 0.01)
        self.assertRoughly(op.StockLength.Value, 100.0, 0.01)

    def testExtractShaftB(self):
        _part, _job, op = self._make_op(SHAFT_B)
        self.assertEqual(op.ProfileStatus, "OK")
        assert_profile(self, op.ProfileData, SHAFT_B)
        got = [tuple(p) for p in json.loads(op.ProfileData)]
        self.assertIn((17.0, 45.0), got)  # groove floor, D34
        self.assertIn((17.0, 51.0), got)

    def testExtractFunctionDirectly(self):
        profile = PathTurning.extract_turning_profile(revolve_profile(SHAFT_A))
        self.assertEqual(len(profile), len(SHAFT_A))
        for (gr, gz), (wr, wz) in zip(profile, SHAFT_A):
            self.assertRoughly(gr, wr, 0.01)
            self.assertRoughly(gz, wz, 0.01)

    def testFingerprintMismatchOnEdit(self):
        part, _job, op = self._make_op(SHAFT_A)
        self.assertEqual(op.ProfileStatus, "OK")
        # Edit the part on the same object: D40 section becomes D36.
        edited = [(0, 0), (25, 0), (25, 20), (18, 20), (18, 60),
                  (15, 60), (15, 100), (0, 100)]
        part.Shape = revolve_profile(edited)
        self.doc.recompute()
        self.assertEqual(op.ProfileStatus, "FINGERPRINT_MISMATCH")
        self.assertEqual(op.ProfileData, "")
        self.assertIn("Invalid", op.State)

    def testFingerprintReRecordRecovers(self):
        part, _job, op = self._make_op(SHAFT_A)
        edited = [(0, 0), (25, 0), (25, 20), (18, 20), (18, 60),
                  (15, 60), (15, 100), (0, 100)]
        part.Shape = revolve_profile(edited)
        self.doc.recompute()
        self.assertEqual(op.ProfileStatus, "FINGERPRINT_MISMATCH")
        op.ReRecordFingerprint = True
        self.doc.recompute()
        self.assertEqual(op.ProfileStatus, "OK")
        assert_profile(self, op.ProfileData, edited)

    def testNonRevolvedFailsLoudly(self):
        box = self.doc.addObject("Part::Feature", "Part")
        box.Shape = Part.makeBox(60, 40, 10)
        job = PathJob.Create("Job", [box], None)
        self.doc.recompute()
        op = PathTurning.Create("Turning", parentJob=job)
        self.doc.recompute()
        self.assertEqual(op.ProfileStatus, "EXTRACTION_FAILED")
        self.assertEqual(op.ProfileData, "")

    # -- Piece 4: finishing (TNRC) ---------------------------------------

    def testPlanFinishShaftA(self):
        # The nose centre follows the profile offset outward by rn:
        # cylinders at profile r + 0.8, shoulders at shoulder z + 0.8.
        # (Line-intersection joins carry float noise ~1e-15, so compare
        # with assertRoughly, not exact equality.)
        path, skipped = PathTurning.plan_finish_pass(SHAFT_A, 0.8)
        self.assertEqual(skipped, [])
        self.assertEqual(len(path), 6)
        want = [(15.8, 100.8), (15.8, 60.8), (20.8, 60.8),
                (20.8, 20.8), (25.8, 20.8), (25.8, 0.8)]
        for (gr, gz), (wr, wz) in zip(path, want):
            self.assertRoughly(gr, wr, 1e-9)
            self.assertRoughly(gz, wz, 1e-9)

    def testPlanFinishOnProfile(self):
        # Every centre point sits exactly one nose radius from the
        # profile — never closer (that would undercut) and never
        # farther than rn*sqrt(2).  The sqrt(2) bound is the convex
        # corners (free-end corner, shoulder exits): the join point is
        # rn from both faces' extensions, so its distance to the
        # shared vertex is rn*sqrt(2), and the corner itself is cut
        # by the flank, not the disk.  The precise on-profile check —
        # each emitted leg exactly rn outside its run/shoulder — is
        # the leg check in gate_piece4.py.
        path, _skipped = PathTurning.plan_finish_pass(SHAFT_A, 0.8)
        segments = list(zip(SHAFT_A, SHAFT_A[1:]))
        for p in path:
            dmin = min(
                PathTurning._point_segment_distance(p, a, b)
                for a, b in segments
            )
            self.assertGreaterEqual(dmin, 0.8 - 1e-6)
            self.assertLessEqual(dmin, 0.8 * 2 ** 0.5 + 0.01)

    def testPlanFinishShaftBGrooveBridged(self):
        # The Shaft-B groove is bridged along the D40 envelope and
        # REPORTED (Piece 6's job) — never silently cut, never
        # silently skipped.  The centre path is the Shaft-A path plus
        # the collinear envelope points at the groove shoulders.
        path, skipped = PathTurning.plan_finish_pass(SHAFT_B, 0.8)
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["z_from"], 45.0)
        self.assertEqual(skipped[0]["z_to"], 51.0)
        self.assertEqual(skipped[0]["floor_radius"], 17.0)
        self.assertEqual(skipped[0]["entry_radius"], 20.0)
        self.assertEqual(len(path), 8)
        want = [(15.8, 100.8), (15.8, 60.8), (20.8, 60.8), (20.8, 51.0),
                (20.8, 45.0), (20.8, 20.8), (25.8, 20.8), (25.8, 0.8)]
        for (gr, gz), (wr, wz) in zip(path, want):
            self.assertRoughly(gr, wr, 1e-9)
            self.assertRoughly(gz, wz, 1e-9)
        # No centre point dips into the groove (r < 20.8 in z 45-51).
        for r, z in path:
            if 45.0 < z < 51.0:
                self.assertGreaterEqual(r, 20.8 - 1e-9)

    def testPlanFinishNarrowGrooveRaises(self):
        # A 1 mm groove entered by a taper and exited by a radial
        # wall is narrower than the 1.6 mm nose diameter: the offset
        # joins double back in z, so the planner fails LOUDLY instead
        # of emitting a gouging pass.  (A full rectangular groove is
        # bridged by _bridge_grooves; this one defeats the bridge
        # because its entry is diagonal, not radial.)
        narrow = [(0, 0), (25, 0), (25, 20), (20, 20), (20, 50),
                  (17, 50), (17, 51), (20, 54), (20, 60), (15, 60),
                  (15, 100), (0, 100)]
        self.assertRaises(
            ValueError, PathTurning.plan_finish_pass, narrow, 0.8
        )

    def testPlanFinishTaper(self):
        # A tapered profile offsets along the taper's own normal: the
        # centre path is the taper shifted by rn perpendicular to it,
        # so every centre point is exactly rn from the taper LINE and
        # the finished surface is exactly on the taper.  Distance to
        # the taper SEGMENT is larger at the two ends — the centre
        # points sit past the segment ends, on the face-tangent
        # lines, and the end corners are cut by the flank sweep, not
        # the disk (the same convex-corner geometry as Shaft-A).
        taper = [(0, 0), (25, 0), (15, 100), (0, 100)]
        path, skipped = PathTurning.plan_finish_pass(taper, 0.8)
        self.assertEqual(skipped, [])
        self.assertEqual(len(path), 2)
        self.assertRoughly(path[0][1], 100.8, 1e-9)
        self.assertRoughly(path[-1][1], 0.8, 1e-9)
        segments = list(zip(taper, taper[1:]))
        for p in path:
            # No undercut: never closer than rn to the profile.
            dmin = min(
                PathTurning._point_segment_distance(p, a, b)
                for a, b in segments
            )
            self.assertGreaterEqual(dmin, 0.8 - 1e-6)
        # Exact offset: distance to the taper line is rn.
        (ax, ay), (bx, by) = taper[1], taper[2]
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        for p in path:
            dline = abs((p[0] - ax) * dy - (p[1] - ay) * dx) / length
            self.assertRoughly(dline, 0.8, 0.01)

    # -- Piece 4: facing ---------------------------------------------------

    def testPlanFacingOverhang(self):
        # 5 mm overhang (bar 105, face 100), rn 0.8: stations step
        # down by one nose diameter (1.6 mm) from the stock end, final
        # station exactly at face + rn (face plane exactly on Z=100).
        stations, note = PathTurning.plan_facing_passes(
            {"radius": 25.0, "z_from": 0.0, "z_to": 105.0}, 100.0, 0.8
        )
        self.assertEqual(note, "")
        self.assertEqual(len(stations), 4)
        for got, want in zip(
            stations, [104.2, 102.6, 101.0, 100.8]
        ):
            self.assertRoughly(got, want, 1e-9)
        # Step-down never exceeds one nose diameter (the disk's reach).
        for a, b in zip(stations, stations[1:]):
            self.assertLessEqual(a - b, 1.6 + 1e-9)
        # First disk top reaches the stock end; last face plane is Z=100.
        self.assertRoughly(stations[0] + 0.8, 105.0, 1e-9)
        self.assertRoughly(stations[-1] - 0.8, 100.0, 1e-9)

    def testPlanFacingNoOverhang(self):
        stations, note = PathTurning.plan_facing_passes(
            {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}, 100.0, 0.8
        )
        self.assertEqual(stations, [])
        self.assertIn("no overhang", note)

    def testPlanFacingCastSkipped(self):
        stations, note = PathTurning.plan_facing_passes(
            {"profile": SHAFT_A, "z_from": 0.0, "z_to": 100.0}, 100.0, 0.8
        )
        self.assertEqual(stations, [])
        self.assertIn("cast stock", note)

    # -- Piece 4: finish allowance + op-level sections ---------------------

    def testPlanRoughingFinishAllowance(self):
        # Roughing stops 0.5 mm short of the profile (one station per
        # run at target + 0.5); the finish pass takes the shell off.
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        passes, blocked = PathTurning.plan_roughing_passes(
            SHAFT_A, stock, 2.0, 0.8, finish_allowance=0.5
        )
        self.assertEqual(blocked, [])
        self.assertEqual(len(passes), 6)
        self.assertEqual(
            [p["cut_radius"] for p in passes],
            [23.0, 21.0, 20.5, 19.0, 17.0, 15.5],
        )

    def testOpFinishingShaftA(self):
        # Defaults: roughing (6 G1) + finishing (6 G1), no facing
        # (the 100 mm bar has no overhang).  The finishing G1s are the
        # centre path in diameter mode: approach onto the profile,
        # then one G1 per centre-path leg.
        _part, _job, op, _tc = self._make_op_with_tool(SHAFT_A)
        self.assertEqual(op.ProfileStatus, "OK")
        sections = self._sections(op)
        self.assertEqual(sections["facing"], [])
        self.assertEqual(len(sections["roughing"]), 6)
        self.assertEqual(len(sections["finishing"]), 6)
        want_finish = [(31.6, 100.8), (31.6, 60.8), (41.6, 60.8),
                       (41.6, 20.8), (51.6, 20.8), (51.6, 0.8)]
        for (gx, gz), (wx, wz) in zip(sections["finishing"], want_finish):
            self.assertRoughly(gx, wx, 1e-9)
            self.assertRoughly(gz, wz, 1e-9)
        # Final diameters from the finishing pass: exact on-profile.
        self.assertRoughly(min(x for x, _z in sections["finishing"]), 31.6, 1e-9)

    def testOpFacingOverhang(self):
        # Bar 105 mm: 4 facing G1s (radial feeds to X=0) first, then
        # roughing (6) and finishing (6).
        _part, _job, op, _tc = self._make_op_with_tool(SHAFT_A)
        op.StockLength = 105.0
        self.doc.recompute()
        self.assertEqual(op.ProfileStatus, "OK")
        sections = self._sections(op)
        self.assertEqual(len(sections["facing"]), 4)
        for (gx, gz), wz in zip(
            sections["facing"], [104.2, 102.6, 101.0, 100.8]
        ):
            self.assertRoughly(gx, 0.0, 1e-9)
            self.assertRoughly(gz, wz, 1e-9)
        self.assertEqual(len(sections["roughing"]), 6)
        self.assertEqual(len(sections["finishing"]), 6)

    def testOpFinishAllowance(self):
        # Allowance 0.5: roughing stops short (last cuts 20.5/15.5),
        # finishing still runs on-profile (deepest X 41.6/31.6).
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, finish_allowance=0.5
        )
        sections = self._sections(op)
        self.assertEqual(len(sections["roughing"]), 6)
        self.assertEqual(
            [x for x, _z in sections["roughing"]],
            [47.6, 43.6, 42.6, 39.6, 35.6, 32.6],
        )
        self.assertEqual(len(sections["finishing"]), 6)
        self.assertRoughly(
            min(x for x, _z in sections["finishing"]), 31.6, 1e-9
        )

    def testOpAllowanceWithoutFinishingFailsLoudly(self):
        # An allowance with finishing off would leave stock nothing
        # removes: loud failure, not a silently short part.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, do_finishing=False, finish_allowance=0.5
        )
        self.assertIn("Invalid", op.State)

    # -- Piece 6: grooving (pure-function planning) -----------------------

    def _shaft_b_grooves(self):
        _bridged, grooves = PathTurning._bridge_grooves(
            PathTurning._outer_chain(SHAFT_B)
        )
        return grooves

    def testPlanGroovingShaftB(self):
        # Shaft-B groove: D34 x 6 wide at Z 45-51, insert width 3.0:
        # two plunges (centres 46.5 / 49.5, edges exactly on the
        # groove walls) plus one wall pass at the floor radius.
        grooves = self._shaft_b_grooves()
        self.assertEqual(len(grooves), 1)
        plunges, walls = PathTurning.plan_grooving_passes(grooves, 3.0, 0.2)
        self.assertEqual(len(plunges), 2)
        self.assertEqual(
            [p["z_centre"] for p in plunges], [46.5, 49.5]
        )
        for p in plunges:
            self.assertRoughly(p["r_start"], 22.0, 1e-9)  # entry + 2
            self.assertRoughly(p["r_end"], 17.0, 1e-9)    # floor, exact
            # Undercut rule: the insert's edges stay inside the walls.
            self.assertGreaterEqual(p["z_centre"] - 1.5, 45.0 - 1e-9)
            self.assertLessEqual(p["z_centre"] + 1.5, 51.0 + 1e-9)
        self.assertEqual(len(walls), 1)
        self.assertRoughly(walls[0]["r_front"], 17.0, 1e-9)
        self.assertRoughly(walls[0]["z_from"], 49.5, 1e-9)
        self.assertRoughly(walls[0]["z_to"], 46.5, 1e-9)

    def testPlanGroovingOneInsertWide(self):
        # Groove exactly one insert wide: one centred plunge, and no
        # wall pass (the plunge already covers it edge to edge).
        grooves = [{"z_from": 45.0, "z_to": 48.0, "floor_radius": 17.0,
                    "entry_radius": 20.0}]
        plunges, walls = PathTurning.plan_grooving_passes(grooves, 3.0, 0.2)
        self.assertEqual(len(plunges), 1)
        self.assertRoughly(plunges[0]["z_centre"], 46.5, 1e-9)
        self.assertEqual(walls, [])

    def testPlanGroovingWidthRemainder(self):
        # 7 mm groove, 3 mm insert: 3 plunges, evenly spaced so the
        # first edge lands on z_from and the last on z_to.
        grooves = [{"z_from": 45.0, "z_to": 52.0, "floor_radius": 17.0,
                    "entry_radius": 20.0}]
        plunges, walls = PathTurning.plan_grooving_passes(grooves, 3.0, 0.2)
        self.assertEqual(len(plunges), 3)
        self.assertEqual(
            [p["z_centre"] for p in plunges], [46.5, 48.5, 50.5]
        )
        self.assertEqual(len(walls), 1)
        self.assertRoughly(walls[0]["z_from"], 50.5, 1e-9)
        self.assertRoughly(walls[0]["z_to"], 46.5, 1e-9)

    def testPlanGroovingNarrowerThanInsertRaises(self):
        # A 2 mm groove cannot take a 3 mm insert without cutting the
        # walls: loud failure, not a silently widened groove.
        grooves = [{"z_from": 45.0, "z_to": 47.0, "floor_radius": 17.0,
                    "entry_radius": 20.0}]
        self.assertRaises(
            ValueError, PathTurning.plan_grooving_passes, grooves, 3.0, 0.2
        )

    # -- Piece 6: part-off (pure-function planning) -----------------------

    def testPlanPartOff(self):
        # Bar 110, part to 100, insert width 3: the kerf sits in the
        # bar at Z 100-103, centre 101.5, plunge from 27 to the axis.
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 110.0}
        plan, _note = PathTurning.plan_partoff_passes(
            stock, 100.0, 100.0, 3.0, 0.2
        )
        self.assertRoughly(plan["z_centre"], 101.5, 1e-9)
        self.assertRoughly(plan["z_kerf_from"], 100.0, 1e-9)
        self.assertRoughly(plan["z_kerf_to"], 103.0, 1e-9)
        self.assertRoughly(plan["r_start"], 27.0, 1e-9)
        self.assertRoughly(plan["r_end"], 0.0, 1e-9)

    def testPlanPartOffIntoPartRaises(self):
        # Part-off Z inside the part span would slice the part.
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 110.0}
        self.assertRaises(
            ValueError, PathTurning.plan_partoff_passes,
            stock, 99.0, 100.0, 3.0, 0.2,
        )

    def testPlanPartOffNoBarRaises(self):
        # Bar ends at the part end: the kerf would run past the bar.
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        self.assertRaises(
            ValueError, PathTurning.plan_partoff_passes,
            stock, 100.0, 100.0, 3.0, 0.2,
        )

    # -- Piece 6: op-level grooving + part-off ----------------------------

    def testOpGroovingShaftB(self):
        # Shaft-B with the grooving insert: roughing 6, finishing 8
        # (bridged), grooving 3 G1s (2 plunges to X 34.0 + 1 wall
        # pass at X 34.0), part-off off.  The grooving comment
        # reports the plunges.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_B, grooving_toolbit="toolbit://Grooving_3mm"
        )
        self.assertEqual(op.ProfileStatus, "OK")
        sections = self._sections(op)
        self.assertEqual(len(sections["roughing"]), 6)
        self.assertEqual(len(sections["finishing"]), 8)
        self.assertEqual(len(sections["grooving"]), 3)
        self.assertEqual(
            [(round(x, 9), round(z, 9)) for x, z in sections["grooving"]],
            [(34.0, 46.5), (34.0, 49.5), (34.0, 46.5)],
        )
        self.assertEqual(sections["part-off"], [])
        comments = [c.toGCode() for c in op.Path.Commands
                    if c.Name not in ("G0", "G1")]
        self.assertTrue(
            any("(Turning: grooving, 1 groove, 2 plunges" in c
                for c in comments)
        )

    def testOpGroovingShaftANoop(self):
        # Shaft-A has no grooves: grooving is a skip comment, no
        # cutting moves, and no grooving tool is needed.
        _part, _job, op, _tc = self._make_op_with_tool(SHAFT_A)
        self.assertEqual(op.ProfileStatus, "OK")
        sections = self._sections(op)
        self.assertEqual(sections["grooving"], [])
        self.assertEqual(len(sections["roughing"]), 6)
        self.assertEqual(len(sections["finishing"]), 6)

    def testOpGroovingNoToolFailsLoudly(self):
        # Shaft-B with grooves but no grooving controller: loud
        # failure, not a silently uncut groove.
        _part, _job, op, _tc = self._make_op_with_tool(SHAFT_B)
        self.assertIn("Invalid", op.State)

    def testOpGroovingOffLeavesGroove(self):
        # DoGrooving off: no grooving moves; the groove stays uncut
        # and the op says so.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_B, do_grooving=False,
            grooving_toolbit="toolbit://Grooving_3mm",
        )
        self.assertEqual(op.ProfileStatus, "OK")
        self.assertEqual(self._sections(op)["grooving"], [])

    def testOpGroovingTurningInsertFailsLoudly(self):
        # A turning insert as the grooving tool has no Width: loud
        # failure, not a groove cut with an invented width.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_B, grooving_toolbit="toolbit://DCMT070208_Roughing"
        )
        self.assertIn("Invalid", op.State)

    def testOpPartOff(self):
        # Bar 110, facing off (facing would eat the part-off bar),
        # part-off at the part end: one G1 plunge to X 0 at Z 101.5.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, do_facing=False, do_partoff=True,
            grooving_toolbit="toolbit://Grooving_3mm",
            stock_length=110.0,
        )
        self.assertEqual(op.ProfileStatus, "OK")
        sections = self._sections(op)
        self.assertEqual(len(sections["roughing"]), 6)
        self.assertEqual(len(sections["finishing"]), 6)
        self.assertEqual(sections["part-off"], [(0.0, 101.5)])
        comments = [c.toGCode() for c in op.Path.Commands
                    if c.Name not in ("G0", "G1")]
        self.assertTrue(
            any("(Turning: part-off, Z=100.000 mm, kerf 100.000-103.000 mm"
                in c for c in comments)
        )

    def testOpPartOffAndFacingFailsLoudly(self):
        # Facing + part-off on an overhanging bar: facing would
        # remove the bar the part-off needs.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, do_facing=True, do_partoff=True,
            grooving_toolbit="toolbit://Grooving_3mm",
            stock_length=110.0,
        )
        self.assertIn("Invalid", op.State)

    def testOpPartOffNoBarFailsLoudly(self):
        # Bar ends at the part end: nothing to part from.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, do_facing=False, do_partoff=True,
            grooving_toolbit="toolbit://Grooving_3mm",
        )
        self.assertIn("Invalid", op.State)

    def testOpPartOffNoToolFailsLoudly(self):
        # Part-off on with no grooving controller: loud failure.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, do_facing=False, do_partoff=True,
            stock_length=110.0,
        )
        self.assertIn("Invalid", op.State)

    # -- Piece 7: threading (V-bit thread-milling) ---------------------

    def _make_threading_op(self, part_shape="cylinder", do_roughing=False,
                           do_finishing=False, do_facing=False,
                           threading_toolbit="toolbit://60degree_Vbit",
                           turning_toolbit=None):
        """A Rod-C threading op: bar D20 x 60, M20x2.5 over z 10-50.

        ``part_shape`` is "cylinder" (a plain bar, whose profile
        extraction would succeed -- threading-only skips it) or "box"
        (a non-revolved solid, whose extraction must fail when any
        other mode is on).  ``threading_toolbit`` None = no V-bit.
        """
        if part_shape == "cylinder":
            part = self.doc.addObject("Part::Cylinder", "Part")
            part.Radius = 10.0
            part.Height = 60.0
        else:
            part = self.doc.addObject("Part::Feature", "Part")
            part.Shape = Part.makeBox(60, 40, 10)
        job = PathJob.Create("Job", [part], None)
        self.doc.recompute()
        op = PathTurning.Create("Turning", parentJob=job)
        if turning_toolbit is not None:
            tool = cam_assets.get(turning_toolbit).attach_to_doc(doc=self.doc)
            tc = PathToolController.Create("TC: Test", tool, 14)
            tc.HorizFeed = 200.0 / 60.0
            tc.VertFeed = 200.0 / 60.0
            tc.HorizRapid = 1000.0 / 60.0
            tc.VertRapid = 1000.0 / 60.0
            op.ToolController = tc
        if threading_toolbit is not None:
            vtool = cam_assets.get(threading_toolbit).attach_to_doc(doc=self.doc)
            vtc = PathToolController.Create("TC: VBit", vtool, 2)
            vtc.HorizFeed = 200.0 / 60.0
            vtc.VertFeed = 200.0 / 60.0
            vtc.HorizRapid = 1000.0 / 60.0
            vtc.VertRapid = 1000.0 / 60.0
            op.ThreadingToolController = vtc
        op.DoRoughing = do_roughing
        op.DoFinishing = do_finishing
        op.DoFacing = do_facing
        op.DoGrooving = False
        op.DoPartOff = False
        op.DoThreading = True
        op.StockDiameter = 20.0
        op.StockLength = 60.0
        op.ThreadPitch = 2.5
        op.ThreadMajorDiameter = 20.0
        op.ThreadMinorDiameter = 16.93
        op.ThreadZFrom = 10.0
        op.ThreadZTo = 50.0
        op.ThreadDepthOfCut = 0.4
        op.ThreadRampTurns = 2
        self.doc.recompute()
        return part, job, op

    def testPlanThreadingRodC(self):
        # M20x2.5: 1.535 mm of radial depth at 0.4 mm/stage is 4
        # stages; the last lands exactly on the minor radius.
        stages, _note = PathTurning.plan_threading_passes(
            2.5, 10.0, 8.465, 10.0, 50.0, 0.4, 60.0, 2, 10.0)
        self.assertEqual(len(stages), 4)
        self.assertEqual(
            [round(s["tip_radius"], 9) for s in stages],
            [9.6, 9.2, 8.8, 8.465],
        )
        self.assertEqual([s["ramp_len"] for s in stages], [5.0] * 4)
        self.assertEqual([s["r_start"] for s in stages], [12.0] * 4)
        self.assertEqual(
            [(s["z_from"], s["z_to"]) for s in stages],
            [(10.0, 50.0)] * 4,
        )

    def testPlanThreadingValidations(self):
        plan = PathTurning.plan_threading_passes
        base = dict(pitch=2.5, major_r=10.0, minor_r=8.465, z_from=10.0,
                    z_to=50.0, depth_of_cut=0.4, tool_angle_deg=60.0,
                    ramp_turns=2, stock_radius=10.0)
        for bad in (
            dict(pitch=0.0),
            dict(major_r=8.0),
            dict(depth_of_cut=0.0),
            dict(tool_angle_deg=0.0),
            # A 90 deg bit cuts a 3.070 mm groove at the major
            # surface -- wider than the 2.5 mm pitch, so adjacent
            # turns would destroy the ridge.
            dict(tool_angle_deg=90.0),
            dict(ramp_turns=0),
            dict(ramp_turns=9),
            dict(stock_radius=11.0),
            dict(z_to=50.0, z_from=50.0),
        ):
            kw = dict(base)
            kw.update(bad)
            with self.assertRaises(ValueError, msg=str(bad)):
                plan(**kw)

    def testThreadingCommands(self):
        stages, _note = PathTurning.plan_threading_passes(
            2.5, 10.0, 8.465, 10.0, 50.0, 0.4, 60.0, 2, 10.0)
        stock = {"radius": 10.0, "z_from": 0.0, "z_to": 60.0}
        cmds = PathTurning.threading_commands(stages, stock, 200.0 / 60.0)
        # Park + 4 x (G0 + 3 G1 + G0) + park = 22 commands, 12 G1s.
        self.assertEqual(len(cmds), 22)
        g1s = [(c.Parameters["X"], c.Parameters["Z"])
               for c in cmds if c.Name == "G1"]
        self.assertEqual(len(g1s), 12)
        # Stage 1: ramp-in (tip descends 12 -> 9.6 over z 10-15),
        # helix at the tip (z 15-45), ramp-out (9.6 -> 12, z 45-50).
        self.assertEqual(
            [(round(x, 9), round(z, 9)) for x, z in g1s[:3]],
            [(19.2, 15.0), (19.2, 45.0), (24.0, 50.0)],
        )
        # Stage 4 lands on the minor radius (X 16.93 = 2 x 8.465).
        self.assertEqual(
            [(round(x, 9), round(z, 9)) for x, z in g1s[9:]],
            [(16.93, 15.0), (16.93, 45.0), (24.0, 50.0)],
        )
        self.assertEqual(
            PathTurning.threading_commands([], stock, 200.0 / 60.0), [])

    def testOpThreadingOnly(self):
        # Threading-only on a plain bar: the core profile comes from
        # the thread properties (the extractor is skipped), the
        # threading section has 12 G1s, nothing else is cut.
        _part, _job, op = self._make_threading_op()
        self.assertEqual(op.ProfileStatus, "OK")
        assert_profile(self, op.ProfileData, [(8.465, 0.0), (8.465, 60.0)])
        self.assertRoughly(op.MinDiameter.Value, 16.93, 0.01)
        self.assertRoughly(op.MaxDiameter.Value, 20.0, 0.01)
        sections = self._sections(op)
        self.assertEqual(len(sections["threading"]), 12)
        self.assertEqual(sections["roughing"], [])
        self.assertEqual(sections["finishing"], [])
        self.assertEqual(sections["facing"], [])
        comments = [c.toGCode() for c in op.Path.Commands
                    if c.Name not in ("G0", "G1")]
        self.assertTrue(
            any("(Turning: threading, 4 stages, pitch 2.500 mm, 16 turns "
                "per stage, V-bit 60.0 deg" in c for c in comments)
        )

    def testOpThreadingNoVBitFailsLoudly(self):
        # DoThreading on with no ThreadingToolController: loud
        # failure, not a thread cut with an invented angle.
        _part, _job, op = self._make_threading_op(
            threading_toolbit=None)
        self.assertIn("Invalid", op.State)

    def testOpThreadingTurningInsertFailsLoudly(self):
        # A turning insert as the threading tool has no
        # CuttingEdgeAngle: loud failure, not a thread cut with a
        # flat endmill's rectangular groove.
        _part, _job, op = self._make_threading_op(
            threading_toolbit="toolbit://DCMT070208_Roughing")
        self.assertIn("Invalid", op.State)

    def testOpDoRoughingFalseSkipsRoughing(self):
        # DoRoughing off with finishing on: the finishing pass runs,
        # no roughing section appears.
        _part, _job, op, _tc = self._make_op_with_tool(
            SHAFT_A, do_roughing=False, do_finishing=True,
        )
        self.assertEqual(op.ProfileStatus, "OK")
        sections = self._sections(op)
        self.assertEqual(sections["roughing"], [])
        self.assertEqual(len(sections["finishing"]), 6)

    def testOpThreadingPlusRoughingOnNonRevolvedFails(self):
        # Threading + roughing on a non-revolved solid: threading-only
        # does not apply, so the profile is extracted -- and the
        # extraction fails loudly, as it must for a helical solid
        # (Rod-C in the gate: the same path, EXTRACTION_FAILED).
        _part, _job, op = self._make_threading_op(
            part_shape="box", do_roughing=True)
        self.assertEqual(op.ProfileStatus, "EXTRACTION_FAILED")
        self.assertIn("Invalid", op.State)

    # -- Piece 10: preview plan summary (pure, recompute-cheap) -----------

    def _preview_tools(self, grooving=False, threading=False):
        tools = {"turning": {"nose_radius": 0.8},
                 "grooving": None, "threading": None}
        if grooving:
            tools["grooving"] = {"width": 3.0, "nose_radius": 0.2}
        if threading:
            tools["threading"] = {"angle_deg": 60.0}
        return tools

    def _preview_params(self, **over):
        params = {"depth_of_cut": 2.0, "finish_allowance": 0.0,
                  "do_facing": True, "do_roughing": True,
                  "do_finishing": True, "do_grooving": True,
                  "do_partoff": False, "do_threading": False,
                  "part_off_z": 0.0, "thread_pitch": 2.5,
                  "thread_major_diameter": 20.0,
                  "thread_minor_diameter": 16.93,
                  "thread_z_from": 10.0, "thread_z_to": 50.0,
                  "thread_depth_of_cut": 0.4, "thread_ramp_turns": 2}
        params.update(over)
        return params

    def testPreviewShaftADefaults(self):
        # Shaft-A, bar stock, DCMT nose 0.8: the same numbers the op
        # emits (Piece 4: roughing 6 passes, finishing 6 moves, no
        # overhang so facing is a no-op, no grooves).
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        lines = PathTurning.preview_plan_summary(
            SHAFT_A, stock, self._preview_tools(), self._preview_params()
        )
        self.assertEqual(len(lines), 6)
        self.assertTrue(lines[0].startswith("Facing: skipped - "))
        self.assertIn("no overhang", lines[0])
        self.assertEqual(
            lines[1],
            "Roughing: 6 passes, depth of cut 2.000 mm, deepest X 31.600 mm",
        )
        self.assertEqual(lines[2], "Finishing: 6 moves")
        self.assertEqual(lines[3], "Grooving: no grooves in profile")
        self.assertEqual(lines[4], "Part-off: off")
        self.assertEqual(lines[5], "Threading: off")

    def testPreviewNoTool(self):
        # No tool attached: the turning sections say so, the others
        # still report — and nothing raises.
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        tools = {"turning": None, "grooving": None, "threading": None}
        lines = PathTurning.preview_plan_summary(
            SHAFT_A, stock, tools, self._preview_params()
        )
        self.assertEqual(len(lines), 6)
        for line in lines[:3]:
            self.assertIn("needs a turning tool", line)
        self.assertEqual(lines[3], "Grooving: no grooves in profile")

    def testPreviewShaftBGrooving(self):
        # Shaft-B: 1 groove, 2 plunges + 1 wall pass with the 3 mm
        # insert (Piece 6 numbers); without the insert it says so.
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        lines = PathTurning.preview_plan_summary(
            SHAFT_B, stock, self._preview_tools(grooving=True),
            self._preview_params(),
        )
        self.assertEqual(
            lines[3],
            "Grooving: 1 groove, 2 plunges + 1 wall passes, "
            "insert width 3.000 mm",
        )
        lines = PathTurning.preview_plan_summary(
            SHAFT_B, stock, self._preview_tools(),
            self._preview_params(),
        )
        self.assertIn("need a grooving insert", lines[3])

    def testPreviewBadModeDoesNotHideOthers(self):
        # Depth of cut 0: roughing reports its error, finishing still
        # plans — one bad mode must not hide the other sections.
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        lines = PathTurning.preview_plan_summary(
            SHAFT_A, stock, self._preview_tools(),
            self._preview_params(depth_of_cut=0.0),
        )
        self.assertIn("cannot plan", lines[1])
        self.assertIn("DepthOfCut", lines[1])
        self.assertEqual(lines[2], "Finishing: 6 moves")

    def testPreviewThreading(self):
        # Threading-only on the Rod-C core profile: 4 stages, 16
        # turns per stage, pitch exact (Piece 7 numbers).
        profile = [(8.465, 0.0), (8.465, 60.0)]
        stock = {"radius": 10.0, "z_from": 0.0, "z_to": 60.0}
        tools = {"turning": None, "grooving": None,
                 "threading": {"angle_deg": 60.0}}
        params = self._preview_params(
            do_facing=False, do_roughing=False, do_finishing=False,
            do_grooving=False, do_threading=True,
        )
        lines = PathTurning.preview_plan_summary(
            profile, stock, tools, params
        )
        self.assertEqual(
            lines[5],
            "Threading: 4 stages, pitch 2.500 mm, 16 turns per stage, "
            "V-bit 60.0 deg, minor radius 8.465 mm",
        )

    def testPreviewPartOff(self):
        # Shaft-A on a 110 mm bar, part-off at Z=100: kerf 100-103
        # (Piece 6 numbers).
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 110.0}
        lines = PathTurning.preview_plan_summary(
            SHAFT_A, stock, self._preview_tools(grooving=True),
            self._preview_params(do_facing=False, do_partoff=True,
                                 part_off_z=100.0),
        )
        self.assertEqual(
            lines[4],
            "Part-off: plunge to X 0.0 at Z 100.000 mm, kerf 100.000-103.000 mm",
        )

    def testPreviewEmptyProfile(self):
        stock = {"radius": 25.0, "z_from": 0.0, "z_to": 100.0}
        lines = PathTurning.preview_plan_summary(
            [], stock, self._preview_tools(), self._preview_params()
        )
        self.assertEqual(len(lines), 1)
        self.assertIn("No profile extracted yet", lines[0])
