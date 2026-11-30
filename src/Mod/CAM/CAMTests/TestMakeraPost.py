# SPDX-License-Identifier: LGPL-2.1-or-later
#
# Makera post-processor tests (CAM turning, Piece 5).
#
# The post translates the Turning kernel's XZ lathe moves (X = diameter,
# Z = axial, single-point nose radius rn) to Makera mill G-code: the part
# spins on the 4th-axis (A, degrees) while a flat endmill (default 1/8 in)
# cuts, X stays axial, Z is the cutter tip height above the rotary
# centreline, Y is always 0.  Only words on Makera's Supported Codes
# page are emitted (G0/G1/G17/G21/G28/G90, M3/M5/M6/M7/M9/M30, X/Y/Z/A/
# F/S/T); G96/G97, G71/G70, G33/G76, G95, M4, M8 are refused loudly.
#
# Piece 7 adds threading: a V-bit (point tip) cuts the thread helix at
# the thread pitch -- threading legs (axial helical pass, slanted
# helical ramp) are segmented by axial travel at the pitch (one G1 per
# pitch of X, dA = 360 deg per segment), with no Rt offset and no
# tangency guard.  Mixed turning+threading programs are refused (one
# tool per program); a threading leg with no pitch, a radial leg in
# the threading section, and a non-V-bit threading tool are refused.
#
# Two levels here: Translator unit tests on hand-built lathe item
# lists (pure, no FreeCAD objects), and export() tests with a fake
# Turning op (real Path.Command objects, plain-Python ToolController
# and tool fakes -- _is_turning_op only needs Path/ProfileData/
# StockDiameter attributes).

import re

import FreeCAD
import Path
import CAMTests.PathTestUtils as PathTestUtils
from importlib import reload
from Path.Post.scripts import makera_post as postprocessor


Path.Log.setLevel(Path.Log.Level.DEBUG, Path.Log.thisModule())
Path.Log.trackModule(Path.Log.thisModule())


# ---------------------------------------------------------------------------
# Fakes for export(): a minimal Turning op.
# ---------------------------------------------------------------------------

class _FakeQuantity(object):
    def __init__(self, value):
        self.Value = float(value)


class _FakeTool(object):
    """A lathe insert: Proxy.get_nose_radius() -> 0.8 mm."""
    class Proxy(object):
        @staticmethod
        def get_nose_radius():
            return 0.8


class _FakeVBit(object):
    """A 60 deg V-bit: CuttingEdgeAngle 60 deg, TipDiameter 0.1 mm.

    No get_nose_radius and no get_cutting_edge_angle on the Proxy --
    the post reads CuttingEdgeAngle straight off the tool, as the
    kernel does.
    """
    class Proxy(object):
        pass

    CuttingEdgeAngle = _FakeQuantity(60.0)
    TipDiameter = _FakeQuantity(0.1)


class _FakeToolController(object):
    def __init__(self, tool_number=1, spindle_speed=10000.0,
                 spindle_mode="Fixed RPM", spindle_dir="Forward",
                 tool=None):
        self.ToolNumber = tool_number
        self.SpindleSpeed = spindle_speed
        self.SpindleMode = spindle_mode
        self.SpindleDir = spindle_dir
        self.Name = "TC: DCMT070208"
        self._tool = tool if tool is not None else _FakeTool()

        class _Feed(object):
            @staticmethod
            def getValueAs(_unit):
                return 200.0

        self.HorizFeed = _Feed()

        class _Proxy(object):
            def __init__(self, tool):
                self._tool = tool

            def getTool(self, _tc):
                return self._tool

        self.Proxy = _Proxy(self._tool)


class _FakeTurningOp(object):
    """A Turning op shape: real Path, fake controller/tool/stock."""
    def __init__(self, commands, tool_number=1, spindle_speed=10000.0,
                 spindle_mode="Fixed RPM", spindle_dir="Forward",
                 stock_diameter=50.0, stock_length=100.0,
                 do_threading=False, threading_tool_number=2,
                 threading_tool="vbit", thread_pitch=2.5):
        self.Name = "Turning"
        self.Label = "Turning"
        self.Path = Path.Path(commands)
        self.ToolController = _FakeToolController(
            tool_number, spindle_speed, spindle_mode, spindle_dir)
        self.ProfileData = []
        self.StockDiameter = _FakeQuantity(stock_diameter)
        self.StockLength = _FakeQuantity(stock_length)
        self.StockProfile = None
        self.DoThreading = do_threading
        self.ThreadPitch = _FakeQuantity(thread_pitch)
        if do_threading and threading_tool is None:
            self.ThreadingToolController = None
        elif do_threading:
            tool = (_FakeVBit() if threading_tool == "vbit"
                    else _FakeTool())
            self.ThreadingToolController = _FakeToolController(
                threading_tool_number, spindle_speed, spindle_mode,
                spindle_dir, tool=tool)
        else:
            self.ThreadingToolController = None


def _fake_op_commands():
    """A small but realistic op: 1 facing station, 1 roughing pass,
    the 6 finishing moves (approach + 5 centre-path legs), parks.
    Rapids are the kernel's: radius stock+2 (54), park z stock+10.
    """
    return [
        Path.Command("(Turning: facing, 1 passes, nose radius 0.800 mm)"),
        Path.Command("G0 X54.000 Z110.000"),
        Path.Command("G0 X54.000 Z104.200"),
        Path.Command("G1 X0.000 Z104.200 F200.000"),
        Path.Command("G0 X54.000 Z104.200"),
        Path.Command("(Turning: roughing, 1 passes, nose radius 0.800 mm)"),
        Path.Command("G0 X54.000 Z110.000"),
        Path.Command("G0 X54.000 Z102.000"),
        Path.Command("G0 X47.600 Z102.000"),
        Path.Command("G1 X47.600 Z60.800 F200.000"),
        Path.Command("G0 X54.000 Z60.800"),
        Path.Command("(Turning: finishing, 6 points, nose radius 0.800 mm)"),
        Path.Command("G0 X54.000 Z110.000"),
        Path.Command("G0 X54.000 Z102.000"),
        Path.Command("G0 X31.600 Z102.000"),
        Path.Command("G1 X31.600 Z100.800 F200.000"),
        Path.Command("G1 X31.600 Z60.800 F200.000"),
        Path.Command("G1 X41.600 Z60.800 F200.000"),
        Path.Command("G1 X41.600 Z20.800 F200.000"),
        Path.Command("G1 X51.600 Z20.800 F200.000"),
        Path.Command("G1 X51.600 Z0.000 F200.000"),
        Path.Command("G0 X54.000 Z0.000"),
    ]


class _FakeJob(object):
    """A Job shape: only the Machine id + PostProcessor matter to
    the post's machine resolution."""
    def __init__(self, machine=""):
        self.Name = "Job"
        self.Label = "Job"
        self.Machine = machine
        self.PostProcessor = "makera"


class _FakeFixture(object):
    """A WrapperPost fixture temp object: InList holds the Job."""
    def __init__(self, job):
        self.Name = "Fixture"
        self.Label = "Fixture"
        self.InList = [job]


def _big_stock_commands():
    """The fake op's commands rescaled to Ø100 x 250 stock: rapids
    at radius stock+2 (X104) and park z stock+10 (Z260), so
    _read_stock infers exactly the big stock."""
    out = []
    for cmd in _fake_op_commands():
        text = cmd.toGCode()
        for old, new in (("X54.000", "X104.000"), ("Z110.000", "Z260.000"),
                         ("Z104.200", "Z254.200"), ("Z102.000", "Z252.000")):
            text = text.replace(old, new)
        out.append(Path.Command(text))
    return out


def _a_values(gcode):
    """A values of the G1 lines, in order (floats)."""
    out = []
    for line in gcode.splitlines():
        m = re.match(r"G1 .*A(-?\d+(?:\.\d+)?)", line)
        if m:
            out.append(float(m.group(1)))
    return out


def _fake_threading_op_commands():
    """One threading stage of the Rod-C program (kernel output):
    park, traverse to the thread start, ramp-in (tip 12 -> 9.6 over
    z 10-15), helix at the tip (z 15-45), ramp-out (9.6 -> 12, z
    45-50), retract.  Rapids are the kernel's: radius stock+2 (24),
    park z stock+10 (70)."""
    return [
        Path.Command("(Turning: threading, 4 stages, pitch 2.500 mm, "
                     "16 turns per stage, V-bit 60.0 deg, minor radius "
                     "8.465 mm)"),
        Path.Command("G0 X24.000 Z70.000"),
        Path.Command("G0 X24.000 Z10.000"),
        Path.Command("G1 X19.200 Z15.000 F200.000"),
        Path.Command("G1 X19.200 Z45.000 F200.000"),
        Path.Command("G1 X24.000 Z50.000 F200.000"),
        Path.Command("G0 X24.000 Z50.000"),
        Path.Command("G0 X24.000 Z70.000"),
    ]


def _fake_threading_items():
    """The same stage as (name, params) items for Translator tests."""
    return [
        ("comment", "(Turning: threading, 4 stages, pitch 2.500 mm, "
                    "16 turns per stage, V-bit 60.0 deg, minor radius "
                    "8.465 mm)"),
        ("G0", {"X": 24.0, "Z": 70.0}),
        ("G0", {"X": 24.0, "Z": 10.0}),
        ("G1", {"X": 19.2, "Z": 15.0, "F": 200.0}),
        ("G1", {"X": 19.2, "Z": 45.0, "F": 200.0}),
        ("G1", {"X": 24.0, "Z": 50.0, "F": 200.0}),
        ("G0", {"X": 24.0, "Z": 50.0}),
        ("G0", {"X": 24.0, "Z": 70.0}),
    ]


def _g_words(gcode):
    """All G/M words in the output (comments stripped)."""
    words = set()
    for raw in gcode.splitlines():
        line = re.sub(r"\(.*?\)", "", raw)
        for letter, num in re.findall(r"([GM])\s*(-?\d+(?:\.\d*)?)",
                                      line.upper()):
            words.add("%s%d" % (letter, int(float(num))))
    return words


class TestMakeraPost(PathTestUtils.PathTestBase):
    @classmethod
    def setUpClass(cls):
        FreeCAD.newDocument("Unnamed")

    @classmethod
    def tearDownClass(cls):
        FreeCAD.closeDocument(FreeCAD.ActiveDocument.Name)

    def setUp(self):
        self.doc = FreeCAD.ActiveDocument
        self.con = FreeCAD.Console
        self.docobj = FreeCAD.ActiveDocument.addObject(
            "Path::Feature", "testpath")
        reload(postprocessor)

    def tearDown(self):
        FreeCAD.ActiveDocument.removeObject("testpath")

    # -- Translator: leg geometry -------------------------------------

    def test000_axial_leg(self):
        """Axial roughing leg: tip = rc - rn, X runs hi-Rt to lo+Rt,
        A increases monotonically, F is the A rate."""
        tr = postprocessor.Translator(0.8, 25.0, 100.0)
        lines, stats = tr.translate([
            ("comment", "(Turning: roughing, 1 passes, nose radius 0.800 mm)"),
            ("G0", {"X": 54.0, "Z": 110.0}),
            ("G0", {"X": 54.0, "Z": 102.0}),
            ("G0", {"X": 47.6, "Z": 102.0}),
            ("G1", {"X": 47.6, "Z": 60.8, "F": 200.0}),
            ("G0", {"X": 54.0, "Z": 60.8}),
        ])
        g1 = [ln for ln in lines if ln.startswith("G1 ")]
        # Entry transition + the leg itself, segmented at 1 mm/rev.
        self.assertTrue(len(g1) > 40)
        # Tip height is the lathe cut radius: rc - rn = 23.0.
        self.assertTrue(all("Z23.000" in ln for ln in g1))
        # X runs from the transition end (hi-Rt-guard) down to lo+Rt+guard.
        first_x = float(re.search(r"X(-?\d+\.\d+)", g1[0]).group(1))
        last_x = float(re.search(r"X(-?\d+\.\d+)", g1[-1]).group(1))
        self.assertAlmostEqual(first_x, 101.2115, places=2)
        self.assertAlmostEqual(last_x, 61.5885, places=2)
        a = _a_values("\n".join(lines))
        self.assertEqual(a, sorted(a))
        self.assertTrue(all("F2400" in ln for ln in g1))

    def test010_radial_leg(self):
        """Facing leg: cutter X is the face plane + Rt (+ guard),
        tip sweeps the nose-centre radii down to the axis."""
        tr = postprocessor.Translator(0.8, 25.0, 100.0)
        lines, _stats = tr.translate([
            ("comment", "(Turning: facing, 1 passes, nose radius 0.800 mm)"),
            ("G0", {"X": 54.0, "Z": 110.0}),
            ("G0", {"X": 54.0, "Z": 104.2}),
            ("G1", {"X": 0.0, "Z": 104.2, "F": 200.0}),
            ("G0", {"X": 54.0, "Z": 104.2}),
        ])
        g1 = [ln for ln in lines if ln.startswith("G1 ")]
        self.assertTrue(len(g1) > 20)
        # Cutter X is the face plane (104.2 - 0.8) + Rt + guard.
        for ln in g1:
            x = float(re.search(r"X(-?\d+\.\d+)", ln).group(1))
            self.assertAlmostEqual(x, 104.9885, places=2)
        # Tip runs from one segment below the rapid radius (27) down
        # to the axis (0): 27 segments of 1 mm/rev.
        self.assertEqual(len(g1), 27)
        first_z = float(re.search(r"Z(-?\d+\.\d+)", g1[0]).group(1))
        last_z = float(re.search(r"Z(-?\d+\.\d+)", g1[-1]).group(1))
        self.assertAlmostEqual(first_z, 26.0, places=3)
        self.assertAlmostEqual(last_z, 0.0, places=3)
        a = _a_values("\n".join(lines))
        self.assertEqual(a, sorted(a))

    def test020_short_leg_clamped(self):
        """Finish approach feed (2.8 mm interval < cutter 3.175 mm):
        the disc is centred on the interval instead of fitting it."""
        tr = postprocessor.Translator(0.8, 25.0, 100.0)
        lines, _stats = tr.translate([
            ("comment", "(Turning: finishing, 6 points, nose radius 0.800 mm)"),
            ("G0", {"X": 54.0, "Z": 110.0}),
            ("G0", {"X": 54.0, "Z": 102.0}),
            ("G0", {"X": 31.6, "Z": 102.0}),
            ("G1", {"X": 31.6, "Z": 100.8, "F": 200.0}),
        ])
        g1 = [ln for ln in lines if ln.startswith("G1 ")]
        self.assertTrue(len(g1) >= 1)
        # All cutting X is the interval midpoint (100.0+102.8)/2 = 101.4.
        for ln in g1:
            x = float(re.search(r"X(-?\d+\.\d+)", ln).group(1))
            self.assertAlmostEqual(x, 101.400, places=3)
        a = _a_values("\n".join(lines))
        self.assertEqual(a, sorted(a))

    def test030_slanted_leg_refused(self):
        """Tapers / discretised curves are refused loudly: the offset
        math for them is a follow-on, not shipped unverified."""
        tr = postprocessor.Translator(0.8, 25.0, 100.0)
        with self.assertRaises(ValueError):
            tr.translate([
                ("G0", {"X": 54.0, "Z": 110.0}),
                ("G1", {"X": 41.6, "Z": 60.8, "F": 200.0}),
                ("G1", {"X": 45.0, "Z": 55.0, "F": 200.0}),
            ])

    def test040_feed_per_rev_refused(self):
        """feed-per-rev above the cutter diameter would leave a
        helical groove between revolutions."""
        with self.assertRaises(ValueError):
            postprocessor.Translator(0.8, 25.0, 100.0, feed_per_rev=4.0)

    def test050_segment_math(self):
        """segment_move: 2.5 mm at 1 mm/rev is 3 segments, each
        360 deg * seg_len / feed-per-rev, accumulating from a0."""
        segs = postprocessor.segment_move(10.0, 20.0, 12.5, 20.0,
                                          100.0, 1.0, 2400.0)
        self.assertEqual(len(segs), 3)
        self.assertAlmostEqual(segs[0][2], 100.0 + 300.0, places=6)
        self.assertAlmostEqual(segs[-1][2], 100.0 + 900.0, places=6)
        self.assertAlmostEqual(segs[-1][0], 12.5, places=9)
        self.assertTrue(all(s[3] == 2400.0 for s in segs))

    # -- export(): the full post on a fake op --------------------------

    def test100_export_fake_op(self):
        """export() on a fake Turning op: M6 T1, M3 S10000, M7 airflow,
        M30 end, only Makera-confirmed words, A monotonic."""
        op = _FakeTurningOp(_fake_op_commands())
        gcode = postprocessor.export(
            [op], "-", "--no-header --no-show-editor")
        self.assertIn("M6 T1", gcode)
        self.assertIn("M3 S10000", gcode)
        self.assertIn("M7", gcode)
        self.assertIn("M30", gcode)
        self.assertNotIn("G96", gcode)
        self.assertNotIn("G97", gcode)
        self.assertNotIn("M4", gcode)
        self.assertNotIn("M8", gcode)
        words = _g_words(gcode)
        self.assertTrue(words <= {"G0", "G1", "G17", "G21", "G28", "G90",
                                  "M3", "M5", "M6", "M7", "M9", "M30"},
                         "unexpected words: %s" % sorted(words))
        a = _a_values(gcode)
        self.assertEqual(a, sorted(a))
        self.assertTrue(len(a) > 100)

    def test110_export_loud_failures(self):
        """CSS mode, reverse spindle and a tool outside the ATC slots
        all fail loudly instead of posting wrong G-code."""
        base = _fake_op_commands()
        with self.assertRaises(ValueError):
            postprocessor.export(
                [_FakeTurningOp(base, spindle_mode="Constant Surface Speed")],
                "-", "--no-header --no-show-editor")
        with self.assertRaises(ValueError):
            postprocessor.export(
                [_FakeTurningOp(base, spindle_dir="Reverse")],
                "-", "--no-header --no-show-editor")
        with self.assertRaises(ValueError):
            postprocessor.export(
                [_FakeTurningOp(base, tool_number=14)],
                "-", "--no-header --no-show-editor")
        with self.assertRaises(ValueError):
            postprocessor.export(
                [_FakeTurningOp(base, spindle_speed=20000)],
                "-", "--no-header --no-show-editor")

    def test120_export_no_turning_op(self):
        """A non-turning Path object is refused, not silently posted."""
        self.docobj.Path = Path.Path([Path.Command("G0 X10 Y20 Z30")])
        with self.assertRaises(ValueError):
            postprocessor.export(
                [self.docobj], "-", "--no-header --no-show-editor")

    def test130_grooving_and_partoff_refused(self):
        """Piece 6: grooving / part-off legs are refused loudly.

        Without the Piece 6 guard the grooving comment would not
        switch the section away from "finishing", and the radial
        plunge would be mistranslated as a finishing radial leg
        (face-milled slot at the wrong place).  The guard refuses
        any leg in a grooving or part-off section, axial or radial.
        """
        tr = postprocessor.Translator(0.8, 25.0, 100.0)
        # Grooving plunge: radial leg after a grooving comment.
        with self.assertRaises(ValueError):
            tr.translate([
                ("comment", "(Turning: finishing, 8 points, nose radius 0.800 mm)"),
                ("G0", {"X": 54.0, "Z": 110.0}),
                ("comment", "(Turning: grooving, 1 groove, 2 plunges, insert width 3.000 mm, nose radius 0.200 mm)"),
                ("G0", {"X": 54.0, "Z": 46.5}),
                ("G0", {"X": 44.0, "Z": 46.5}),
                ("G1", {"X": 34.0, "Z": 46.5, "F": 200.0}),
            ])
        # Grooving wall pass: axial leg in the grooving section.
        with self.assertRaises(ValueError):
            tr.translate([
                ("comment", "(Turning: grooving, 1 groove, 2 plunges, insert width 3.000 mm, nose radius 0.200 mm)"),
                ("G0", {"X": 54.0, "Z": 110.0}),
                ("G0", {"X": 34.0, "Z": 49.5}),
                ("G1", {"X": 34.0, "Z": 46.5, "F": 200.0}),
            ])
        # Part-off plunge: radial leg in the part-off section.
        with self.assertRaises(ValueError):
            tr.translate([
                ("comment", "(Turning: part-off, Z=100.000 mm, kerf 100.000-103.000 mm, insert width 3.000 mm)"),
                ("G0", {"X": 54.0, "Z": 120.0}),
                ("G0", {"X": 54.0, "Z": 101.5}),
                ("G0", {"X": 54.0, "Z": 101.5}),
                ("G1", {"X": 0.0, "Z": 101.5, "F": 200.0}),
            ])

    # -- Piece 7: threading (V-bit thread-milling) --------------------

    def test140_segment_thread_math(self):
        """segment_thread: segmentation by AXIAL travel at the pitch --
        5 mm at 2.5 mm pitch is 2 segments, each 2.5 mm of X and
        360 deg of A, the tip interpolated linearly."""
        segs = postprocessor.segment_thread(10.0, 12.0, 15.0, 9.6,
                                            0.0, 2.5, 2400.0)
        self.assertEqual(len(segs), 2)
        self.assertAlmostEqual(segs[0][0], 12.5, places=9)
        self.assertAlmostEqual(segs[0][1], 10.8, places=9)
        self.assertAlmostEqual(segs[0][2], 360.0, places=9)
        self.assertAlmostEqual(segs[1][0], 15.0, places=9)
        self.assertAlmostEqual(segs[1][1], 9.6, places=9)
        self.assertAlmostEqual(segs[1][2], 720.0, places=9)
        self.assertTrue(all(s[3] == 2400.0 for s in segs))
        # The helix: 30 mm at 2.5 mm pitch is 12 segments, each
        # exactly one turn.
        helix = postprocessor.segment_thread(15.0, 9.6, 45.0, 9.6,
                                             720.0, 2.5, 2400.0)
        self.assertEqual(len(helix), 12)
        for i, s in enumerate(helix):
            self.assertAlmostEqual(s[0], 17.5 + 2.5 * i, places=9)
            self.assertAlmostEqual(s[1], 9.6, places=9)
            self.assertAlmostEqual(s[2], 720.0 + 360.0 * (i + 1),
                                   places=9)

    def test150_threading_legs(self):
        """One threading stage through the Translator: 16 G1s (2 ramp
        + 12 helix + 2 ramp-out), pitch exactly 2.5 mm on every
        segment, A monotonic, tip height is the programmed radius
        (no Rt offset -- the V-bit tip is a point)."""
        tr = postprocessor.Translator(0.0, 10.0, 60.0,
                                      thread_angle=60.0, thread_pitch=2.5)
        lines, stats = tr.translate(_fake_threading_items())
        g1 = [ln for ln in lines if ln.startswith("G1 ")]
        self.assertEqual(len(g1), 16)
        xs = [float(re.search(r"X(-?\d+\.\d+)", ln).group(1))
              for ln in g1]
        zs = [float(re.search(r"Z(-?\d+\.\d+)", ln).group(1))
              for ln in g1]
        a = _a_values("\n".join(lines))
        self.assertEqual(a, sorted(a))
        self.assertTrue(all("F2400" in ln for ln in g1))
        # X steps by exactly one pitch per segment, from 12.5 to 50.
        self.assertAlmostEqual(xs[0], 12.5, places=3)
        self.assertAlmostEqual(xs[-1], 50.0, places=3)
        for x0, x1, a0, a1 in zip(xs, xs[1:], a, a[1:]):
            self.assertAlmostEqual((x1 - x0) / ((a1 - a0) / 360.0),
                                   2.5, places=6)
        # The helix (segments 3-14) runs at the stage tip, 9.600.
        self.assertTrue(all(abs(z - 9.6) < 1e-9 for z in zs[2:14]))
        # Ramp-in descends 12 -> 9.6, ramp-out rises 9.6 -> 12.
        self.assertAlmostEqual(zs[0], 10.8, places=3)
        self.assertAlmostEqual(zs[1], 9.6, places=3)
        self.assertAlmostEqual(zs[14], 10.8, places=3)
        self.assertAlmostEqual(zs[15], 12.0, places=3)
        self.assertEqual(stats["cut_segments"], 16)
        self.assertAlmostEqual(stats["total_a_deg"], 5760.0, places=6)

    def test160_threading_ramp_slanted_allowed(self):
        """A slanted leg in the threading section is a helical ramp,
        not a taper: it is legal (the Piece 5 slanted refusal does
        not apply here)."""
        tr = postprocessor.Translator(0.0, 10.0, 60.0,
                                      thread_angle=60.0, thread_pitch=2.5)
        lines, _stats = tr.translate([
            ("comment", "(Turning: threading, 4 stages, pitch 2.500 mm, "
                        "16 turns per stage, V-bit 60.0 deg, minor radius "
                        "8.465 mm)"),
            ("G0", {"X": 24.0, "Z": 70.0}),
            ("G0", {"X": 24.0, "Z": 10.0}),
            ("G1", {"X": 19.2, "Z": 15.0, "F": 200.0}),
        ])
        g1 = [ln for ln in lines if ln.startswith("G1 ")]
        self.assertEqual(len(g1), 2)

    def test170_threading_radial_refused(self):
        """A pure radial leg in the threading section would be a V-bit
        plunge (a dent, not a groove): refused loudly."""
        tr = postprocessor.Translator(0.0, 10.0, 60.0,
                                      thread_angle=60.0, thread_pitch=2.5)
        with self.assertRaises(ValueError):
            tr.translate([
                ("comment", "(Turning: threading, 4 stages, pitch 2.500 mm, "
                            "16 turns per stage, V-bit 60.0 deg, minor radius "
                            "8.465 mm)"),
                ("G0", {"X": 24.0, "Z": 70.0}),
                ("G0", {"X": 24.0, "Z": 30.0}),
                ("G1", {"X": 19.2, "Z": 30.0, "F": 200.0}),
            ])

    def test180_threading_without_pitch_refused(self):
        """Threading legs with no thread pitch on the Translator:
        refused, not posted with an invented pitch."""
        tr = postprocessor.Translator(0.8, 25.0, 100.0)
        with self.assertRaises(ValueError):
            tr.translate(_fake_threading_items())

    def test190_export_threading_op(self):
        """export() on a fake threading op: M6 T2, M3 S10000, M7
        airflow, M30 end, only Makera-confirmed words (no G33/G76),
        A monotonic, 16 G1s for the one stage."""
        op = _FakeTurningOp(_fake_threading_op_commands(),
                            stock_diameter=20.0, stock_length=60.0,
                            do_threading=True)
        gcode = postprocessor.export(
            [op], "-", "--no-header --no-show-editor")
        self.assertIn("M6 T2", gcode)
        self.assertIn("M3 S10000", gcode)
        self.assertIn("M7", gcode)
        self.assertIn("M30", gcode)
        self.assertNotIn("G33", gcode)
        self.assertNotIn("G76", gcode)
        self.assertNotIn("G95", gcode)
        self.assertNotIn("G96", gcode)
        self.assertNotIn("G97", gcode)
        words = _g_words(gcode)
        self.assertTrue(words <= {"G0", "G1", "G17", "G21", "G28", "G90",
                                  "M3", "M5", "M6", "M7", "M9", "M30"},
                         "unexpected words: %s" % sorted(words))
        a = _a_values(gcode)
        self.assertEqual(a, sorted(a))
        self.assertEqual(len(a), 16)
        self.assertAlmostEqual(a[-1], 5760.0, places=6)

    def test200_export_mixed_refused(self):
        """A program with finishing AND threading sections needs a
        mid-program tool change (insert -> V-bit): refused loudly.

        The stock is the finishing op's (D50 x 100: the rapids say
        radius 27, park 110), so _read_stock passes and the refusal
        is the mixed-program check, not a stock mismatch.
        """
        cmds = _fake_op_commands() + _fake_threading_op_commands()
        op = _FakeTurningOp(cmds, stock_diameter=50.0,
                            stock_length=100.0, do_threading=True)
        with self.assertRaises(ValueError):
            postprocessor.export(
                [op], "-", "--no-header --no-show-editor")

    def test210_export_threading_no_tool_refused(self):
        """DoThreading on with no ThreadingToolController: refused."""
        op = _FakeTurningOp(_fake_threading_op_commands(),
                            stock_diameter=20.0, stock_length=60.0,
                            do_threading=True, threading_tool=None)
        with self.assertRaises(ValueError):
            postprocessor.export(
                [op], "-", "--no-header --no-show-editor")

    def test220_export_threading_insert_refused(self):
        """A turning insert as the threading tool has no
        CuttingEdgeAngle: refused, not posted with an invented V."""
        op = _FakeTurningOp(_fake_threading_op_commands(),
                            stock_diameter=20.0, stock_length=60.0,
                            do_threading=True, threading_tool="insert")
        with self.assertRaises(ValueError):
            postprocessor.export(
                [op], "-", "--no-header --no-show-editor")

    def test230_threading_skips_feed_per_rev_rule(self):
        """The feed-per-rev overlap rule is a turning rule: a
        threading-only post does not apply it (there are no turning
        legs to overlap-check)."""
        tr = postprocessor.Translator(0.0, 10.0, 60.0, feed_per_rev=4.0,
                                      thread_angle=60.0, thread_pitch=2.5)
        lines, _stats = tr.translate(_fake_threading_items())
        self.assertEqual(
            len([ln for ln in lines if ln.startswith("G1 ")]), 16)

    # -- Piece 11: machine-based post pipeline -----------------------

    def test240_find_job(self):
        """_find_job: no job in a bare op list; the Job itself; and
        a fixture temp object whose InList holds the Job (the
        WrapperPost sublist shape)."""
        op = _FakeTurningOp(_fake_op_commands())
        self.assertIsNone(postprocessor._find_job([op]))
        job = _FakeJob("makera-carvera-air")
        self.assertIs(postprocessor._find_job([job, op]), job)
        fixture = _FakeFixture(job)
        self.assertIs(postprocessor._find_job([fixture, op]), job)

    def test250_machine_byte_identical(self):
        """G4: the Shaft-A-shaped fake program posts byte-identical
        with no machine, with Job.Machine=makera-carvera-air (direct
        and via a fixture InList) -- the machine only changes where
        the limits come from, not the emitted text."""
        op = _FakeTurningOp(_fake_op_commands())
        job = _FakeJob("makera-carvera-air")
        args = "--no-header --no-show-editor"
        plain = postprocessor.export([op], "-", args)
        via_job = postprocessor.export([job, op], "-", args)
        via_fixture = postprocessor.export([_FakeFixture(job), op], "-", args)
        self.assertEqual(via_job, plain)
        self.assertEqual(via_fixture, plain)

    def test260_machine_unknown_id_refused(self):
        """An unknown Job.Machine id fails loudly, not silently
        with the post's own defaults."""
        op = _FakeTurningOp(_fake_op_commands())
        job = _FakeJob("no-such-machine")
        with self.assertRaisesRegex(ValueError, "not a known machine id"):
            postprocessor.export(
                [job, op], "-", "--no-header --no-show-editor")

    def test270_machine_envelope_refused(self):
        """Stock over the Air envelope (Ø100 x 250 vs Ø92 x 200)
        is refused loudly, naming the limit."""
        op = _FakeTurningOp(_big_stock_commands(),
                            stock_diameter=100.0, stock_length=250.0)
        job = _FakeJob("makera-carvera-air")
        with self.assertRaisesRegex(ValueError, "does not fit"):
            postprocessor.export(
                [job, op], "-", "--no-header --no-show-editor")

    def test280_machine_spindle_max(self):
        """CLI --spindle-max above the Air ceiling (15000 > 13000)
        is refused; a tighter CLI ceiling (12000) posts fine and
        matches the no-machine run at the same CLI."""
        op = _FakeTurningOp(_fake_op_commands())
        job = _FakeJob("makera-carvera-air")
        with self.assertRaisesRegex(ValueError, "exceeds the attached machine"):
            postprocessor.export(
                [job, op], "-", "--no-header --no-show-editor --spindle-max 15000")
        with_machine = postprocessor.export(
            [job, op], "-", "--no-header --no-show-editor --spindle-max 12000")
        without_machine = postprocessor.export(
            [op], "-", "--no-header --no-show-editor --spindle-max 12000")
        self.assertEqual(with_machine, without_machine)

    def test290_machine_a_speed(self):
        """CLI --a-speed above the Air rotary max (3000 > 2400) is
        refused; the machine's own 2400 default posts fine."""
        op = _FakeTurningOp(_fake_op_commands())
        job = _FakeJob("makera-carvera-air")
        with self.assertRaisesRegex(ValueError, "A speed"):
            postprocessor.export(
                [job, op], "-", "--no-header --no-show-editor --a-speed 3000")
        gcode = postprocessor.export(
            [job, op], "-", "--no-header --no-show-editor")
        self.assertIn("F2400", gcode)
