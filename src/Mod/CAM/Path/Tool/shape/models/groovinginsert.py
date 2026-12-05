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

"""Grooving / parting insert tool shape.

Same tool-local frame as TurningInsert: the origin is the centre of
the front face -- the programmed point -- +X runs from the front face
into the tool body (toward the shank), XY is the plan view and Z is
the thickness, centred at 0. The front face is Width wide with both
corners rounded to NoseRadius. Hand and Orientation follow the
TurningInsert convention (LinuxCNC 9-point orientation, 3 for a
right-hand OD tool).
"""

import FreeCAD
from typing import Tuple, Mapping
from .base import ToolBitShape


class ToolBitShapeGroovingInsert(ToolBitShape):
    name = "GroovingInsert"
    aliases = ("groovinginsert", "grooving", "parting")

    @classmethod
    def schema(cls) -> Mapping[str, Tuple[str, str]]:
        return {
            "Width": (
                FreeCAD.Qt.translate("ToolBitShape", "Insert width"),
                "App::PropertyLength",
            ),
            "NoseRadius": (
                FreeCAD.Qt.translate("ToolBitShape", "Nose radius"),
                "App::PropertyLength",
            ),
            "InsertLength": (
                FreeCAD.Qt.translate("ToolBitShape", "Insert length"),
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
            "ClearanceAngle": (
                FreeCAD.Qt.translate("ToolBitShape", "Clearance angle"),
                "App::PropertyAngle",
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
        return FreeCAD.Qt.translate("ToolBitShape", "Grooving insert")
