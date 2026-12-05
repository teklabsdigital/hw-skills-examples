"""Tests for design/calcs/buck_design.py (BR-04-22): the datasheet's own worked example reproduced, the outputs pinned,
the run deterministic, and one planted fault for each check, so each check is shown to fail when it should (WR-02).
Written here (BR-04-22), standard library only (unittest).
Run: python3 design/calcs/buck_design_test.py
"""
import copy
import importlib.util
import io
import os
import contextlib
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
spec = importlib.util.spec_from_file_location("buck_design", os.path.join(HERE, "buck_design.py"))
bd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bd)

PINNED_SHEET = [
    "SHEET | Feedback divider R202/R203 | Eq. 6, p14; Table 1 | 5.0 V; rail 4.5 to 5.5 V | 4.852 to 5.119 V | "
    "0.35 V low, 0.38 V high | optimal",
    "SHEET | RT R201 | Eq. 7, p14; p6 | 200 kOhm for 500 kHz | 200 kOhm (450 to 550 kHz) | 0 % | optimal",
    "SHEET | Input caps C201, C202, C210 to C213 | p16 (no equation) | >= 20 uF effective | 23.9 uF at 12.6 V, -10 % "
    "| +3.9 uF | meets the minimum by 3.87 uF (19 %)",
    "SHEET | Input caps, RMS current | p16 rule | rating > 0.49 A (half of 0.980 A) | rating not published | - | "
    "no verdict",
    "SHEET | Output caps C203, C204 (+ rail) | Eq. 10, Eq. 11, p16; p20 | Eq. 11 > 6.1 uF; ~30 uF basis | 21.5 uF near "
    "(16.8 low); 35.1 uF rail | Eq. 11 x2.8; ripple 18 mV of 352 mV | acceptable",
    "SHEET | Inductor L201, ripple | Eq. 8, p15 | dIL 30 to 40 % of 2 A (L 7.3 to 9.7 uH) | 10 uH: 29.1 % at 12 V | "
    "0.9 points under | acceptable",
    "SHEET | Inductor L201, current and DCR | Eq. 9, p15; p6 | Isat > 4.5 A limit; Irms > 2.7 A; DCR < 50 mOhm | "
    "12 A; 7.5 A; 30 mOhm max | x2.7; x2.8; 20 mOhm | meets the minimum",
    "SHEET | R5 R204, crossover fC | Eq. 17, p19; p18 | fC < 45 kHz; design point 20 kHz | 14.0 kOhm: fC 17.1 kHz "
    "(14.5 to 37.2) | 7.8 kHz under the limit | optimal",
    "SHEET | C5 C206 | Eq. 18, p19; Table 1 | 12.8 nF at 0.980 A (6.3 nF at 2 A) | 5.6 nF +/-10 % | 56 % under at "
    "0.980 A | acceptable",
    "SHEET | C4 C207, C6 C208 | Eq. 19, 20, p19 | optional ('may be omitted') | not fitted (Table 1: OPEN) | - | "
    "as the datasheet allows",
    "SHEET | Phase margin, gain margin | Eq. 12, 13, p18; p22 | > 45 deg; < -10 dB | first order >= 81 deg; no gain "
    "margin found | not published terms | no verdict",
]


def run_main(path):
    with contextlib.redirect_stdout(io.StringIO()):
        code = bd.main(["--out", path])
    with open(path, encoding="utf-8") as fh:
        return code, fh.read()


class Example(unittest.TestCase):
    """The datasheet's p20 example and p21 results: the equations are transcribed right."""

    def test_eq17(self):
        e = bd.EXAMPLE
        self.assertAlmostEqual(bd.eq17_r5(e["fc"], e["vout"], e["cout"]) / 5.04e3, 1, delta=0.002)

    def test_eq18(self):
        e = bd.EXAMPLE
        self.assertAlmostEqual(bd.eq18_c5(e["vout"], e["cout"], e["iout"], e["r5"]) / 5.41e-9, 1, delta=0.002)

    def test_eq19(self):
        e = bd.EXAMPLE
        self.assertAlmostEqual(bd.eq19_c6(e["rc"], e["cout"], e["r5"], e["fsw"]) / 127.58e-12, 1, delta=0.001)

    def test_eq20(self):
        lo, hi = bd.eq20_c4(20e3, 12.4e3)
        self.assertAlmostEqual(lo / 128.4e-12, 1, delta=0.001)
        self.assertAlmostEqual(hi / 320.9e-12, 1, delta=0.001)

    def test_table1_design_point(self):
        self.assertAlmostEqual(bd.eq17_fc(14.0e3, 5.0, 30e-6) / 20e3, 1, delta=0.01)

    def test_eq8_inverse(self):
        d = bd.eq8_ripple(12.0, 4.984, 10e-6, 500e3)
        self.assertAlmostEqual(bd.eq8_l(12.0, 4.984, d, 500e3), 10e-6, places=12)

    def test_dcbias(self):
        self.assertAlmostEqual(bd.dcbias_scale("CL21A226MAQNNNE", 5.0), 1 - 0.51297, places=5)
        self.assertAlmostEqual(bd.dcbias_scale("CL31B106KBHNNNE", 12.6), 1 + (-55.656 + (-57.913 + 55.656) *
                                                                              (12.6 - 12.5625) / (13.192 - 12.5625))
                               / 100, places=6)


class Pinned(unittest.TestCase):
    def test_sheet_rows_and_exit(self):
        with tempfile.TemporaryDirectory() as d:
            code, text = run_main(os.path.join(d, "out.txt"))
        self.assertEqual(code, 0)
        self.assertEqual([x for x in text.splitlines() if x.startswith("SHEET |")], PINNED_SHEET)
        self.assertIn("Fitted values against hardware/blinky.net and the existing scripts: agree", text)
        self.assertIn("result: no item is not met", text)

    def test_deterministic(self):
        with tempfile.TemporaryDirectory() as d:
            _c1, t1 = run_main(os.path.join(d, "a.txt"))
            _c2, t2 = run_main(os.path.join(d, "b.txt"))
        self.assertEqual(t1, t2)


class PlantedFaults(unittest.TestCase):
    """Each check fails on a fault planted for it."""

    def test_min_fails(self):
        self.assertTrue(bd.judge_min(19e-6, 20e-6, "F").startswith("not met"))
        self.assertTrue(bd.judge_min(21e-6, 20e-6, "F").startswith("meets"))

    def test_max_fails(self):
        self.assertTrue(bd.judge_max(46e3, 45e3, "Hz").startswith("not met"))
        self.assertTrue(bd.judge_max(44e3, 45e3, "Hz").startswith("meets"))

    def test_target(self):
        self.assertEqual(bd.judge_target(1.0, 1.0, False), "not met")
        self.assertEqual(bd.judge_target(1.0, 1.0, True), "optimal")
        self.assertEqual(bd.judge_target(1.25, 1.0, True), "acceptable")            # outside NEAR
        self.assertEqual(bd.judge_target(1.0, 1.0, True, window=(0.5, 0.9)), "acceptable")   # outside window

    def _board(self):
        comps, fitted, caps_on = bd.read_board()
        return comps, fitted, caps_on, bd.load("buck_parts"), bd.load("buck_fb"), bd.load("buck_cin")

    def test_inputs_agree_now(self):
        self.assertEqual(bd.check_inputs(*self._board())[0], [])

    def test_inputs_value_changed(self):
        comps, fitted, caps_on, bp, fb, cm = self._board()
        comps = copy.deepcopy(comps)
        comps["R204"]["value"] = "15k"
        self.assertTrue(any(x.startswith("R204") for x in bd.check_inputs(comps, fitted, caps_on, bp, fb, cm)[0]))

    def test_inputs_not_fitted_part_fitted(self):
        comps, _fitted, caps_on, bp, fb, cm = self._board()
        self.assertTrue(any(x.startswith("C208") for x in
                            bd.check_inputs(comps, lambda r: r in comps, caps_on, bp, fb, cm)[0]))

    def test_inputs_script_changed(self):
        comps, fitted, caps_on, bp, fb, cm = self._board()
        bp.C5 = 6.8e-9
        self.assertTrue(any(x.startswith("buck_parts.C5") for x in
                            bd.check_inputs(comps, fitted, caps_on, bp, fb, cm)[0]))

    def test_phase_margin_can_fail(self):
        # zero far above crossover (C5 50 pF): the phase margin must come out under 45 deg
        _fc, pm, _g = bd.margins(r1=52.3e3, r2=10e3, r5=14e3, c5=50e-12, cout=35e-6, iout=0.98, vout=4.984)
        self.assertLess(pm, 45.0)

    def test_phase_margin_example(self):
        fc, pm, gm = bd.margins(r1=12.4e3, r2=10e3, r5=4.99e3, c5=5.6e-9, cout=30e-6, iout=2.0, vout=1.8, rc=2e-3)
        self.assertAlmostEqual(fc / 19.8e3, 1, delta=0.01)
        self.assertGreater(pm, 85.0)
        self.assertIsNone(gm)


if __name__ == "__main__":
    unittest.main(verbosity=2)
