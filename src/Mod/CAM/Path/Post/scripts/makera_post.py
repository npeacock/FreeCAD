# SPDX-License-Identifier: LGPL-2.1-or-later
#
# Makera rotary-turning post-processor for FreeCAD CAM.
#
# Turns a Turning op's XZ lathe toolpath into GRBL-flavoured mill
# G-code for a Makera Carvera / Carvera Air with the 4th Axis Module
# (harmonic-drive rotary axis + 4-jaw chuck).  There is no lathe on a
# Makera: the work spins on the A axis while the milling spindle cuts
# it with a flat endmill.  This post is the mapping — see the module
# docstring below and CAM-Turning-Piece5-Results.md for the evidence.
#
# This file is part of the FreeCAD CAx development system (Neal's
# private FreeCAD work, branch tnp-v1-patches, local only).

"""Makera rotary-turning post-processor.

MAPPING (lathe kernel -> Makera mill), all dimensions in mm:

* Lathe axis Z (axial, chuck end z=0, free end z=stock end) maps to
  machine X, 1:1 plus --x-origin (work zero at the chuck face).
* Finished radius r maps to the cutter TIP height Z = --z-centre + r.
  Makera's own 4th-axis guidance sets work Z zero at the centre of
  the stock, so --z-centre defaults to 0.  Y is always 0 (the cutter
  stays centred over the rotary axis).
* The cutter is a FLAT endmill (--cutter-diameter, default 3.175 mm,
  the 1/8 in Makera standard bit), radius Rt.  Its rectangular
  footprint in the (axial, radial) plane replaces the lathe insert's
  round nose disk (radius rn).  The translation is per LEG, from the
  leg's swept region -- never per point, because a leg's two ends
  need different shifts (see Piece 5 results, section 2):

  - Axial G1 (constant nose-centre radius rc, z from z0 to z1):
    intended cut interval [min(z)-rn, max(z)+rn]; the cutter-centre
    X runs from (max(z)+rn-Rt) to (min(z)-rn+Rt); tip height is
    rc-rn.  Requires the interval to be at least 2*Rt long; a
    shorter leg (the finish approach feed) is centred on its
    interval instead, and the parse-back verifier checks the
    overhang for gouge.  Both ends carry a 0.001 mm tangency guard
    (TANGENCY_GUARD): the posted X rounds to 0.001 mm, and a tangent
    value such as 21.5875 rounds DOWN to 21.587 -- 0.0005 mm into
    the part at the shoulder plane -- so the disc is pulled 0.001 mm
    off each plane; the cost is a <= 0.001 mm sliver left at each
    shoulder corner.
  - Radial G1 (constant nose-centre z, radii rc0->rc1, facing or a
    shoulder): face plane z_f = zc-rn (stock on the +Z side, the
    Piece 0 verifier's facing convention); cutter X is z_f+Rt (the
    disc sits on the stock side of the face), plus the same 0.001 mm
    tangency guard; the tip sweeps the nose-centre radii [rc0, rc1].
  - G0 rapids move only in air: Z at clearance (tip above the stock
    radius) or X beyond the stock end + Rt.  Every G0 descent is
    asserted in air; the parse-back verifier re-checks every rapid
    for gouge.

* A axis: every cutting move is segmented into steps of
  --feed-per-rev (default 1.0 mm) of dominant-axis travel, each step
  with dA = 360 deg * step/feed-per-rev, so the X:A ratio -- and
  hence the helical pitch -- is fixed by the segment geometry,
  whatever the firmware's feed interpretation.  F on a cutting line
  is the A rate in deg/min (--a-speed, default 2400 = the module
  max).  A is absolute and increases monotonically; the workpiece
  rotates one way for the whole program.

* Threading (Piece 7): the thread is a helix at the thread pitch,
  cut with a V-bit (point tip), NOT a flat endmill and NOT a lathe
  threading cycle (G33/G76 do not exist on Makera).  A threading
  leg (axial helical pass, or a slanted helical ramp) is segmented
  by AXIAL travel only -- one G1 per pitch of X, dA = 360 deg per
  segment -- so the pitch is exact by construction (dX/dA = pitch),
  whatever the tip descent.  The V-bit tip is a point: unlike the
  flat endmill there is no Rt offset and no tangency guard on a
  threading leg (the groove is centred on the helix).  Threading
  legs are recognised by the "(Turning: threading, ...)" section
  comment; the pitch and the V-bit angle come from the op
  (ThreadPitch + ThreadingToolController), not from --feed-per-rev.
  A program mixing turning and threading sections is refused
  loudly: it would need a mid-program tool change (insert -> V-bit)
  and this post does one tool per program.

* Spindle: M3 S fixed RPM only (from the ToolController's
  SpindleSpeed, default 10000, clamped by --spindle-max, default
  13000 = the Carvera Air ceiling, safe on both machines).  The
  ToolController's SpindleMode must be Fixed RPM and SpindleDir
  Forward: CSS (G96/G97) and reverse (M4) do not exist on Makera
  and fail loudly here.  Tool change M6 T1..T6 (Carvera ATC slots);
  anything else fails loudly.  Airflow M7 on / M9 off (M7/M9 are
  airflow on Makera, NOT coolant -- there is no M8).  Program end
  M30 (a no-op on the Carvera) after M5 + G28 clearance.

WORDS EMITTED (and only these): G0, G1, G17, G21, G28, G90, M3, M5,
M6, M7, M9, M30, plus X/Y/Z/A/F/S/T words and (...) comments.  Every
word is on Makera's Supported Codes page (wiki.makera.com/en/
supported-codes, verified 2026-11-30) except the A axis word itself,
which that page does not tabulate but which is proven by Makera's
own VCarve Wrap X2A post, the Fusion Carvera.cps A moves, and the
4th-axis console commands (enable_4th / check_4th).  Deliberately
NOT emitted: G94 (the community FreeCAD post emits it, but it is
absent from Makera's stock list), G96/G97, G71/G70, G33/G76, G95,
M4, M8, M0/M1/M2, G98/G99.

The VCarve Wrap X2A concept informs this post only by contrast:
Wrap X2A wraps a flat X design ONTO the A axis (X becomes rotation,
for engraving a cylinder).  This post does the opposite: the turning
profile's axial coordinate STAYS on X, and rotation is ADDED (A
turns while X feeds) -- that is what makes a turned cylinder rather
than a wrapped engraving.

LIMITS (loud failures, not silent wrong code): slanted legs (tapers
and discretised curves -- the offset math for them is recorded in
the Piece 5 results as the follow-on, but no taper gate exists yet,
so the post refuses them); axial legs whose interval the cutter
cannot cover are centred (see above); cast stock is supported only
through the rapid-inferred stock envelope; one tool per program.

MACHINE (Piece 11): if the Job carries a Machine id
(Job.Machine, e.g. "makera-carvera-air"), the post reads its limits
from the machine asset -- spindle ceiling, A-axis max rate, and the
work envelope, which the stock is validated against (stock over the
envelope is refused, not posted). Precedence: CLI arg > machine >
module default, so a program posted with no machine attached is
byte-identical to Piece 5. Only builtin machine ids resolve; an
unknown id fails loudly.

SURFACE (Sim4th Piece 4): a rotational Surface op (ScanType
Rotational) is posted by a separate pass-through path: its
commands are already mill XYZ+A moves, so they are kept as
emitted -- only the F units are converted (the op emits F in
FreeCAD per-second units, numerically deg/s on rotary lines;
the post x60s it to deg/min), the A-rate is clamped to the
machine max, and a sawtooth (single-step |dA| > 180 deg on a
cutting line) is refused loudly instead of re-wrapped.  The
stock envelope is validated from the Job stock's swept
diameter and length.  The Turning path is untouched by this
addition.
"""

import argparse
import datetime
import math

import FreeCAD

TOOLTIP = """
Generate rotary G-code for a Makera Carvera / Carvera Air
with the 4th Axis Module from a Turning operation or a
rotational Surface operation.
import makera_post
makera_post.export(object, "/path/to/file.nc")
"""

# ---------------------------------------------------------------------------
# Globals set customization preferences (grbl_post shape)
# ---------------------------------------------------------------------------

OUTPUT_COMMENTS = True
OUTPUT_HEADER = True
SHOW_EDITOR = False

PRECISION = 3            # decimals for X/Z (mm)
PRECISION_A = 2          # decimals for A (deg, the module resolves 0.01)
UNITS = "G21"
UNIT_FORMAT = "mm"
UNIT_SPEED_FORMAT = "mm/min"

# Makera machine limits (research doc, verified 2026-11-30):
#   A axis max 2400 deg/min, 0.01 deg resolution, harmonic drive.
#   Spindle: Carvera 15000 RPM, Carvera Air 13000 RPM (200 W).
#   4th Axis work envelope: dia 92 x 240 mm (Carvera) / 200 mm (Air).
A_MAX_DEG_MIN = 2400.0
SPINDLE_MAX_CARVERA = 15000.0
SPINDLE_MAX_AIR = 13000.0
ATC_SLOTS = 6

# Defaults for the post arguments.
DEF_CUTTER_DIAMETER = 3.175   # 1/8 in flat endmill, Makera standard bit
DEF_FEED_PER_REV = 1.0        # mm of dominant-axis travel per A revolution
DEF_A_SPEED = 2400.0          # deg/min (module max)
DEF_SPINDLE = 10000.0         # RPM when the ToolController asks for none
DEF_SPINDLE_MAX = 13000.0     # Air ceiling: safe on both machines
DEF_Z_CENTRE = 0.0            # work Z zero at the rotary-axis centreline
DEF_X_ORIGIN = 0.0            # lathe z=0 (chuck face) maps to machine X=0
DEF_CLEARANCE = 2.0           # mm above the stock radius for air moves

# Kernel constants this post relies on when inferring the stock from
# the rapids (Turning.py: _ROUGH_CLEARANCE = 2.0, _ROUGH_PARK_Z =
# 10.0 -- the kernel rapids at stock radius + 2 and parks at stock
# end + 10).  The post prefers the op's StockDiameter/StockLength
# and cross-checks the inference against them.
KERNEL_CLEARANCE = 2.0
KERNEL_PARK_Z = 10.0

# Tangency guard (mm) on every leg end that places the cutter disc
# exactly tangent to a profile plane (axial leg ends, radial leg
# face).  The posted X is rounded to 0.001 mm, and a tangent value
# such as 21.5875 mm rounds DOWN to 21.587 -- 0.0005 mm INTO the
# part -- which the parse-back verifier (rightly) reads as a gouge
# at the shoulder plane.  The guard pulls the disc 0.001 mm off the
# plane, so after rounding it still clears by >= 0.0005 mm; the cost
# is a <= 0.001 mm sliver left at each shoulder corner (conservative:
# it leaves material, it never removes part material).
TANGENCY_GUARD = 0.001

PREAMBLE = "G21 G90 G17\n"
POSTAMBLE = "M9\nM5\nG28\nM30\n"

# Parser arguments list & definition (grbl_post shape).
parser = argparse.ArgumentParser(prog="makera", add_help=False)
parser.add_argument("--header", action="store_true",
                    help="output headers (default)")
parser.add_argument("--no-header", action="store_true",
                    help="suppress header output")
parser.add_argument("--comments", action="store_true",
                    help="output comment (default)")
parser.add_argument("--no-comments", action="store_true",
                    help="suppress comment output")
parser.add_argument("--no-show-editor", action="store_true",
                    help="don't pop up editor (default headless)")
parser.add_argument("--cutter-diameter", default=str(DEF_CUTTER_DIAMETER),
                    help="flat endmill diameter in mm (default 3.175)")
parser.add_argument("--feed-per-rev", default=str(DEF_FEED_PER_REV),
                    help="mm of travel per A revolution (default 1.0)")
parser.add_argument("--a-speed", default=None,
                    help="A-axis rate in deg/min (default: the attached "
                    "machine's rotary max, else 2400)")
parser.add_argument("--spindle", default=None,
                    help="spindle RPM, overrides the ToolController")
parser.add_argument("--spindle-max", default=None,
                    help="spindle RPM ceiling (default: the attached "
                    "machine's max RPM, else 13000, Air)")
parser.add_argument("--z-centre", default=str(DEF_Z_CENTRE),
                    help="work Z of the rotary-axis centreline (default 0)")
parser.add_argument("--x-origin", default=str(DEF_X_ORIGIN),
                    help="machine X of lathe z=0 (default 0)")
parser.add_argument("--clearance", default=str(DEF_CLEARANCE),
                    help="air clearance above the stock radius (default 2)")
TOOLTIP_ARGS = parser.format_help()


def _sanitize_comment(text):
    """G-code comments must be printable ASCII with no nested parens."""
    out = []
    for ch in str(text):
        if ch == "(" or ch == ")":
            out.append(" ")
        elif 32 <= ord(ch) < 127:
            out.append(ch)
        else:
            out.append("-")
    return "".join(out).strip()


# ---------------------------------------------------------------------------
# Pure translation core (no FreeCAD calls -- unit-testable under FreeCADCmd)
# ---------------------------------------------------------------------------

def segment_move(x0, tip0, x1, tip1, a0, feed_per_rev, a_speed):
    """Segment a cutting move into feed-per-rev steps with A rotation.

    Returns a list of (x, tip, a, f) endpoints, starting AFTER
    (x0, tip0, a0): each step advances the dominant axis by at most
    feed_per_rev and rotates A by 360 deg per feed_per_rev of travel,
    so the helical pitch is feed_per_rev whatever the firmware's
    feed interpretation.  A increases monotonically; f is the A rate.
    """
    dx = x1 - x0
    dt = tip1 - tip0
    length = max(abs(dx), abs(dt))
    if length < 1e-12:
        return []
    n = max(1, int(math.ceil(length / float(feed_per_rev))))
    step_len = length / n
    da = 360.0 * step_len / float(feed_per_rev)
    out = []
    for i in range(1, n + 1):
        t = float(i) / n
        out.append((x0 + dx * t, tip0 + dt * t, a0 + da * i,
                    float(a_speed)))
    return out


def segment_thread(x0, tip0, x1, tip1, a0, pitch, a_speed):
    """Segment a threading move into one-turn steps at the thread pitch.

    Returns a list of (x, tip, a, f) endpoints, starting AFTER
    (x0, tip0, a0): each step advances X by at most ``pitch`` and
    rotates A by 360 deg per ``pitch`` of X travel, so the X:A ratio
    -- the thread pitch -- is exact by construction, whatever the
    firmware's feed interpretation and whatever the tip descent
    (the helical ramps descend while X advances).  The tip is
    interpolated linearly.  A increases monotonically (A always
    rotates the same way, even if X runs chuck-ward); f is the A
    rate.  Segmenting by dominant-axis travel (segment_move) would
    be wrong here: on a ramp the tip descent can exceed the X travel,
    and the A ratio would then follow the descent instead of the
    pitch.
    """
    dx = x1 - x0
    dt = tip1 - tip0
    if abs(dx) < 1e-12:
        return []
    n = max(1, int(math.ceil(abs(dx) / float(pitch))))
    step = dx / n
    da = 360.0 * abs(step) / float(pitch)
    out = []
    for i in range(1, n + 1):
        t = float(i) / n
        out.append((x0 + dx * t, tip0 + dt * t, a0 + da * i,
                    float(a_speed)))
    return out


class Translator:
    """Translate one Turning op's lathe commands to Makera mill moves.

    Inputs are plain values (rn, stock radius/end, cutter diameter,
    ...).  ``translate()`` takes the op's Path.Command list as
    (name, params) tuples and returns (lines, stats).  Lines are
    G-code text without header/postamble; stats carries the totals
    the gate asserts on (segments, total A rotation, estimated
    minutes, max tip, min tip).
    """

    EPS = 1e-9

    def __init__(self, rn, stock_radius, stock_end,
                 cutter_diameter=DEF_CUTTER_DIAMETER,
                 feed_per_rev=DEF_FEED_PER_REV,
                 a_speed=DEF_A_SPEED,
                 z_centre=DEF_Z_CENTRE, x_origin=DEF_X_ORIGIN,
                 clearance=DEF_CLEARANCE,
                 thread_angle=None, thread_pitch=None,
                 a_speed_max=A_MAX_DEG_MIN):
        self.rn = float(rn)
        self.stock_radius = float(stock_radius)
        self.stock_end = float(stock_end)
        self.rt = float(cutter_diameter) / 2.0
        self.feed_per_rev = float(feed_per_rev)
        self.a_speed = float(a_speed)
        self.z_centre = float(z_centre)
        self.x_origin = float(x_origin)
        self.clearance = float(clearance)
        # Threading (Piece 7): None = turning mode (flat endmill,
        # nose-radius legs).  A threading op passes the V-bit angle
        # and the thread pitch; threading legs then use the
        # point-tip mapping and the pitch-driven segmentation, and
        # the turning feed-per-rev overlap rule does not apply
        # (there are no turning legs in a threading program).
        self.thread_angle = (
            None if thread_angle is None else float(thread_angle)
        )
        self.thread_pitch = (
            None if thread_pitch is None else float(thread_pitch)
        )
        self.a_speed_max = float(a_speed_max)
        if self.thread_angle is not None and not (
            0.0 < self.thread_angle < 180.0
        ):
            raise ValueError(
                "Makera post: V-bit angle %.3f deg is outside 0-180"
                % self.thread_angle
            )
        if self.thread_pitch is not None and self.thread_pitch <= 0:
            raise ValueError(
                "Makera post: thread pitch must be > 0 (got %.3f mm)"
                % self.thread_pitch
            )
        if self.rn < 0:
            raise ValueError("Makera post: nose radius must be >= 0")
        if self.rt <= 0:
            raise ValueError("Makera post: cutter diameter must be > 0")
        if self.feed_per_rev <= 0:
            raise ValueError("Makera post: feed-per-rev must be > 0")
        if self.thread_pitch is None and \
                self.feed_per_rev > 2.0 * self.rt:
            raise ValueError(
                "Makera post: feed-per-rev %.3f mm exceeds the cutter "
                "diameter %.3f mm -- successive revolutions would not "
                "overlap and the turned surface would be a helical "
                "groove" % (self.feed_per_rev, 2.0 * self.rt))
        if self.a_speed <= 0 or self.a_speed > self.a_speed_max:
            raise ValueError(
                "Makera post: A speed %.1f deg/min is outside 0-%.0f"
                % (self.a_speed, self.a_speed_max))
        # State: current cutter-tip position (machine X, tip height
        # above the centreline) and absolute A.  None = not placed.
        self.x = None
        self.tip = None
        self.a = 0.0
        self.lines = []
        self.cut_segments = 0
        self.total_a = 0.0
        self.y_emitted = False

    # -- formatting ------------------------------------------------------
    def _f(self, v):
        s = format(float(v), ".%df" % PRECISION)
        return "0" if s in ("-0.000", "-0.00", "-0.0") else s

    def _fa(self, v):
        s = format(float(v), ".%df" % PRECISION_A)
        return "0" if s in ("-0.00", "-0.0") else s

    # -- air moves -------------------------------------------------------
    @property
    def clearance_tip(self):
        return self.stock_radius + self.clearance

    @property
    def x_plunge(self):
        """X where a Z descent is in air: disc clear of the stock end."""
        return self.stock_end + self.rt + 0.5

    @property
    def x_park(self):
        return self.stock_end + KERNEL_PARK_Z

    def _emit_g0(self, x, tip):
        """G0 to (x, tip), routed via clearance height if needed.

        The move is emitted as up-to-three G0 lines (rise to
        clearance, X traverse, descend).  The descent is asserted in
        air: either the tip stays above the stock radius, or the
        disc's x-range clears the stock end.  Y=0 is emitted on the
        first G0 of the program.
        """
        x = float(x) + self.x_origin
        tip = float(tip)
        if self.x is None:
            # Program start: the machine is wherever it is; rise first.
            self.lines.append(self._g0_line(x, self.clearance_tip))
            self.x, self.tip = x, self.clearance_tip
        if abs(self.tip - self.clearance_tip) > self.EPS:
            self.lines.append(self._g0_line(self.x, self.clearance_tip))
            self.tip = self.clearance_tip
        if abs(self.x - x) > self.EPS:
            self.lines.append(self._g0_line(x, self.clearance_tip))
            self.x = x
        if abs(self.tip - tip) > self.EPS:
            if tip < self.stock_radius - self.EPS and \
                    (x - self.rt) < self.stock_end - self.EPS:
                raise ValueError(
                    "Makera post: G0 descent to tip %.3f mm at X %.3f "
                    "would cut stock (disc overlaps the stock end "
                    "%.3f) -- the air-move assumption is violated"
                    % (tip, x, self.stock_end))
            self.lines.append(self._g0_line(x, tip))
            self.tip = tip

    def _g0_line(self, x, tip):
        if not self.y_emitted:
            self.y_emitted = True
            return "G0 X%s Y0.000 Z%s" % (
                self._f(x), self._f(self.z_centre + tip))
        return "G0 X%s Z%s" % (
            self._f(x), self._f(self.z_centre + tip))

    # -- cutting moves ---------------------------------------------------
    def _emit_cut(self, x1, tip1, thread_pitch=None):
        """Segmented G1 (with A) from the current position to (x1, tip1).

        A threading move (thread_pitch given) is segmented by axial
        travel at the thread pitch (segment_thread) -- the X:A ratio
        is the pitch.  A turning move is segmented by dominant-axis
        travel at feed-per-rev (segment_move).
        """
        if self.x is None or self.tip is None:
            raise ValueError(
                "Makera post: cutting move with no current position -- "
                "a G0 entry is missing")
        x1 = float(x1) + self.x_origin
        tip1 = float(tip1)
        if tip1 < -self.EPS:
            raise ValueError(
                "Makera post: tip height %.3f mm below the rotary axis"
                % tip1)
        if thread_pitch is not None:
            if tip1 <= 0:
                raise ValueError(
                    "Makera post: threading tip radius %.3f mm must be "
                    "> 0 -- the V-bit tip never reaches the axis"
                    % tip1)
            segs = segment_thread(self.x, self.tip, x1, tip1, self.a,
                                  thread_pitch, self.a_speed)
        else:
            segs = segment_move(self.x, self.tip, x1, tip1, self.a,
                                self.feed_per_rev, self.a_speed)
        for (x, tip, a, f) in segs:
            self.lines.append(
                "G1 X%s Z%s A%s F%.0f"
                % (self._f(x), self._f(self.z_centre + tip),
                   self._fa(a), f))
            self.a = a           # A is absolute and monotonic: the
            self.total_a = a     # next cut continues from here.
            self.cut_segments += 1
        self.x, self.tip = x1, tip1

    # -- leg translation -------------------------------------------------
    def _axial_leg(self, rc, z0, z1):
        """Axial G1 -> (x_start, tip, x_end).  See module docstring."""
        tip = rc - self.rn
        if tip < -self.EPS:
            raise ValueError(
                "Makera post: axial leg at nose radius %.3f mm with "
                "nose radius %.3f mm puts the tip below the axis"
                % (rc, self.rn))
        lo = min(z0, z1) - self.rn
        hi = max(z0, z1) + self.rn
        if hi - lo >= 2.0 * self.rt - self.EPS:
            return (hi - self.rt - TANGENCY_GUARD, tip,
                    lo + self.rt + TANGENCY_GUARD)
        # Short leg (the finish approach feed): the disc cannot fit
        # the interval, so centre it on the interval -- the disc then
        # covers [lo, hi] with equal overhang each side, and the
        # parse-back verifier checks the overhang for gouge.
        mid = 0.5 * (lo + hi)
        return (mid, tip, mid)

    def _radial_leg(self, zc, rc0, rc1):
        """Radial G1 -> (x, tip_from, tip_to).  See module docstring."""
        zf = zc - self.rn
        return (zf + self.rt + TANGENCY_GUARD, rc0, rc1)

    def _leg_entry(self, kind, leg):
        """Entry point (x, tip) for a leg reached via air (after a G0)."""
        if kind == "axial":
            x_start, tip, _x_end = leg
            return (self.x_plunge, tip)
        if kind == "thread":
            # Threading: the leg starts at its own X with the tip at
            # the leg's start radius -- above the bar surface for a
            # ramp-in (r_start = stock radius + clearance), so the
            # G0 entry is in air.  NOT x_plunge: that point is past
            # the stock end and the thread starts inside the bar.
            z0, rc0, _z1, _rc1 = leg
            return (z0, rc0)
        # Radial: the leg starts at its own X with the tip at the
        # leg's start radius (above the stock for facing).
        x, tip_from, _tip_to = leg
        return (x, tip_from)

    def translate(self, items):
        """Translate lathe command items to Makera G-code lines.

        ``items``: list of (name, params) with name "G0"/"G1" and
        params {"X": diameter, "Z": z} (F ignored -- the Makera feed
        is the A rate), or ("comment", text).  Section comments
        ("(Turning: facing/roughing/finishing/grooving/part-off/
        threading, ...)") set the section; radial legs are only
        legal in facing/finishing.  Grooving/part-off legs are
        refused loudly (Piece 6): the grooving insert's rectangular
        footprint needs a groove-aware translation the post does not
        have yet — the radial-leg translation would face-mill a slot
        at the wrong place, so the post refuses instead of
        mistranslating.  Threading legs (axial helical pass or
        slanted helical ramp, Piece 7) are segmented at the thread
        pitch with the V-bit point-tip mapping -- no Rt offset, no
        tangency guard.  Returns (lines, stats).
        """
        # Pass 1: walk the lathe positions, building legs.  A G1's
        # start is the previous G0/G1 endpoint (the op always opens
        # with a park G0, so a start always exists).
        legs = []          # (kind, leg, section) per G1, in order
        actions = []       # ("comment", text) | ("air", leg|None) | ("leg", idx)
        section = None
        last = None        # (rc, z) lathe position
        leg_index = 0
        pending_g0 = 0     # G0s seen since the last emitted action
        for item in items:
            name, params = item
            if name == "comment":
                text = params
                for key in ("facing", "roughing", "finishing",
                            "grooving", "part-off", "threading"):
                    if "(Turning: %s," % key in text:
                        section = key
                actions.append(("comment", text))
                continue
            if name not in ("G0", "G1"):
                raise ValueError(
                    "Makera post: unsupported lathe command %r -- this "
                    "post only translates G0/G1 turning paths" % name)
            rc = float(params["X"]) / 2.0
            z = float(params["Z"])
            if name == "G0":
                pending_g0 += 1
                last = (rc, z)
                continue
            # G1 leg from `last` to (rc, z).
            if last is None:
                raise ValueError(
                    "Makera post: cutting move with no preceding "
                    "positioning move")
            leg = self._classify_leg(last, (rc, z), section)
            legs.append(leg)
            if pending_g0:
                actions.append(("air", leg_index))
                pending_g0 = 0
            actions.append(("leg", leg_index))
            leg_index += 1
            last = (rc, z)
        if pending_g0:
            actions.append(("air", None))

        # Pass 2: emit.
        for action in actions:
            if action[0] == "comment":
                self.lines.append(
                    "(%s)" % _sanitize_comment(action[1]))
                continue
            if action[0] == "air":
                leg_idx = action[1]
                if leg_idx is None:
                    self._emit_g0(self.x_park, self.clearance_tip)
                else:
                    kind, leg = legs[leg_idx]
                    entry = self._leg_entry(kind, leg)
                    self._emit_g0(entry[0], entry[1])
                continue
            kind, leg = legs[action[1]]
            if kind == "thread":
                z0, rc0, z1, rc1 = leg
                if self.thread_pitch is None:
                    raise ValueError(
                        "Makera post: threading leg (z %.3f -> %.3f mm, "
                        "tip %.3f -> %.3f mm) with no thread pitch -- "
                        "post a threading op with its V-bit tool"
                        % (z0, z1, rc0, rc1))
                if self.x is None:
                    self._emit_g0(z0, rc0)
                elif (abs(self.x - z0 - self.x_origin) > self.EPS
                        or abs(self.tip - rc0) > self.EPS):
                    # Transition (a helical move at the thread pitch
                    # to the leg start -- the previous leg ended
                    # elsewhere).
                    self._emit_cut(z0, rc0, self.thread_pitch)
                self._emit_cut(z1, rc1, self.thread_pitch)
            elif kind == "axial":
                x_start, tip, x_end = leg
                if self.x is None:
                    self._emit_g0(self.x_plunge, tip)
                elif (abs(self.x - x_start) > self.EPS
                        or abs(self.tip - tip) > self.EPS):
                    # Transition (a cutting move at cutting height):
                    # the previous leg ended elsewhere -- e.g. the
                    # radial leg's tip vs the next axial leg's tip.
                    self._emit_cut(x_start, tip)
                self._emit_cut(x_end, tip)
            else:
                x, tip_from, tip_to = leg
                if self.x is None:
                    self._emit_g0(x, tip_from)
                elif (abs(self.x - x) > self.EPS
                        or abs(self.tip - tip_from) > self.EPS):
                    self._emit_cut(x, tip_from)
                self._emit_cut(x, tip_to)
        # Park at the end of the op.
        self._emit_g0(self.x_park, self.clearance_tip)
        stats = {
            "cut_segments": self.cut_segments,
            "total_a_deg": self.total_a,
            "est_minutes": self.total_a / self.a_speed
            if self.a_speed > 0 else 0.0,
        }
        return self.lines, stats

    def _classify_leg(self, start, end, section):
        """A lathe G1 from start=(rc0, z0) to end=(rc1, z1) ->
        ("axial", (x_start, tip, x_end)) or
        ("radial", (x, tip_from, tip_to)) or
        ("thread", (z0, rc0, z1, rc1)).  Slanted legs are refused
        loudly: the offset math for tapers is recorded in the Piece 5
        results as the follow-on, but no taper gate exists yet --
        EXCEPT in the threading section, where a slanted leg is a
        helical ramp (Piece 7) and is legal.
        """
        (rc0, z0), (rc1, z1) = start, end
        if section in ("grooving", "part-off"):
            # Piece 6: grooving/part-off legs use the rectangular
            # grooving insert, not the turning insert's nose disk —
            # neither the axial nor the radial translation applies.
            # Refuse loudly; a groove-aware post translation is the
            # follow-on, not a silent mistranslation.
            raise ValueError(
                "Makera post: %s leg (nose radius %.3f -> %.3f mm, "
                "z %.3f -> %.3f mm) -- grooving and part-off are not "
                "posted yet, see Piece 6 results"
                % (section, rc0, rc1, z0, z1))
        if section == "threading":
            # Piece 7: an axial leg is the helical pass at the stage
            # tip, a slanted leg is a helical ramp (tip descends
            # while X advances at the thread pitch).  A pure radial
            # leg would be a V-bit plunge -- it cuts a dent, not a
            # groove -- so it is refused, not mistranslated.  The
            # point-tip mapping is applied at emission: the leg is
            # carried as (z0, rc0, z1, rc1), lathe coordinates, with
            # no Rt offset and no tangency guard (the groove is
            # centred on the helix).
            if self.thread_pitch is None:
                raise ValueError(
                    "Makera post: threading leg (nose radius %.3f -> "
                    "%.3f mm, z %.3f -> %.3f mm) with no thread pitch "
                    "-- post a threading op with its V-bit tool"
                    % (rc0, rc1, z0, z1))
            drc = rc1 - rc0
            dz = z1 - z0
            if abs(dz) < self.EPS:
                raise ValueError(
                    "Makera post: radial leg in the threading section "
                    "(tip %.3f -> %.3f mm at z %.3f mm) -- threading "
                    "uses helical ramps, not radial plunges"
                    % (rc0, rc1, z0))
            return ("thread", (z0, rc0, z1, rc1))
        drc = rc1 - rc0
        dz = z1 - z0
        if abs(drc) > self.EPS and abs(dz) > self.EPS:
            raise ValueError(
                "Makera post: slanted leg (nose radius %.3f -> %.3f "
                "mm, z %.3f -> %.3f mm) -- tapers and curves are not "
                "posted yet, see Piece 5 results"
                % (rc0, rc1, z0, z1))
        if abs(dz) >= abs(drc):
            # Axial: constant nose-centre radius.
            if abs(drc) > self.EPS:
                raise ValueError(
                    "Makera post: near-axial leg changes radius by "
                    "%.4f mm -- refusing an ambiguous leg" % drc)
            return ("axial", self._axial_leg(rc0, z0, z1))
        # Radial: constant nose-centre z.
        if section not in ("facing", "finishing"):
            raise ValueError(
                "Makera post: radial leg in the %s section -- radial "
                "moves are only expected in facing/finishing"
                % (section,))
        return ("radial", self._radial_leg(z0, rc0, rc1))


class SurfaceTranslator:
    """Pass-through translator for one Surface rotational op.

    A Surface op's commands are already mill XYZ+A moves -- there is
    no lathe geometry to translate, so unlike Translator this class
    keeps the emitted positions and only converts the units and
    enforces the machine limits:
    * F is converted from the op's per-second convention to per-minute
      (x60) on every G1 that carries F.  The op emits F in FreeCAD
      internal velocity units; on a line carrying the rotary word the
      value is numerically a deg/s rate, on a line without it a mm/s
      linear rate -- x60 converts both to per-minute, exactly the step
      the stock posts do and this post never does for Turning (Turning
      F is already mm/min).
    * G0 lines are emitted without F: they are rapids, and the F the
      op attaches to them is its own feed bookkeeping, not a rapid
      rate.
    * Sawtooth defence-in-depth: the op already emits monotonic A
      (Sim4th piece 3), but if a cutting G1 ever steps A by more than
      180 deg this raises instead of silently re-wrapping.  Only
      cutting (G1) lines are checked: G0 A-moves are positioning in
      air, and degenerate multi-pass rings legitimately step a full
      turn on a G0 (piece-3 results section 7).
    * The resulting A-rate on cutting lines is clamped to
      ``a_rate_cap`` (the CLI > machine > module-default A speed
      resolved in export()); clamped lines are counted and reported
      in the stats.
    * The rotary word must be "A": the Carvera rotary axis is A about
      X.  A B/C word (RotationAxis Y/Z) is refused loudly -- there is
      no second rotary axis to map it onto.
    The op's own air moves are trusted as emitted: unlike Translator
    this class does not re-validate rapids against a stock model (the
    pass-through has no stock model of its own; the envelope is
    checked once per op in export()).
    Lines are G-code text without header/postamble; stats carries the
    totals the gate asserts on (cutting lines, total A rotation,
    estimated cutting minutes, clamped lines, max A-rate).
    """

    EPS = 1e-9
    SAWTOOTH_MAX_STEP_DEG = 180.0

    def __init__(self, a_rate_cap=A_MAX_DEG_MIN,
                 a_speed_max=A_MAX_DEG_MIN,
                 x_origin=DEF_X_ORIGIN, z_centre=DEF_Z_CENTRE):
        self.a_rate_cap = float(a_rate_cap)
        self.a_speed_max = float(a_speed_max)
        self.x_origin = float(x_origin)
        self.z_centre = float(z_centre)
        if self.a_rate_cap <= 0 or self.a_rate_cap > self.a_speed_max:
            raise ValueError(
                "Makera post: A speed %.1f deg/min is outside 0-%.0f"
                % (self.a_rate_cap, self.a_speed_max))
        # Last emitted position (machine coords); None = not placed.
        self.x = None
        self.y = None
        self.z = None
        # Last A on a cutting G1: the sawtooth check and the rotary
        # time run over the cutting sequence only, not the G0
        # positions (a G0 A-move sits between two cutting lines and
        # would hide a reset step if it reset the tracker).
        self.prev_cut_a = None
        self.lines = []
        self.cut_lines = 0
        self.clamped_lines = 0
        self.total_a_deg = 0.0
        self.est_minutes = 0.0
        self.max_a_rate = 0.0

    # -- formatting ------------------------------------------------------
    def _f(self, v):
        s = format(float(v), ".%df" % PRECISION)
        return "0" if s in ("-0.000", "-0.00", "-0.0") else s

    def _fa(self, v):
        s = format(float(v), ".%df" % PRECISION_A)
        return "0" if s in ("-0.00", "-0.0") else s

    def _ff(self, v):
        # F in deg/min (or mm/min on linear lines): 3 decimals, the
        # stock posts' precision -- an integer F would quantise the
        # per-segment rotary rate by up to 0.5 deg/min.
        s = format(float(v), ".3f")
        return "0" if s == "-0.000" else s

    def _motion_words(self, words):
        """X/Y/Z/A words for one move, in canonical order."""
        out = ""
        if "X" in words:
            out += " X%s" % self._f(float(words["X"]) + self.x_origin)
        if "Y" in words:
            out += " Y%s" % self._f(float(words["Y"]))
        if "Z" in words:
            out += " Z%s" % self._f(float(words["Z"]) + self.z_centre)
        if "A" in words:
            out += " A%s" % self._fa(float(words["A"]))
        return out

    def _emit_g0(self, words):
        """G0 pass-through, without F (rapids run at the rapid rate)."""
        self.lines.append("G0" + self._motion_words(words))
        if "X" in words:
            self.x = float(words["X"]) + self.x_origin
        if "Y" in words:
            self.y = float(words["Y"])
        if "Z" in words:
            self.z = float(words["Z"]) + self.z_centre

    def _emit_g1(self, words, op_name):
        """G1 pass-through with the F conversion, sawtooth check, clamp."""
        f_min = None
        if "F" in words:
            f_min = float(words["F"]) * 60.0
        if "A" in words:
            a = float(words["A"])
            da = 0.0
            if self.prev_cut_a is not None:
                da = a - self.prev_cut_a
                if abs(da) > self.SAWTOOTH_MAX_STEP_DEG:
                    raise ValueError(
                        "Makera post: Surface op %r: A jumps %.2f -> "
                        "%.2f deg on a cutting line (single-step |dA| "
                        "%.2f deg > 180 deg) -- the program is a "
                        "sawtooth, not a helix; refusing to re-wrap"
                        % (op_name, self.prev_cut_a, a, abs(da)))
            if f_min is not None:
                if f_min > self.a_rate_cap:
                    f_min = self.a_rate_cap
                    self.clamped_lines += 1
                if f_min > self.max_a_rate:
                    self.max_a_rate = f_min
            self.total_a_deg += abs(da)
            if f_min is not None and f_min > 0:
                self.est_minutes += abs(da) / f_min
            self.prev_cut_a = a
        elif f_min is not None and f_min > 0:
            # Pure-linear cutting line (lead-in / retract): block time
            # is the linear distance over the converted linear feed.
            nx = (float(words["X"]) + self.x_origin
                  if "X" in words else self.x)
            ny = float(words["Y"]) if "Y" in words else self.y
            nz = (float(words["Z"]) + self.z_centre
                  if "Z" in words else self.z)
            if None not in (self.x, self.y, self.z, nx, ny, nz):
                dist = math.sqrt((nx - self.x) ** 2 + (ny - self.y) ** 2
                                 + (nz - self.z) ** 2)
                self.est_minutes += dist / f_min
        line = "G1" + self._motion_words(words)
        if f_min is not None:
            line += " F%s" % self._ff(f_min)
        self.lines.append(line)
        self.cut_lines += 1
        if "X" in words:
            self.x = float(words["X"]) + self.x_origin
        if "Y" in words:
            self.y = float(words["Y"])
        if "Z" in words:
            self.z = float(words["Z"]) + self.z_centre

    def translate(self, items, op_name="?"):
        """Translate Surface command items to Makera G-code lines.

        ``items``: list of (name, params-or-text) with name "G0"/"G1"
        and params {"X"/"Y"/"Z"/"A"/"F"} or ("comment", text), as read
        by _surface_op_commands.  Comments pass through verbatim
        (including the piece-2 clamp records).  Returns (lines, stats).
        """
        for item in items:
            name, params = item
            if name == "comment":
                self.lines.append("(%s)" % _sanitize_comment(params))
                continue
            if name not in ("G0", "G1"):
                raise ValueError(
                    "Makera post: unsupported Surface command %r in op "
                    "%r -- this post only passes through G0/G1 surface "
                    "paths" % (name, op_name))
            if "B" in params or "C" in params:
                bad = "B" if "B" in params else "C"
                raise ValueError(
                    "Makera post: Surface op %r carries a %s word -- "
                    "the Carvera rotary axis is A about X; RotationAxis "
                    "Y/Z is not posted yet" % (op_name, bad))
            if name == "G0":
                self._emit_g0(params)
            else:
                self._emit_g1(params, op_name)
        stats = {
            "cut_lines": self.cut_lines,
            "clamped_lines": self.clamped_lines,
            "total_a_deg": self.total_a_deg,
            "est_minutes": self.est_minutes,
            "max_a_rate_deg_min": self.max_a_rate,
        }
        return self.lines, stats


# ---------------------------------------------------------------------------
# Op reading (FreeCAD document objects -- mirrors Turning._resolve_tool)
# ---------------------------------------------------------------------------

def _is_turning_op(obj):
    return (hasattr(obj, "Path")
            and hasattr(obj, "ProfileData")
            and hasattr(obj, "StockDiameter"))


def _iter_turning_ops(objectslist):
    ops = []
    for obj in objectslist:
        if _is_turning_op(obj):
            ops.append(obj)
        elif hasattr(obj, "Group"):
            for child in obj.Group:
                ops.extend(_iter_turning_ops([child]))
    return ops


def _is_surface_op(obj):
    """A rotational Surface op, recognised by op type.

    Path + ScanType Rotational + RotationAxis: the op's own
    type-level declaration, not a sniff of its command
    content.  (A planar Surface op has no RotationAxis and a
    Turning op has no ScanType, so neither qualifies.)
    """
    return (hasattr(obj, "Path")
            and getattr(obj, "ScanType", None) == "Rotational"
            and hasattr(obj, "RotationAxis"))


def _iter_surface_ops(objectslist):
    ops = []
    for obj in objectslist:
        if _is_surface_op(obj):
            ops.append(obj)
        elif hasattr(obj, "Group"):
            for child in obj.Group:
                ops.extend(_iter_surface_ops([child]))
    return ops


def _read_spindle(tc, label):
    """Spindle + tool-number + feed note for one ToolController.

    ``label`` is the controller name used in failure messages
    ("ToolController" / "ThreadingToolController").  Fails loudly
    on a CSS spindle mode, a reverse spindle direction, or a tool
    number outside the ATC slots -- none of those can be posted to
    a Makera.  Returns (tool_number, spindle_rpm, feed_note).
    """
    mode = str(getattr(tc, "SpindleMode", "Fixed RPM"))
    if mode != "Fixed RPM":
        raise ValueError(
            "Makera post: %s spindle mode is %r -- Makera "
            "has no constant surface speed (G96/G97 do not exist on "
            "stock firmware); set Fixed RPM" % (label, mode))
    direction = str(getattr(tc, "SpindleDir", "Forward"))
    if direction != "Forward":
        raise ValueError(
            "Makera post: spindle direction %r -- Makera has no "
            "spindle reverse (M4 does not exist)" % direction)
    tool_number = int(getattr(tc, "ToolNumber", 0))
    if tool_number < 1 or tool_number > ATC_SLOTS:
        raise ValueError(
            "Makera post: tool number T%d is outside the Carvera ATC "
            "slots T1-T%d" % (tool_number, ATC_SLOTS))
    rpm = 0.0
    try:
        rpm = float(getattr(tc, "SpindleSpeed", 0.0) or 0.0)
    except Exception:
        rpm = 0.0
    feed_note = ""
    try:
        hfeed = tc.HorizFeed.getValueAs("mm/min")
    except Exception:
        hfeed = 0.0
    if hfeed and hfeed > 0:
        feed_note = ("%s feed %.0f mm/min is not used -- "
                     "axial feed is feed-per-rev x A-speed"
                     % (label, hfeed))
    return tool_number, rpm, feed_note


def _read_threading(op):
    """Read the threading V-bit + pitch from the op, or None.

    Returns None when the op is not a threading op (DoThreading off
    or absent).  Fails loudly when DoThreading is on but the
    ThreadingToolController is missing, the tool is not a V-bit (no
    CuttingEdgeAngle), the tip is too blunt (TipDiameter > 0.2 mm --
    the tip flat is the groove's root flat), or the pitch is not
    positive.  Returns (angle_deg, pitch, tool_number, spindle_rpm,
    feed_note).
    """
    if not bool(getattr(op, "DoThreading", False)):
        return None
    tc = getattr(op, "ThreadingToolController", None)
    if tc is None or getattr(tc, "ToolNumber", 0) == 0:
        raise ValueError(
            "Makera post: Threading op %r has no "
            "ThreadingToolController -- nothing to post"
            % (getattr(op, "Name", "?"),))
    try:
        tool_doc = tc.Proxy.getTool(tc)
    except Exception as exc:
        raise ValueError(
            "Makera post: cannot resolve the threading tool from "
            "ThreadingToolController %r (%r)"
            % (getattr(tc, "Name", "?"), exc))
    if tool_doc is None:
        raise ValueError(
            "Makera post: ThreadingToolController %r has no tool "
            "attached" % (getattr(tc, "Name", "?"),))
    angle = None
    proxy = getattr(tool_doc, "Proxy", None)
    if proxy is not None and hasattr(proxy, "get_cutting_edge_angle"):
        angle = proxy.get_cutting_edge_angle()
    elif hasattr(tool_doc, "CuttingEdgeAngle"):
        angle = tool_doc.CuttingEdgeAngle
    if angle is None:
        raise ValueError(
            "Makera post: threading tool %r has no cutting-edge "
            "angle -- threading needs a V-bit (CuttingEdgeAngle)"
            % (getattr(tool_doc, "Name", "?"),))
    ang = float(angle.Value) if hasattr(angle, "Value") else float(angle)
    if not 0.0 < ang < 180.0:
        raise ValueError(
            "Makera post: threading tool %r has a cutting-edge angle "
            "of %.3f degrees" % (getattr(tool_doc, "Name", "?"), ang))
    tip_d = 0.0
    if hasattr(tool_doc, "TipDiameter"):
        tip_raw = tool_doc.TipDiameter
        tip_d = (
            float(tip_raw.Value)
            if hasattr(tip_raw, "Value") else float(tip_raw)
        )
    if tip_d > 0.2:
        raise ValueError(
            "Makera post: threading tool %r has a tip diameter of "
            "%.3f mm -- the V-bit tip must be near-sharp (<= 0.2 mm)"
            % (getattr(tool_doc, "Name", "?"), tip_d))
    try:
        pitch = float(op.ThreadPitch.Value)
    except Exception:
        raise ValueError(
            "Makera post: Threading op %r has no ThreadPitch -- set "
            "the thread pitch" % (getattr(op, "Name", "?"),))
    if pitch <= 0:
        raise ValueError(
            "Makera post: thread pitch must be > 0 (got %.3f mm)"
            % pitch)
    tnum, rpm, feed_note = _read_spindle(tc, "ThreadingToolController")
    return ang, pitch, tnum, rpm, feed_note


def _op_sections(items):
    """Section keys present in the op's command comments."""
    sections = set()
    for name, params in items:
        if name == "comment":
            for key in ("facing", "roughing", "finishing",
                        "grooving", "part-off", "threading"):
                if "(Turning: %s," % key in params:
                    sections.add(key)
    return sections


def _read_tool_and_spindle(op):
    """Read rn + spindle settings from the op's ToolController.

    Returns (rn, tool_number, spindle_rpm, tc_feed_note).  Fails
    loudly on a missing controller, a tool without a nose radius, a
    CSS spindle mode, or a reverse spindle direction -- none of
    those can be posted to a Makera.
    """
    tc = getattr(op, "ToolController", None)
    if tc is None or getattr(tc, "ToolNumber", 0) == 0:
        raise ValueError(
            "Makera post: Turning op %r has no ToolController -- "
            "nothing to post" % (getattr(op, "Name", "?"),))
    try:
        tool_doc = tc.Proxy.getTool(tc)
    except Exception as exc:
        raise ValueError(
            "Makera post: cannot resolve the tool from ToolController "
            "%r (%r)" % (getattr(tc, "Name", "?"), exc))
    if tool_doc is None:
        raise ValueError(
            "Makera post: ToolController %r has no tool attached"
            % (getattr(tc, "Name", "?"),))
    nose = None
    proxy = getattr(tool_doc, "Proxy", None)
    if proxy is not None and hasattr(proxy, "get_nose_radius"):
        nose = proxy.get_nose_radius()
    elif hasattr(tool_doc, "NoseRadius"):
        nose = tool_doc.NoseRadius
    if nose is None:
        raise ValueError(
            "Makera post: tool %r has no nose radius -- a turning op "
            "needs a lathe insert (TurningToolMixin.get_nose_radius)"
            % (getattr(tool_doc, "Name", "?"),))
    rn = float(nose.Value) if hasattr(nose, "Value") else float(nose)
    if rn < 0:
        raise ValueError(
            "Makera post: tool %r has a negative nose radius %.3f mm"
            % (getattr(tool_doc, "Name", "?"), rn))
    tnum, rpm, feed_note = _read_spindle(tc, "ToolController")
    return rn, tnum, rpm, feed_note


def _read_surface_tool_and_spindle(op):
    """Tool number + spindle RPM for a Surface op.

    Reuses _read_spindle's loud failures (CSS mode, reverse
    direction, tool outside the ATC slots).  The feed note
    _read_spindle returns is Turning-specific (feed-per-rev)
    and is dropped here: a Surface op's F is used, converted
    x60 by the translator.  Returns (tool_number, spindle_rpm).
    """
    tc = getattr(op, "ToolController", None)
    if tc is None or getattr(tc, "ToolNumber", 0) == 0:
        raise ValueError(
            "Makera post: Surface op %r has no ToolController -- "
            "nothing to post" % (getattr(op, "Name", "?"),))
    tnum, rpm, _feed_note = _read_spindle(tc, "ToolController")
    return tnum, rpm


def _read_stock(op, commands):
    """Stock radius + end for the op.

    Prefers the op's StockDiameter/StockLength (bar stock) and
    cross-checks them against the rapids the kernel emitted (rapid
    radius = stock radius + 2, park Z = stock end + 10).  For cast
    stock (StockProfile linked) the op properties do not describe
    the stock, so the rapids alone define the envelope.
    """
    is_cast = False
    try:
        raw = getattr(op, "StockProfile", None)
        if raw is not None:
            if isinstance(raw, tuple) and len(raw) == 2:
                is_cast = raw[0] is not None
            elif raw:
                is_cast = True
    except Exception:
        is_cast = False
    # Infer from the rapids (always available: the kernel opens and
    # closes every section with a park rapid).
    rapid_r = None
    park_z = None
    for name, params in commands:
        if name == "G0":
            rc = float(params["X"]) / 2.0
            z = float(params["Z"])
            rapid_r = rc if rapid_r is None else max(rapid_r, rc)
            park_z = z if park_z is None else max(park_z, z)
    if rapid_r is None or park_z is None:
        raise ValueError(
            "Makera post: op %r has no G0 rapids -- cannot infer the "
            "stock envelope" % (getattr(op, "Name", "?"),))
    inf_radius = rapid_r - KERNEL_CLEARANCE
    inf_end = park_z - KERNEL_PARK_Z
    if is_cast:
        return inf_radius, inf_end
    try:
        prop_radius = float(op.StockDiameter.Value) / 2.0
        prop_end = float(op.StockLength.Value)
    except Exception:
        return inf_radius, inf_end
    if prop_end <= 0:
        # StockLength unset: the kernel used the part's own z_max as
        # the stock end -- the rapids say it exactly.
        return inf_radius, inf_end
    if abs(prop_radius - inf_radius) > 0.01 or \
            abs(prop_end - inf_end) > 0.01:
        raise ValueError(
            "Makera post: op stock (diameter %.3f, length %.3f) "
            "disagrees with the rapids (radius %.3f, end %.3f) -- "
            "refusing to post an inconsistent job"
            % (2.0 * prop_radius, prop_end, inf_radius, inf_end))
    return prop_radius, prop_end


def _surface_stock(op, job, rotation_axis):
    """Stock diameter + length for a Surface op, for the envelope check.

    The stock is the Job's Stock shape (a box): the diameter is
    the diameter the stock SWEEPS as it rotates -- twice the
    largest distance from the rotation axis over the stock
    bounding-box corners in the plane perpendicular to the
    axis -- and the length is the stock extent along the axis.
    That is conservative for a cylindrical bar (its
    bounding-box corners sweep wider than the bar), which is
    the safe direction for an envelope check.  Falls back to
    the op's Base part bounding box when the Job carries no
    stock; refuses loudly when neither is available (the
    envelope cannot be validated).  Returns (diameter, length)
    in mm.
    """
    axis = str(rotation_axis or "X").upper()
    if axis == "X":
        perp = ("Y", "Z")
        along = "X"
    elif axis == "Y":
        perp = ("X", "Z")
        along = "Y"
    elif axis == "Z":
        perp = ("X", "Y")
        along = "Z"
    else:
        raise ValueError(
            "Makera post: Surface op %r has unknown RotationAxis %r"
            % (getattr(op, "Name", "?"), rotation_axis))
    shape = None
    if job is not None:
        stock = getattr(job, "Stock", None)
        if stock is not None:
            shape = getattr(stock, "Shape", None)
    if shape is None:
        base = getattr(op, "Base", None) or []
        if base:
            try:
                shape = base[0][0].Shape
            except Exception:
                shape = None
    if shape is None:
        raise ValueError(
            "Makera post: Surface op %r has no Job stock and no "
            "Base part -- cannot validate the stock envelope"
            % (getattr(op, "Name", "?"),))
    bb = shape.BoundBox
    c1_lo = getattr(bb, perp[0] + "Min")
    c1_hi = getattr(bb, perp[0] + "Max")
    c2_lo = getattr(bb, perp[1] + "Min")
    c2_hi = getattr(bb, perp[1] + "Max")
    radius = 0.0
    for u in (c1_lo, c1_hi):
        for v in (c2_lo, c2_hi):
            radius = max(radius, math.hypot(float(u), float(v)))
    length = float(getattr(bb, along + "Max")
                   - getattr(bb, along + "Min"))
    if radius <= 0 or length <= 0:
        raise ValueError(
            "Makera post: Surface op %r has a degenerate stock "
            "envelope (diameter %.3f, length %.3f) -- cannot "
            "validate it" % (getattr(op, "Name", "?"),
                              2.0 * radius, length))
    return 2.0 * radius, length


def _op_commands(op):
    """The op's Path as (name, params-or-text) items, in order."""
    items = []
    for cmd in op.Path.Commands:
        if cmd.Name in ("G0", "G1"):
            items.append((cmd.Name, dict(cmd.Parameters)))
        elif cmd.Name.startswith("("):
            items.append(("comment", cmd.toGCode()))
        else:
            raise ValueError(
                "Makera post: unsupported Path command %r in op %r -- "
                "this post only translates G0/G1 turning paths"
                % (cmd.Name, getattr(op, "Name", "?")))
    if not any(name == "G1" for name, _p in items):
        raise ValueError(
            "Makera post: op %r has no cutting moves -- nothing to "
            "post" % (getattr(op, "Name", "?"),))
    return items


def _surface_op_commands(op):
    """The Surface op's Path as (name, params-or-text) items, in order.

    Unlike _op_commands, a Surface program carries no Turning
    section-comment markers and its commands are already mill
    XYZ+A moves, so they are read verbatim: G0/G1 with their
    parameters (including F in the op's per-second convention),
    and every comment command (including the piece-2 clamp
    records) as text.
    """
    items = []
    for cmd in op.Path.Commands:
        if cmd.Name in ("G0", "G1"):
            items.append((cmd.Name, dict(cmd.Parameters)))
        elif cmd.Name.startswith("("):
            items.append(("comment", cmd.toGCode()))
        else:
            raise ValueError(
                "Makera post: unsupported Path command %r in Surface "
                "op %r -- this post only passes through G0/G1 "
                "surface paths"
                % (cmd.Name, getattr(op, "Name", "?")))
    if not any(name == "G1" for name, _p in items):
        raise ValueError(
            "Makera post: Surface op %r has no cutting moves -- "
            "nothing to post" % (getattr(op, "Name", "?"),))
    return items


def _process_args(argstring):
    global OUTPUT_COMMENTS
    global OUTPUT_HEADER
    global SHOW_EDITOR
    args = []
    if argstring:
        import shlex
        args = shlex.split(argstring)
    opts = parser.parse_args(args)
    if opts.no_header:
        OUTPUT_HEADER = False
    if opts.no_comments:
        OUTPUT_COMMENTS = False
    if opts.no_show_editor:
        SHOW_EDITOR = False
    return opts


def _find_job(objectslist):
    """Finds the Job in an export() objectslist, or None.

    The WrapperPost sublist holds fixture temp objects (whose InList
    holds the Job), tool controllers and ops -- never the Job itself.
    So: direct match first (an object with Machine + PostProcessor
    properties), then fixture objects' InList, then any op's
    Document. Fake ops in the unit tests have no Document, so the
    direct match is what the tests exercise.
    """
    for obj in objectslist:
        if hasattr(obj, "Machine") and hasattr(obj, "PostProcessor"):
            return obj
    for obj in objectslist:
        for parent in getattr(obj, "InList", None) or []:
            if hasattr(parent, "Machine") and hasattr(parent, "PostProcessor"):
                return parent
    for obj in objectslist:
        doc = getattr(obj, "Document", None)
        if doc is not None:
            for candidate in doc.Objects:
                if hasattr(candidate, "Machine") and hasattr(
                    candidate, "PostProcessor"
                ):
                    return candidate
    return None


def _find_machine_file(machine_id):
    """Finds the .fcm file for a machine id, or None.

    The builtin asset store (Mod/CAM/Tools/Machine/<id>.fcm) is
    checked first -- that is where the shipped definitions live --
    then the Machine library's builtin templates, user store and
    addon dirs, matched on filename stem.
    """
    import pathlib

    builtin = (
        pathlib.Path(FreeCAD.getHomePath())
        / "Mod" / "CAM" / "Tools" / "Machine" / (machine_id + ".fcm")
    )
    if builtin.is_file():
        return builtin
    try:
        from Machine.models.machine import MachineFactory
    except Exception:
        return None
    candidates = []
    try:
        candidates += [p for _name, p in MachineFactory.list_builtin_templates()]
    except Exception:
        pass
    try:
        candidates += [
            MachineFactory.get_config_directory() / fname
            for _name, fname in MachineFactory.list_configuration_files()
        ]
    except Exception:
        pass
    try:
        candidates += [p for _ns, _name, p in MachineFactory.list_addon_templates()]
    except Exception:
        pass
    for candidate in candidates:
        if pathlib.Path(candidate).stem == machine_id:
            return pathlib.Path(candidate)
    return None


def _resolve_machine(objectslist):
    """Resolves the Job's Machine to a Machine asset, or None.

    Returns (machine_or_None, machine_id). No Job, or a Job with an
    empty Machine, means no machine attached (legacy behaviour: the
    post's own defaults). An unknown id fails loudly -- silently
    posting with the wrong limits would be worse than refusing.
    Only builtin machine ids resolve today: the shipped
    ``makera-carvera-air`` definition (Mod/CAM/Tools/Machine/) plus
    any user/addon machine whose .fcm filename stem matches the id.
    """
    job = _find_job(objectslist)
    if job is None:
        return None, ""
    machine_id = str(getattr(job, "Machine", "") or "")
    if not machine_id:
        return None, ""
    path = _find_machine_file(machine_id)
    if path is None:
        raise ValueError(
            "Makera post: Job Machine %r is not a known machine id "
            "(builtin machines: makera-carvera-air)" % machine_id
        )
    try:
        from Machine.models.machine import MachineFactory
    except Exception as exc:  # pragma: no cover - import failure
        raise ValueError(
            "Makera post: cannot load the machine library (%s)" % exc
        )
    return MachineFactory.load_configuration(path), machine_id


def _machine_rotary_max_deg_min(machine, name="A"):
    """Max rotary speed (deg/min) for the named axis, or None."""
    if machine is None:
        return None
    axis = machine.rotary_axes.get(name)
    if axis is None:
        return None
    return float(axis.max_velocity)


def _machine_spindle_max_rpm(machine):
    """Max spindle speed (RPM) of the machine's rotary toolhead, or None."""
    if machine is None:
        return None
    for toolhead in machine.toolheads:
        if getattr(toolhead, "max_rpm", 0):
            return float(toolhead.max_rpm)
    return None


def _machine_extra_axis_values(machine, name):
    """Extra (non-schema) keys carried on a rotary axis, as a dict.

    The 26.3 schema preserves unknown keys on load/round-trip via
    unknown_keys, as (path, value) tuples; flat keys come back with a
    one-element path.
    """
    axis = machine.rotary_axes.get(name)
    if axis is None:
        return {}
    return {
        path[-1]: value
        for path, value in getattr(axis, "unknown_keys", [])
        if len(path) == 1
    }


def _machine_validate_stock(machine, diameter_mm, length_mm):
    """Checks bar stock (diameter x length, mm) against this machine's
    work envelope. Returns (ok, messages).

    A rotary envelope (work_diameter_mm / work_length_mm on the A
    axis) governs when present -- that is the 4th-axis chuck envelope.
    Otherwise the stock must fit the linear envelope as a box
    (length on X, diameter on Y and Z). A machine with no envelope
    recorded passes with a warning message: nothing was checked, and
    the caller should say so.
    """
    messages = []
    extra = _machine_extra_axis_values(machine, "A")
    rotary_d = extra.get("work_diameter_mm")
    rotary_l = extra.get("work_length_mm")
    if rotary_d is not None and rotary_l is not None:
        if diameter_mm > rotary_d:
            messages.append(
                "Stock diameter %.3f mm exceeds the rotary envelope "
                "diameter %.3f mm" % (diameter_mm, rotary_d)
            )
        if length_mm > rotary_l:
            messages.append(
                "Stock length %.3f mm exceeds the rotary envelope "
                "length %.3f mm" % (length_mm, rotary_l)
            )
    else:
        limits = {}
        for axis_name in ("X", "Y", "Z"):
            axis = machine.linear_axes.get(axis_name)
            if axis is not None:
                limits[axis_name] = axis.max_limit - axis.min_limit
        if limits.get("X") is not None:
            if length_mm > limits["X"]:
                messages.append(
                    "Stock length %.3f mm exceeds the X envelope %.3f mm"
                    % (length_mm, limits["X"])
                )
            for axis_name in ("Y", "Z"):
                if (
                    limits.get(axis_name) is not None
                    and diameter_mm > limits[axis_name]
                ):
                    messages.append(
                        "Stock diameter %.3f mm exceeds the %s envelope %.3f mm"
                        % (diameter_mm, axis_name, limits[axis_name])
                    )
        else:
            messages.append(
                "Machine %r has no work envelope recorded; stock was not checked"
                % machine.name
            )
            return True, messages
    return (not messages), messages


def _export_surface_ops(surface_ops, objectslist, machine, machine_id,
                        opts, a_speed, a_speed_max, spindle_max,
                        z_centre, x_origin):
    """Post rotational Surface ops: the Surface path of export().

    One tool + one spindle setting per program (the same rule as the
    Turning path).  Each op is read by _surface_op_commands (its
    commands are already mill XYZ+A moves) and translated by
    SurfaceTranslator (F deg/s -> deg/min, sawtooth refusal, A-rate
    clamp).  The stock envelope is validated against the attached
    machine, if any, from the Job stock's swept diameter and length;
    with no machine attached the envelope is unchecked, exactly like
    the Turning legacy behaviour.  Returns the full G-code text
    (header + preamble + ops + postamble).
    """
    job = _find_job(objectslist)
    tool_number = None
    spindle_rpm = None
    per_op = []  # (op, items)
    for op in surface_ops:
        items = _surface_op_commands(op)
        axis = str(getattr(op, "RotationAxis", "X"))
        tnum, rpm = _read_surface_tool_and_spindle(op)
        if tool_number is None:
            tool_number = tnum
        elif tnum != tool_number:
            raise ValueError(
                "Makera post: ops use different tools (T%d vs T%d) -- "
                "one tool per program" % (tool_number, tnum))
        if opts.spindle is not None:
            rpm = float(opts.spindle)
        if rpm <= 0:
            rpm = DEF_SPINDLE
        if rpm > spindle_max:
            raise ValueError(
                "Makera post: spindle %.0f RPM exceeds the --spindle-max "
                "ceiling %.0f RPM" % (rpm, spindle_max))
        if spindle_rpm is None:
            spindle_rpm = rpm
        elif abs(rpm - spindle_rpm) > 1e-9:
            raise ValueError(
                "Makera post: ops use different spindle speeds (%.0f vs "
                "%.0f RPM) -- one spindle setting per program"
                % (spindle_rpm, rpm))
        if machine is not None:
            stock_diameter, stock_length = _surface_stock(op, job, axis)
            ok, messages = machine.validate_stock(stock_diameter,
                                                  stock_length)
            if not ok:
                raise ValueError(
                    "Makera post: Surface stock (diameter %.3f, length "
                    "%.3f) does not fit the attached machine %r: %s"
                    % (stock_diameter, stock_length, machine_id,
                       "; ".join(messages)))
        per_op.append((op, items))

    gcode = ""
    if OUTPUT_HEADER:
        gcode += "(Exported by FreeCAD)\n"
        gcode += ("(Post Processor: makera_post -- Makera rotary "
                  "surface)\n")
        gcode += "(Output Time: %s)\n" % datetime.datetime.now()
        gcode += ("(Surface: XYZ+A pass-through, F deg/s -> deg/min, "
                  "A cap %.0f deg/min)\n" % a_speed)
    if OUTPUT_COMMENTS:
        gcode += "(Begin preamble)\n"
    gcode += PREAMBLE
    gcode += "M6 T%d\n" % tool_number
    gcode += "M3 S%.0f\n" % spindle_rpm
    gcode += "M7\n"

    total_minutes = 0.0
    total_lines = 0
    total_a = 0.0
    for (op, items) in per_op:
        if OUTPUT_COMMENTS:
            gcode += "(Begin operation: %s)\n" % _sanitize_comment(
                getattr(op, "Label", getattr(op, "Name", "?")))
        tr = SurfaceTranslator(a_rate_cap=a_speed,
                               a_speed_max=a_speed_max,
                               x_origin=x_origin, z_centre=z_centre)
        lines, stats = tr.translate(
            items, op_name=getattr(op, "Name", "?"))
        for line in lines:
            if line.startswith("(") and not OUTPUT_COMMENTS:
                continue
            gcode += line + "\n"
        total_lines += stats["cut_lines"]
        total_minutes += stats["est_minutes"]
        total_a += stats["total_a_deg"]
        if OUTPUT_COMMENTS:
            if stats["clamped_lines"]:
                gcode += ("(Surface feed clamped: %d cutting lines "
                          "capped at %.0f deg/min -- actual surface "
                          "speed below commanded on those lines)\n"
                          % (stats["clamped_lines"], a_speed))
            gcode += "(Finish operation: %s)\n" % _sanitize_comment(
                getattr(op, "Label", getattr(op, "Name", "?")))

    if OUTPUT_COMMENTS:
        gcode += "(Begin postamble)\n"
        gcode += ("(Cutting lines: %d, total A rotation: %.0f deg, "
                  "estimated cutting time: %.1f min)\n"
                  % (total_lines, total_a, total_minutes))
    gcode += POSTAMBLE
    return gcode


# ---------------------------------------------------------------------------
# export() -- the WrapperPost entry point (grbl_post shape)
# ---------------------------------------------------------------------------

def export(objectslist, filename, argstring):
    machine, machine_id = _resolve_machine(objectslist)
    opts = _process_args(argstring)
    cutter_diameter = float(opts.cutter_diameter)
    feed_per_rev = float(opts.feed_per_rev)
    # Limit precedence: CLI arg > attached machine > module default.
    # --a-speed / --spindle-max now default to None so "not given"
    # is distinguishable from "given as the old default".
    machine_a_max = _machine_rotary_max_deg_min(machine)
    if opts.a_speed is not None:
        a_speed = float(opts.a_speed)
    elif machine_a_max is not None:
        a_speed = machine_a_max
    else:
        a_speed = DEF_A_SPEED
    a_speed_max = machine_a_max if machine_a_max is not None else A_MAX_DEG_MIN
    machine_spindle_max = _machine_spindle_max_rpm(machine)
    if opts.spindle_max is not None:
        spindle_max = float(opts.spindle_max)
    elif machine_spindle_max is not None:
        spindle_max = machine_spindle_max
    else:
        spindle_max = DEF_SPINDLE_MAX
    z_centre = float(opts.z_centre)
    x_origin = float(opts.x_origin)
    clearance = float(opts.clearance)
    if spindle_max <= 0 or spindle_max > SPINDLE_MAX_CARVERA:
        raise ValueError(
            "Makera post: --spindle-max %.0f RPM is outside 0-%.0f "
            "(Carvera ceiling)" % (spindle_max, SPINDLE_MAX_CARVERA))
    if machine_spindle_max is not None and spindle_max > machine_spindle_max:
        raise ValueError(
            "Makera post: --spindle-max %.0f RPM exceeds the attached "
            "machine %r ceiling %.0f RPM"
            % (spindle_max, machine_id, machine_spindle_max))

    turning_ops = _iter_turning_ops(objectslist)
    surface_ops = _iter_surface_ops(objectslist)
    if not turning_ops and not surface_ops:
        raise ValueError(
            "Makera post: no Turning or Surface operation found -- "
            "this post only posts Turning ops (Path::FeaturePython "
            "with ProfileData/StockDiameter) and rotational "
            "Surface ops (ScanType Rotational)")
    if turning_ops and surface_ops:
        raise ValueError(
            "Makera post: cannot post Turning and Surface ops "
            "together -- one op type per program")
    if surface_ops:
        # Piece 4 (Sim4th): the Surface path -- pass-through
        # XYZ+A, F deg/s -> deg/min, A-rate clamp, envelope
        # check.  The Turning flow below is untouched by this
        # branch.
        return _export_surface_ops(
            surface_ops, objectslist, machine, machine_id, opts,
            a_speed, a_speed_max, spindle_max, z_centre, x_origin)
    # One tool + one spindle setting per program.
    tool_number = None
    spindle_rpm = None
    feed_notes = []
    per_op = []
    for op in turning_ops:
        items = _op_commands(op)
        sections = _op_sections(items)
        thread = _read_threading(op)
        if "threading" in sections and thread is None:
            raise ValueError(
                "Makera post: op %r has threading moves but no "
                "threading tool -- attach the V-bit "
                "ThreadingToolController"
                % (getattr(op, "Name", "?"),))
        if thread is not None:
            # Threading-only program: the V-bit is the tool.  A
            # program mixing turning and threading sections would
            # need a mid-program tool change (insert -> V-bit) --
            # refused here; post threading-only, or turning-only.
            if sections & {"facing", "roughing", "finishing"}:
                raise ValueError(
                    "Makera post: op %r mixes turning and threading "
                    "-- one tool per program; post threading-only"
                    % (getattr(op, "Name", "?"),))
            ang, pitch, tnum, rpm, feed_note = thread
            rn = 0.0  # no turning legs: the nose radius is unused
        else:
            rn, tnum, rpm, feed_note = _read_tool_and_spindle(op)
            ang, pitch = None, None
        if tool_number is None:
            tool_number = tnum
        elif tnum != tool_number:
            raise ValueError(
                "Makera post: ops use different tools (T%d vs T%d) -- "
                "one tool per program" % (tool_number, tnum))
        if opts.spindle is not None:
            rpm = float(opts.spindle)
        if rpm <= 0:
            rpm = DEF_SPINDLE
        if rpm > spindle_max:
            raise ValueError(
                "Makera post: spindle %.0f RPM exceeds the --spindle-max "
                "ceiling %.0f RPM" % (rpm, spindle_max))
        if spindle_rpm is None:
            spindle_rpm = rpm
        elif abs(rpm - spindle_rpm) > 1e-9:
            raise ValueError(
                "Makera post: ops use different spindle speeds (%.0f vs "
                "%.0f RPM) -- one spindle setting per program"
                % (spindle_rpm, rpm))
        if feed_note:
            feed_notes.append(feed_note)
        stock_radius, stock_end = _read_stock(op, items)
        if machine is not None:
            ok, messages = _machine_validate_stock(
                machine, 2.0 * stock_radius, stock_end
            )
            if not ok:
                raise ValueError(
                    "Makera post: stock (diameter %.3f, length %.3f) does "
                    "not fit the attached machine %r: %s"
                    % (2.0 * stock_radius, stock_end, machine_id, "; ".join(messages))
                )
        per_op.append((op, rn, stock_radius, stock_end, items, ang,
                       pitch))

    gcode = ""
    if OUTPUT_HEADER:
        gcode += "(Exported by FreeCAD)\n"
        gcode += "(Post Processor: makera_post -- Makera rotary turning)\n"
        gcode += "(Output Time: %s)\n" % datetime.datetime.now()
        if any(ang is not None for (_o, _rn, _sr, _se, _i, ang, _p)
               in per_op):
            for (_o, _rn, _sr, _se, _i, ang, pitch) in per_op:
                if ang is not None:
                    gcode += ("(Threading: V-bit %.1f deg, pitch %.3f mm, "
                              "A speed %.0f deg/min)\n"
                              % (ang, pitch, a_speed))
        else:
            gcode += "(Cutter: flat endmill D%.3f mm, feed-per-rev %.3f mm, " \
                     "A speed %.0f deg/min)\n" % (
                         cutter_diameter, feed_per_rev, a_speed)
        for note in feed_notes:
            gcode += "(%s)\n" % _sanitize_comment(note)
    if OUTPUT_COMMENTS:
        gcode += "(Begin preamble)\n"
    gcode += PREAMBLE
    gcode += "M6 T%d\n" % tool_number
    gcode += "M3 S%.0f\n" % spindle_rpm
    gcode += "M7\n"

    total_minutes = 0.0
    total_segments = 0
    for (op, rn, stock_radius, stock_end, items, ang, pitch) in per_op:
        if OUTPUT_COMMENTS:
            gcode += "(Begin operation: %s)\n" % _sanitize_comment(
                getattr(op, "Label", getattr(op, "Name", "?")))
        tr = Translator(rn, stock_radius, stock_end,
                        cutter_diameter=cutter_diameter,
                        feed_per_rev=feed_per_rev,
                        a_speed=a_speed, z_centre=z_centre,
                        x_origin=x_origin, clearance=clearance,
                        thread_angle=ang, thread_pitch=pitch,
                        a_speed_max=a_speed_max)
        lines, stats = tr.translate(items)
        for line in lines:
            if line.startswith("(") and not OUTPUT_COMMENTS:
                continue
            gcode += line + "\n"
        total_segments += stats["cut_segments"]
        total_minutes += stats["est_minutes"]
        if OUTPUT_COMMENTS:
            gcode += "(Finish operation: %s)\n" % _sanitize_comment(
                getattr(op, "Label", getattr(op, "Name", "?")))

    if OUTPUT_COMMENTS:
        gcode += "(Begin postamble)\n"
        gcode += "(Cutting segments: %d, total A rotation: %.0f deg, " \
                 "estimated cutting time: %.1f min at %.0f deg/min)\n" % (
                     total_segments, total_minutes * a_speed,
                     total_minutes, a_speed)
    gcode += POSTAMBLE

    if filename and filename != "-":
        with open(filename, "w") as f:
            f.write(gcode)
    return gcode
