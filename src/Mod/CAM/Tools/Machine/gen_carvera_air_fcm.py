"""Generates the Carvera Air machine definition in the 26.3 Machine-library
schema (Machine.to_dict JSON) and writes it to the tree at
src/Mod/CAM/Tools/Machine/makera-carvera-air.fcm (the builtin asset-store
location: Mod/CAM/Tools/Machine/<id>.fcm, id = filename stem).

Run with FreeCADCmd (it self-locates the Machine package and writes
the .fcm next to this script):
  ./bin/FreeCADCmd src/Mod/CAM/Tools/Machine/gen_carvera_air_fcm.py

This script is the single source of truth for the shipped
makera-carvera-air.fcm: re-running it must reproduce that file
byte-identically. It is a dev-time generator, not a shipped asset
(Tools_Machine_SRCS lists the .fcm only).

Source of the numbers: the 1.1.4 factory makera_carvera_air() in
Path/Tool/machine/definitions.py (Piece 11) + the shipped v2 .fcm:
  work area 300x200x130 mm, 4th-axis work area 92 mm dia x 200 mm,
  200 W spindle 0-13,000 RPM closed-loop, 1/8 in proprietary collet,
  manual quick-change (no ATC), 30 kg, max travel speed 4000 mm/min.
  4th Axis Module CA1-4TH: harmonic drive, NEMA 17, max rotational
  speed 2400 deg/min, rotary precision 0.01 deg.

Schema mapping (old v2 -> new):
  id "makera-carvera-air" -> filename stem (the new Machine has no id
    field; the asset store and the post resolve by stem).
  label -> machine.name; manufacturer "Makera" (new).
  kind "rotary-mill" + spindle_axis "Z" -> expressed by the axes
    (3 linear + 1 rotary about X) and the description; no kind field.
  work_envelope x/y/z -> linear axis limits (X 0-300, Y 0-200, Z 0-130).
  max_feed 4000 mm/min -> linear axes' max_velocity.
  rotary_axes[0] -> rotary axis A: rotation vector X, max_velocity 2400
    deg/min, wrap_strategy UNWOUND (the makera post emits unwound A).
    work_diameter_mm / work_length_mm / precision_deg / module / drive /
    motor have no dataclass fields; they are written as extra keys on
    the A axis dict, which the schema's unknown_keys mechanism preserves
    on load and round-trip (validate.py reports them as an
    ignored-keys WARNING, not an error; the post reads them back for
    its stock-envelope check).
  max_power 0.2 kW / min_rpm 0 / max_rpm 13000 -> spindle Toolhead.
  post_processor "makera" -> postprocessor.file_name.
  kinematics type "cartesian-3-plus-A" -> kinematics.notes; rotation
    strategy NONE (the Carvera control has no DWO/TWP; the makera post
    commands A directly).
"""

import json
import pathlib
import sys

# The Machine package lives under Mod/CAM/; locate it relative to this
# script (src/Mod/CAM/Tools/Machine/) so the generator works from any
# checkout. FreeCADCmd normally puts Mod/CAM on the path already, but
# be explicit so the script also works from plain python with the
# FreeCAD module available.
_CAM_DIR = pathlib.Path(__file__).resolve().parent.parent.parent
if str(_CAM_DIR) not in sys.path:
    sys.path.insert(0, str(_CAM_DIR))

import FreeCAD  # noqa: E402
from Machine.models.machine import (  # noqa: E402
    AxisRole,
    Kinematics,
    LinearAxis,
    Machine,
    MachineFactory,
    RotaryAxis,
    RotationStrategy,
    Toolhead,
    ToolheadType,
    WrapStrategy,
)
from Machine.models.validate import Severity, validate_file  # noqa: E402

# The shipped asset this generator produces (same directory as this script).
OUT = pathlib.Path(__file__).resolve().parent / "makera-carvera-air.fcm"


def build_machine():
    return Machine(
        name="Makera Carvera Air (CA1) + 4th Axis Module CA1-4TH",
        manufacturer="Makera",
        description=(
            "Carvera Air rotary-mill (300x200x130 mm work area) with the "
            "CA1-4TH 4th-axis module (harmonic drive, NEMA 17 stepper, "
            "0.01 deg rotary precision, 92 mm dia x 200 mm work area). "
            "Spindle 200 W, 0-13000 RPM closed-loop, 1/8 in proprietary "
            "quick-change collet, manual tool change (no ATC). "
            "Post-processor: makera."
        ),
        configuration_units="metric",
        linear_axes={
            "X": LinearAxis(
                "X", FreeCAD.Vector(1, 0, 0),
                min_limit=0, max_limit=300, max_velocity=4000,
                role=AxisRole.TABLE_LINEAR,
            ),
            "Y": LinearAxis(
                "Y", FreeCAD.Vector(0, 1, 0),
                min_limit=0, max_limit=200, max_velocity=4000,
                role=AxisRole.TABLE_LINEAR,
            ),
            "Z": LinearAxis(
                "Z", FreeCAD.Vector(0, 0, 1),
                min_limit=0, max_limit=130, max_velocity=4000,
                role=AxisRole.HEAD_LINEAR,
            ),
        },
        rotary_axes={
            "A": RotaryAxis(
                "A", FreeCAD.Vector(1, 0, 0),
                min_limit=-360, max_limit=360, max_velocity=2400,
                role=AxisRole.TABLE_ROTARY,
                wrap_strategy=WrapStrategy.UNWOUND,
            ),
        },
        toolheads=[
            Toolhead(
                name="Spindle",
                toolhead_type=ToolheadType.ROTARY,
                max_power_kw=0.2,
                max_rpm=13000,
                min_rpm=0,
                tool_change="manual",
            ),
        ],
        kinematics=Kinematics(
            rotation_strategy=RotationStrategy.NONE,
            notes="cartesian-3-plus-A: linear X/Y/Z + rotary A about X",
        ),
        postprocessor_file_name="makera",
    )


def main():
    machine = build_machine()
    data = machine.to_dict()
    # Rotary-envelope details have no dataclass fields; carry them as
    # extra keys on the A axis dict (preserved via unknown_keys).
    data["machine"]["axes"]["A"].update(
        {
            "work_diameter_mm": 92.0,
            "work_length_mm": 200.0,
            "precision_deg": 0.01,
            "module": "CA1-4TH",
            "drive": "harmonic",
            "motor": "NEMA 17",
        }
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(data, f, sort_keys=True, indent=4)
        f.write("\n")

    # Verify: load back through the factory, check the values the post
    # and the tests read, and run the validator.
    loaded = MachineFactory.load_configuration(str(OUT))
    checks = {
        "name": loaded.name,
        "A_max_velocity": loaded.rotary_axes["A"].max_velocity,
        "A_wrap": loaded.rotary_axes["A"].wrap_strategy.value,
        "A_extra": {
            path[-1]: value
            for path, value in loaded.rotary_axes["A"].unknown_keys
            if len(path) == 1
        },
        "spindle_max_rpm": loaded.toolheads[0].max_rpm,
        "spindle_max_power_kw": loaded.toolheads[0].max_power_kw,
        "X_limits": [
            loaded.linear_axes["X"].min_limit,
            loaded.linear_axes["X"].max_limit,
        ],
        "Y_limits": [
            loaded.linear_axes["Y"].min_limit,
            loaded.linear_axes["Y"].max_limit,
        ],
        "Z_limits": [
            loaded.linear_axes["Z"].min_limit,
            loaded.linear_axes["Z"].max_limit,
        ],
        "postprocessor": loaded.postprocessor_file_name,
    }
    findings = validate_file(str(OUT))
    status = {
        "out": str(OUT),
        "checks": checks,
        "findings": [f.to_dict() for f in findings],
        "errors": [f.code for f in findings if f.severity is Severity.ERROR],
    }
    print("WROTE %s" % OUT)
    print(json.dumps(status, indent=2))


main()
