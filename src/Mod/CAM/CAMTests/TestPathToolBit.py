# SPDX-License-Identifier: LGPL-2.1-or-later

# ***************************************************************************
# *   Copyright (c) 2019 sliptonic <shopinthewoods@gmail.com>               *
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

from typing import cast
import os
import uuid
import pathlib
import FreeCAD
from CAMTests.PathTestUtils import PathTestWithAssets
from Path.Tool.library import Library
from Path.Tool.shape import (
    ToolBitShapeBullnose,
    ToolBitShapeGroovingInsert,
    ToolBitShapeTurningInsert,
)
from Path.Tool.toolbit import (
    ToolBit,
    ToolBitBullnose,
    ToolBitEndmill,
    ToolBitGroovingInsert,
    ToolBitTurningInsert,
)


TOOL_DIR = pathlib.Path(os.path.realpath(__file__)).parent.parent / "Tools"
SHAPE_DIR = TOOL_DIR / "Shape"
BIT_DIR = TOOL_DIR / "Bit"


class TestPathToolBit(PathTestWithAssets):
    def testGetToolBit(self):
        """Find a tool bit from file name"""
        toolbit = self.assets.get("toolbit://5mm_Endmill")
        self.assertIsInstance(toolbit, ToolBitEndmill)
        self.assertEqual(toolbit.id, "5mm_Endmill")

    def testGetLibrary(self):
        """Find a tool library from file name"""
        library = self.assets.get("toolbitlibrary://Default")
        self.assertIsInstance(library, Library)
        self.assertEqual(library.id, "Default")

    def testBullnose(self):
        """Test ToolBitBullnose basic parameters"""
        shape = self.assets.get("toolbitshape://bullnose")
        shape = cast(ToolBitShapeBullnose, shape)

        bullnose_bit = ToolBitBullnose(shape, id="mybullnose")
        self.assertEqual(bullnose_bit.get_id(), "mybullnose")

        bullnose_bit = ToolBitBullnose(shape)
        uuid.UUID(bullnose_bit.get_id())  # will raise if not valid UUID

        # Parameters should be loaded from the shape file and set on the tool bit's object
        self.assertEqual(bullnose_bit.obj.Diameter, FreeCAD.Units.Quantity("5.0 mm"))
        self.assertEqual(bullnose_bit.obj.CornerRadius, FreeCAD.Units.Quantity("1.5 mm"))

    def testToolBitPickle(self):
        """Test if ToolBit is picklable"""
        import pickle

        shape = self.assets.get("toolbitshape://bullnose")
        shape = cast(ToolBitShapeBullnose, shape)
        bullnose_bit = ToolBitBullnose(shape, id="mybullnose")
        try:
            pickled_bit = pickle.dumps(bullnose_bit)
            unpickled_bit = pickle.loads(pickled_bit)
            self.assertIsInstance(unpickled_bit, ToolBitBullnose)
            self.assertEqual(unpickled_bit.get_id(), "mybullnose")
            # Add more assertions here to check if other attributes are preserved
        except Exception as e:
            self.fail(f"ToolBit is not picklable: {e}")

    def testTurningInsert(self):
        """Turning insert shape parameters (CAM turning Piece 1)"""
        shape = self.assets.get("toolbitshape://turninginsert")
        shape = cast(ToolBitShapeTurningInsert, shape)

        bit = ToolBitTurningInsert(shape, id="myturninginsert")
        self.assertEqual(bit.get_id(), "myturninginsert")
        # Parameters loaded from the shape file and set on the tool bit
        self.assertEqual(bit.obj.NoseRadius, FreeCAD.Units.Quantity("0.8 mm"))
        self.assertEqual(bit.obj.InsertAngle, FreeCAD.Units.Quantity("55.0 deg"))
        self.assertEqual(bit.obj.ClearanceAngle, FreeCAD.Units.Quantity("7.0 deg"))
        self.assertEqual(bit.obj.EdgeLength, FreeCAD.Units.Quantity("7.75 mm"))
        self.assertEqual(bit.obj.Hand, "Right")
        self.assertEqual(bit.obj.Orientation, 3)
        # A lathe tool does not spin; the workpiece does.
        self.assertFalse(bit.can_rotate())
        # The nose radius is a real, read property -- the kernel
        # consumes it through this accessor (Piece 3/4).
        self.assertEqual(
            bit.get_nose_radius(), FreeCAD.Units.Quantity("0.8 mm")
        )
        self.assertEqual(
            bit.get_insert_angle(), FreeCAD.Units.Quantity("55.0 deg")
        )
        self.assertEqual(bit.get_hand(), "Right")
        self.assertEqual(bit.get_orientation(), 3)
        self.assertTrue(bit.summary)

    def testTurningInsertRoundTrip(self):
        """Shipped roughing bit round-trips with its nose radius intact"""
        toolbit = self.assets.get("toolbit://DCMT070208_Roughing")
        self.assertIsInstance(toolbit, ToolBitTurningInsert)
        self.assertEqual(
            toolbit.get_nose_radius(), FreeCAD.Units.Quantity("0.8 mm")
        )
        # Change the nose radius and round-trip through save/reload:
        # the VALUE must survive, not just the load.
        toolbit.obj.NoseRadius = FreeCAD.Units.Quantity("0.4 mm")
        reloaded = ToolBit.from_dict(toolbit.to_dict())
        self.assertIsInstance(reloaded, ToolBitTurningInsert)
        self.assertEqual(
            reloaded.get_nose_radius(), FreeCAD.Units.Quantity("0.4 mm")
        )
        self.assertEqual(reloaded.get_hand(), "Right")
        self.assertEqual(reloaded.get_orientation(), 3)

    def testGroovingInsert(self):
        """Grooving insert shape parameters (CAM turning Piece 1)"""
        shape = self.assets.get("toolbitshape://groovinginsert")
        shape = cast(ToolBitShapeGroovingInsert, shape)

        bit = ToolBitGroovingInsert(shape, id="mygroovinginsert")
        self.assertEqual(bit.get_id(), "mygroovinginsert")
        self.assertEqual(bit.obj.Width, FreeCAD.Units.Quantity("3.0 mm"))
        self.assertEqual(bit.obj.NoseRadius, FreeCAD.Units.Quantity("0.2 mm"))
        self.assertEqual(bit.obj.InsertLength, FreeCAD.Units.Quantity("20.0 mm"))
        self.assertEqual(bit.obj.Hand, "Right")
        self.assertEqual(bit.obj.Orientation, 3)
        self.assertFalse(bit.can_rotate())
        self.assertEqual(bit.get_width(), FreeCAD.Units.Quantity("3.0 mm"))
        self.assertEqual(
            bit.get_nose_radius(), FreeCAD.Units.Quantity("0.2 mm")
        )
        self.assertTrue(bit.summary)

    def testGroovingInsertRoundTrip(self):
        """Shipped grooving bit round-trips with width intact"""
        toolbit = self.assets.get("toolbit://Grooving_3mm")
        self.assertIsInstance(toolbit, ToolBitGroovingInsert)
        self.assertEqual(toolbit.get_width(), FreeCAD.Units.Quantity("3.0 mm"))
        toolbit.obj.Width = FreeCAD.Units.Quantity("4.0 mm")
        reloaded = ToolBit.from_dict(toolbit.to_dict())
        self.assertIsInstance(reloaded, ToolBitGroovingInsert)
        self.assertEqual(reloaded.get_width(), FreeCAD.Units.Quantity("4.0 mm"))
        self.assertEqual(
            reloaded.get_nose_radius(), FreeCAD.Units.Quantity("0.2 mm")
        )
