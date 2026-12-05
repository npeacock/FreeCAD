# SPDX-License-Identifier: LGPL-2.1-or-later

"""Machine-model port tests (26.3).

Ports TestPathToolMachine.py from the 1.1.4 branch onto the 26.3 Machine
library. Upstream 26.3 deleted the old Machine(Asset) class (its
setters, torque curve, validate(), dump(), machine_by_id registry and
v1/v2 .fcm schema) and replaced it with the Machine dataclass library
(Machine.models.machine) + MachineFactory + validate.py, so the old
tests of that class have no new-schema equivalent and are NOT ported
here; what is ported is the Carvera Air definition and the behaviour
the makera post reads from it:

- the shipped makera-carvera-air.fcm (builtin asset store:
  Mod/CAM/Tools/Machine/makera-carvera-air.fcm) loads through the
  factory with the Piece 11 values (A 2400 deg/min unwound, spindle
  200 W / 0-13000 RPM, envelope 300x200x130 + rotary 92x200);
- the file round-trips (from_dict(to_dict())) and validates with no
  ERROR findings (the rotary-envelope extra keys on the A axis are
  reported by validate.py as an ignored-keys WARNING -- they are
  preserved by the schema's unknown_keys mechanism and read back by
  the post's stock check, so the warning is expected, not a defect);
- the post's machine helpers read the same limits the old API gave
  (_machine_rotary_max_deg_min, _machine_spindle_max_rpm,
  _machine_validate_stock) and _resolve_machine resolves the id.

Sources for the Carvera Air numbers: Makera Carvera Air product page
and the 4th Axis Module CA1-4TH listing, as recorded in the 1.1.4
definitions.py docstring (work area 300x200x130 mm, 4th-axis work
area 92 mm dia x 200 mm, 200 W spindle 0-13,000 RPM closed-loop,
max travel speed 4000 mm/min; CA1-4TH harmonic drive, NEMA 17,
max rotational speed 2400 deg/min, rotary precision 0.01 deg).
"""

import pathlib
import unittest

import FreeCAD
from Machine.models.machine import Machine, MachineFactory, WrapStrategy
from Machine.models.validate import Severity, validate_file
from Path.Post.scripts import makera_post as postprocessor

MAKERA_CARVERA_AIR_ID = "makera-carvera-air"


def _shipped_fcm():
    return (
        pathlib.Path(FreeCAD.getHomePath())
        / "Mod"
        / "CAM"
        / "Tools"
        / "Machine"
        / (MAKERA_CARVERA_AIR_ID + ".fcm")
    )


class _FakeJob(object):
    """A Job shape: only the Machine id + PostProcessor matter to
    the post's machine resolution."""

    def __init__(self, machine=""):
        self.Name = "Job"
        self.Label = "Job"
        self.Machine = machine
        self.PostProcessor = "makera"


class TestPathToolMachine(unittest.TestCase):
    def test_shipped_fcm_loads_with_carvera_air_values(self):
        fcm = _shipped_fcm()
        self.assertTrue(fcm.is_file(), "shipped fcm missing: %s" % fcm)
        air = MachineFactory.load_configuration(str(fcm))
        self.assertEqual(
            air.name, "Makera Carvera Air (CA1) + 4th Axis Module CA1-4TH"
        )
        self.assertEqual(air.manufacturer, "Makera")
        self.assertEqual(air.configuration_units, "metric")
        self.assertEqual(air.postprocessor_file_name, "makera")
        # Linear envelope: 300x200x130 mm, max travel 4000 mm/min.
        self.assertEqual(
            (air.linear_axes["X"].min_limit, air.linear_axes["X"].max_limit),
            (0, 300),
        )
        self.assertEqual(
            (air.linear_axes["Y"].min_limit, air.linear_axes["Y"].max_limit),
            (0, 200),
        )
        self.assertEqual(
            (air.linear_axes["Z"].min_limit, air.linear_axes["Z"].max_limit),
            (0, 130),
        )
        for axis_name in ("X", "Y", "Z"):
            self.assertEqual(air.linear_axes[axis_name].max_velocity, 4000)
        # Rotary A: about X, 2400 deg/min, unwound (the makera post
        # emits monotonic A across full revolutions).
        axis_a = air.rotary_axes["A"]
        self.assertEqual(
            (axis_a.rotation_vector.x, axis_a.rotation_vector.y, axis_a.rotation_vector.z),
            (1, 0, 0),
        )
        self.assertEqual(axis_a.max_velocity, 2400)
        self.assertEqual(axis_a.wrap_strategy, WrapStrategy.UNWOUND)
        # Spindle toolhead: 200 W, 0-13000 RPM.
        spindle = air.toolheads[0]
        self.assertEqual(spindle.max_power_kw, 0.2)
        self.assertEqual(spindle.min_rpm, 0)
        self.assertEqual(spindle.max_rpm, 13000)
        # Rotary envelope details ride as extra keys on the A axis.
        extra = postprocessor._machine_extra_axis_values(air, "A")
        self.assertEqual(extra["work_diameter_mm"], 92.0)
        self.assertEqual(extra["work_length_mm"], 200.0)
        self.assertEqual(extra["precision_deg"], 0.01)
        self.assertEqual(extra["module"], "CA1-4TH")
        self.assertEqual(extra["drive"], "harmonic")
        self.assertEqual(extra["motor"], "NEMA 17")

    def test_shipped_fcm_roundtrip(self):
        air = MachineFactory.load_configuration(str(_shipped_fcm()))
        restored = Machine.from_dict(air.to_dict())
        self.assertEqual(restored.name, air.name)
        self.assertEqual(
            restored.rotary_axes["A"].max_velocity,
            air.rotary_axes["A"].max_velocity,
        )
        self.assertEqual(
            restored.rotary_axes["A"].wrap_strategy,
            air.rotary_axes["A"].wrap_strategy,
        )
        self.assertEqual(restored.toolheads[0].max_rpm, 13000)
        self.assertEqual(
            restored.linear_axes["X"].max_limit,
            air.linear_axes["X"].max_limit,
        )
        # The A-axis extra keys survive the round-trip.
        self.assertEqual(
            postprocessor._machine_extra_axis_values(restored, "A"),
            postprocessor._machine_extra_axis_values(air, "A"),
        )

    def test_shipped_fcm_validates_no_errors(self):
        findings = validate_file(str(_shipped_fcm()))
        errors = [f for f in findings if f.severity is Severity.ERROR]
        self.assertEqual(errors, [])
        # The only expected finding is the ignored-keys warning for the
        # rotary-envelope extra keys on the A axis.
        warnings = [f for f in findings if f.severity is Severity.WARNING]
        self.assertTrue(
            all(f.code == "ignored-keys" for f in warnings),
            "unexpected warnings: %s" % [str(f) for f in warnings],
        )

    def test_post_machine_helpers(self):
        air = MachineFactory.load_configuration(str(_shipped_fcm()))
        self.assertEqual(
            postprocessor._machine_rotary_max_deg_min(air), 2400.0
        )
        self.assertIsNone(postprocessor._machine_rotary_max_deg_min(air, "B"))
        self.assertEqual(postprocessor._machine_spindle_max_rpm(air), 13000.0)
        self.assertIsNone(postprocessor._machine_spindle_max_rpm(None))
        self.assertIsNone(postprocessor._machine_rotary_max_deg_min(None))

    def test_post_validate_stock(self):
        air = MachineFactory.load_configuration(str(_shipped_fcm()))
        # Shaft-A stock (Piece 0 corpus): fits with room to spare.
        ok, _ = postprocessor._machine_validate_stock(air, 50.0, 100.0)
        self.assertTrue(ok)
        # Boundary: exactly the envelope fits.
        ok, _ = postprocessor._machine_validate_stock(air, 92.0, 200.0)
        self.assertTrue(ok)
        # Over diameter: refused, and the message names the limit.
        ok, messages = postprocessor._machine_validate_stock(air, 100.0, 100.0)
        self.assertFalse(ok)
        self.assertTrue(any("92" in m for m in messages))
        # Over length: refused, and the message names the limit.
        ok, messages = postprocessor._machine_validate_stock(air, 50.0, 250.0)
        self.assertFalse(ok)
        self.assertTrue(any("200" in m for m in messages))

    def test_resolve_machine_by_id(self):
        job = _FakeJob(MAKERA_CARVERA_AIR_ID)
        machine, machine_id = postprocessor._resolve_machine([job])
        self.assertIsNotNone(machine)
        self.assertEqual(machine_id, MAKERA_CARVERA_AIR_ID)
        self.assertEqual(machine.toolheads[0].max_rpm, 13000)
        # No Job, or an empty Machine, means no machine attached.
        self.assertEqual(postprocessor._resolve_machine([]), (None, ""))
        self.assertEqual(
            postprocessor._resolve_machine([_FakeJob("")]), (None, "")
        )
        # An unknown id fails loudly.
        with self.assertRaisesRegex(ValueError, "not a known machine id"):
            postprocessor._resolve_machine([_FakeJob("no-such-machine")])


if __name__ == "__main__":
    unittest.main()
