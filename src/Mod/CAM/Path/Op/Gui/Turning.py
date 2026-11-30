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

"""CAM Turning operation UI (Piece 10: full task panel).

Replaces the Piece 2 read-only summary page with editable sections:
profile source + lathe axis, stock, tool controllers (filtered by
what each tool can actually do — see _controller_tool_kinds), depths
and operation modes, threading parameters, spindle mode / CSS (read
from the selected tool controller, where Piece 1 put it), and a
Preview button.

Preview is recompute-cheap by construction: it plans on the CURRENT
profile only (the op's cached ProfileData, or a one-off live
extraction when nothing is cached yet) through the pure
Path.Op.Turning.preview_plan_summary() — no document recompute, no
property writes, and it runs only on the explicit Preview button,
never per keystroke or mouse move (the Design456 failure mode from
item 3 — a full recompute per mouse move — is not repeated here).

Graceful behaviour: a mode checkbox is enabled only when its tool is
selected (roughing / finishing / facing need a turning insert,
grooving / part-off a grooving insert, threading a V-bit), and the
tool combos offer only controllers whose tool has the capability the
slot needs — a milling endmill never appears in any of them.  With no
lathe tool selected the panel says so plainly and the op still
recomputes cleanly (profile extracted, no toolpath).  With a
non-revolved solid the profile extraction fails loudly: the status
label shows EXTRACTION_FAILED and the preview shows the error, never
a silently wrong profile.
"""

import json

import FreeCAD
import FreeCADGui
import Path.Op.Gui.Base as PathOpGui
import Path.Op.Turning as PathTurning
import PathScripts.PathUtils as PathUtils
from PySide import QtWidgets
from PySide.QtCore import QT_TRANSLATE_NOOP

translate = FreeCAD.Qt.translate

__title__ = "CAM Turning Operation UI"
__author__ = "Neal Peacock"
__url__ = "https://www.freecad.org"
__doc__ = "Turning operation page controller and command implementation."


def _controller_tool_kinds(tc):
    """Capabilities of a tool controller's tool, as a set.

    Read-only: resolves the tool and checks the same Proxy
    capabilities the op's _resolve_* methods require — nose radius
    (turning insert), insert width (grooving insert), cutting-edge
    angle (threading V-bit).  A grooving insert has both a width and
    a nose radius, so it reports {"grooving", "turning"}.  Returns
    the empty set when there is no controller, no tool, or the tool
    has none of the lathe capabilities (e.g. a milling endmill) —
    such a controller is offered in no turning slot.
    """
    if tc is None:
        return set()
    try:
        tool_doc = tc.Proxy.getTool(tc)
    except Exception:
        return set()
    if tool_doc is None:
        return set()
    kinds = set()
    proxy = getattr(tool_doc, "Proxy", None)
    if proxy is not None and hasattr(proxy, "get_width"):
        try:
            if proxy.get_width() is not None:
                kinds.add("grooving")
        except Exception:
            pass
    elif hasattr(tool_doc, "Width"):
        kinds.add("grooving")
    if proxy is not None and hasattr(proxy, "get_cutting_edge_angle"):
        try:
            if proxy.get_cutting_edge_angle() is not None:
                kinds.add("threading")
        except Exception:
            pass
    elif hasattr(tool_doc, "CuttingEdgeAngle"):
        kinds.add("threading")
    if proxy is not None and hasattr(proxy, "get_nose_radius"):
        try:
            if proxy.get_nose_radius() is not None:
                kinds.add("turning")
        except Exception:
            pass
    elif hasattr(tool_doc, "NoseRadius"):
        kinds.add("turning")
    return kinds


def _tool_params(tc, kind):
    """Resolved tool parameters for one controller + kind, or None.

    Mirrors the op's _resolve_* methods without touching the op:
    turning -> {"nose_radius": rn}, grooving -> {"width": w,
    "nose_radius": rn}, threading -> {"angle_deg": a}.  None when
    the controller is missing, has no tool, or lacks the capability.
    """
    if tc is None:
        return None
    try:
        tool_doc = tc.Proxy.getTool(tc)
    except Exception:
        return None
    if tool_doc is None:
        return None
    proxy = getattr(tool_doc, "Proxy", None)

    def _value(raw):
        return float(raw.Value) if hasattr(raw, "Value") else float(raw)

    try:
        if kind == "turning":
            nose = None
            if proxy is not None and hasattr(proxy, "get_nose_radius"):
                nose = proxy.get_nose_radius()
            elif hasattr(tool_doc, "NoseRadius"):
                nose = tool_doc.NoseRadius
            if nose is None:
                return None
            return {"nose_radius": _value(nose)}
        if kind == "grooving":
            width = None
            if proxy is not None and hasattr(proxy, "get_width"):
                width = proxy.get_width()
            elif hasattr(tool_doc, "Width"):
                width = tool_doc.Width
            nose = None
            if proxy is not None and hasattr(proxy, "get_nose_radius"):
                nose = proxy.get_nose_radius()
            elif hasattr(tool_doc, "NoseRadius"):
                nose = tool_doc.NoseRadius
            if width is None or nose is None:
                return None
            return {"width": _value(width), "nose_radius": _value(nose)}
        if kind == "threading":
            angle = None
            if proxy is not None and hasattr(proxy, "get_cutting_edge_angle"):
                angle = proxy.get_cutting_edge_angle()
            elif hasattr(tool_doc, "CuttingEdgeAngle"):
                angle = tool_doc.CuttingEdgeAngle
            if angle is None:
                return None
            return {"angle_deg": _value(angle)}
    except Exception:
        return None
    return None


def _qty(value, default=0.0):
    """float() of a property value (Quantity or plain number)."""
    try:
        return float(value.Value) if hasattr(value, "Value") else float(value)
    except Exception:
        return default


def _spindle_summary(tc):
    """One-line spindle mode / CSS summary for a tool controller."""
    if tc is None:
        return translate(
            "CAM_Turning", "Spindle: no tool controller selected"
        )
    mode = str(getattr(tc, "SpindleMode", "") or "")
    rpm = _qty(getattr(tc, "SpindleSpeed", 0.0))
    if mode == "Constant Surface Speed":
        speed = _qty(getattr(tc, "SurfaceSpeed", 0.0))
        max_rpm = _qty(getattr(tc, "MaxSpindleSpeed", 0.0))
        text = translate(
            "CAM_Turning",
            "Spindle: constant surface speed %.0f m/min, max %.0f RPM",
        ) % (speed, max_rpm)
    else:
        text = translate("CAM_Turning", "Spindle: fixed %.0f RPM") % rpm
    text += translate(
        "CAM_Turning",
        " — Makera post uses fixed RPM only (no G96/G97 on stock firmware)",
    )
    return text


class TaskPanelOpPage(PathOpGui.TaskPanelPage):
    """Page controller for the turning operation (Piece 10: full panel)."""

    def getForm(self):
        """getForm() ... builds the full editable panel (no .ui file)."""
        form = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(form)

        def _header(text):
            label = QtWidgets.QLabel(text)
            font = label.font()
            font.setBold(True)
            label.setFont(font)
            layout.addWidget(label)
            return label

        def _spin(minimum, maximum, step=0.1, decimals=3, suffix=" mm"):
            spin = QtWidgets.QDoubleSpinBox()
            spin.setRange(minimum, maximum)
            spin.setSingleStep(step)
            spin.setDecimals(decimals)
            if suffix:
                spin.setSuffix(suffix)
            return spin

        # -- Profile status (read-only, kept from Piece 2) --
        _header(translate("CAM_Turning", "Profile"))
        self.statusLabel = QtWidgets.QLabel()
        self.profileLabel = QtWidgets.QLabel()
        self.diameterLabel = QtWidgets.QLabel()
        self.stockLabel = QtWidgets.QLabel()
        self.warningLabel = QtWidgets.QLabel()
        for label in (
            self.statusLabel,
            self.profileLabel,
            self.diameterLabel,
            self.stockLabel,
            self.warningLabel,
        ):
            label.setWordWrap(True)
            layout.addWidget(label)

        formLayout = QtWidgets.QFormLayout()
        layout.addLayout(formLayout)
        self.latheAxisCombo = QtWidgets.QComboBox()
        self.latheAxisCombo.addItems(["Z", "X", "Y"])
        formLayout.addRow(
            translate("CAM_Turning", "Lathe axis"), self.latheAxisCombo
        )
        self.reRecordCheck = QtWidgets.QCheckBox(
            translate(
                "CAM_Turning",
                "Re-record fingerprint after intentional edit",
            )
        )
        formLayout.addRow("", self.reRecordCheck)

        # -- Stock --
        _header(translate("CAM_Turning", "Stock"))
        self.stockTypeCombo = QtWidgets.QComboBox()
        self.stockTypeCombo.addItems(["Bar", "CastProfile"])
        formLayout.addRow(
            translate("CAM_Turning", "Stock type"), self.stockTypeCombo
        )
        self.stockDiaSpin = _spin(0.0, 10000.0)
        formLayout.addRow(
            translate("CAM_Turning", "Bar diameter"), self.stockDiaSpin
        )
        self.stockLenSpin = _spin(0.0, 10000.0)
        formLayout.addRow(
            translate("CAM_Turning", "Bar length"), self.stockLenSpin
        )

        # -- Tool --
        _header(translate("CAM_Turning", "Tool"))
        self.toolCombo = QtWidgets.QComboBox()
        formLayout.addRow(
            translate("CAM_Turning", "Turning tool"), self.toolCombo
        )
        self.groovingCombo = QtWidgets.QComboBox()
        formLayout.addRow(
            translate("CAM_Turning", "Grooving tool"), self.groovingCombo
        )
        self.threadingCombo = QtWidgets.QComboBox()
        formLayout.addRow(
            translate("CAM_Turning", "Threading tool (V-bit)"),
            self.threadingCombo,
        )
        self.spindleLabel = QtWidgets.QLabel()
        self.spindleLabel.setWordWrap(True)
        layout.addWidget(self.spindleLabel)

        # -- Depths + modes --
        _header(translate("CAM_Turning", "Depths and operations"))
        self.depthSpin = _spin(0.01, 100.0)
        formLayout.addRow(
            translate("CAM_Turning", "Depth of cut"), self.depthSpin
        )
        self.allowanceSpin = _spin(0.0, 100.0)
        formLayout.addRow(
            translate("CAM_Turning", "Finish allowance"), self.allowanceSpin
        )
        self.roughCheck = QtWidgets.QCheckBox(
            translate("CAM_Turning", "Roughing")
        )
        self.finishCheck = QtWidgets.QCheckBox(
            translate("CAM_Turning", "Finishing")
        )
        self.facingCheck = QtWidgets.QCheckBox(
            translate("CAM_Turning", "Facing")
        )
        self.grooveCheck = QtWidgets.QCheckBox(
            translate("CAM_Turning", "Grooving")
        )
        self.partoffCheck = QtWidgets.QCheckBox(
            translate("CAM_Turning", "Part-off")
        )
        self.threadCheck = QtWidgets.QCheckBox(
            translate("CAM_Turning", "Threading")
        )
        for check in (
            self.roughCheck,
            self.finishCheck,
            self.facingCheck,
            self.grooveCheck,
            self.partoffCheck,
            self.threadCheck,
        ):
            formLayout.addRow("", check)
        self.partoffZSpin = _spin(0.0, 10000.0)
        formLayout.addRow(
            translate("CAM_Turning", "Part-off Z (0 = part end face)"),
            self.partoffZSpin,
        )

        # -- Threading --
        _header(translate("CAM_Turning", "Threading (M20x2.5 defaults)"))
        self.pitchSpin = _spin(0.01, 100.0)
        formLayout.addRow(
            translate("CAM_Turning", "Pitch"), self.pitchSpin
        )
        self.majorSpin = _spin(0.01, 10000.0)
        formLayout.addRow(
            translate("CAM_Turning", "Major diameter"), self.majorSpin
        )
        self.minorSpin = _spin(0.01, 10000.0)
        formLayout.addRow(
            translate("CAM_Turning", "Minor diameter"), self.minorSpin
        )
        self.zFromSpin = _spin(0.0, 10000.0)
        formLayout.addRow(
            translate("CAM_Turning", "Thread Z from"), self.zFromSpin
        )
        self.zToSpin = _spin(0.0, 10000.0)
        formLayout.addRow(
            translate("CAM_Turning", "Thread Z to"), self.zToSpin
        )
        self.threadDocSpin = _spin(0.01, 100.0)
        formLayout.addRow(
            translate("CAM_Turning", "Thread depth of cut"),
            self.threadDocSpin,
        )
        self.rampSpin = QtWidgets.QSpinBox()
        self.rampSpin.setRange(1, 99)
        self.rampSpin.setSuffix(
            translate("CAM_Turning", " turns")
        )
        formLayout.addRow(
            translate("CAM_Turning", "Ramp turns"), self.rampSpin
        )

        # -- Preview (explicit button only — never per keystroke) --
        _header(translate("CAM_Turning", "Preview"))
        self.previewButton = QtWidgets.QPushButton(
            translate("CAM_Turning", "Preview passes")
        )
        layout.addWidget(self.previewButton)
        self.previewText = QtWidgets.QPlainTextEdit()
        self.previewText.setReadOnly(True)
        self.previewText.setPlaceholderText(
            translate(
                "CAM_Turning",
                "Preview plans the passes on the current profile only "
                "— no recompute, no changes applied. Press Preview "
                "passes to run it.",
            )
        )
        layout.addWidget(self.previewText)

        layout.addStretch()
        return form

    def initPage(self, obj):
        self.setTitle("Turning - " + obj.Label)
        self.setFields(obj)

    def getTitle(self, obj):
        return translate("CAM_Turning", "Turning")

    # -- helpers ------------------------------------------------------

    def _job_controllers(self, obj):
        """Tool controllers of the parent job (read-only)."""
        try:
            job = PathUtils.findParentJob(obj)
        except Exception:
            return []
        if job is None:
            return []
        try:
            return list(job.Tools.Group)
        except Exception:
            return []

    def _fill_tool_combo(self, combo, obj, kind, current):
        """Offer only controllers whose tool can do `kind`."""
        current_name = current.Name if current is not None else ""
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(translate("CAM_Turning", "(none)"), "")
        for tc in self._job_controllers(obj):
            if kind in _controller_tool_kinds(tc):
                combo.addItem(tc.Label, tc.Name)
        if current is not None and combo.findData(current_name) < 0:
            # The op holds a controller this slot cannot use (e.g. a
            # milling tool assigned by script): keep it visible so
            # Apply round-trips it instead of silently clearing it.
            # The op itself still refuses it loudly on recompute.
            combo.addItem(
                translate("CAM_Turning", "%s (not a %s tool)")
                % (current.Label, kind),
                current_name,
            )
        combo.blockSignals(False)
        index = combo.findData(current_name)
        combo.setCurrentIndex(index if index >= 0 else 0)

    def _combo_selection(self, obj, combo):
        """Controller object for the combo's current item, or None."""
        name = combo.currentData()
        if not name:
            return None
        try:
            return obj.Document.getObject(name)
        except Exception:
            return None

    def _refresh_status(self, obj):
        """Refresh the read-only labels + mode enablement (no edits)."""
        status = str(getattr(obj, "ProfileStatus", ""))
        self.statusLabel.setText(
            translate("CAM_Turning", "Profile status: %s") % status
        )
        try:
            profile = json.loads(obj.ProfileData) if obj.ProfileData else []
        except Exception:
            profile = []
        if profile:
            self.profileLabel.setText(
                translate("CAM_Turning", "Profile: %d points, Z %.3f-%.3f mm")
                % (len(profile), profile[0][1], profile[-1][1])
            )
        else:
            self.profileLabel.setText(
                translate("CAM_Turning", "Profile: not extracted")
            )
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
        # Mode checkboxes follow their tools, and the spindle label
        # follows the turning tool — from the given controllers (the
        # op's applied ones in setFields/updateData, the combo
        # selections while the user is editing).
        self._refresh_tool_widgets(
            getattr(obj, "ToolController", None),
            getattr(obj, "GroovingToolController", None),
            getattr(obj, "ThreadingToolController", None),
            status,
        )

    def _refresh_tool_widgets(self, turning, grooving, threading, status=None):
        """Enablement + spindle label + tool warnings for given tools.

        A mode whose tool is missing is disabled (its property is left
        alone — getFields only writes enabled checkboxes, so opening
        the panel with no tool cannot silently turn a mode off).
        """
        if status is None:
            status = str(getattr(self.obj, "ProfileStatus", ""))
        has_turning = turning is not None and getattr(
            turning, "ToolNumber", 0
        ) != 0
        has_grooving = grooving is not None and getattr(
            grooving, "ToolNumber", 0
        ) != 0
        has_threading = threading is not None and getattr(
            threading, "ToolNumber", 0
        ) != 0
        self.roughCheck.setEnabled(has_turning)
        self.finishCheck.setEnabled(has_turning)
        self.facingCheck.setEnabled(has_turning)
        self.grooveCheck.setEnabled(has_grooving)
        self.partoffCheck.setEnabled(has_grooving)
        self.threadCheck.setEnabled(has_threading)
        self.spindleLabel.setText(_spindle_summary(turning))
        warnings = []
        if status in ("EXTRACTION_FAILED", "FINGERPRINT_MISMATCH", "NO_SOURCE"):
            warnings.append(
                translate(
                    "CAM_Turning",
                    "Profile extraction failed (%s) — the op refuses "
                    "to cut a possibly-wrong profile. Fix the profile "
                    "source (or re-record the fingerprint after an "
                    "intentional edit) before applying.",
                )
                % status
            )
        if not has_turning and not has_threading:
            warnings.append(
                translate(
                    "CAM_Turning",
                    "No lathe tool selected — roughing, finishing and "
                    "facing are unavailable. Select a turning tool to "
                    "enable them; the profile is still extracted.",
                )
            )
        self.warningLabel.setText("\n".join(warnings))

    def _on_tool_combo_changed(self):
        """A tool combo changed: refresh enablement + spindle label now.

        The framework's getSignalsForUpdate connection writes the
        choice to the op on Apply; this handler only updates the
        panel's own state from the combo selections, so the user sees
        the modes enable and the spindle mode the moment a tool is
        picked, not after Apply.
        """
        self._refresh_tool_widgets(
            self._combo_selection(self.obj, self.toolCombo),
            self._combo_selection(self.obj, self.groovingCombo),
            self._combo_selection(self.obj, self.threadingCombo),
        )

    def _current_profile(self, obj):
        """Cached profile, or a one-off live extraction (no recompute).

        Returns (profile, error): the cached ProfileData when present,
        else a live section of the source solid through
        extract_turning_profile — read-only, no fingerprint recorded,
        no document touched.  A non-revolved solid returns its error
        here, loudly, instead of a wrong profile.
        """
        try:
            profile = json.loads(obj.ProfileData) if obj.ProfileData else []
        except Exception:
            profile = []
        if profile:
            return [tuple(p) for p in profile], ""
        try:
            resolved = obj.Proxy._resolve_source(obj)
            shape = obj.Proxy._source_shape(resolved)
            profile = PathTurning.extract_turning_profile(
                shape, axis=str(self.latheAxisCombo.currentText())
            )
            return profile, ""
        except ValueError as exc:
            return [], str(exc)
        except Exception as exc:
            return [], str(exc)

    # -- framework interface ------------------------------------------

    def getFields(self, obj):
        """getFields(obj) ... transfers values from UI to obj's properties.

        Only enabled mode checkboxes are written: a disabled checkbox
        means its tool is missing, and writing it would silently turn
        a mode off just by opening the panel.
        """
        if obj.LatheAxis != str(self.latheAxisCombo.currentText()):
            obj.LatheAxis = str(self.latheAxisCombo.currentText())
        if obj.ReRecordFingerprint != self.reRecordCheck.isChecked():
            obj.ReRecordFingerprint = self.reRecordCheck.isChecked()
        if obj.StockType != str(self.stockTypeCombo.currentText()):
            obj.StockType = str(self.stockTypeCombo.currentText())
        if obj.StockDiameter.Value != self.stockDiaSpin.value():
            obj.StockDiameter = self.stockDiaSpin.value()
        if obj.StockLength.Value != self.stockLenSpin.value():
            obj.StockLength = self.stockLenSpin.value()

        for combo, prop in (
            (self.toolCombo, "ToolController"),
            (self.groovingCombo, "GroovingToolController"),
            (self.threadingCombo, "ThreadingToolController"),
        ):
            selected = self._combo_selection(obj, combo)
            if getattr(obj, prop) != selected:
                setattr(obj, prop, selected)

        if obj.DepthOfCut.Value != self.depthSpin.value():
            obj.DepthOfCut = self.depthSpin.value()
        if obj.FinishAllowance.Value != self.allowanceSpin.value():
            obj.FinishAllowance = self.allowanceSpin.value()
        for check, prop in (
            (self.roughCheck, "DoRoughing"),
            (self.finishCheck, "DoFinishing"),
            (self.facingCheck, "DoFacing"),
            (self.grooveCheck, "DoGrooving"),
            (self.partoffCheck, "DoPartOff"),
            (self.threadCheck, "DoThreading"),
        ):
            if check.isEnabled() and getattr(obj, prop) != check.isChecked():
                setattr(obj, prop, check.isChecked())
        if obj.PartOffZ.Value != self.partoffZSpin.value():
            obj.PartOffZ = self.partoffZSpin.value()

        if obj.ThreadPitch.Value != self.pitchSpin.value():
            obj.ThreadPitch = self.pitchSpin.value()
        if obj.ThreadMajorDiameter.Value != self.majorSpin.value():
            obj.ThreadMajorDiameter = self.majorSpin.value()
        if obj.ThreadMinorDiameter.Value != self.minorSpin.value():
            obj.ThreadMinorDiameter = self.minorSpin.value()
        if obj.ThreadZFrom.Value != self.zFromSpin.value():
            obj.ThreadZFrom = self.zFromSpin.value()
        if obj.ThreadZTo.Value != self.zToSpin.value():
            obj.ThreadZTo = self.zToSpin.value()
        if obj.ThreadDepthOfCut.Value != self.threadDocSpin.value():
            obj.ThreadDepthOfCut = self.threadDocSpin.value()
        if obj.ThreadRampTurns != self.rampSpin.value():
            obj.ThreadRampTurns = self.rampSpin.value()

    def setFields(self, obj):
        """setFields(obj) ... transfers obj's property values to UI."""
        self._refresh_status(obj)
        self._select_in_combo(self.latheAxisCombo, str(obj.LatheAxis))
        self.reRecordCheck.setChecked(bool(obj.ReRecordFingerprint))
        self._select_in_combo(self.stockTypeCombo, str(obj.StockType))
        self.stockDiaSpin.setValue(obj.StockDiameter.Value)
        self.stockLenSpin.setValue(obj.StockLength.Value)
        self._fill_tool_combo(
            self.toolCombo, obj, "turning", getattr(obj, "ToolController", None)
        )
        self._fill_tool_combo(
            self.groovingCombo, obj, "grooving",
            getattr(obj, "GroovingToolController", None),
        )
        self._fill_tool_combo(
            self.threadingCombo, obj, "threading",
            getattr(obj, "ThreadingToolController", None),
        )
        self.depthSpin.setValue(obj.DepthOfCut.Value)
        self.allowanceSpin.setValue(obj.FinishAllowance.Value)
        self.roughCheck.setChecked(bool(obj.DoRoughing))
        self.finishCheck.setChecked(bool(obj.DoFinishing))
        self.facingCheck.setChecked(bool(obj.DoFacing))
        self.grooveCheck.setChecked(bool(obj.DoGrooving))
        self.partoffCheck.setChecked(bool(obj.DoPartOff))
        self.threadCheck.setChecked(bool(obj.DoThreading))
        self.partoffZSpin.setValue(obj.PartOffZ.Value)
        self.pitchSpin.setValue(obj.ThreadPitch.Value)
        self.majorSpin.setValue(obj.ThreadMajorDiameter.Value)
        self.minorSpin.setValue(obj.ThreadMinorDiameter.Value)
        self.zFromSpin.setValue(obj.ThreadZFrom.Value)
        self.zToSpin.setValue(obj.ThreadZTo.Value)
        self.threadDocSpin.setValue(obj.ThreadDepthOfCut.Value)
        self.rampSpin.setValue(int(obj.ThreadRampTurns))
        # Re-apply enablement after the checkboxes are set: setChecked
        # on a disabled checkbox is fine, but _refresh_status must run
        # last so the enablement matches the (possibly just selected)
        # tools, not the pre-combo state.
        self._refresh_status(obj)

    def _select_in_combo(self, combo, text):
        index = combo.findText(text)
        if index >= 0:
            combo.setCurrentIndex(index)

    def getSignalsForUpdate(self, obj):
        """getSignalsForUpdate(obj) ... editing signals mark the page dirty.

        editingFinished (not valueChanged) for the spins, so typing a
        value does not touch the model per keystroke; the model is
        only written on Apply/OK.  The Preview button is NOT here —
        it has its own handler and never writes properties.
        """
        signals = []
        for spin in (
            self.stockDiaSpin,
            self.stockLenSpin,
            self.depthSpin,
            self.allowanceSpin,
            self.partoffZSpin,
            self.pitchSpin,
            self.majorSpin,
            self.minorSpin,
            self.zFromSpin,
            self.zToSpin,
            self.threadDocSpin,
        ):
            signals.append(spin.editingFinished)
        signals.append(self.rampSpin.editingFinished)
        for combo in (
            self.latheAxisCombo,
            self.stockTypeCombo,
            self.toolCombo,
            self.groovingCombo,
            self.threadingCombo,
        ):
            signals.append(combo.currentIndexChanged)
        for check in (
            self.reRecordCheck,
            self.roughCheck,
            self.finishCheck,
            self.facingCheck,
            self.grooveCheck,
            self.partoffCheck,
            self.threadCheck,
        ):
            signals.append(check.toggled)
        return signals

    def registerSignalHandlers(self, obj):
        """registerSignalHandlers(obj) ... Preview button + tool combos."""
        self.previewButton.clicked.connect(self.onPreview)
        for combo in (self.toolCombo, self.groovingCombo, self.threadingCombo):
            combo.currentIndexChanged.connect(self._on_tool_combo_changed)

    def updateData(self, obj, prop):
        """updateData(obj, prop) ... refresh labels when the op changes."""
        if prop in (
            "ProfileStatus",
            "ProfileData",
            "MinDiameter",
            "MaxDiameter",
            "StockDiameter",
            "StockLength",
            "StockType",
            "ToolController",
            "GroovingToolController",
            "ThreadingToolController",
        ):
            self._refresh_status(obj)

    def onPreview(self):
        """Preview button: plan on the CURRENT profile, no recompute.

        Reads the panel's current widget values (not yet applied) and
        the cached profile — or a one-off live extraction when nothing
        is cached — and shows the per-section pass plan.  Writes no
        properties, touches no document object, and runs the pure
        preview_plan_summary() only.  Cast stock is not previewed:
        its profile lives in the linked stock object, so the preview
        says to apply once and recompute with it instead.
        """
        obj = self.obj
        header = translate(
            "CAM_Turning",
            "Preview — current profile, panel values (not yet applied):",
        )
        if str(self.stockTypeCombo.currentText()) == "CastProfile":
            self.previewText.setPlainText(
                header
                + "\n"
                + translate(
                    "CAM_Turning",
                    "Cast stock is not previewed — apply once to "
                    "recompute with the linked cast profile.",
                )
            )
            return
        profile, error = self._current_profile(obj)
        if error:
            self.previewText.setPlainText(
                header
                + "\n"
                + translate(
                    "CAM_Turning", "Profile extraction failed: %s"
                )
                % error
            )
            return
        z_from = min(z for _r, z in profile)
        bar_length = self.stockLenSpin.value()
        stock = {
            "radius": self.stockDiaSpin.value() / 2.0,
            "z_from": z_from,
            "z_to": z_from + bar_length if bar_length > 0 else max(
                z for _r, z in profile
            ),
        }
        tools = {
            "turning": _tool_params(
                self._combo_selection(obj, self.toolCombo), "turning"
            ),
            "grooving": _tool_params(
                self._combo_selection(obj, self.groovingCombo), "grooving"
            ),
            "threading": _tool_params(
                self._combo_selection(obj, self.threadingCombo), "threading"
            ),
        }
        params = {
            "depth_of_cut": self.depthSpin.value(),
            "finish_allowance": self.allowanceSpin.value(),
            "do_facing": self.facingCheck.isChecked(),
            "do_roughing": self.roughCheck.isChecked(),
            "do_finishing": self.finishCheck.isChecked(),
            "do_grooving": self.grooveCheck.isChecked(),
            "do_partoff": self.partoffCheck.isChecked(),
            "do_threading": self.threadCheck.isChecked(),
            "part_off_z": self.partoffZSpin.value(),
            "thread_pitch": self.pitchSpin.value(),
            "thread_major_diameter": self.majorSpin.value(),
            "thread_minor_diameter": self.minorSpin.value(),
            "thread_z_from": self.zFromSpin.value(),
            "thread_z_to": self.zToSpin.value(),
            "thread_depth_of_cut": self.threadDocSpin.value(),
            "thread_ramp_turns": self.rampSpin.value(),
        }
        lines = PathTurning.preview_plan_summary(profile, stock, tools, params)
        self.previewText.setPlainText(header + "\n" + "\n".join(lines))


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
