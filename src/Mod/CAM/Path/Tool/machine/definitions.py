# SPDX-License-Identifier: LGPL-2.1-or-later

"""Builtin machine definitions shipped with the CAM workbench.

Each definition is a factory returning a Machine asset. The matching
``.fcm`` file under ``Tools/Machine/`` is GENERATED from the factory
(see ``cam-turning-piece11/gen_carvera_air_fcm.py``) so the factory
is the single source of truth; a unit test asserts the shipped file
equals the factory on every field.

Sources for the Carvera Air numbers: Makera Carvera Air product page
and the 4th Axis Module CA1-4TH listing (Core Electronics CE10417),
as recorded in ``Makera-Reference-Target.md`` (2026-11-30):
work area 300x200x130 mm, 4th-axis work area 92 mm dia x 200 mm,
200 W spindle 0-13,000 RPM closed-loop, 1/8 in (3.175 mm)
proprietary quick-change collet (not ER), manual quick-change (no
ATC; ATC upgrade kit announced Dec 2026), 30 kg, max travel speed
4000 mm/min. 4th Axis Module: harmonic drive, NEMA 17 stepper, max
rotational speed 2400 deg/min, rotary precision 0.01 deg.

Open question carried from the reference doc: whether the CA1-4TH
box includes a tailstock (Make: review says yes; the reseller
contents list says no). The definition records no tailstock until
Neal confirms it from his hardware.
"""

from .models.machine import Machine

MAKERA_CARVERA_AIR_ID = "makera-carvera-air"


def makera_carvera_air() -> Machine:
    """Makera Carvera Air (CA1) + 4th Axis Module CA1-4TH."""
    return Machine(
        label="Makera Carvera Air (CA1) + 4th Axis Module CA1-4TH",
        id=MAKERA_CARVERA_AIR_ID,
        max_power=0.2,  # 200 W spindle
        min_rpm=0,
        max_rpm=13000,
        min_feed=1,
        max_feed=4000,  # max travel speed 4000 mm/min
        kind="rotary-mill",
        spindle_axis="Z",
        rotary_axes=[
            {
                "name": "A",
                "axis_vector": [1, 0, 0],  # stock axis along X
                "max_speed_deg_min": 2400.0,
                "precision_deg": 0.01,
                "work_diameter_mm": 92.0,
                "work_length_mm": 200.0,
                "module": "CA1-4TH",
                "drive": "harmonic",
                "motor": "NEMA 17",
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


_BUILTIN_FACTORIES = {
    MAKERA_CARVERA_AIR_ID: makera_carvera_air,
}


def machine_by_id(machine_id: str):
    """Returns the builtin Machine for the id, or None if unknown."""
    factory = _BUILTIN_FACTORIES.get(machine_id)
    return factory() if factory is not None else None


def builtin_machine_ids():
    """Returns the ids of the builtin machine definitions."""
    return sorted(_BUILTIN_FACTORIES)
