"""Worst case: the LED data line of the tree-topper (DC-174, DC-175). U701 and R702 sit on the stem; /LED_DIN runs
from R702 up the stem and through the neck to D801 DIN on the star's front; the chain hops from D825 (front) to
D826 (back) through a via; D850's DOUT runs back to R801 and TP801 on the stem. Serves FR-01. Rows: DS-622, DS-623
(DIN thresholds), DS-629, DS-631 (T0H, T1H), DS-637, DS-639, DS-640 (protective resistors), DS-644 (no DIN
capacitance, DOUT drive or pin rating published), DS-780 (buffer VOH), DS-790 (buffer delay).

Written here (BR-04-04), standard library only. It extends led_data.py and led_chain.py without changing them:
their figures are imported. A run of /LED_DIN this long is a line driven through 510 ohm, so it is checked as an
RC (the line is short against the edge) and by how much the slow edge moves the high time the LED reads.
Run: python3 design/calcs/topper_data.py   (exit 1 when a check fails at RUN_MAX)
"""
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import led_data  # noqa: E402
import led_chain  # noqa: E402
import topper_5v  # noqa: E402

# name: (min, nominal, max), source
R702 = (led_data.R_SERIES * 0.99, led_data.R_SERIES, led_data.R_SERIES * 1.01)   # 510 ohm 1 %, parts.csv
C_DIN = led_data.C_DIN                       # 15 pF own (DS-644: none published)
RUN = (0.080, 0.120, 0.200)                  # m: R702 to D801: stem 70 to 90 mm (DC-174) plus up to 30 mm into the
                                             # star; RUN_MAX 200 mm is the limit this calc proposes
W_DATA = (0.20e-3, 0.25e-3, 0.30e-3)         # m: data track width; 0.16 mm is the maker's 2 oz minimum
                                             # (datasheets/jlcpcb_copper-weight_2026-12-03.txt, line 169 to 171)
C_PER_M_PLANELESS = 80e-12                   # F/m: own upper figure where no solid plane lies under the track
                                             # (poured ground beside it on the star)
V_DRIVE = led_data.BUF_VOH_LIGHT             # 4.4 V: DS-780 at VCC 4.5 V, the cautious swing
VDD_LED = (topper_5v.V5[0] - 0.074, topper_5v.V5[2])   # LED 1 VDD: +5V min less the proposed-width drop, +5V max
TPD_BUF = led_data.TPD_MAX                   # 8.5 ns, DS-790: taken as a full rise-fall skew, cautious
T0H_LIM, T1H_LIM = led_chain.T0H, led_chain.T1H
SPI_T0H = (2 / (led_chain.HSI[2] / led_chain.SPI_DIV), 2 / (led_chain.HSI[0] / led_chain.SPI_DIV))
SPI_T1H = (5 / (led_chain.HSI[2] / led_chain.SPI_DIV), 5 / (led_chain.HSI[0] / led_chain.SPI_DIV))
HOP_MAX = 0.025                              # m: own: the longest LED-to-LED hop on a 125 mm outline ring with 25
                                             # LEDs is about 430 / 25 = 17 mm (topper_5v.py ring); 25 mm allowed
LEFT_OUT = ["DOUT drive, rise time and levels (DS-644): every DOUT is taken to drive its hop as it does on any strip",
            "LED DIN input capacitance (own 15 pF)", "the via at the front-to-back hop (about 0.3 pF, from memory)",
            "crosstalk from the +5V and switching nets: the rules unit keeps the data track off the buck's SW node"]


def t_cross_rise(rc, vs, vth):
    return rc * math.log(vs / (vs - vth))


def t_cross_fall(rc, vs, vth):
    return rc * math.log(vs / vth)


def main():
    fails = []

    def line(name, value, limit, ok):
        print("%-66s %s  limit %s  %s" % (name, value, limit, "inside" if ok else "OUTSIDE"))
        if not ok:
            fails.append(name)

    z0, tpd, lpm, cpm = topper_5v.microstrip(W_DATA[0], topper_5v.T_CU[2])
    print("/LED_DIN as a %.2f mm microstrip over the stem ground: Z0 %.0f ohm, %.2f ns/m, %.0f pF/m (IPC-2141, from"
          " memory); own %.0f pF/m where no plane lies under it" % (W_DATA[0] * 1e3, z0, tpd * 1e9, cpm * 1e12,
                                                                    C_PER_M_PLANELESS * 1e12))
    c_m = max(cpm, C_PER_M_PLANELESS)
    print("%-8s %9s %9s %9s %11s %13s %13s" % ("run", "C total", "RC", "10-90 %", "line delay", "T0H seen", "T1H seen"))
    worst = None
    for run in (0.080, 0.120, 0.160, 0.200, 0.300):
        c = C_DIN + c_m * run
        rc = R702[2] * c
        delay = tpd * run
        lo, hi = [], []
        for vth in (0.30 * VDD_LED[0], 0.65 * VDD_LED[1]):
            shift = t_cross_fall(rc, V_DRIVE, vth) - t_cross_rise(rc, V_DRIVE, vth)
            lo.append(shift)
            hi.append(shift)
        s_min, s_max = min(lo) - TPD_BUF, max(hi) + TPD_BUF
        t0 = (SPI_T0H[0] + s_min, SPI_T0H[1] + s_max)
        t1 = (SPI_T1H[0] + s_min, SPI_T1H[1] + s_max)
        print("%-8s %6.1f pF %6.1f ns %6.1f ns %8.2f ns %5.0f-%3.0f ns %5.0f-%3.0f ns" % (
            "%.0f mm" % (run * 1e3), c * 1e12, rc * 1e9, 2.2 * rc * 1e9, delay * 1e9, t0[0] * 1e9, t0[1] * 1e9,
            t1[0] * 1e9, t1[1] * 1e9))
        if abs(run - RUN[2]) < 1e-9:
            worst = (c, rc, delay, t0, t1)
    c, rc, delay, t0, t1 = worst
    line("T0H seen at D801 DIN, run %.0f mm" % (RUN[2] * 1e3), "%.0f to %.0f ns" % (t0[0] * 1e9, t0[1] * 1e9),
         "%.0f to %.0f ns (DS-629)" % (T0H_LIM[0] * 1e9, T0H_LIM[1] * 1e9), T0H_LIM[0] <= t0[0] and t0[1] <= T0H_LIM[1])
    line("T1H seen at D801 DIN, run %.0f mm" % (RUN[2] * 1e3), "%.0f to %.0f ns" % (t1[0] * 1e9, t1[1] * 1e9),
         "%.0f to %.0f ns (DS-631)" % (T1H_LIM[0] * 1e9, T1H_LIM[1] * 1e9), T1H_LIM[0] <= t1[0] and t1[1] <= T1H_LIM[1])
    line("R702 against the line's Z0 (source resistance above Z0: no overshoot)", "%.0f ohm" % R702[0],
         ">= Z0 %.0f ohm" % z0, R702[0] >= z0)
    line("edge against the round trip (lumped when 10-90 % >= 6 x one-way delay, own)", "%.1f ns" % (2.2 * rc * 1e9),
         ">= %.1f ns" % (6 * delay * 1e9), 2.2 * rc >= 6 * delay)
    print("  the 2.2 RC edge here (%.0f ns) is over led_data.py's own 10 %% of T0H (25 ns); the high time it moves is"
          " the figure that matters, checked above" % (2.2 * rc * 1e9))
    hop_c = c_m * HOP_MAX + C_DIN
    print("Hop D825 DOUT to D826 DIN through one via, and every LED-to-LED hop: at most %.0f mm, %.1f pF with the DIN;"
          " DOUT drive not published (DS-644), the same load as any strip hop" % (HOP_MAX * 1e3, hop_c * 1e12))
    print("D850 DOUT to R801: the DOUT drives the track before R801 directly; keep it no longer than the longest hop"
          " (%.0f mm), so no DOUT drives more than the chain already proves at every LED" % (HOP_MAX * 1e3))
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("check: %s" % ("FAIL " + ", ".join(fails) if fails else "all inside"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
