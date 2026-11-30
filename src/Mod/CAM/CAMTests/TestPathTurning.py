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

"""Unit tests for the CAM Turning operation (Piece 2).

Covers: profile extraction exact on the Shaft-A / Shaft-B analytic
profiles (0.01 mm), diameter + stock wiring, fingerprint
re-resolution (unchanged OK / edited part fails loudly /
re-record recovers), and loud failure on a non-revolved part.
The headless gate (cam-turning-piece2/gate_piece2.py) additionally
covers the LatheAxis X case, face references, and the sketch-dimension
edit; those live there because they need corpus files / Sketcher.
"""

import json

import FreeCAD
import Part
import Path.Main.Job as PathJob
import Path.Op.Turning as PathTurning
from CAMTests.PathTestUtils import PathTestBase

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
