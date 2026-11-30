# SPDX-License-Identifier: LGPL-2.1-or-later

# ***************************************************************************
# *   Copyright (c) 2021 sliptonic <shopinthewoods@gmail.com>               *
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

import FreeCAD
import Path
import Path.Base.Generator.rotation as generator
import CAMTests.PathTestUtils as PathTestUtils
import numpy as np

Path.Log.setLevel(Path.Log.Level.INFO, Path.Log.thisModule())
Path.Log.trackModule(Path.Log.thisModule())


class TestPathRotationGenerator(PathTestUtils.PathTestBase):
    def test00(self):
        """Test relAngle function"""
        v = FreeCAD.Vector(0.5, 0.5, 0.5)
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.x), 45))
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.y), 45))
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.z), 45))

        v = FreeCAD.Vector(-0.5, 0.5, 0.5)
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.x), 135))
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.y), -45))
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.z), 45))

        v = FreeCAD.Vector(-0.5, -0.5, -0.5)
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.x), -135))
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.y), -135))
        self.assertTrue(np.isclose(generator.relAngle(v, generator.refAxis.z), -135))

    def test10(self):
        """Test Basic Rotation Generator Return"""
        v1 = FreeCAD.Vector(0.0, 0.0, 1.0)
        args = {
            "normalVector": v1,
            "aMin": -360,
            "aMax": 360,
            "cMin": -360,
            "cMax": 360,
            "compound": True,
        }

        result = generator.generate(**args)

        self.assertTrue(type(result) is list)
        self.assertTrue(len(result) == 1)
        self.assertTrue(type(result[0]) is Path.Command)

        command = result[0]
        self.assertTrue(np.isclose(command.Parameters["A"], 0))
        self.assertTrue(np.isclose(command.Parameters["C"], 0))

        args["compound"] = False
        result = generator.generate(**args)
        self.assertTrue(len(result) == 2)

        Path.Log.debug(result)

    def test20(self):
        """Test non-zero rotation"""
        v1 = FreeCAD.Vector(0.5, 0.5, 0.5)
        args = {
            "normalVector": v1,
            "aMin": -360,
            "aMax": 360,
            "cMin": -360,
            "cMax": 360,
            "compound": True,
        }

        result = generator.generate(**args)

        command = result[0]
        Path.Log.debug(command.Parameters)
        self.assertTrue(np.isclose(command.Parameters["A"], 54.736))
        self.assertTrue(np.isclose(command.Parameters["C"], 45))

        Path.Log.track(result)

    def test30(self):
        """Test A limits"""
        v1 = FreeCAD.Vector(0.5, 0.5, 0.5)

        args = {"normalVector": v1, "cMin": -360, "cMax": 360, "compound": True}

        # Constrain a axis rotation negative
        args["aMin"] = -90
        args["aMax"] = 0

        result = generator.generate(**args)
        Path.Log.debug(result)

        command = result[0]
        self.assertTrue(np.isclose(command.Parameters["A"], -54.736))
        self.assertTrue(np.isclose(command.Parameters["C"], -135))

        # Constrain a axis rotation positive
        args["aMin"] = 0
        args["aMax"] = 90

        result = generator.generate(**args)
        Path.Log.debug(result)

        command = result[0]
        self.assertTrue(np.isclose(command.Parameters["A"], 54.736))
        self.assertTrue(np.isclose(command.Parameters["C"], 45))

    def test40(self):
        """Test C limits"""
        v1 = FreeCAD.Vector(0.5, 0.5, 0.5)

        args = {"normalVector": v1, "aMin": -360, "aMax": 360, "compound": True}

        # Constrain a axis rotation negative
        args["cMin"] = -180
        args["cMax"] = 0

        result = generator.generate(**args)
        Path.Log.debug(result)

        command = result[0]
        self.assertTrue(np.isclose(command.Parameters["A"], -54.736))
        self.assertTrue(np.isclose(command.Parameters["C"], -135))

        # Constrain a axis rotation positive
        args["cMin"] = 0
        args["cMax"] = 180

        result = generator.generate(**args)
        Path.Log.debug(result)

        command = result[0]
        self.assertTrue(np.isclose(command.Parameters["A"], 54.736))
        self.assertTrue(np.isclose(command.Parameters["C"], 45))

    def test50(self):
        """Test handling of no valid solution"""
        v1 = FreeCAD.Vector(0.5, 0.5, 0.5)
        args = {
            "normalVector": v1,
            "aMin": 0,
            "aMax": 10,
            "cMin": 0,
            "cMax": 10,
            "compound": True,
        }

        self.assertRaises(ValueError, generator.generate, **args)

    def test60(self):
        """Test solve_tilt on the Block-D normal (Piece 8, D5 case)"""
        # Block-D tilted face normal: (sin30, 0, cos30)
        v1 = FreeCAD.Vector(0.5, 0, 0.8660254037844387)
        solved = generator.solve_tilt(v1)
        self.assertTrue(np.isclose(solved["A"], 30))
        self.assertTrue(np.isclose(solved["C"], 90))
        # The returned rotation maps the normal onto +Z exactly
        mapped = solved["rotation"].multVec(v1)
        self.assertTrue(np.isclose(mapped.x, 0, atol=1e-9))
        self.assertTrue(np.isclose(mapped.y, 0, atol=1e-9))
        self.assertTrue(np.isclose(mapped.z, 1, atol=1e-9))
        # generate() agrees with solve_tilt() on the same input
        commands = generator.generate(v1, compound=True)
        self.assertTrue(len(commands) == 1)
        self.assertTrue(np.isclose(commands[0].Parameters["A"], 30))
        self.assertTrue(np.isclose(commands[0].Parameters["C"], 90))

    def test61(self):
        """Test non-compound emission order is C first, then A (Piece 8)"""
        # With A first the composed rotation is Rz(C)*Rx(A), which does NOT
        # align the vector with +Z; C first composes to Rx(A)*Rz(C), which does.
        v1 = FreeCAD.Vector(0.5, 0, 0.8660254037844387)
        result = generator.generate(v1, compound=False)
        self.assertTrue(len(result) == 2)
        self.assertTrue("C" in result[0].Parameters and "A" not in result[0].Parameters)
        self.assertTrue("A" in result[1].Parameters and "C" not in result[1].Parameters)
        self.assertTrue(np.isclose(result[0].Parameters["C"], 90))
        self.assertTrue(np.isclose(result[1].Parameters["A"], 30))
        # Composing the emitted moves in order must align the normal with +Z
        rot_c = FreeCAD.Rotation(FreeCAD.Vector(0, 0, 1), result[0].Parameters["C"])
        rot_a = FreeCAD.Rotation(FreeCAD.Vector(1, 0, 0), result[1].Parameters["A"])
        mapped = rot_a.multiply(rot_c).multVec(v1)
        self.assertTrue(np.isclose(mapped.z, 1, atol=1e-9))

    def test62(self):
        """Test generate() emits no stdout output (Piece 8)"""
        import contextlib
        import io

        v1 = FreeCAD.Vector(0.5, 0, 0.8660254037844387)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            generator.generate(v1, compound=False)
            generator.generate(v1, compound=True)
        self.assertTrue(buf.getvalue() == "")
