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
import FreeCAD
import Path
from ...shape import ToolBitShapeGroovingInsert
from ..mixins import CuttingToolMixin, TurningToolMixin
from .base import ToolBit


class ToolBitGroovingInsert(ToolBit, CuttingToolMixin, TurningToolMixin):
    SHAPE_CLASS = ToolBitShapeGroovingInsert

    def __init__(
        self, shape: ToolBitShapeGroovingInsert, id: str | None = None, attrs=None
    ):
        Path.Log.track(f"ToolBitGroovingInsert __init__ called with shape: {shape}, id: {id}")
        super().__init__(shape, id=id, attrs=attrs)
        self._init_cutting_properties(self.obj)
        self.validate_turning()

    def get_width(self) -> FreeCAD.Units.Quantity:
        """Width of the grooving insert (the groove it cuts)."""
        return self.obj.Width

    def can_rotate(self) -> bool:
        # A lathe tool does not spin -- the workpiece does.
        # (Overridden here, as in ToolBitProbe: the mixin method would
        # lose to ToolBit.can_rotate in the MRO.)
        return False

    @property
    def summary(self) -> str:
        width = self.get_property_str("Width", "?", precision=3)
        nose_radius = self.get_property_str("NoseRadius", "?", precision=3)
        hand = self.get_property("Hand")
        return FreeCAD.Qt.translate(
            "CAM",
            f"{width} grooving insert, {nose_radius} nose radius, {hand} hand",
        )
