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

"""Mixin for insert-based lathe (turning / grooving) tool bits.

A lathe tool does not spin -- the workpiece does -- so the concrete
toolbit models override can_rotate() to False (as ToolBitProbe does:
a mixin method would lose to ToolBit.can_rotate in the MRO). That
makes get_spindle_direction() return OFF, so a toolchange never
spins a lathe tool up like a mill cutter.

The accessors below are the single place the turning kernel (Piece
3/4) reads the insert geometry from: get_nose_radius() is the nose
radius the kernel MUST use to offset the programmed path -- LibLathe
stored a nose_radius it never read and left 2,021 mm^3 uncut at the
shoulders (Piece 0.5 verdict). This piece makes the radius a real,
read, used property: the shape file carries it as a driving sketch
parameter, the toolbit round-trips it through save/reload, and the
kernel consumes it via this accessor.
"""

import FreeCAD

# LinuxCNC 9-point tool orientation (Q word): 0 = no orientation,
# 1-9 = the nine tracking-point orientations around the nose.
VALID_ORIENTATIONS = tuple(range(10))
VALID_HANDS = ("Right", "Left")


class TurningToolMixin:
    """
    Mixin class for turning tool bits.
    Provides accessors for the insert geometry the turning kernel
    consumes, and validation of the orientation properties.
    (can_rotate() lives on the concrete toolbit models, not here --
    see the module docstring.)
    """

    def get_nose_radius(self) -> FreeCAD.Units.Quantity:
        """Nose radius of the insert (the radius the kernel offsets by)."""
        return self.obj.NoseRadius

    def get_insert_angle(self) -> FreeCAD.Units.Quantity:
        """Included angle of the rhombic insert (TurningInsert only)."""
        if not hasattr(self.obj, "InsertAngle"):
            raise AttributeError(
                "This turning tool has no InsertAngle property "
                "(only TurningInsert shapes carry one)"
            )
        return self.obj.InsertAngle

    def get_clearance_angle(self) -> FreeCAD.Units.Quantity:
        """Relief angle of the insert (stored; the kernel reads it)."""
        return self.obj.ClearanceAngle

    def get_hand(self) -> str:
        """\"Right\" or \"Left\" hand tool."""
        return self.obj.Hand

    def get_orientation(self) -> int:
        """LinuxCNC 9-point tool orientation integer (0-9)."""
        return self.obj.Orientation

    def validate_turning(self) -> None:
        """Fail fast on insert geometry the kernel cannot use."""
        if self.obj.NoseRadius.Value < 0:
            raise ValueError(
                f"NoseRadius must be >= 0, got {self.obj.NoseRadius}"
            )
        if self.obj.Hand not in VALID_HANDS:
            raise ValueError(
                f"Hand must be one of {VALID_HANDS}, got {self.obj.Hand!r}"
            )
        if self.obj.Orientation not in VALID_ORIENTATIONS:
            raise ValueError(
                "Orientation must be a LinuxCNC orientation 0-9, "
                f"got {self.obj.Orientation}"
            )
        if hasattr(self.obj, "InsertAngle"):
            angle = self.obj.InsertAngle.Value
            if not 0 < angle < 180:
                raise ValueError(
                    f"InsertAngle must be between 0 and 180 deg, got {angle}"
                )
        if hasattr(self.obj, "ClearanceAngle"):
            if self.obj.ClearanceAngle.Value < 0:
                raise ValueError(
                    "ClearanceAngle must be >= 0, "
                    f"got {self.obj.ClearanceAngle}"
                )
