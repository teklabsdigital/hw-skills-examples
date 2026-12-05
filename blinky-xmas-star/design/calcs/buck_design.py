"""The AP64200 buck's fitted parts checked against the datasheet's own equations, at every corner, with one verdict
per item, for the one-page design sheet the user confirms (DC-238). Serves: FR-01, QC-02, QC-05, QC-08.
Rows: DS-049/159 (Table 1), DS-161 (Eq. 7), DS-158 (Eq. 6), DS-162 to DS-169 (Eq. 8, 9, inductor), DS-170 to DS-176
(input capacitor), DS-177 to DS-180 (Eq. 10, 11, output capacitor), DS-185 to DS-202 (loop compensation, Eq. 12 to 20),
DS-116 (current limit), DS-121 (fSW), DS-124 (VFB); SRP1038A-100M p1 table.

Written here (BR-04-22), standard library only, plus the project's hwskills/hwcommon.py (read only) to read the
exported netlist. Deterministic: fixed inputs, no randomness, no clock; the same output on every run.

Datasheet: datasheets/AP64200SP-13.pdf, DS43573 Rev. 2-2 (December 2024). Equations read from the page renders
(pages 16, 18, 19, 22: design/renders/AP64200SP-13_p18.png and the scratch renders of BR-04-22) and the text extract.
Verdict words: "optimal" = inside the datasheet's window and within NEAR (20 %, own threshold) of its target;
"acceptable" = meets every limit but away from the target (reason printed); "meets the minimum by X" where the
datasheet gives only a minimum; "not met"; "no verdict" where a needed figure is not published.

Run: python3 design/calcs/buck_design.py [--out FILE]   (writes design/calcs/buck_design.txt by default;
exit 1 when an item is "not met", 2 when the fitted values in hardware/blinky.net differ from this script's inputs)
"""
import argparse
import cmath
import contextlib
import importlib.util
import io
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
NETLIST = os.path.join(ROOT, "hardware", "blinky.net")
OUT = os.path.join(HERE, "buck_design.txt")
NEAR = 0.20                                   # own threshold for "near the target"

# ---------------------------------------------------------------- datasheet figures (AP64200, DS43573 Rev. 2-2)
GM = 0.15e-3            # error amplifier gm, p19 (Eq. 17 'Where')
RT_SENSE = 0.089        # current-sense gain RT [V/A], p19
VFB = (0.792, 0.800, 0.808)   # VFB CCM min/typ/max, p6 (DS-124)
K17 = 4.67e3            # Eq. 17 constant [Ohm/A] as printed, p19
F_SW = (450e3, 500e3, 550e3)  # fSW at RT = 200 kOhm, p6 (DS-121)
I_RATED = 2.0           # 'maximum load current of 2A', p15 (DS-163)
I_LIMIT_MAX = 4.5       # HS peak current limit max, p6 (DS-116)
RIPPLE_WINDOW = (0.30, 0.40)  # dIL as a fraction of 2 A, p15 (DS-163)
L_RANGE = (3.3e-6, 22e-6)     # 'approximately 3.3uH to 22uH', p15 (DS-166)
DC_RATING_FACTOR = 1.35       # 'at least 35% higher than the maximum load current', p15 (DS-167)
DCR_LIMIT = 0.050             # 'less than 50mOhm', p15 (DS-168)
CIN_MIN = 20e-6               # 'ceramic capacitor of 20uF or greater is sufficient', p16 (DS-176)
COUT_BASIS = 30e-6            # '2 x 22uF sufficient' p16, 'C2 = 2 x 22uF (Effectively, COUT ~ 30uF)' p20
FC_FRACTION = 0.10            # 'fC less than 10% of fSW', p18 (DS-188)
PM_MIN = 45.0                 # 'Phase Margin greater than 45 deg', p18 (DS-187)
GM_MAX_DB = -10.0             # 'Gain Margin less than -10dB', p18 (DS-186)
TABLE1 = [  # p14, Table 1 (fSW = 500 kHz): VOUT, R1 kOhm, L uH, R5 kOhm, C5 nF
    (1.2, 4.99, 3.3, 3.32, 5.6), (1.5, 8.66, 4.7, 4.22, 5.6), (1.8, 12.40, 4.7, 4.99, 5.6),
    (2.5, 21.50, 6.8, 6.98, 5.6), (3.3, 31.60, 6.8, 9.31, 5.6), (5.0, 52.30, 10.0, 14.0, 5.6),
    (12.0, 140.00, 22.0, 22.1, 5.6)]
EXAMPLE = dict(vin=12.0, vout=1.8, iout=2.0, fsw=500e3, fc=20e3, r1=12.4e3, r2=10e3, l=4.7e-6, cout=30e-6,
               rc=2e-3, r5=4.99e3, c5=5.6e-9)            # p20 conditions, p21 choices (Figure 31)
EXAMPLE_PUBLISHED = dict(r5=5.04e3, c5=5.41e-9, c6=(12.02e-12, 127.58e-12), c4=(128.4e-12, 320.9e-12),
                         fc=14.5e3, pm=74.5, gm_db=-14.4)  # p21 results, p22 first-order response

# ---------------------------------------------------------------- other parts' published figures
L_NOM, L_TOL = 10e-6, 0.20    # SRP1038A-100M 10 uH +/-20 %, datasheets/SRP1038A-100M.txt p1 table
L_DCR_MAX, L_IRMS, L_ISAT = 0.030, 7.5, 12.0    # same table: DCR max 30 mOhm, Irms 7.5 A, Isat 12 A
TOL = {"CL21A226MAQNNNE": 0.20, "CL31B106KBHNNNE": 0.10, "CC0805KRX7R9BB104": 0.10,
       "0805B562K101NT": 0.10}  # product pages / parts.csv (22 uF M = 20 %; 10 uF K; 100 nF K; 5.6 nF K)
R_TOL = 0.01                  # 1 % resistors (parts.csv)
DCBIAS = {"CL21A226MAQNNNE": "CL21A226MAQNNNE_dc-bias.txt", "CL31B106KBHNNNE": "CL31B106KBHNNNE_dc-bias.txt"}

# ---------------------------------------------------------------- this board's fitted values (checked against the netlist)
FITTED = {"R201": "200k", "R202": "52.3k", "R203": "10k", "R204": "14k", "C206": "5.6nF", "L201": "10uH",
          "C203": "22uF", "C204": "22uF"}
NOT_FITTED = ["C207", "C208"]   # C4 (FB feed-forward) and C6 (COMP to GND) positions
R1, R2, R5, C5, RT_RES = 52.3e3, 10e3, 14.0e3, 5.6e-9, 200e3


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(mod)
    return mod


def dcbias_scale(mpn, v):
    """1 + deltaC/100 at v volts, linear between the maker's points (datasheets/<MPN>_dc-bias.txt, 25 C)."""
    pts = []
    with open(os.path.join(ROOT, "datasheets", DCBIAS[mpn]), encoding="utf-8") as fh:
        for line in fh:
            p = line.strip().split(",")
            if len(p) == 2:
                try:
                    pts.append((float(p[0]), float(p[1])))
                except ValueError:
                    pass
    pts.sort()
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= v <= x1:
            return 1.0 + (y0 + (y1 - y0) * (v - x0) / (x1 - x0)) / 100.0
    raise ValueError("%s: %.2f V outside the saved curve" % (mpn, v))


def fmt_si(x, unit):
    for f, p in ((1e-12, "p"), (1e-9, "n"), (1e-6, "u"), (1e-3, "m"), (1.0, ""), (1e3, "k"), (1e6, "M")):
        if abs(x) < f * 1000 or p == "M":
            return "%.3g %s%s" % (x / f, p, unit)


# ---------------------------------------------------------------- verdicts (tested in buck_design_test.py)
def judge_min(value, minimum, unit=""):
    if value >= minimum:
        return "meets the minimum by %s (%.0f %%)" % (fmt_si(value - minimum, unit), 100 * (value / minimum - 1))
    return "not met: %s short of the minimum" % fmt_si(minimum - value, unit)


def judge_max(value, maximum, unit=""):
    if value < maximum:
        return "meets the limit by %s (%.0f %%)" % (fmt_si(maximum - value, unit), 100 * (1 - value / maximum))
    return "not met: %s over the limit" % fmt_si(value - maximum, unit)


def judge_target(value, target, limits_met, window=None):
    """optimal: limits met, inside the window (if any) and within NEAR of the target."""
    if not limits_met:
        return "not met"
    inside = window is None or window[0] <= value <= window[1]
    if inside and abs(value / target - 1) <= NEAR:
        return "optimal"
    return "acceptable"


# ---------------------------------------------------------------- equations
def eq6_vout(vfb, r1, r2):
    return vfb * (1 + r1 / r2)                                   # Eq. 6 solved for VOUT, p14


def eq7_rt_kohm(fsw):
    return 100000.0 / (fsw / 1e3)                                # Eq. 7, p14


def eq8_ripple(vin, vout, l, fsw):
    return vout * (vin - vout) / (vin * l * fsw)                 # Eq. 8 solved for dIL, p15


def eq8_l(vin, vout, dil, fsw):
    return vout * (vin - vout) / (vin * dil * fsw)               # Eq. 8, p15


def eq10_cap_term(dil, fsw, cout):
    return dil / (8 * fsw * cout)                                # Eq. 10 without ESR, p16


def eq11_cmin(l, itrans, dv_over, dv_under, vin, vout):
    return max(l * itrans ** 2 / (dv_over * vout), l * itrans ** 2 / (dv_under * (vin - vout)))   # Eq. 11, p16


def eq17_r5(fc, vout, cout):
    return K17 * fc * vout * cout                                # Eq. 17, p19


def eq17_fc(r5, vout, cout):
    return r5 / (K17 * vout * cout)                              # Eq. 17 solved for fC


def eq18_c5(vout, cout, iout, r5):
    return vout * cout / (iout * r5)                             # Eq. 18, p19


def eq19_c6(rc, cout, r5, fsw):
    return max(rc * cout / r5, 1 / (math.pi * fsw * r5))         # Eq. 19, p19


def eq20_c4(fc, r1):
    return (1 / (10 * math.pi * fc * r1), 1 / (4 * math.pi * fc * r1))   # Eq. 20, p19


def loop_gain(f, r1, r2, r5, c5, cout, iout, vout, reading="A", rc=0.0):
    """First-order loop gain T(j2pi f).
    Compensator: Eq. 12 with C4 and C6 open (Eq. 13 zero only). Reading A: prefactor gm*R2/(R1+R2), the form Eq. 17
    is solved from (unity gain at fC with K = VFB/VOUT); reading B: gm*R5/(R1+R2), Eq. 12 as printed on p18.
    Modulator: 1/RT (current-sense gain, p19); power stage: the load Ro = VOUT/IOUT with COUT (and ESR rc), the
    'single-order system' of p17. He(S), SE and Fm of Figure 28 have no published values and are left out."""
    s = 2j * math.pi * f
    pre = GM * (r2 if reading == "A" else r5) / (r1 + r2)
    comp = pre * (1 + s * r5 * c5) / (s * c5)
    zc = (1 + s * rc * cout) / (s * cout)
    zo = zc if iout <= 0 else (vout / iout) * zc / (vout / iout + zc)
    return comp / RT_SENSE * zo


def margins(**kw):
    """(fC, phase margin, gain margin dB or None) from a fine log sweep, 10 Hz to 2 MHz, bisected to 0.01 %."""
    def mag(f):
        return abs(loop_gain(f, **kw))
    lo, hi = 10.0, 2e6
    if mag(lo) < 1 or mag(hi) > 1:
        return None, None, None
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if mag(mid) > 1 else (lo, mid)
    fc = math.sqrt(lo * hi)
    pm = 180.0 + math.degrees(cmath.phase(loop_gain(fc, **kw)))
    if pm > 180:
        pm -= 360
    gmdb = None
    prev = None
    n = 4000
    for k in range(n + 1):
        f = 10 * (2e6 / 10) ** (k / n)
        ph = math.degrees(cmath.phase(loop_gain(f, **kw)))
        if prev is not None and prev[1] < 0 and ph > 0 and abs(ph) > 90:   # wrap through -180
            gmdb = 20 * math.log10(mag(f))
            break
        prev = (f, ph)
    return fc, pm, gmdb


# ---------------------------------------------------------------- the board
def read_board():
    sys.path.insert(0, os.path.join(ROOT, "hwskills"))
    import hwcommon  # noqa: E402  (project copy, read only)
    comps, nets = hwcommon.read_netlist(NETLIST)

    def fitted(ref):
        return ref in comps and "dnp" not in comps[ref].get("properties", {})

    def caps_on(net):
        out = []
        gnd = set((r, p) for r, p, _f, _t in nets.get("GND", []))
        for r, p, _f, _t in nets.get(net, []):
            if r.startswith("C") and fitted(r) and (r, "2" if p == "1" else "1") in gnd:
                out.append((r, comps[r]["fields"].get("MPN", ""), comps[r]["value"]))
        return sorted(out, key=lambda x: hwcommon.ref_key(x[0]))
    return comps, fitted, caps_on


def check_inputs(comps, fitted, caps_on, bp, fb, cin_mod):
    """Differences between the netlist, this script's inputs and the existing scripts' inputs."""
    diffs = []
    for ref, val in FITTED.items():
        if not fitted(ref) or comps[ref]["value"] != val:
            diffs.append("%s: netlist %s, script %s" % (ref, comps.get(ref, {}).get("value", "absent"), val))
    for ref in NOT_FITTED:
        if fitted(ref):
            diffs.append("%s fitted in the netlist; this script takes it as not fitted" % ref)
    pairs = [("buck_parts.R5", bp.R5, R5), ("buck_parts.C5", bp.C5, C5), ("buck_parts.L", bp.L[1], L_NOM),
             ("buck_parts.RT_OHM", bp.RT_OHM, RT_RES), ("buck_parts.F_SW", bp.F_SW, F_SW),
             ("buck_parts.DCR_MAX", bp.DCR_MAX, L_DCR_MAX), ("buck_parts.I_SAT", bp.I_SAT, L_ISAT),
             ("buck_parts.I_RMS_L", bp.I_RMS_L, L_IRMS), ("buck_parts.GAIN_K", bp.GAIN_K, K17),
             ("buck_fb.R_UPPER", fb.R_UPPER, R1), ("buck_fb.R_LOWER", fb.R_LOWER, R2),
             ("buck_fb.vfb", fb.INPUTS["vfb"], VFB)]
    for name, theirs, ours in pairs:
        if theirs != ours:
            diffs.append("%s = %r, this script %r" % (name, theirs, ours))
    notes = []
    n_in = len([c for c in caps_on("+VIN") if (c[1], c[2]) == cin_mod.BULK])   # bulk only, as buck_cin.py (BR-05-06)
    if abs(bp.C_IN_NOM - n_in * 10e-6) > 1e-9:
        notes.append("buck_parts.C_IN_NOM is %.0f uF (two capacitors); the netlist has %d x 10 uF (DC-169); "
                     "buck_cin.py reads the netlist and is the one used here" % (bp.C_IN_NOM * 1e6, n_in))
    return diffs, notes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=OUT, help="output text file (default design/calcs/buck_design.txt)")
    a = ap.parse_args(argv)
    lines = []
    p = lines.append
    sheet = []
    worst = {"not_met": 0}

    def row(item, eq, required, fitted_eff, margin, verdict):
        sheet.append("SHEET | %s | %s | %s | %s | %s | %s" % (item, eq, required, fitted_eff, margin, verdict))
        if verdict.startswith("not met"):
            worst["not_met"] += 1

    budget, bp, fb, cinm = load("power_budget"), load("buck_parts"), load("buck_fb"), load("buck_cin")
    comps, fitted, caps_on = read_board()
    diffs, notes = check_inputs(comps, fitted, caps_on, bp, fb, cinm)
    i_load = budget.led_current(1.0, 2) + budget.I_BUF + budget.three_v3()      # power_budget.py: +5V worst
    vin_lo, vin_nom, vin_adapt_max, vin_hot, vin_fault = budget.VIN_LOW, 12.0, 12.6, 14.8, 25.2
    vins = (vin_lo, vin_nom, vin_adapt_max, vin_fault)
    vout = {k: eq6_vout(v, r1, r2) for k, v, r1, r2 in
            (("min", VFB[0], R1 * (1 - R_TOL), R2 * (1 + R_TOL)), ("nom", VFB[1], R1, R2),
             ("max", VFB[2], R1 * (1 + R_TOL), R2 * (1 - R_TOL)))}
    ls = (L_NOM * (1 - L_TOL), L_NOM, L_NOM * (1 + L_TOL))

    p("AP64200 buck design check against DS43573 Rev. 2-2 (design/calcs/buck_design.py, BR-04-22)")
    p("Inputs: +5V worst load %.3f A (power_budget.py as it runs now, and its saved power_budget.txt since "
      "BR-05-06; sim_buck/sim_input.py's 'full' still says 0.977 A); +VIN %.2f V (12 V -5 %% less SS34), 12.0 V, 12.6 V "
      "(adaptor +5 %%), 25.2 V (wrong 24 V adaptor +5 %%, a fault case, DC-146)" % (i_load, vin_lo))
    p("Fitted values against hardware/blinky.net and the existing scripts: %s"
      % ("agree" if not diffs else "DIFFER: " + "; ".join(diffs)))
    for n in notes:
        p("  note: " + n)
    if diffs:
        print("\n".join(lines))
        return 2

    # ---- the datasheet's own worked example, reproduced (a check of the transcription)
    e = EXAMPLE
    ex_r5 = eq17_r5(e["fc"], e["vout"], e["cout"])
    ex_c5 = eq18_c5(e["vout"], e["cout"], e["iout"], e["r5"])
    ex_c6 = (e["rc"] * e["cout"] / e["r5"], 1 / (math.pi * e["fsw"] * e["r5"]))
    ex_c4 = eq20_c4(e["fc"], e["r1"])
    k_calc = 2 * math.pi * RT_SENSE / (GM * 0.8)
    p("")
    p("Datasheet example reproduced (p20 conditions, p21 results):")
    p("  Eq. 17 R5 %.2f kOhm (p21: 5.04); Eq. 18 C5 %.2f nF (p21: 5.41); Eq. 19 terms %.2f pF, %.2f pF (p21: 12.02, "
      "127.58); Eq. 20 C4 %.1f to %.1f pF (p21: 128.4 to 320.9)" % (ex_r5 / 1e3, ex_c5 * 1e9, ex_c6[0] * 1e12,
                                                                     ex_c6[1] * 1e12, ex_c4[0] * 1e12, ex_c4[1] * 1e12))
    p("  Eq. 17 constant from its own terms 2 pi RT / (gm VFB) = %.0f Ohm/A; printed 4.67e3 (used as printed)" % k_calc)
    ex_loop = {}
    for rd in ("A", "B"):
        ex_loop[rd] = margins(r1=e["r1"], r2=e["r2"], r5=e["r5"], c5=e["c5"], cout=e["cout"], iout=e["iout"],
                              vout=e["vout"], reading=rd, rc=e["rc"])
    for rd, (fc_, pm_, gm_) in sorted(ex_loop.items()):
        p("  first-order loop, reading %s, on the example: fC %.1f kHz, phase margin %.1f deg, gain margin %s "
          "(p22 publishes 14.5 kHz, 74.5 deg, -14.4 dB)" % (rd, fc_ / 1e3, pm_, "none (phase never reaches -180)"
                                                            if gm_ is None else "%.1f dB" % gm_))
    pm_gap = ex_loop["A"][1] - EXAMPLE_PUBLISHED["pm"]
    p("  => the published figures do not reproduce the maker's own loop response: reading A is %.1f deg more "
      "optimistic in phase margin; the maker's model holds terms not published (He(S), SE, Fm of Figure 28)" % pm_gap)
    p("  Table 1 back-solved with Eq. 17 and the example's 30 uF effective COUT: " + ", ".join(
        "%.1f V %.1f kHz" % (v, eq17_fc(r5 * 1e3, v, COUT_BASIS) / 1e3) for v, _r1, _l, r5, _c5 in TABLE1))
    fc_t1 = eq17_fc(14.0e3, 5.0, COUT_BASIS)
    p("  => Table 1's R5 values are Eq. 17 at fC about 20 kHz with 30 uF; the 5.0 V row: %.1f kHz. The design "
      "point used below as the target: fC = 20 kHz" % (fc_t1 / 1e3))
    FC_TARGET = 20e3

    # ---- (e) feedback divider and RT, reprinted
    p("")
    p("(e) Feedback divider R202/R203 (R1/R2) and RT R201 (reprinted from buck_fb.py and buck_parts.py, sources there)")
    p("  Eq. 6 (p14): VOUT %.3f V min, %.3f V nominal, %.3f V max (VFB 0.792 to 0.808 V p6, 1 %% resistors); "
      "limit 4.5 to 5.5 V (DS-773 buffer VCC min, DS-621 LED VDD max)" % (vout["min"], vout["nom"], vout["max"]))
    room_lo, room_hi = vout["min"] - 4.5, 5.5 - vout["max"]
    v_div = judge_target(vout["nom"], 5.0, vout["min"] >= 4.5 and vout["max"] <= 5.5)
    p("  verdict: %s (Table 1 5.0 V row R1 52.3k / R2 10k exactly; nominal %.1f %% from 5.0 V; room %.2f V low, "
      "%.2f V high)" % (v_div, 100 * (vout["nom"] / 5 - 1), room_lo, room_hi))
    row("Feedback divider R202/R203", "Eq. 6, p14; Table 1", "5.0 V; rail 4.5 to 5.5 V",
        "%.3f to %.3f V" % (vout["min"], vout["max"]), "%.2f V low, %.2f V high" % (room_lo, room_hi), v_div)
    rt_need = eq7_rt_kohm(500e3)
    v_rt = judge_target(RT_RES / 1e3, rt_need, True)
    p("  Eq. 7 (p14): RT = 100000 / 500 kHz = %.0f kOhm; fitted %.0f kOhm 1 %%; fSW 450 to 550 kHz (p6); verdict: %s"
      % (rt_need, RT_RES / 1e3, v_rt))
    row("RT R201", "Eq. 7, p14; p6", "%.0f kOhm for 500 kHz" % rt_need, "200 kOhm (450 to 550 kHz)", "0 %", v_rt)

    # ---- (a) input capacitors
    # bulk only: the 100 nF HF capacitor at VIN pin 2 (C214, DC-272, DC-274) is listed apart, as buck_cin.py does
    # (BR-05-06, FD-723); anything else on +VIN is caught by buck_cin.py's own check
    on_vin = caps_on("+VIN")
    cin = [c for c in on_vin if (c[1], c[2]) == cinm.BULK]
    n_in = len(cin)
    p("")
    p("(a) Input capacitors: %s, %d x 10 uF CL31B106KBHNNNE, -10 %% tolerance, DC bias from the maker's curve"
      % (", ".join(c[0] for c in cin), n_in))
    for c in on_vin:
        if (c[1], c[2]) in cinm.HF:
            p("  %s %s %s: %s" % (c[0], c[2], c[1], cinm.HF[(c[1], c[2])]))
    p("  The datasheet gives no input-ripple equation (section 13, p16); its figure is 'a ceramic capacitor of 20uF "
      "or greater is sufficient', read as effective (p19: 'use its worst case capacitance value')")
    cin_eff = {}
    for v in (vin_lo, vin_nom, vin_adapt_max, vin_hot, vin_fault):
        cin_eff[v] = n_in * 10e-6 * dcbias_scale("CL31B106KBHNNNE", v) * (1 - TOL["CL31B106KBHNNNE"])
        p("  +VIN %5.2f V: effective %5.1f uF at -10 %%%s" % (v, cin_eff[v] * 1e6,
          "  (fault case)" if v == vin_fault else "  (hot-plug peak, BR-03-13)" if v == vin_hot else ""))
    v_cin = judge_min(cin_eff[vin_adapt_max], CIN_MIN, "F")
    p("  verdict at 12.6 V (adaptor maximum, as DC-169): %s; at the 25.2 V fault case %.1f uF (accepted for that "
      "case, DC-146)" % (v_cin, cin_eff[vin_fault] * 1e6))
    row("Input caps C201, C202, C210 to C213", "p16 (no equation)", ">= 20 uF effective",
        "%.1f uF at 12.6 V, -10 %%" % (cin_eff[vin_adapt_max] * 1e6),
        "+%.1f uF" % ((cin_eff[vin_adapt_max] - CIN_MIN) * 1e6), v_cin)
    d_lo = vout["nom"] / vin_lo
    i_rms = i_load * math.sqrt(d_lo * (1 - d_lo))
    p("  RMS current: the datasheet's rule 'RMS current rating greater than half of the maximum load current' (p16): "
      "%.2f A at this board's %.3f A, %.2f A at the 2 A rating; I*sqrt(D(1-D)) = %.2f A at %.2f V (from memory, "
      "not verified), shared by %d capacitors" % (i_load / 2, i_load, I_RATED / 2, i_rms, vin_lo, n_in))
    p("  the capacitors' RMS current rating is not published (parts.csv 'not published', DS-170): no verdict")
    row("Input caps, RMS current", "p16 rule", "rating > %.2f A (half of %.3f A)" % (i_load / 2, i_load),
        "rating not published", "-", "no verdict")
    p("  context: placement, CN-013 own proxy 2.0 mm from VIN pin 2 (from DS-209 'as closely as possible'), held "
      "by C214 since DC-274; C201 next out on pin 2's +VIN copper")

    # ---- (b) output capacitors
    rail = caps_on("+5V")
    near = [c for c in rail if c[0] in ("C203", "C204")]
    others = [c for c in rail if c[0] not in ("C203", "C204")]

    def c_eff(caps, vbias, side):
        tot = 0.0
        for _r, mpn, val in caps:
            c0 = {"22uF": 22e-6, "10uF": 10e-6, "100nF": 100e-9}[val]
            k = dcbias_scale(mpn, vbias) if mpn in DCBIAS else 1.0
            t = TOL.get(mpn, 0.0)
            tot += c0 * k * (1 + side * t)
        return tot
    co = {"near_lo": c_eff(near, vout["max"], -1), "near_nom": c_eff(near, 4.98, 0),
          "near_hi": c_eff(near, vout["min"], +1)}
    co.update({"rail_lo": co["near_lo"] + c_eff(others, vout["max"], -1),
               "rail_nom": co["near_nom"] + c_eff(others, 4.98, 0),
               "rail_hi": co["near_hi"] + c_eff(others, vout["min"], +1), "nominal_44": 44e-6})
    p("")
    p("(b) Output capacitors: C203, C204 (2 x 22 uF CL21A226MAQNNNE, 0805 X5R, +/-20 %%) beside the converter; "
      "the whole +5V rail adds %s" % ", ".join("%d x %s %s" % (sum(1 for c in others if c[2] == v), v, m) for v, m in
                                                sorted(set((c[2], c[1]) for c in others))))
    p("  DC bias x%.3f (CL21A226MAQNNNE) and x%.3f (CL31B106KBHNNNE) at 4.98 V, as sim_buck/cout.txt; 100 nF "
      "counted at nominal (no curve saved); temperature not counted (no curve saved)"
      % (dcbias_scale("CL21A226MAQNNNE", 4.98), dcbias_scale("CL31B106KBHNNNE", 4.98)))
    p("  C203 + C204 effective: %.1f uF low (bias at %.2f V, -20 %%), %.1f uF nominal, %.1f uF high"
      % (co["near_lo"] * 1e6, vout["max"], co["near_nom"] * 1e6, co["near_hi"] * 1e6))
    p("  whole +5V rail effective: %.1f uF low, %.1f uF nominal, %.1f uF high (kept apart: at fSW only C203, C204 "
      "count; at the 10 to 40 kHz crossover the rail's capacitors all sit on the solid +5V plane, own reasoning)"
      % (co["rail_lo"] * 1e6, co["rail_nom"] * 1e6, co["rail_hi"] * 1e6))
    dil_all = [(eq8_ripple(v, vout["nom"], l, f), v, l, f) for v in vins for l in ls for f in F_SW]
    dil_max = max(dil_all)
    dil_max_normal = max(x for x in dil_all if x[1] <= vin_adapt_max)
    rip = eq10_cap_term(dil_max[0], dil_max[3], co["near_lo"])
    rip_n = eq10_cap_term(dil_max_normal[0], dil_max_normal[3], co["near_lo"])
    p("  Eq. 10 (p16), capacitive term with C203 + C204 low: %.1f mV p-p at the largest dIL %.2f A (%.1f V, %.0f uH, "
      "%.0f kHz); %.1f mV at the adaptor's range; the ESR term is left out: ESR not published (DS-975)"
      % (rip * 1e3, dil_max[0], dil_max[1], dil_max[2] * 1e6, dil_max[3] / 1e3, rip_n * 1e3, ))
    room = min(room_lo, room_hi)
    v_rip = judge_max(rip, room, "V")
    p("  the datasheet sets no ripple limit; against the rail's room %.0f mV (Eq. 6 corners to 4.5 / 5.5 V): %s"
      % (room * 1e3, v_rip))
    cmin = eq11_cmin(ls[2], i_load, room_hi, room_lo, vin_lo, vout["nom"])
    p("  Eq. 11 (p16): a 0 to %.3f A step, L %.0f uH, overshoot room %.0f mV, undershoot room %.0f mV, VIN %.2f V: "
      "COUT > %.1f uF" % (i_load, ls[2] * 1e6, room_hi * 1e3, room_lo * 1e3, vin_lo, cmin * 1e6))
    v_eq11 = judge_min(co["near_lo"], cmin, "F")
    p("  C203 + C204 low %.1f uF: %s" % (co["near_lo"] * 1e6, v_eq11))
    p("  '2 x 22uF ... is sufficient' (p16), which the example takes as 'Effectively, COUT ~ 30uF' (p20): C203 + C204 "
      "nominal %.1f uF is %.0f %% of it; the whole rail %.1f uF nominal (%.1f uF low) is %.0f %%"
      % (co["near_nom"] * 1e6, 100 * co["near_nom"] / COUT_BASIS, co["rail_nom"] * 1e6, co["rail_lo"] * 1e6,
         100 * co["rail_nom"] / COUT_BASIS))
    v_out = "acceptable" if (not v_rip.startswith("not") and not v_eq11.startswith("not")) else "not met"
    p("  verdict: %s: Eq. 10 and Eq. 11 met with wide margins; the ~30 uF basis is met by the whole rail, not by "
      "C203 + C204 alone (0805 X5R loses %.0f %% at 5 V; the maker's EVM uses 1210 X7R, eval guide p7)"
      % (v_out, 100 * (1 - dcbias_scale("CL21A226MAQNNNE", 4.98))))
    row("Output caps C203, C204 (+ rail)", "Eq. 10, Eq. 11, p16; p20",
        "Eq. 11 > %.1f uF; ~30 uF basis" % (cmin * 1e6),
        "%.1f uF near (%.1f low); %.1f uF rail" % (co["near_nom"] * 1e6, co["near_lo"] * 1e6, co["rail_nom"] * 1e6),
        "Eq. 11 x%.1f; ripple %.0f mV of %.0f mV" % (co["near_lo"] / cmin, rip * 1e3, room * 1e3), v_out)
    third = c_eff(near + [("C2xx", "CL21A226MAQNNNE", "22uF")], 4.98, 0)
    p("  option toward the basis: a third CL21A226MAQNNNE beside C203, C204: %.1f uF near nominal; Eq. 17 fC with "
      "the rail falls to %.1f kHz (from %.1f)" % (third * 1e6, eq17_fc(R5, vout["nom"], co["rail_nom"] + third -
                                                                       co["near_nom"]) / 1e3,
                                                  eq17_fc(R5, vout["nom"], co["rail_nom"]) / 1e3))

    # ---- (c) inductor
    p("")
    d_nom = eq8_ripple(vin_nom, vout["nom"], L_NOM, F_SW[1])
    d_lo_n = eq8_ripple(vin_lo, vout["nom"], L_NOM, F_SW[1])
    d_hi_n = eq8_ripple(vin_adapt_max, vout["nom"], L_NOM, F_SW[1])
    dmin = min(dil_all)
    p("(c) Inductor L201 SRP1038A-100M, 10 uH +/-20 %")
    p("  Eq. 8 (p15) dIL: %.3f A at 12 V, 10 uH, 500 kHz = %.1f %% of 2 A; %.2f to %.2f A over the adaptor's %.2f to "
      "12.6 V; %.2f to %.2f A over every corner (to the 25.2 V fault case)" % (d_nom, 100 * d_nom / I_RATED, d_lo_n,
                                                                               d_hi_n, vin_lo, dmin[0], dil_max[0]))
    l_win = [eq8_l(vin_nom, vout["nom"], fr * I_RATED, F_SW[1]) for fr in (RIPPLE_WINDOW[0], 0.35, RIPPLE_WINDOW[1])]
    p("  Eq. 8 for the 30 %% to 40 %% window (p15) at 12 V, 500 kHz: L %.2f uH (30 %%), %.2f uH (35 %%, centre), "
      "%.2f uH (40 %%)" % (l_win[0] * 1e6, l_win[1] * 1e6, l_win[2] * 1e6))
    pk = i_load + dil_max[0] / 2
    pk_rated = I_RATED + dil_max[0] / 2
    lim_ok = (L_RANGE[0] <= L_NOM <= L_RANGE[1] and L_ISAT > I_LIMIT_MAX and L_IRMS > DC_RATING_FACTOR * I_RATED
              and L_DCR_MAX < DCR_LIMIT)
    v_l = judge_target(L_NOM, l_win[1], lim_ok, window=(l_win[2], l_win[0]))
    p("  Eq. 9 (p15) peak: %.2f A at %.3f A load, %.2f A at the 2 A rating; Isat %.0f A (p1 table) against both and "
      "against the current limit max %.1f A (p6): %s" % (pk, i_load, pk_rated, L_ISAT, I_LIMIT_MAX,
                                                         judge_min(L_ISAT, I_LIMIT_MAX, "A")))
    p("  DC rating: Irms %.1f A against 135 %% of 2 A = %.2f A (p15): %s" % (L_IRMS, DC_RATING_FACTOR * I_RATED,
                                                                             judge_min(L_IRMS, DC_RATING_FACTOR * I_RATED, "A")))
    p("  DCR max %.0f mOhm against 'less than 50mOhm' (p15): %s; L 10 uH inside 3.3 to 22 uH (p15)"
      % (L_DCR_MAX * 1e3, judge_max(L_DCR_MAX, DCR_LIMIT, "Ohm")))
    p("  verdict: %s: %.1f %% of 2 A at 12 V is %.1f points under the window, inside it from %.1f V up; 10 uH is the "
      "datasheet's own Table 1 inductor for 5.0 V (p14), and p15 asks a larger inductance for light-load efficiency"
      % (v_l, 100 * d_nom / I_RATED, 100 * (RIPPLE_WINDOW[0] - d_nom / I_RATED),
         next(v / 10 for v in range(100, 400) if eq8_ripple(v / 10, vout["nom"], L_NOM, F_SW[1]) >= 0.6)))
    row("Inductor L201, ripple", "Eq. 8, p15", "dIL 30 to 40 %% of 2 A (L %.1f to %.1f uH)" % (l_win[2] * 1e6,
                                                                                              l_win[0] * 1e6),
        "10 uH: %.1f %% at 12 V" % (100 * d_nom / I_RATED), "%.1f points under" % (100 * (RIPPLE_WINDOW[0] - d_nom /
                                                                                            I_RATED)), v_l)
    row("Inductor L201, current and DCR", "Eq. 9, p15; p6", "Isat > 4.5 A limit; Irms > 2.7 A; DCR < 50 mOhm",
        "12 A; 7.5 A; 30 mOhm max", "x%.1f; x%.1f; 20 mOhm" % (L_ISAT / I_LIMIT_MAX, L_IRMS / 2.7),
        "meets the minimum")
    d82 = eq8_ripple(vin_nom, vout["nom"], 8.2e-6, F_SW[1])
    p("  option at the window's centre: 8.2 uH (SRP1038A-8R2M, p1 table: Isat 12.5 A, Irms 8 A, DCR 24 mOhm max): "
      "dIL %.3f A = %.1f %% at 12 V; peak +%.2f A; Eq. 10 ripple x%.2f; Eq. 11 COUT minimum x0.82; Eq. 17 and 18 "
      "unchanged (L is not in them)" % (d82, 100 * d82 / I_RATED, (d82 - d_nom) / 2, d82 / d_nom))

    # ---- (d) loop compensation
    p("")
    p("(d) Loop compensation: R204 = R5 14.0 kOhm 1 %, C206 = C5 5.6 nF X7R +/-10 %; C207 (C4) and C208 (C6) "
      "not fitted (Table 1: C4 OPEN, C6 OPEN)")
    fcs = {}
    for k in ("near_lo", "near_nom", "rail_lo", "rail_nom", "rail_hi", "nominal_44"):
        fcs[k] = eq17_fc(R5, vout["nom"], co[k])
    fc_worst = eq17_fc(R5 * (1 + R_TOL), vout["min"], co["near_lo"])
    fc_limit = FC_FRACTION * F_SW[0]
    p("  Eq. 17 (p19) solved for fC with R5 14.0 kOhm: " + "; ".join("%s %.1f uF -> %.1f kHz" % (k, co[k] * 1e6,
                                                                                               v / 1e3)
                                                                       for k, v in fcs.items()))
    p("  highest corner (C203 + C204 low, R5 +1 %%, VOUT min): %.1f kHz against 10 %% of fSW min = %.0f kHz (p18): %s"
      % (fc_worst / 1e3, fc_limit / 1e3, judge_max(fc_worst, fc_limit, "Hz")))
    r5_t = {k: eq17_r5(FC_TARGET, vout["nom"], co[k]) for k in ("near_nom", "rail_lo", "rail_nom", "rail_hi")}
    p("  R5 for the 20 kHz design point: " + "; ".join("%s %.1f kOhm" % (k, v / 1e3) for k, v in r5_t.items()))
    v_r5 = judge_target(fcs["rail_nom"], FC_TARGET, fc_worst < fc_limit)
    p("  verdict: %s: with the rail's capacitance fC %.1f kHz (%.0f %% from 20 kHz; %.1f to %.1f kHz over tolerance); "
      "C203 + C204 alone %.1f kHz; every corner under %.0f kHz" % (v_r5, fcs["rail_nom"] / 1e3,
                                                                    100 * (fcs["rail_nom"] / FC_TARGET - 1),
                                                                    fcs["rail_hi"] / 1e3, fcs["rail_lo"] / 1e3,
                                                                    fcs["near_nom"] / 1e3, fc_limit / 1e3))
    row("R5 R204, crossover fC", "Eq. 17, p19; p18", "fC < %.0f kHz; design point 20 kHz" % (fc_limit / 1e3),
        "14.0 kOhm: fC %.1f kHz (%.1f to %.1f)" % (fcs["rail_nom"] / 1e3, fcs["rail_hi"] / 1e3, fc_worst / 1e3),
        "%.1f kHz under the limit" % ((fc_limit - fc_worst) / 1e3), v_r5)
    p("  Eq. 18 (p19) C5 = VOUT COUT / (IOUT R5) at each corner:")
    c5s = {}
    for k in ("near_lo", "near_nom", "rail_nom", "rail_hi", "nominal_44"):
        for io_ in (I_RATED, i_load):
            c5s[(k, io_)] = eq18_c5(vout["nom"], co[k], io_, R5)
        p("    %-10s %5.1f uF: %5.1f nF at 2 A (the part's rating, the datasheet example's convention), %5.1f nF at "
          "%.3f A (this board's full load)" % (k, co[k] * 1e6, c5s[(k, I_RATED)] * 1e9, c5s[(k, i_load)] * 1e9, i_load))
    c5_spread = (min(c5s.values()), max(c5s.values()))
    c5_target = c5s[("rail_nom", i_load)]
    c5_conv = c5s[("rail_nom", I_RATED)]
    p("    spread %.1f to %.1f nF; at no load Eq. 18 has no finite value (IOUT -> 0); fitted 5.6 nF +/-10 %%"
      % (c5_spread[0] * 1e9, c5_spread[1] * 1e9))
    fz = 1 / (2 * math.pi * R5 * C5)
    fp = 1 / (2 * math.pi * (vout["nom"] / i_load) * co["rail_nom"])
    p("  zero (Eq. 13) %.2f kHz; output pole at %.3f A with the rail %.2f kHz: the zero sits x%.1f above the pole "
      "(Eq. 18 puts them together)" % (fz / 1e3, i_load, fp / 1e3, fz / fp))
    v_c5 = "acceptable"
    p("  verdict: %s: 5.6 nF is Table 1's value and within %.0f %% of Eq. 18 at the 2 A rating (%.1f nF, the example's "
      "convention), but %.0f %% under Eq. 18 at this board's full load (%.1f nF); phase margin is not set by it at "
      "first order (below)" % (v_c5, 100 * abs(C5 / c5_conv - 1), c5_conv * 1e9, 100 * (1 - C5 / c5_target),
                              c5_target * 1e9))
    row("C5 C206", "Eq. 18, p19; Table 1", "%.1f nF at %.3f A (%.1f nF at 2 A)" % (c5_target * 1e9, i_load,
                                                                                c5_conv * 1e9),
        "5.6 nF +/-10 %", "%.0f %% under at %.3f A" % (100 * (1 - C5 / c5_target), i_load), v_c5)
    c6 = [1 / (math.pi * f * R5) for f in (F_SW[2], F_SW[0])]
    c4 = [eq20_c4(f, R1) for f in (fcs["rail_hi"], fc_worst)]
    p("  Eq. 19 (p19) C6: the 1/(pi fSW R5) term %.0f to %.0f pF; the RC COUT / R5 term needs the ESR (not "
      "published); C6 optional, 'may be omitted' (p19); not fitted" % (c6[0] * 1e12, c6[1] * 1e12))
    p("  Eq. 20 (p19) C4: %.0f to %.0f pF over the fC corners; optional (p19); not fitted"
      % (min(x[0] for x in c4) * 1e12, max(x[1] for x in c4) * 1e12))
    row("C4 C207, C6 C208", "Eq. 19, 20, p19", "optional ('may be omitted')", "not fitted (Table 1: OPEN)", "-",
        "as the datasheet allows")

    # phase margin, first order
    p("  Phase and gain margin, first order from the published figures (gm 0.15 mS, RT 0.089 V/A, p19; Eq. 12, 13; "
      "the single-order stage of p17); ESR 0 (not published):")
    res = []
    for rd in ("A", "B"):
        for k in ("near_lo", "near_nom", "rail_lo", "rail_nom", "rail_hi"):
            for io_ in (0.0, i_load, I_RATED):
                for c5x in (C5 * 0.9, C5 * 1.1):
                    for r5x in (R5 * 0.99, R5 * 1.01):
                        fc_, pm_, gm_ = margins(r1=R1, r2=R2, r5=r5x, c5=c5x, cout=co[k], iout=io_, vout=vout["nom"],
                                                reading=rd)
                        res.append((pm_, fc_, gm_, rd, k, io_, c5x, r5x))
    for rd in ("A", "B"):
        sub = [x for x in res if x[3] == rd]
        lo_pm = min(sub)
        p("    reading %s: phase margin %.1f to %.1f deg; fC %.1f to %.1f kHz; worst at %s, %.3f A, C5 %.2f nF; gain "
          "margin: %s" % (rd, lo_pm[0], max(sub)[0], min(x[1] for x in sub) / 1e3, max(x[1] for x in sub) / 1e3,
                          lo_pm[4], lo_pm[5], lo_pm[6] * 1e9,
                          "none found (phase never reaches -180 deg)" if all(x[2] is None for x in sub) else "found"))
    pm_min = min(res)[0]
    for alt in (12e-9,):
        alt_pm = min(margins(r1=R1, r2=R2, r5=R5, c5=alt, cout=co[k], iout=i_load, vout=vout["nom"], reading="A")[1]
                     for k in ("near_lo", "rail_nom", "rail_hi"))
        base_pm = min(margins(r1=R1, r2=R2, r5=R5, c5=C5, cout=co[k], iout=i_load, vout=vout["nom"], reading="A")[1]
                      for k in ("near_lo", "rail_nom", "rail_hi"))
        p("    C5 option 12 nF (Eq. 18 at full load, E12): zero %.2f kHz; first-order phase margin at full load %.1f deg "
          "against %.1f deg with 5.6 nF; fC unchanged (R5 sets it)" % (1 / (2 * math.pi * R5 * alt) / 1e3, alt_pm,
                                                                       base_pm))
    p("  verdict: no verdict: first order gives at least %.1f deg (> 45 deg), but the same model gives %.1f deg on "
      "the datasheet's own example, where the maker publishes 74.5 deg and -14.4 dB (p22); the terms that make the "
      "difference are not published. First order less the %.1f deg gap: %.1f deg (an estimate, not a result)"
      % (pm_min, ex_loop["A"][1], pm_gap, pm_min - pm_gap))
    row("Phase margin, gain margin", "Eq. 12, 13, p18; p22", "> 45 deg; < -10 dB",
        "first order >= %.0f deg; no gain margin found" % pm_min, "not published terms", "no verdict")
    p("  Eq. 12 as printed (p18) has gm*R5 over (R1+R2) where Eq. 17 (p19) needs gm*R2/(R1+R2): a datasheet "
      "inconsistency (WR-22); both readings are run above")
    b_rail = max(x[1] for x in res if x[3] == "B" and x[4].startswith("rail"))
    b_near = max(x[1] for x in res if x[3] == "B" and x[4] == "near_lo")
    p("    reading B against the 45 kHz limit: highest fC %.1f kHz with the rail's capacitance (%s), %.1f kHz with "
      "C203 + C204 alone at their low corner (%s)" % (b_rail / 1e3, "under" if b_rail < fc_limit else "OVER",
                                                      b_near / 1e3, "under" if b_near < fc_limit else "OVER"))

    # ---- summary
    p("")
    p("One-page sheet rows (item | equation and page | required | fitted, effective | margin | verdict):")
    lines.extend(sheet)
    p("left out: capacitor temperature change and ageing (no curves saved); 100 nF DC bias; ESR of every capacitor "
      "(not published); inductance fall with current (graph not read); FSS +/-6 % jitter (p12); He(S), SE, Fm "
      "(no published values)")
    p("result: %s" % ("an item is NOT MET" if worst["not_met"] else "no item is not met"))
    text = "\n".join(lines) + "\n"
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(text)
    sys.stdout.write(text)
    return 1 if worst["not_met"] else 0


if __name__ == "__main__":
    sys.exit(main())
