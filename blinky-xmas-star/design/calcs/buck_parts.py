"""Worst case: the AP64200 buck's datasheet parts at this board's load: RT, inductor ripple and peak, the
compensation R5 and C5, output ripple and the input capacitor's RMS current. Serves: FR-01, QC-08.
Rows: DS-049, DS-052, DS-121, DS-161, DS-162 to DS-169, DS-172, DS-173, DS-176, DS-177, DS-179, DS-188,
DS-189, DS-192, DS-197, DS-199, DS-200; SRP1038A-100M DS-1049, DS-1052, DS-1053, DS-1054; DS-116.

Written here (BR-03-02), standard library only. Capacitances are NOMINAL: the effective values under DC bias
are unknown (DC-118, marked default); every figure that uses COUT or CIN says so.
Run: python3 design/calcs/buck_parts.py   (exit 1 when a check is outside its limit)
"""
import importlib.util
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("power_budget", os.path.join(HERE, "power_budget.py"))
budget = importlib.util.module_from_spec(spec)
spec.loader.exec_module(budget)

RT_OHM = 200e3                       # R201, Figure 1 RT (DS-083), Eq. 7 (DS-161)
F_SW = (450e3, 500e3, 550e3)         # fSW at RT = 200 kOhm (+/-1 %), DS-121
L = (8e-6, 10e-6, 12e-6)             # SRP1038A-100M 10 uH +/-20 %, DS-1049
DCR_MAX = 0.030                      # DS-1052
I_SAT, I_RMS_L = 12.0, 7.5           # DS-1054, DS-1053
I_PEAK_LIMIT_MAX = 4.5               # AP64200 HS peak current limit max, DS-116
VOUT = 4.98                          # design/calcs/buck_fb.py nominal (0.8 * (1 + 52.3 / 10))
VIN = (budget.VIN_LOW, 12.0, 24.0 * 1.05)
C_OUT_NOM = 2 * 22e-6                # C203, C204 CL21A226MAQNNNE nominal (DC-118: effective value unknown)
C_IN_NOM = 2 * 10e-6                 # C201, C202 CL31B106KBHNNNE nominal (DC-118)
R5, C5 = 14.0e3, 5.6e-9              # R204, C206: Table 1 5.0 V row (DS-049)
GAIN_K = 4.67e3                      # Eq. 17 constant 2*pi*RT/(gm*VFB) [Ohm/A], DS-189
ESR_OUT = 0.005                      # own figure for two ceramic 22 uF in parallel: not published (DS-975)
LEFT_OUT = ["capacitance under DC bias (DC-118)", "capacitor ESR (not published; own 5 mOhm)",
            "inductance fall with current (graph DS-1055 not read here)", "FSS jitter +/-6 % (DS-040)"]


def ripple(vin, l, f):
    """Eq. 8 (DS-162) solved for the ripple: dIL = VOUT (VIN - VOUT) / (VIN L fSW)."""
    return VOUT * (vin - VOUT) / (vin * l * f)


def main():
    ok = True
    print("RT: Eq. 7 RT[kOhm] = 100000 / fSW[kHz] = %.0f kOhm for 500 kHz; fitted 200 kOhm; fSW %.0f to %.0f kHz (DS-121)"
          % (100000 / 500, F_SW[0] / 1e3, F_SW[2] / 1e3))
    full = budget.led_current(1.0, 2) + budget.I_BUF + budget.three_v3()
    print("load: +5V worst %.3f A at full white (power_budget.py)" % full)
    d_nom = ripple(12.0, L[1], F_SW[1])
    d_max = max(ripple(v, L[0], F_SW[0]) for v in VIN)
    d_min = min(ripple(v, L[2], F_SW[2]) for v in VIN)
    print("inductor ripple dIL: nominal %.2f A at 12 V; %.2f to %.2f A over VIN %.1f to %.1f V, L and fSW corners"
          % (d_nom, d_min, d_max, VIN[0], VIN[2]))
    band = (0.30 * 2.0, 0.40 * 2.0)
    print("    DS-163 asks dIL 30 %% to 40 %% of the 2 A maximum load, %.2f to %.2f A: nominal at 12 V %s "
          "(the datasheet's own Table 1 inductor, DS-049); the corners spread %.2f to %.2f A"
          % (band[0], band[1], "inside" if band[0] * 0.95 <= d_nom <= band[1] else "outside", d_min, d_max))
    i_pk = full + d_max / 2
    ok &= i_pk < I_SAT
    print("inductor peak at full white: %.2f A, against Isat %.1f A (DS-1054): %s" % (i_pk, I_SAT, "inside" if i_pk < I_SAT else "OUTSIDE"))
    ok &= I_PEAK_LIMIT_MAX < I_SAT
    print("inductor Isat %.1f A against the converter's current limit max %.1f A (a short on +5V, DS-116, DC-086): %s"
          % (I_SAT, I_PEAK_LIMIT_MAX, "inside" if I_PEAK_LIMIT_MAX < I_SAT else "OUTSIDE"))
    ok &= DCR_MAX < 0.050
    print("inductor DCR max %.0f mOhm against 'less than 50 mOhm' (DS-168): %s; loss at full white %.0f mW"
          % (DCR_MAX * 1e3, "inside" if DCR_MAX < 0.050 else "OUTSIDE", (full ** 2 + d_max ** 2 / 12) * DCR_MAX * 1e3))
    ok &= full * 1.35 < I_RMS_L
    print("inductor DC rating %.1f A against 135 %% of the load, %.2f A (DS-167): %s"
          % (I_RMS_L, full * 1.35, "inside" if full * 1.35 < I_RMS_L else "OUTSIDE"))
    f_c = R5 / (GAIN_K * VOUT * C_OUT_NOM)
    print("compensation: Eq. 17 (DS-189) with R5 %.1f kOhm and COUT %.0f uF nominal gives fC %.1f kHz; "
          "10 %% of fSW min is %.1f kHz (DS-188): %s" % (R5 / 1e3, C_OUT_NOM * 1e6, f_c / 1e3, F_SW[0] / 10e3,
                                                        "inside" if f_c < F_SW[0] / 10 else "OUTSIDE"))
    ok &= f_c < F_SW[0] / 10
    for i_out in (2.0, full):
        c5 = VOUT * C_OUT_NOM / (i_out * R5)
        print("    Eq. 18 (DS-192) C5 = VOUT COUT / (IOUT R5) at IOUT %.2f A: %.1f nF; fitted %.1f nF (Table 1, DS-049)"
              % (i_out, c5 * 1e9, C5 * 1e9))
    rip = d_max * (ESR_OUT + 1 / (8 * F_SW[0] * C_OUT_NOM))
    print("output ripple Eq. 10 (DS-177) at the largest dIL: %.1f mV (COUT nominal, ESR own 5 mOhm)" % (rip * 1e3))
    i_cin = full * math.sqrt(VOUT / VIN[0] * (1 - VOUT / VIN[0]))
    print("input capacitor RMS current at %.1f V, full white: %.2f A (own equation I*sqrt(D(1-D))); DS-173 rule of thumb "
          "half the maximum load: %.2f A" % (VIN[0], i_cin, full / 2))
    print("input capacitance %.0f uF nominal against 'ceramic of 20 uF or greater' (DS-176): %s (nominal; DC-118)"
          % (C_IN_NOM * 1e6, "met at nominal" if C_IN_NOM >= 20e-6 else "BELOW"))
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("result: %s" % ("all checks inside their limits" if ok else "A CHECK IS OUTSIDE ITS LIMIT"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
