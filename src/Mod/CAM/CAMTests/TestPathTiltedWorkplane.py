# SPDX-License-Identifier: LGPL-2.1-or-later
#
# CAM Turning, Piece 8 (3+2 indexed machining): tilted-workplane tests
# for the Profile operation.
#
# Builds the Block-D test plate (60x40x10 mm, face milled at 30 deg tilt
# about Y; tilted-face normal (0.5, 0, 0.8660254), face plane z' = 33.660254
# in the tilted frame) and checks:
#   - the rotation generator is actually called during recompute
#   - the emitted path carries the solved A/C rotary positioning move
#     (A 30, C 90) before the first cutting move
#   - every cutting move lies in the tilted plane (D5)
#   - without TiltFace the op is unchanged (no A/C words anywhere)

import math
import unittest
from unittest import mock

import FreeCAD
import Part
import Path
import Path.Base.Generator.rotation as RotationGenerator
import Path.Main.Job as PathJob
import Path.Op.Profile as PathProfile
import Path.Tool.Controller as PathToolController
from CAMTests.PathTestUtils import PathTestBase

import numpy as np

Path.Log.setLevel(Path.Log.Level.INFO, Path.Log.thisModule())

# Block-D analytic values (CAM-Turning-Corpus.md)
TILT_NORMAL = FreeCAD.Vector(0.5, 0, 0.8660254037844387)
FACE_Z = 25.0 + 10.0 * math.cos(math.radians(30))  # 33.66025403784439


def _addViewProvider(obj):
    if FreeCAD.GuiUp:
        import Path.Op.Gui.Profile as PathProfileGui

        obj.ViewObject.Proxy = PathProfileGui.ViewProvider(obj.ViewObject)


def _block_d_solid():
    """Block-D plate: 60x40x10 mm with a 30 deg bevel at the +X top edge."""
    z_bevel = 10.0 - 10.0 * math.tan(math.radians(30))  # 4.2265
    pts = [
        FreeCAD.Vector(0, 0, 0),
        FreeCAD.Vector(60, 0, 0),
        FreeCAD.Vector(60, 0, z_bevel),
        FreeCAD.Vector(50, 0, 10),
        FreeCAD.Vector(0, 0, 10),
        FreeCAD.Vector(0, 0, 0),
    ]
    face = Part.Face(Part.makePolygon(pts))
    return face.extrude(FreeCAD.Vector(0, 40, 0))


class TestPathTiltedWorkplane(PathTestBase):
    """Unit tests for 3+2 tilted-workplane Profile (Piece 8)."""

    @classmethod
    def setUpClass(cls):
        cls.needsInit = True

    @classmethod
    def initClass(cls):
        cls.needsInit = False
        FreeCAD.ConfigSet("SuppressRecomputeRequiredDialog", "True")
        cls.doc = FreeCAD.newDocument("TestPathTiltedWorkplane")

        cls.plate = cls.doc.addObject("Part::Feature", "Plate")
        cls.plate.Shape = _block_d_solid()
        cls.doc.recompute()

        # The tilted face: the planar face whose normal is the Block-D normal
        cls.faceName = None
        for i, f in enumerate(cls.plate.Shape.Faces):
            n = f.normalAt(0, 0)
            if abs(n.x - 0.5) < 1e-6 and abs(n.y) < 1e-6 and abs(n.z - 0.8660254) < 1e-6:
                cls.faceName = "Face%d" % (i + 1)
                cls.tiltFace = f
                break
        assert cls.faceName is not None, "tilted face not found in Block-D solid"

        cls.normal = TILT_NORMAL
        cls.rotation = RotationGenerator.solve_tilt(cls.normal)["rotation"]
        cls.faceZ = cls.rotation.multVec(cls.tiltFace.CenterOfMass).z
        assert abs(cls.faceZ - FACE_Z) < 1e-6, "faceZ %r != %r" % (cls.faceZ, FACE_Z)

        cls.job = PathJob.Create("Job", [cls.plate], None)
        cls.job.GeometryTolerance.Value = 0.001

        cls.tc = PathToolController.Create("TC: 6mm Endmill", toolNumber=1)
        try:
            cls.tc.Tool.Diameter = 6.0
        except Exception:
            pass
        if hasattr(cls.job, "ToolController"):
            cls.job.ToolController = [cls.tc]

        FreeCAD.ConfigSet("SuppressRecomputeRequiredDialog", "")

    @classmethod
    def tearDownClass(cls):
        if not cls.needsInit:
            FreeCAD.closeDocument(cls.doc.Name)

    def setUp(self):
        if self.needsInit:
            self.initClass()

    def _make_profile(self, tilt=True, label="Profile"):
        profile = PathProfile.Create(label, parentJob=self.job)
        profile.Base = [(self.plate, [self.faceName])]
        profile.ToolController = self.tc
        profile.UseComp = False
        profile.Direction = "CW"
        # Depths/heights are read in the tilted frame when tilted.
        # They are expression-bound by default (StartDepth -> OpStartDepth
        # etc., and Op* is recomputed from world-Z bboxes), so a scripted
        # set must clear the bindings first — exactly what the GUI task
        # panel does when the user edits a depth (Path/Op/Gui/Base.py).
        for prop in ("StartDepth", "FinalDepth", "SafeHeight", "ClearanceHeight"):
            profile.setExpression(prop, None)
        profile.StartDepth = self.faceZ
        profile.FinalDepth = self.faceZ
        profile.StepDown = 1.0
        profile.SafeHeight = self.faceZ + 5.0
        profile.ClearanceHeight = self.faceZ + 10.0
        if tilt:
            profile.TiltFace = (self.plate, [self.faceName])
        try:
            if profile not in self.job.Operations.Group:
                self.job.Operations.addObject(profile)
        except Exception:
            pass
        _addViewProvider(profile)
        return profile

    def _cutting_points(self, commands):
        """Track the running position over G1/G2/G3 moves.

        Returns a list of (x, y, z) tilted-frame endpoints, one per
        cutting move.
        """
        pos = [None, None, None]
        points = []
        for cmd in commands:
            if cmd.Name not in ("G1", "G2", "G3"):
                continue
            for key, idx in (("X", 0), ("Y", 1), ("Z", 2)):
                if key in cmd.Parameters:
                    pos[idx] = cmd.Parameters[key]
            if None not in pos:
                points.append(tuple(pos))
        return points

    def test10_generator_called_and_rotary_move_emitted(self):
        """The rotation generator is called; A30/C90 precedes the first cut."""
        profile = self._make_profile(tilt=True, label="ProfileTilt")
        calls = []
        original = RotationGenerator.generate

        def counting(*args, **kwargs):
            calls.append(args)
            return original(*args, **kwargs)

        with mock.patch(
            "Path.Base.Generator.rotation.generate", side_effect=counting
        ):
            self.doc.recompute()

        self.assertTrue(len(calls) >= 1, "rotation.generate was never called")
        self.assertTrue(
            np.isclose(calls[0][0].x, 0.5)
            and np.isclose(calls[0][0].z, 0.8660254),
            "generate was not called with the tilted-face normal: %r" % (calls,),
        )

        commands = profile.Path.Commands
        rotary = [
            c
            for c in commands
            if c.Name == "G0" and ("A" in c.Parameters or "C" in c.Parameters)
        ]
        self.assertTrue(len(rotary) == 1, "expected 1 rotary move, got %r" % (rotary,))
        self.assertTrue(np.isclose(rotary[0].Parameters["A"], 30))
        self.assertTrue(np.isclose(rotary[0].Parameters["C"], 90))
        first_cut = next(
            i for i, c in enumerate(commands) if c.Name in ("G1", "G2", "G3")
        )
        first_rotary = next(
            i
            for i, c in enumerate(commands)
            if c.Name == "G0" and ("A" in c.Parameters or "C" in c.Parameters)
        )
        self.assertTrue(
            first_rotary < first_cut, "rotary move must precede the first cut"
        )

    def test20_cutting_moves_lie_in_tilted_plane(self):
        """D5: every cutting move lies in the tilted plane (or above it)."""
        profile = self._make_profile(tilt=True, label="ProfilePlane")
        self.doc.recompute()

        commands = profile.Path.Commands
        points = self._cutting_points(commands)
        self.assertTrue(len(points) > 0, "no cutting moves emitted")

        rot_inv = self.rotation.inverted()
        n_cut = 0
        for (x, y, z) in points:
            world = rot_inv.multVec(FreeCAD.Vector(x, y, z))
            along = self.normal.dot(world)
            # The tool never goes below the tilted face plane.
            self.assertTrue(
                along >= self.faceZ - 1e-4,
                "cutting move below the tilted face plane: %r -> %r" % ((x, y, z), along),
            )
            if abs(z - self.faceZ) < 1e-6:
                # Moves at the cut depth lie exactly in the tilted plane.
                n_cut += 1
                self.assertTrue(
                    abs(along - self.faceZ) < 1e-4,
                    "cut-depth move off the tilted plane: %r -> %r"
                    % ((x, y, z), along),
                )
        self.assertTrue(n_cut > 0, "no moves at the cut depth")

        # The traced outline is the tilted face outline: every corner of
        # the rotated face is reached by a cutting move.
        corners = [
            self.rotation.multVec(v.Point) for v in self.tiltFace.Vertexes
        ]
        for corner in corners:
            hit = any(
                abs(p[0] - corner.x) < 0.01
                and abs(p[1] - corner.y) < 0.01
                and abs(p[2] - corner.z) < 0.01
                for p in points
            )
            self.assertTrue(hit, "face corner never reached: %r" % (corner,))

    def test30_no_tilt_is_unchanged(self):
        """Without TiltFace the op emits no rotary words at all."""
        profile = self._make_profile(tilt=False, label="ProfileFlat")
        self.doc.recompute()

        commands = profile.Path.Commands
        self.assertTrue(len(commands) > 0, "no path emitted")
        rotary = [
            c
            for c in commands
            if "A" in c.Parameters or "C" in c.Parameters
        ]
        self.assertTrue(len(rotary) == 0, "unexpected rotary words: %r" % (rotary,))

    def test40_tilted_edges_fail_loudly(self):
        """Tilted workplane + edge selection fails instead of cutting Z-up."""
        profile = self._make_profile(tilt=True, label="ProfileEdge")
        # An edge of the tilted face: must fail, not silently profile Z-up.
        edge_name = None
        for i, e in enumerate(self.tiltFace.Edges):
            edge_name = "Edge%d" % (i + 1)
            break
        profile.Base = [(self.plate, [edge_name])]
        self.doc.recompute()
        commands = profile.Path.Commands
        cutting = [c for c in commands if c.Name in ("G1", "G2", "G3")]
        self.assertTrue(
            len(cutting) == 0,
            "tilted edge selection produced cutting moves instead of failing",
        )
