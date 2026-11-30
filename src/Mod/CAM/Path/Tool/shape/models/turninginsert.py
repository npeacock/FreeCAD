# SPDX-License-Identifier: LGPL-2.1-or-later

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

"""Insert-based turning (lathe) tool shape.

The solid is built in a tool-local frame whose origin is the nose
centre -- the programmed point (LinuxCNC tracking point P9, the same
convention the Piece 0 verifier uses: the finished surface sits at
centre minus nose radius). +X runs from the nose into the tool body
(toward the shank), XY is the plan view and Z is the thickness,
centred at 0.

The insert is an ISO 1832-style rhombic insert: NoseRadius is the
radius of the rounded nose, InsertAngle the included angle of the
rhombus (55 deg for a DCMT/DNMG-style diamond), ClearanceAngle the
insert relief angle (7 deg for a C insert). ClearanceAngle is stored
as a descriptive parameter only -- it is NOT applied to the solid
(a Pad taper would relieve the wrong face); the turning kernel reads
it in Piece 3/4. Hand is "Right" or "Left"; Orientation is the
LinuxCNC 9-point tool orientation integer (0-9), 3 for a right-hand
OD tool. The kernel derives the front/back angles (I/J) from the
insert angle, hand and orientation.
"""

import FreeCAD
from typing import Tuple, Mapping
from .base import ToolBitShape


class ToolBitShapeTurningInsert(ToolBitShape):
    name = "TurningInsert"
    aliases = ("turninginsert", "turning", "lathe")

    @classmethod
    def schema(cls) -> Mapping[str, Tuple[str, str]]:
        return {
            "NoseRadius": (
                FreeCAD.Qt.translate("ToolBitShape", "Nose radius"),
                "App::PropertyLength",
            ),
            "InsertAngle": (
                FreeCAD.Qt.translate("ToolBitShape", "Insert angle"),
                "App::PropertyAngle",
            ),
            "ClearanceAngle": (
                FreeCAD.Qt.translate("ToolBitShape", "Clearance angle"),
                "App::PropertyAngle",
            ),
            "EdgeLength": (
                FreeCAD.Qt.translate("ToolBitShape", "Insert edge length"),
                "App::PropertyLength",
            ),
            "Thickness": (
                FreeCAD.Qt.translate("ToolBitShape", "Insert thickness"),
                "App::PropertyLength",
            ),
            "Length": (
                FreeCAD.Qt.translate("ToolBitShape", "Overall tool length"),
                "App::PropertyLength",
            ),
            "ShankWidth": (
                FreeCAD.Qt.translate("ToolBitShape", "Shank width"),
                "App::PropertyLength",
            ),
            "Hand": (
                FreeCAD.Qt.translate("ToolBitShape", "Hand"),
                "App::PropertyString",
            ),
            "Orientation": (
                FreeCAD.Qt.translate("ToolBitShape", "Orientation"),
                "App::PropertyInteger",
            ),
        }

    @property
    def label(self) -> str:
        return FreeCAD.Qt.translate("ToolBitShape", "Turning insert")
