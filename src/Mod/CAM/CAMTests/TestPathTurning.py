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

"""Unit tests for the CAM Turning operation (Pieces 2 + 3).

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
"""

import json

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
                            toolbit="toolbit://DCMT070208_Roughing"):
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
        self.doc.recompute()
        return part, job, op, tc

    def _g1_moves(self, op):
        """(X diameter, Z) of every G1 move in the op's Path."""
        out = []
        for cmd in op.Path.Commands:
            if cmd.Name == "G1":
                out.append((cmd.Parameters["X"], cmd.Parameters["Z"]))
        return out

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
        _part, _job, op, _tc = self._make_op_with_tool(SHAFT_A)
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
            SHAFT_A, depth_of_cut=1.0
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
