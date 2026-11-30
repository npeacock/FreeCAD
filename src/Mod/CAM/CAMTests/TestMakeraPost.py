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


class _FakeToolController(object):
    def __init__(self, tool_number=1, spindle_speed=10000.0,
                 spindle_mode="Fixed RPM", spindle_dir="Forward"):
        self.ToolNumber = tool_number
        self.SpindleSpeed = spindle_speed
        self.SpindleMode = spindle_mode
        self.SpindleDir = spindle_dir
        self.Name = "TC: DCMT070208"

        class _Feed(object):
            @staticmethod
            def getValueAs(_unit):
                return 200.0

        self.HorizFeed = _Feed()

        class _Proxy(object):
            @staticmethod
            def getTool(_tc):
                return _FakeTool()

        self.Proxy = _Proxy()


class _FakeTurningOp(object):
    """A Turning op shape: real Path, fake controller/tool/stock."""
    def __init__(self, commands, tool_number=1, spindle_speed=10000.0,
                 spindle_mode="Fixed RPM", spindle_dir="Forward",
                 stock_diameter=50.0, stock_length=100.0):
        self.Name = "Turning"
        self.Label = "Turning"
        self.Path = Path.Path(commands)
        self.ToolController = _FakeToolController(
            tool_number, spindle_speed, spindle_mode, spindle_dir)
        self.ProfileData = []
        self.StockDiameter = _FakeQuantity(stock_diameter)
        self.StockLength = _FakeQuantity(stock_length)
        self.StockProfile = None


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


def _a_values(gcode):
    """A values of the G1 lines, in order (floats)."""
    out = []
    for line in gcode.splitlines():
        m = re.match(r"G1 .*A(-?\d+(?:\.\d+)?)", line)
        if m:
            out.append(float(m.group(1)))
    return out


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
