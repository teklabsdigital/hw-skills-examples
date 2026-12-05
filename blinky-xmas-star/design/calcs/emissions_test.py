"""Planted faults for design/calcs/emissions.py (BR-04-11, WR-02, WR-14).
Part A: each planted change of an input moves the result by the amount the physics says, and the closed-form
spectra agree with a numeric Fourier sum. Part B: each test is shown to have teeth: a planted fault in the model
(a wrong exponent, a lost factor, a wrong corner) makes the test that should catch it fail.
Written here (BR-04-11), standard library only, deterministic. Run: python3 design/calcs/emissions_test.py
(exit 1 if a test fails or a planted model fault goes uncaught).
"""
import io
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import emissions as em  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append(bool(ok))
    print("%-78s %s%s" % (name, "ok" if ok else "TEST FAILED", ("  (" + detail + ")") if detail else ""))
    return bool(ok)


def near(a, b, tol):
    return abs(a - b) <= tol


def dft_line(wave, n, samples=20000):
    """Numeric amplitude of harmonic n of a periodic waveform given as a function of phase 0..1."""
    re = im = 0.0
    for k in range(samples):
        x = k / samples
        y = wave(x)
        re += y * math.cos(2 * math.pi * n * x)
        im += y * math.sin(2 * math.pi * n * x)
    return 2 * math.hypot(re, im) / samples


def trapezoid(a, d, tr_frac):
    """Pulse of height a, width d at 50 %, centred at 0.5, linear edges tr_frac of the period."""
    lo, hi = 0.5 - d / 2, 0.5 + d / 2

    def w(x):
        if x < lo - tr_frac / 2 or x > hi + tr_frac / 2:
            return 0.0
        if x < lo + tr_frac / 2:
            return a * (x - (lo - tr_frac / 2)) / tr_frac
        if x > hi - tr_frac / 2:
            return a * ((hi + tr_frac / 2) - x) / tr_frac
        return a
    return w


def triangle(di, dd):
    def w(x):
        return di * x / dd if x < dd else di * (1 - x) / (1 - dd)
    return w


SYNTH = """(kicad_pcb (version 20260206)
 (gr_line (start 0 0) (end 30 0) (layer "Edge.Cuts"))
 (gr_line (start 30 0) (end 30 100) (layer "Edge.Cuts"))
 (footprint "x:U" (layer "F.Cu") (at 10 10) (property "Reference" "U201")
   (pad "2" smd rect (at -2 0) (net "+VIN")) (pad "9" smd rect (at 0 0) (net "GND"))
   (pad "3" smd rect (at 2 0) (net "Net-(U201-SW)")))
 (footprint "x:C" (layer "F.Cu") (at 8 14) (property "Reference" "C201")
   (pad "1" smd rect (at 0 -1) (net "+VIN")) (pad "2" smd rect (at 2 -1) (net "GND")))
 (footprint "x:L" (layer "F.Cu") (at 20 10) (property "Reference" "L201")
   (pad "1" smd rect (at -4 0) (net "Net-(U201-SW)")) (pad "2" smd rect (at 4 0) (net "+5V")))
 (footprint "x:C" (layer "F.Cu") (at 24 16) (property "Reference" "C203")
   (pad "1" smd rect (at 0 -2) (net "+5V")) (pad "2" smd rect (at 0 2) (net "GND")))
 (segment (start 0 50) (end 0 80) (width 0.2) (layer "F.Cu") (net "/LED_DIN"))
 (segment (start 0 80) (end 4 83) (width 0.2) (layer "F.Cu") (net "/LED_DIN"))
)"""


def part_a():
    v = [em.corner(i) for i in range(3)]
    typ = v[1]
    g = {"board_len": (0.1934, "t"), "hops": ([(None, 0.02)] * 49, "t"), "star_path": (0.1, "t")}

    # 1 a doubled loop area raises the differential-mode field by 6.02 dB
    for key, name in (("hot_dm", "hot_area"), ("out_dm", "out_area")):
        w = dict(typ)
        w[name] *= 2
        d = em.db_uv(em.field(key, w, g, 150e6, 3.0)) - em.db_uv(em.field(key, typ, g, 150e6, 3.0))
        if key == "hot_dm":   # the loop's own inductance also moves the ring, so only the trapezoid part is exact
            d = em.db_uv(em.e_dm(150e6, w[name], 1e-3, 3.0)) - em.db_uv(em.e_dm(150e6, typ[name], 1e-3, 3.0))
        check("planted: doubled %s raises the %s field by 6.02 dB" % (name, key), near(d, 6.02, 0.02), "%.3f dB" % d)
    # 2 the differential-mode field grows 40 dB/decade with frequency at fixed current
    d = em.db_uv(em.e_dm(200e6, 1e-5, 1e-3, 3)) - em.db_uv(em.e_dm(100e6, 1e-5, 1e-3, 3))
    check("planted: doubled frequency at a fixed loop current raises E by 12.04 dB", near(d, 12.04, 0.02), "%.3f" % d)
    # 3 a halved rise time doubles the upper corner frequency, and 6 dB more above both corners
    c1 = em.corner_freqs(0.4, 500e3, 4e-9)[1]
    c2 = em.corner_freqs(0.4, 500e3, 2e-9)[1]
    check("planted: halved rise time moves the upper corner from %.0f to %.0f MHz" % (c1 / 1e6, c2 / 1e6),
          near(c2 / c1, 2.0, 1e-9))
    d = em.db_uv(em.trap_env(12, 0.4, 500e3, 2e-9, 500e6)) - em.db_uv(em.trap_env(12, 0.4, 500e3, 4e-9, 500e6))
    check("planted: halved rise time raises a line above both corners by 6.02 dB", near(d, 6.02, 0.02), "%.3f" % d)
    d = em.db_uv(em.trap_env(12, 0.4, 500e3, 2e-9, 10e6)) - em.db_uv(em.trap_env(12, 0.4, 500e3, 4e-9, 10e6))
    check("planted: below the upper corner the rise time changes nothing", near(d, 0.0, 1e-9), "%.3f" % d)
    # 4 closed forms against a numeric Fourier sum
    worst = 0.0
    for n in (1, 2, 3, 7, 15):
        num = dft_line(trapezoid(5.0, 0.4, 0.02), n)
        ana = em.trap_line(5.0, 0.4, 1.0, 0.02, n)
        worst = max(worst, abs(num - ana) / max(ana, 1e-9))
    check("trapezoid line amplitude equals a numeric Fourier sum (n 1 to 15)", worst < 2e-3, "worst %.2e" % worst)
    env_ok = all(em.trap_env(5.0, 0.4, 1.0, 0.02, n) >= em.trap_line(5.0, 0.4, 1.0, 0.02, n) - 1e-12
                 for n in range(1, 400))
    check("trapezoid envelope is never below the exact line (n 1 to 399)", env_ok)
    worst = 0.0
    for n in (1, 2, 3, 5, 9):
        num = dft_line(triangle(1.0, 0.42), n)
        ana = em.tri_line(1.0, 0.42, n)
        worst = max(worst, abs(num - ana) / max(ana, 1e-9))
    check("triangle line amplitude equals a numeric Fourier sum (n 1 to 9)", worst < 2e-3, "worst %.2e" % worst)
    # 5 damped ring: the spectrum peaks at f_r with |V| = A tau / 2 (high-Q limit)
    fr, q, a = 200e6, 8.0, 1.0
    tau = q / (math.pi * fr)
    peak = em.ring_spec(a, fr, q, fr)
    check("damped ring peaks at A tau / 2 at its own frequency (Q 8)", near(peak / (a * tau / 2), 1.0, 0.01),
          "%.4f" % (peak / (a * tau / 2)))
    check("damped ring falls off its frequency (2 f_r at least 10 dB down)",
          em.db_uv(em.ring_spec(a, fr, q, 2 * fr)) < em.db_uv(peak) - 10)
    # 6 the common-mode field is capped at a resonant dipole's 120 I / r
    e = em.e_cm(900e6, 2.2, 1e-6, 3.0)
    check("common-mode field capped at 120 I / r far above resonance", near(e, 120e-6 / 3, 1e-12))
    e = em.e_cm(10e6, 0.1, 1e-6, 3.0)
    check("common-mode field of a short wire is 1.257e-6 f L I / r", near(e, 1.257e-6 * 10e6 * 0.1e-6 / 3, 1e-15))
    # 7 distance: 10 m is 10.46 dB below 3 m
    d = em.db_uv(em.e_dm(100e6, 1e-5, 1e-3, 3)) - em.db_uv(em.e_dm(100e6, 1e-5, 1e-3, 10))
    check("1/r: the field at 10 m is 10.46 dB below 3 m", near(d, 10.46, 0.01), "%.3f" % d)
    # 8 the yardstick lines
    check("radiated limit at 230 MHz is the tighter 40 dBuV/m (15.109(c))", em.limit_at(em.RAD_LIMIT_3M, 230e6) == 40.0)
    check("radiated limit at 500 MHz is 47 dBuV/m at 3 m, 37 at 10 m",
          em.limit_at(em.RAD_LIMIT_3M, 500e6) == 47.0 and em.limit_at(em.RAD_LIMIT_10M, 500e6) == 37.0)
    mid = math.sqrt(0.15e6 * 0.5e6)
    check("conducted QP falls with log f: 66, 61 at the log midpoint, 56",
          near(em.con_limit_at(0.15e6, 0), 66, 1e-9) and near(em.con_limit_at(mid, 0), 61, 1e-9)
          and near(em.con_limit_at(0.5e6, 0), 56, 1e-9))
    # 9 spreading credit: none at fss_credit 0, the full 10 log(2 x 6 % f / RBW) at 1
    w = dict(typ)
    w["fss_credit"] = 1.0
    c = em.fss_db(w, 100e6, 120e3)
    check("planted: full FSS credit at 100 MHz is 10 log(2 x 0.06 x 100 MHz / 120 kHz) = 20.0 dB",
          near(c, 10 * math.log10(0.12 * 100e6 / 120e3), 1e-9), "%.2f" % c)
    w["fss_credit"] = 0.0
    check("planted: no FSS credit at fss_credit 0", em.fss_db(w, 100e6, 120e3) == 0.0)
    # 10 conducted: the bead alone does nothing at fSW; an LC in FB101 and C101 does
    vw = v[2]
    link = em.db_uv(em.v_j101(vw, 500e3))
    bead = em.db_uv(em.v_j101(vw, 500e3, "bead"))
    lc = em.db_uv(em.v_j101(vw, 500e3, "lc"))
    check("planted: the 120 ohm bead alone gains under 1 dB at 500 kHz", abs(link - bead) < 1.0, "%.2f dB" % (link - bead))
    check("planted: into the 50 ohm LISN the LC option gains under 6 dB (C101 on the converter side)",
          0 <= link - lc < 6, "%.1f dB" % (link - lc))
    il = em.input_path(vw, 500e3, "link", em.z_lead(vw, 500e3))[1]
    il_lc = em.input_path(vw, 500e3, "lc", em.z_lead(vw, 500e3))[1]
    check("planted: into the plug pack the LC option cuts the lead current by over 10 dB at 500 kHz",
          em.db_uv(il) - em.db_uv(il_lc) > 10, "%.1f dB" % (em.db_uv(il) - em.db_uv(il_lc)))
    check("the lead's impedance is capped at the pair's line impedance at 100 MHz",
          em.z_lead(vw, 100e6) == complex(em.Z_LINE, 0))
    w = dict(vw)
    w["lead_len"] *= 2
    d = em.db_uv(em.input_path(w, 500e3, "link", em.z_lead(w, 500e3))[1]) - em.db_uv(il)
    check("planted: a lead twice as long (twice its inductance) lowers the 500 kHz lead current by about 6 dB",
          near(d, -6.0, 0.6), "%.2f dB" % d)
    w = dict(vw)
    w["cin_c"] *= 2
    d = em.db_uv(em.v_j101(w, 500e3)) - link
    check("planted: doubled input capacitance lowers the 500 kHz line by about 6 dB", near(d, -6.0, 0.5), "%.2f" % d)
    # 11 sensitivity reports the doubling of an area as +6 dB
    s = dict(em.sensitivity("out_dm", typ, g, 150e6, top=10))
    check("sensitivity: out_area doubling reads +6.0 dB on the output loop", near(s.get("out_area", 0), 6.02, 0.05),
          "%s" % s.get("out_area"))
    # 12 geometry from a board file: hot loop, output loop and routed /LED_DIN length
    b = em.read_board_bytes(SYNTH.encode())
    gg = em.geometry(b)
    # hot loop: C201 +VIN (8,13), U201 VIN (8,10), U201 GND (10,10), C201 GND (10,13): 2 x 3 = 6 mm2
    check("board: hot loop area from placed pads is 6.0 mm2", near(gg.get("hot_area", (0,))[0], 6e-6, 1e-9),
          "%s" % (gg.get("hot_area"),))
    # output loop: SW (12,10), L201 (16,10), (24,10), C203 +5V (24,14), GND (24,18), U201 GND (10,10)
    poly = [(12, 10), (16, 10), (24, 10), (24, 14), (24, 18), (10, 10)]
    check("board: output loop area from placed pads", near(gg.get("out_area", (0,))[0], em.shoelace(poly) * 1e-6, 1e-9),
          "%s" % (gg.get("out_area"),))
    check("board: routed /LED_DIN length 35 mm from its tracks", near(gg.get("din_len", (0,))[0], 0.035, 1e-9))
    check("board: Edge.Cuts height 100 mm", near(gg["board_len"][0], 0.1, 1e-9))
    v2 = em.apply_geometry(em.corner(2), gg)
    check("board figures replace the assumed corners", v2["hot_area"] == gg["hot_area"][0]
          and near(v2["din_len"], 0.035, 1e-12) and v2["out_area"] == gg["out_area"][0])
    # 13 calibration: a measured lead current gives the field by the common-mode formula
    keep = dict(em.CAL["lead_cm_dbua"])
    em.CAL["lead_cm_dbua"].clear()
    em.CAL["lead_cm_dbua"][100.0] = 20.0
    rows = em.calibrated({"board_len": (0.1934, "t")})
    em.CAL["lead_cm_dbua"].clear()
    em.CAL["lead_cm_dbua"].update(keep)
    want = em.db_uv(min(1.257e-6 * 100e6 * 2.1934 * 1e-5, 120 * 1e-5) / 3)
    check("calibration: 20 dBuA at 100 MHz predicts %.1f dBuV/m at 3 m" % want, rows and near(rows[0][2], want, 1e-6))
    keep = em.CAL["sw_rise_ns"]
    em.CAL["sw_rise_ns"] = 1.0
    tr = em.buck_parts(typ)[1]
    em.CAL["sw_rise_ns"] = keep
    check("calibration: a measured 1 ns rise replaces the assumed edge", near(tr, 1e-9, 1e-15))
    keep = (em.CAL["ring_freq_mhz"], em.CAL["ring_amp_v"])
    em.CAL["ring_freq_mhz"], em.CAL["ring_amp_v"] = 150.0, 2.0
    _, _, _, fr, ring_v, _ = em.buck_parts(typ)
    em.CAL["ring_freq_mhz"], em.CAL["ring_amp_v"] = keep
    check("calibration: a measured 150 MHz, 2 V ring replaces the assumed ring", near(fr, 150e6, 1e-3) and ring_v == 2.0)
    # 14 determinism: two runs on the same board give the same bytes
    board = em.read_board(em.BOARD)
    o1, o2 = io.StringIO(), io.StringIO()
    em.main(out=o1, board=board)
    em.main(out=o2, board=board)
    check("two runs on the same board give identical output", o1.getvalue() == o2.getvalue() and len(o1.getvalue()) > 1000)


def part_b():
    """Each planted model fault must make its test fail (the tests have teeth)."""
    caught = []

    def expect_fail(name, mutate, restore, test):
        mutate()
        try:
            ok = test()
        finally:
            restore()
        caught.append(not ok)
        print("%-78s %s" % ("model fault caught: " + name, "ok" if not ok else "NOT CAUGHT"))

    orig_edm = em.e_dm
    expect_fail("field grows as f, not f^2",
                lambda: setattr(em, "e_dm", lambda f, a, i, r: 2.63e-14 * f * 1e8 * a * i / r),
                lambda: setattr(em, "e_dm", orig_edm),
                lambda: near(em.db_uv(em.e_dm(200e6, 1e-5, 1e-3, 3)) - em.db_uv(em.e_dm(100e6, 1e-5, 1e-3, 3)), 12.04, 0.02))
    expect_fail("field grows as the square root of the area",
                lambda: setattr(em, "e_dm", lambda f, a, i, r: 2.63e-14 * f * f * math.sqrt(a * 1e-5) * i / r),
                lambda: setattr(em, "e_dm", orig_edm),
                lambda: near(em.db_uv(em.e_dm(150e6, 2e-5, 1e-3, 3)) - em.db_uv(em.e_dm(150e6, 1e-5, 1e-3, 3)), 6.02, 0.02))
    orig_env = em.trap_env
    expect_fail("upper corner at 1/tr instead of 1/(pi tr)",
                lambda: setattr(em, "corner_freqs", lambda d, f0, tr: (f0 / (math.pi * d), 1.0 / tr)),
                lambda: setattr(em, "corner_freqs", em_corner),
                lambda: near(em.corner_freqs(0.4, 500e3, 2e-9)[1], 1 / (math.pi * 2e-9), 1.0))
    expect_fail("envelope drops the rise-time term",
                lambda: setattr(em, "trap_env", lambda a, d, f0, tr, f: 2 * a * d * min(1, 1 / (math.pi * f / f0 * d))),
                lambda: setattr(em, "trap_env", orig_env),
                lambda: near(em.db_uv(em.trap_env(12, 0.4, 500e3, 2e-9, 500e6))
                             - em.db_uv(em.trap_env(12, 0.4, 500e3, 4e-9, 500e6)), 6.02, 0.02))
    orig_line = em.trap_line
    expect_fail("trapezoid line missing the factor 2",
                lambda: setattr(em, "trap_line", lambda a, d, f0, tr, n: orig_line(a, d, f0, tr, n) / 2),
                lambda: setattr(em, "trap_line", orig_line),
                lambda: abs(dft_line(trapezoid(5.0, 0.4, 0.02), 3) - em.trap_line(5.0, 0.4, 1.0, 0.02, 3)) < 1e-3)
    orig_cm = em.e_cm
    expect_fail("common-mode field without the resonance cap",
                lambda: setattr(em, "e_cm", lambda f, L, i, r: 1.257e-6 * f * L * i / r),
                lambda: setattr(em, "e_cm", orig_cm),
                lambda: near(em.e_cm(900e6, 2.2, 1e-6, 3.0), 120e-6 / 3, 1e-12))
    orig_lim = em.RAD_LIMIT_3M
    expect_fail("band edge takes the looser limit",
                lambda: setattr(em, "RAD_LIMIT_3M", ((30e6, 229.9e6, 40.0), (229.9e6, 1000e6, 47.0))),
                lambda: setattr(em, "RAD_LIMIT_3M", orig_lim),
                lambda: em.limit_at(em.RAD_LIMIT_3M, 230e6) == 40.0)
    vw = em.corner(2)

    def lc_cut():
        a = em.input_path(vw, 500e3, "link", em.z_lead(vw, 500e3))[1]
        b = em.input_path(vw, 500e3, "lc", em.z_lead(vw, 500e3))[1]
        return em.db_uv(a) - em.db_uv(b) > 10
    keep_l = em.FILT_L
    expect_fail("the LC option without its inductor in FB101",
                lambda: setattr(em, "FILT_L", 1e-12),
                lambda: setattr(em, "FILT_L", keep_l),
                lc_cut)
    orig_zl = em.z_lead
    expect_fail("the lead's impedance not capped at its line impedance",
                lambda: setattr(em, "z_lead", lambda v, f: complex(v["z_pack"], 2 * math.pi * f * 1e-6)),
                lambda: setattr(em, "z_lead", orig_zl),
                lambda: em.z_lead(vw, 100e6) == complex(em.Z_LINE, 0))
    return all(caught)


em_corner = em.corner_freqs


def main():
    part_a()
    teeth = part_b()
    ok = all(RESULTS) and teeth
    print("%d checks, %d failed; every planted model fault caught: %s" % (len(RESULTS), RESULTS.count(False),
                                                                          "yes" if teeth else "NO"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
