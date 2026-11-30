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

"""CAM Turning operation UI (Piece 2: minimal command).

The full task panel (profile source, stock, tool, depths, spindle
mode, CSS) is Piece 10.  This piece only makes the op creatable from
the GUI: the standard TaskPanel framework appends the Diameters page
automatically because the op sets FeatureDiameters, and this page
shows the extracted-profile summary (read-only).
"""

import FreeCAD
import FreeCADGui
import Path.Op.Gui.Base as PathOpGui
import Path.Op.Turning as PathTurning
from PySide import QtWidgets
from PySide.QtCore import QT_TRANSLATE_NOOP

translate = FreeCAD.Qt.translate

__title__ = "CAM Turning Operation UI"
__author__ = "Neal Peacock"
__url__ = "https://www.freecad.org"
__doc__ = "Turning operation page controller and command implementation."


class TaskPanelOpPage(PathOpGui.TaskPanelPage):
    """Page controller for the turning operation (Piece 2: read-only summary)."""

    def getForm(self):
        """getForm() ... returns a small read-only summary widget."""
        form = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(form)
        self.statusLabel = QtWidgets.QLabel()
        self.profileLabel = QtWidgets.QLabel()
        self.diameterLabel = QtWidgets.QLabel()
        self.stockLabel = QtWidgets.QLabel()
        for label in (
            self.statusLabel,
            self.profileLabel,
            self.diameterLabel,
            self.stockLabel,
        ):
            label.setWordWrap(True)
            layout.addWidget(label)
        layout.addStretch()
        return form

    def initPage(self, obj):
        self.setTitle("Turning - " + obj.Label)

    def getTitle(self, obj):
        return translate("CAM_Turning", "Turning")

    def getFields(self, obj):
        """getFields(obj) ... nothing to transfer (read-only page)."""

    def setFields(self, obj):
        """setFields(obj) ... show the extracted-profile summary."""
        self.statusLabel.setText(
            translate("CAM_Turning", "Profile status: %s") % obj.ProfileStatus
        )
        try:
            import json

            profile = json.loads(obj.ProfileData) if obj.ProfileData else []
        except Exception:
            profile = []
        if profile:
            self.profileLabel.setText(
                translate("CAM_Turning", "Profile: %d points, Z %.3f-%.3f mm")
                % (len(profile), profile[0][1], profile[-1][1])
            )
        else:
            self.profileLabel.setText(translate("CAM_Turning", "Profile: not extracted"))
        self.diameterLabel.setText(
            translate("CAM_Turning", "Diameters: %.3f - %.3f mm")
            % (obj.MinDiameter.Value, obj.MaxDiameter.Value)
        )
        self.stockLabel.setText(
            translate(
                "CAM_Turning",
                "Stock: %s, diameter %.3f mm, length %.3f mm",
            )
            % (obj.StockType, obj.StockDiameter.Value, obj.StockLength.Value)
        )

    def getSignalsForUpdate(self, obj):
        """getSignalsForUpdate(obj) ... no editable fields in this piece."""
        return []


# Eclass


Command = PathOpGui.SetupOperation(
    "Turning",
    PathTurning.Create,
    TaskPanelOpPage,
    "CAM_Turning",
    QT_TRANSLATE_NOOP("CAM_Turning", "Turning"),
    QT_TRANSLATE_NOOP(
        "CAM_Turning",
        "Turning operation — extract the revolved profile and rough/finish it from bar stock",
    ),
    PathTurning.SetupProperties,
)

FreeCAD.Console.PrintLog("Loading PathTurningGui ... done\n")
