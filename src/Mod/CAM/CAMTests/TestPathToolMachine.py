# SPDX-License-Identifier: LGPL-2.1-or-later

import pathlib
import unittest
import FreeCAD
from Path.Tool.machine.definitions import (
    MAKERA_CARVERA_AIR_ID,
    builtin_machine_ids,
    machine_by_id,
    makera_carvera_air,
)
from Path.Tool.machine.models.machine import Machine


class TestPathToolMachine(unittest.TestCase):
    def setUp(self):
        self.default_machine = Machine()

    def test_initialization_defaults(self):
        self.assertEqual(self.default_machine.label, "Machine")
        self.assertAlmostEqual(self.default_machine.max_power.getValueAs("W").Value, 2000)
        self.assertAlmostEqual(self.default_machine.get_min_rpm_value(), 3000)
        self.assertAlmostEqual(self.default_machine.get_max_rpm_value(), 60000)
        self.assertAlmostEqual(self.default_machine.min_feed.getValueAs("mm/min").Value, 1)
        self.assertAlmostEqual(self.default_machine.max_feed.getValueAs("mm/min").Value, 2000)
        expected_peak_torque_rpm = 60000 / 3
        self.assertAlmostEqual(
            self.default_machine.get_peak_torque_rpm_value(),
            expected_peak_torque_rpm,
        )
        expected_max_torque_nm = 2000 * 9.5488 / expected_peak_torque_rpm
        self.assertAlmostEqual(
            self.default_machine.max_torque.getValueAs("Nm").Value,
            expected_max_torque_nm,
        )
        self.assertIsNotNone(self.default_machine.id)

    def test_initialization_custom_values(self):
        custom_machine = Machine(
            label="Custom Machine",
            max_power=5,
            min_rpm=1000,
            max_rpm=20000,
            max_torque=50,
            peak_torque_rpm=15000,
            min_feed=10,
            max_feed=5000,
            id="custom-id",
        )
        self.assertEqual(custom_machine.label, "Custom Machine")
        self.assertAlmostEqual(custom_machine.max_power.getValueAs("W").Value, 5000)
        self.assertAlmostEqual(custom_machine.get_min_rpm_value(), 1000)
        self.assertAlmostEqual(custom_machine.get_max_rpm_value(), 20000)
        self.assertAlmostEqual(custom_machine.max_torque.getValueAs("Nm").Value, 50)
        self.assertAlmostEqual(custom_machine.get_peak_torque_rpm_value(), 15000)
        self.assertAlmostEqual(custom_machine.min_feed.getValueAs("mm/min").Value, 10)
        self.assertAlmostEqual(custom_machine.max_feed.getValueAs("mm/min").Value, 5000)
        self.assertEqual(custom_machine.id, "custom-id")

    def test_initialization_custom_torque_quantity(self):
        custom_torque_machine = Machine(max_torque=FreeCAD.Units.Quantity(100, "Nm"))
        self.assertAlmostEqual(custom_torque_machine.max_torque.getValueAs("Nm").Value, 100)

    def test_validate_valid(self):
        try:
            self.default_machine.validate()
        except AttributeError as e:
            self.fail(f"Validation failed unexpectedly: {e}")

    def test_validate_missing_label(self):
        self.default_machine.label = ""
        with self.assertRaisesRegex(AttributeError, "Machine name is required"):
            self.default_machine.validate()

    def test_validate_peak_torque_rpm_greater_than_max_rpm(self):
        self.default_machine.set_peak_torque_rpm(70000)
        with self.assertRaisesRegex(AttributeError, "Peak Torque RPM.*must be less than max RPM"):
            self.default_machine.validate()

    def test_validate_max_rpm_less_than_min_rpm(self):
        self.default_machine = Machine()
        self.default_machine.set_min_rpm(4000)  # min_rpm = 4000 RPM
        self.default_machine.set_peak_torque_rpm(1000)  # peak_torque_rpm = 1000 RPM
        self.default_machine._max_rpm = 2000 / 60.0  # max_rpm = 2000 RPM (33.33 1/s)
        self.assertLess(
            self.default_machine.get_max_rpm_value(),
            self.default_machine.get_min_rpm_value(),
        )
        with self.assertRaisesRegex(AttributeError, "Max RPM must be larger than min RPM"):
            self.default_machine.validate()

    def test_validate_max_feed_less_than_min_feed(self):
        self.default_machine.set_min_feed(1000)
        self.default_machine._max_feed = 500
        with self.assertRaisesRegex(AttributeError, "Max feed must be larger than min feed"):
            self.default_machine.validate()

    def test_get_torque_at_rpm(self):
        torque_below_peak = self.default_machine.get_torque_at_rpm(10000)
        expected_peak_torque_rpm = 60000 / 3
        expected_max_torque_nm = 2000 * 9.5488 / expected_peak_torque_rpm
        expected_torque_below_peak = expected_max_torque_nm / expected_peak_torque_rpm * 10000
        self.assertAlmostEqual(torque_below_peak, expected_torque_below_peak)

        torque_at_peak = self.default_machine.get_torque_at_rpm(
            self.default_machine.get_peak_torque_rpm_value()
        )
        self.assertAlmostEqual(
            torque_at_peak,
            self.default_machine.max_torque.getValueAs("Nm").Value,
        )

        torque_above_peak = self.default_machine.get_torque_at_rpm(50000)
        expected_torque_above_peak = 2000 * 9.5488 / 50000
        self.assertAlmostEqual(torque_above_peak, expected_torque_above_peak)

    def test_set_label(self):
        self.default_machine.label = "New Label"
        self.assertEqual(self.default_machine.label, "New Label")

    def test_set_max_power(self):
        self.default_machine = Machine()
        self.default_machine.set_max_power(5, "hp")
        self.assertAlmostEqual(
            self.default_machine.max_power.getValueAs("W").Value,
            5 * 745.7,
            places=4,
        )
        with self.assertRaisesRegex(AttributeError, "Max power must be positive"):
            self.default_machine.set_max_power(0)

    def test_set_min_rpm(self):
        self.default_machine = Machine()
        self.default_machine.set_min_rpm(5000)
        self.assertAlmostEqual(self.default_machine.get_min_rpm_value(), 5000)
        with self.assertRaisesRegex(AttributeError, "Min RPM cannot be negative"):
            self.default_machine.set_min_rpm(-100)
        self.default_machine = Machine()
        self.default_machine.set_min_rpm(70000)
        self.assertAlmostEqual(self.default_machine.get_min_rpm_value(), 70000)
        self.assertAlmostEqual(self.default_machine.get_max_rpm_value(), 70001)

    def test_set_max_rpm(self):
        self.default_machine = Machine()
        self.default_machine.set_max_rpm(50000)
        self.assertAlmostEqual(self.default_machine.get_max_rpm_value(), 50000)
        with self.assertRaisesRegex(AttributeError, "Max RPM must be positive"):
            self.default_machine.set_max_rpm(0)
        self.default_machine = Machine()
        self.default_machine.set_max_rpm(2000)
        self.assertAlmostEqual(self.default_machine.get_max_rpm_value(), 2000)
        self.assertAlmostEqual(self.default_machine.get_min_rpm_value(), 1999)
        self.default_machine = Machine()
        self.default_machine.set_max_rpm(0.5)
        self.assertAlmostEqual(self.default_machine.get_max_rpm_value(), 0.5)
        self.assertAlmostEqual(self.default_machine.get_min_rpm_value(), 0)

    def test_set_min_feed(self):
        self.default_machine = Machine()
        self.default_machine.set_min_feed(500, "inch/min")
        self.assertAlmostEqual(
            self.default_machine.min_feed.getValueAs("mm/min").Value,
            500 * 25.4,
            places=4,
        )
        with self.assertRaisesRegex(AttributeError, "Min feed cannot be negative"):
            self.default_machine.set_min_feed(-10)
        self.default_machine = Machine()
        self.default_machine.set_min_feed(3000)
        self.assertAlmostEqual(self.default_machine.min_feed.getValueAs("mm/min").Value, 3000)
        self.assertAlmostEqual(self.default_machine.max_feed.getValueAs("mm/min").Value, 3001)

    def test_set_max_feed(self):
        self.default_machine = Machine()
        self.default_machine.set_max_feed(3000)
        self.assertAlmostEqual(self.default_machine.max_feed.getValueAs("mm/min").Value, 3000)
        with self.assertRaisesRegex(AttributeError, "Max feed must be positive"):
            self.default_machine.set_max_feed(0)
        self.default_machine = Machine()
        self.default_machine.set_min_feed(600)
        self.default_machine.set_max_feed(500)
        self.assertAlmostEqual(self.default_machine.max_feed.getValueAs("mm/min").Value, 500)
        self.assertAlmostEqual(self.default_machine.min_feed.getValueAs("mm/min").Value, 499)
        self.default_machine = Machine()
        self.default_machine.set_max_feed(0.5)
        self.assertAlmostEqual(self.default_machine.max_feed.getValueAs("mm/min").Value, 0.5)
        self.assertAlmostEqual(self.default_machine.min_feed.getValueAs("mm/min").Value, 0)

    def test_set_peak_torque_rpm(self):
        self.default_machine = Machine()
        self.default_machine.set_peak_torque_rpm(40000)
        self.assertAlmostEqual(self.default_machine.get_peak_torque_rpm_value(), 40000)
        with self.assertRaisesRegex(AttributeError, "Peak torque RPM cannot be negative"):
            self.default_machine.set_peak_torque_rpm(-100)

    def test_set_max_torque(self):
        self.default_machine = Machine()
        self.default_machine.set_max_torque(200, "in-lbf")
        self.assertAlmostEqual(
            self.default_machine.max_torque.getValueAs("Nm").Value,
            200 * 0.112985,
            places=4,
        )
        with self.assertRaisesRegex(AttributeError, "Max torque must be positive"):
            self.default_machine.set_max_torque(0)

    def test_dump(self):
        try:
            self.default_machine.dump(False)
        except Exception as e:
            self.fail(f"dump() method failed unexpectedly: {e}")

    # -- Piece 11: machine model v2 -------------------------------------

    def _v2_machine(self):
        return Machine(
            label="V2 Machine",
            max_power=5,
            min_rpm=1000,
            max_rpm=20000,
            max_torque=50,
            peak_torque_rpm=15000,
            min_feed=10,
            max_feed=5000,
            id="v2-id",
            kind="rotary-mill",
            spindle_axis="Z",
            rotary_axes=[
                {
                    "name": "A",
                    "axis_vector": [1, 0, 0],
                    "max_speed_deg_min": 2400.0,
                    "precision_deg": 0.01,
                    "work_diameter_mm": 92.0,
                    "work_length_mm": 200.0,
                }
            ],
            kinematics={
                "type": "cartesian-3-plus-A",
                "linear_axes": ["X", "Y", "Z"],
                "rotary_axis": "A",
                "rotary_axis_vector": [1, 0, 0],
            },
            work_envelope={
                "x_mm": 300.0,
                "y_mm": 200.0,
                "z_mm": 130.0,
                "rotary_diameter_mm": 92.0,
                "rotary_length_mm": 200.0,
            },
            post_processor="makera",
        )

    def _assert_machine_equal(self, a, b):
        # Field-wise comparison: dict equality is too strict across a
        # Quantity round-trip (4000 mm/min comes back as
        # 4000.0000000000005 through the unit conversion, and ints
        # become floats).
        self.assertEqual(a.id, b.id)
        self.assertEqual(a.label, b.label)
        self.assertEqual(a.kind, b.kind)
        self.assertEqual(a.spindle_axis, b.spindle_axis)
        self.assertEqual(a.rotary_axes, b.rotary_axes)
        self.assertEqual(a.kinematics, b.kinematics)
        self.assertEqual(a.work_envelope, b.work_envelope)
        self.assertEqual(a.post_processor, b.post_processor)
        self.assertAlmostEqual(a.max_power.getValueAs("W").Value, b.max_power.getValueAs("W").Value)
        self.assertAlmostEqual(a.get_min_rpm_value(), b.get_min_rpm_value())
        self.assertAlmostEqual(a.get_max_rpm_value(), b.get_max_rpm_value())
        self.assertAlmostEqual(a.max_torque.getValueAs("Nm").Value, b.max_torque.getValueAs("Nm").Value)
        self.assertAlmostEqual(a.get_peak_torque_rpm_value(), b.get_peak_torque_rpm_value())
        self.assertAlmostEqual(a.min_feed.getValueAs("mm/min").Value, b.min_feed.getValueAs("mm/min").Value)
        self.assertAlmostEqual(a.max_feed.getValueAs("mm/min").Value, b.max_feed.getValueAs("mm/min").Value)

    def test_v2_fields_roundtrip_dict(self):
        machine = self._v2_machine()
        restored = Machine.from_dict(machine.to_dict(), machine.id)
        self.assertEqual(restored.kind, "rotary-mill")
        self.assertEqual(restored.spindle_axis, "Z")
        self.assertEqual(restored.rotary_axes, machine.rotary_axes)
        self.assertEqual(restored.kinematics, machine.kinematics)
        self.assertEqual(restored.work_envelope, machine.work_envelope)
        self.assertEqual(restored.post_processor, "makera")
        # The SI values survive too (regression: from_dict used to
        # read stored W / 1/s as kW / RPM).
        self.assertAlmostEqual(restored.max_power.getValueAs("W").Value, 5000)
        self.assertAlmostEqual(restored.get_max_rpm_value(), 20000)
        self.assertAlmostEqual(restored.get_min_rpm_value(), 1000)
        self.assertAlmostEqual(restored.max_torque.getValueAs("Nm").Value, 50)
        self.assertAlmostEqual(restored.get_peak_torque_rpm_value(), 15000)

    def test_v2_fields_roundtrip_bytes(self):
        machine = self._v2_machine()
        restored = Machine.from_bytes(machine.to_bytes(None), machine.id, None)
        self._assert_machine_equal(restored, machine)

    def test_default_machine_roundtrip_preserves_power_and_rpm(self):
        # Regression test for the Piece 11 round-trip fix: a default
        # machine saved and reloaded used to come back as 2,000,000 W
        # and 1000 RPM.
        restored = Machine.from_dict(self.default_machine.to_dict(), "x")
        self.assertAlmostEqual(restored.max_power.getValueAs("W").Value, 2000)
        self.assertAlmostEqual(restored.get_max_rpm_value(), 60000)
        self.assertAlmostEqual(restored.get_min_rpm_value(), 3000)

    def test_v1_dict_loads_with_defaults(self):
        v1 = {
            "version": 1,
            "id": "v1-id",
            "label": "Old Machine",
            "max_power": 2000.0,
            "min_rpm": 50.0,
            "max_rpm": 1000.0,
            "max_torque": 0.95488,
            "peak_torque_rpm": 1000.0 / 3.0,
            "min_feed": 1.0,
            "max_feed": 2000.0,
        }
        machine = Machine.from_dict(v1, "v1-id")
        self.assertEqual(machine.kind, "mill")
        self.assertEqual(machine.spindle_axis, "Z")
        self.assertEqual(machine.rotary_axes, [])
        self.assertEqual(machine.kinematics, {})
        self.assertEqual(machine.work_envelope, {})
        self.assertEqual(machine.post_processor, "")
        self.assertAlmostEqual(machine.max_power.getValueAs("W").Value, 2000)
        self.assertAlmostEqual(machine.get_max_rpm_value(), 60000)
        machine.validate()

    def test_validate_bad_kind(self):
        machine = Machine(kind="laser")
        with self.assertRaisesRegex(AttributeError, "kind"):
            machine.validate()

    def test_validate_bad_spindle_axis(self):
        machine = Machine(spindle_axis="W")
        with self.assertRaisesRegex(AttributeError, "Spindle axis"):
            machine.validate()

    def test_validate_bad_envelope(self):
        machine = Machine(work_envelope={"x_mm": 0.0})
        with self.assertRaisesRegex(AttributeError, "Work envelope"):
            machine.validate()

    def test_validate_duplicate_rotary_axis(self):
        machine = Machine(
            rotary_axes=[{"name": "A"}, {"name": "A"}],
        )
        with self.assertRaisesRegex(AttributeError, "Duplicate rotary axis"):
            machine.validate()

    def test_validate_kinematics_rotary_axis_mismatch(self):
        machine = Machine(
            rotary_axes=[{"name": "A"}],
            kinematics={"rotary_axis": "B"},
        )
        with self.assertRaisesRegex(AttributeError, "no matching rotary axis"):
            machine.validate()

    def test_get_rotary_axis(self):
        machine = self._v2_machine()
        axis = machine.get_rotary_axis("A")
        self.assertEqual(axis["max_speed_deg_min"], 2400.0)
        self.assertIsNone(machine.get_rotary_axis("B"))

    def test_validate_stock_no_envelope(self):
        ok, messages = Machine().validate_stock(50.0, 100.0)
        self.assertTrue(ok)
        self.assertTrue(any("no work envelope" in m for m in messages))

    def test_carvera_air_factory_values(self):
        air = makera_carvera_air()
        self.assertEqual(air.id, MAKERA_CARVERA_AIR_ID)
        self.assertEqual(air.kind, "rotary-mill")
        self.assertEqual(air.spindle_axis, "Z")
        self.assertEqual(air.get_min_rpm_value(), 0)
        self.assertEqual(air.get_max_rpm_value(), 13000)
        self.assertAlmostEqual(air.max_power.getValueAs("W").Value, 200)
        self.assertAlmostEqual(air.max_feed.getValueAs("mm/min").Value, 4000)
        self.assertEqual(air.post_processor, "makera")
        self.assertEqual(
            air.work_envelope,
            {
                "x_mm": 300.0,
                "y_mm": 200.0,
                "z_mm": 130.0,
                "rotary_diameter_mm": 92.0,
                "rotary_length_mm": 200.0,
            },
        )
        axis_a = air.get_rotary_axis("A")
        self.assertEqual(axis_a["axis_vector"], [1, 0, 0])
        self.assertEqual(axis_a["max_speed_deg_min"], 2400.0)
        self.assertEqual(axis_a["precision_deg"], 0.01)
        self.assertEqual(axis_a["module"], "CA1-4TH")
        self.assertEqual(air.kinematics["type"], "cartesian-3-plus-A")
        air.validate()

    def test_carvera_air_validate_stock(self):
        air = makera_carvera_air()
        # Shaft-A stock (Piece 0 corpus): fits with room to spare.
        ok, _ = air.validate_stock(50.0, 100.0)
        self.assertTrue(ok)
        # Boundary: exactly the envelope fits.
        ok, _ = air.validate_stock(92.0, 200.0)
        self.assertTrue(ok)
        # Over diameter: refused, and the message names the limit.
        ok, messages = air.validate_stock(100.0, 100.0)
        self.assertFalse(ok)
        self.assertTrue(any("92" in m for m in messages))
        # Over length: refused, and the message names the limit.
        ok, messages = air.validate_stock(50.0, 250.0)
        self.assertFalse(ok)
        self.assertTrue(any("200" in m for m in messages))

    def test_machine_by_id(self):
        self.assertIn(MAKERA_CARVERA_AIR_ID, builtin_machine_ids())
        air = machine_by_id(MAKERA_CARVERA_AIR_ID)
        self.assertIsNotNone(air)
        self.assertEqual(air.get_max_rpm_value(), 13000)
        self.assertIsNone(machine_by_id("no-such-machine"))

    def test_carvera_air_fcm_matches_factory(self):
        fcm = (
            pathlib.Path(FreeCAD.getHomePath())
            / "Mod"
            / "CAM"
            / "Tools"
            / "Machine"
            / "carvera-air.fcm"
        )
        self.assertTrue(fcm.is_file(), "shipped carvera-air.fcm missing: %s" % fcm)
        shipped = Machine.from_bytes(fcm.read_bytes(), MAKERA_CARVERA_AIR_ID, None)
        self._assert_machine_equal(shipped, makera_carvera_air())


if __name__ == "__main__":
    unittest.main()
