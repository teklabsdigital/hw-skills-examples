"""Worst case: the pattern button filter (User controls frame): pull-up R601 to +3V3, the button SW602 to GND
on the button node, series R602 from the button node to BTN, filter C601 from BTN to GND, ESD diode D601 on
the button node. Serves FR-06; schematic.md circuit defaults (EL-48: debounce capacitor at the switch,
value from a calculation against the input's thresholds and the switch's contact rating).
DC-158 (the user): the button is debounced in hardware only; the filter is sized so that its time constant
covers the button's bounce time, or 10 ms where the datasheet gives none, relying on the input's hysteresis.
The TS-1187A drawing (DS-1022 to DS-1034, rev A0, render TS-1187A-B-A-B_p1) gives no bounce time, so 10 ms.
Rows: DS-1024 (TS-1187A contact rating 50 mA, 12 V DC), DS-1025 (100 mOhm); C601 CL21B225KAFNNNE 2.2 uF
+/-10 % X7R 25 V (LCSC page C19110, read 2026-12-02; datasheet not saved); STM32C011F6P6 DS-1231 (VIL
0.3 VDDIO1), DS-1232 (VIH 0.7 VDDIO1), DS-1233 (hysteresis 200 mV typical only), DS-1235 (total leakage
10 uA + 0.6 uA per pin), DS-1239 (graph: VIH(min) 0.49 VDD + 0.26, VIL(max) 0.39 VDD - 0.06, design values,
read from graph), DS-1267 (slow Schmitt triggers recommended); PESD5V0U1UA (datasheets/PESD5V0U1UA.pdf,
Table 6 p4: VRWM 5 V, IRM 100 nA max at 5 V, VBR 5.8 V min, VCL 11 V max at 1.3 A).

Written here (BR-03-08), resized for DC-158 (BR-03-10), standard library only, with hwskills/worstcase.py.
The generator reads R_PULL, R_SERIES, C_FILTER and the timing figures from here.
Run: python3 design/calcs/button.py   (exit 1 when a check is outside its limit)
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, "hwskills"))
sys.path.insert(0, HERE)
from worstcase import tol, extremes  # noqa: E402
import ldo_3v3  # noqa: E402

R_PULL = 10e3          # R601, 10 kOhm (the user's default pull, DC-057), 0805W8F1002T5E 1 %
R_SERIES = 10e3        # R602, 10 kOhm 1 %: sets the press time constant with C601 and limits pin current
C_FILTER = 2.2e-6      # C601, CL21B225KAFNNNE 2.2 uF +/-10 % X7R 25 V (DC-158; LCSC C19110)
C_BIAS_LOSS = 0.0      # capacitance lost under 3.5 V DC bias: not known (the maker's DC-bias curve is not saved);
                       # no figure from memory is used (as DC-118 rules for the buck capacitors); the run prints the
                       # largest loss the 10 ms check still allows
BOUNCE = 10e-3         # DC-158: the TS-1187A gives no bounce time (DS-1022 to DS-1034), so 10 ms
VHYS_TYP = 0.200       # DS-1233: input hysteresis 200 mV typical only (no minimum published)
VDD = extremes(ldo_3v3.result, ldo_3v3.INPUTS)[:3]
I_LEAK_PIN = 10.6e-6   # STM32 total pad leakage, ITotal_leak_max = 10 uA + 1 x 0.6 uA (staged electrical-66; the
                       # 0.6 uA is the typical figure taken as the maximum, none printed)
I_LEAK_ESD = 100e-9    # PESD5V0U1UA IRM max at 5 V (Table 6 p4)
VRWM_ESD = 5.0         # PESD5V0U1UA VRWM (Table 6 p4)
VBR_ESD_MIN = 5.8      # PESD5V0U1UA VBR min (Table 6 p4)
VCL_ESD_MAX = 11.0     # PESD5V0U1UA VCL max at IPPM 1.3 A (Table 6 p4)
CONTACT_I = 50e-3      # TS-1187A contact rating 50 mA (DS-1024)
CONTACT_V = 12.0       # TS-1187A contact rating 12 V DC (DS-1024)
ESD_Q = 150e-12 * 8e3  # own bound: a whole 8 kV, 150 pF contact strike (IEC 61000-4-2 level 4 values, from memory,
                       # not verified) taken as charge dumped into C601, with no share kept by D601
VIN_ABS_ABOVE = 4.0    # DS-1187: VIN max VDDIO1 + 4.0 V on an FT pin (5 V tolerant, DS-1178)
PRESS_SEEN_MAX = 50e-3  # own limit: a press is acted on within 50 ms, under the lag a user notices (from memory,
                        # not verified)
RELEASE_SEEN_MAX = 100e-3  # own limit: the release is seen within 100 ms, the shortest gap taken between two
                           # deliberate presses (from memory, not verified), so a quick second press is not lost
TAP_MIN = 60e-3        # own figure: the shortest deliberate tap taken as 60 ms (from memory, not verified)
LEFT_OUT = ["input hysteresis (200 mV typical only, DS-1233; not counted in the thresholds)",
            "C601 insulation resistance (not read; far above the 10 kOhm paths)",
            "C601 capacitance lost under DC bias (not known; the largest loss allowed is printed)",
            "the bounce time of the TS-1187A (not published; DC-158's 10 ms used)"]


def tau(r, c):
    return r * c


def corners():
    r_p, r_s, c = tol(R_PULL, 1), tol(R_SERIES, 1), tol(C_FILTER, 10)
    c = (c[0] * (1 - C_BIAS_LOSS), c[1], c[2])
    return r_p, r_s, c


def figures():
    r_p, r_s, c = corners()
    f = {}
    # press: BTN falls from VDD to VIL = 0.3 VDD through R602 into the closed contact
    f["press_min"] = tau(r_s[0], c[0]) * math.log(1 / 0.3)
    f["press_max"] = tau(r_s[2], c[2]) * math.log(1 / 0.3)
    # release: BTN rises from 0 to VIH = 0.7 VDD through R601 + R602
    f["release_min"] = tau(r_p[0] + r_s[0], c[0]) * math.log(1 / 0.3)
    f["release_max"] = tau(r_p[2] + r_s[2], c[2]) * math.log(1 / 0.3)
    # levels
    leak = I_LEAK_PIN + I_LEAK_ESD
    f["high_min"] = VDD[0] - leak * (r_p[2] + r_s[2]) - I_LEAK_ESD * 0      # released, BTN
    f["vih_max"] = 0.7 * VDD[2]
    f["low_max"] = I_LEAK_PIN * r_s[2]                                      # pressed, BTN (contact at 0 V)
    f["vil_min"] = 0.3 * VDD[0]
    # contact current at the moment of pressing: C601 discharges through R602, plus the pull-up
    f["contact_peak"] = VDD[2] / r_s[0] + VDD[2] / r_p[0]
    f["contact_steady"] = VDD[2] / r_p[0]
    # an ESD strike clamped at VCL: current through R602 toward the pin; FT pins take no positive injection
    # (DS-1194 'NA', DS-1274), so it is the pin voltage that matters: the strike's charge lands in C601
    f["pin_inject"] = (VCL_ESD_MAX - VDD[2]) / r_s[0]
    f["esd_rise"] = ESD_Q / c[0]
    # bounce: the shortest closure that pulls BTN from VDD to VIL (shorter glitches are filtered)
    f["glitch_reject"] = f["press_min"]
    # DC-158: the time constants themselves, at their lowest corner, against the 10 ms bounce time
    f["tau_press_min"] = tau(r_s[0], c[0])
    f["tau_release_min"] = tau(r_p[0] + r_s[0], c[0])
    # slope at the thresholds (V/s) and the time the 200 mV typical hysteresis spans there
    f["slope_press"] = 0.3 * VDD[2] / tau(r_s[2], c[2])
    f["slope_release"] = 0.3 * VDD[2] / tau(r_p[2] + r_s[2], c[2])
    f["hys_time"] = VHYS_TYP / max(f["slope_press"], f["slope_release"])
    # D601 leakage: its drop across R601 on the released button node
    f["esd_drop"] = I_LEAK_ESD * r_p[2]
    return f


def main():
    f = figures()
    fails = []

    def line(name, value, limit, ok, unit=""):
        print("%-58s %s  limit %s  %s" % (name, value, limit, "inside" if ok else "OUTSIDE"))
        if not ok:
            fails.append(name)

    print("R601 %.0f k, R602 %.0f k, C601 %.1f uF (%.2f to %.2f uF with tolerance, DC-bias loss not counted);"
          " +3V3 %.3f to %.3f V (design/calcs/ldo_3v3.py)"
          % (R_PULL / 1e3, R_SERIES / 1e3, C_FILTER * 1e6, corners()[2][0] * 1e6, corners()[2][2] * 1e6, VDD[0], VDD[2]))
    line("press time constant R602 x C601, lowest corner", "%.1f ms" % (f["tau_press_min"] * 1e3),
         ">= bounce %.0f ms (DC-158)" % (BOUNCE * 1e3), f["tau_press_min"] >= BOUNCE)
    line("release time constant (R601 + R602) x C601, lowest corner", "%.1f ms" % (f["tau_release_min"] * 1e3),
         ">= bounce %.0f ms (DC-158)" % (BOUNCE * 1e3), f["tau_release_min"] >= BOUNCE)
    line("closures shorter than this are filtered out", "%.2f ms" % (f["glitch_reject"] * 1e3),
         ">= bounce %.0f ms (DC-158)" % (BOUNCE * 1e3), f["glitch_reject"] >= BOUNCE)
    line("press seen after (BTN down to 0.3 VDD)", "%.2f to %.2f ms" % (f["press_min"] * 1e3, f["press_max"] * 1e3),
         "<= %.0f ms (own)" % (PRESS_SEEN_MAX * 1e3), f["press_max"] <= PRESS_SEEN_MAX)
    line("a deliberate tap is still seen (press seen within the tap)", "%.2f ms" % (f["press_max"] * 1e3),
         "<= tap %.0f ms (own)" % (TAP_MIN * 1e3), f["press_max"] <= TAP_MIN)
    line("release seen after (BTN up to 0.7 VDD)", "%.2f to %.2f ms" % (f["release_min"] * 1e3, f["release_max"] * 1e3),
         "<= %.0f ms (own)" % (RELEASE_SEEN_MAX * 1e3), f["release_max"] <= RELEASE_SEEN_MAX)
    print("  largest DC-bias loss of C601 that keeps the press time constant at %.0f ms: %.0f %% (not known; DC-118)"
          % (BOUNCE * 1e3, 100 * (1 - BOUNCE / (tol(R_SERIES, 1)[0] * tol(C_FILTER, 10)[0]))))
    print("  slope at the threshold: press %.0f V/s, release %.0f V/s; the 200 mV typical hysteresis (DS-1233) spans"
          " %.1f ms of the faster edge" % (f["slope_press"], f["slope_release"], f["hys_time"] * 1e3))
    line("BTN released, lowest level", "%.3f V" % f["high_min"], ">= VIH %.3f V" % f["vih_max"],
         f["high_min"] >= f["vih_max"])
    print("  margin %.3f V" % (f["high_min"] - f["vih_max"]))
    line("BTN pressed, highest level", "%.3f V" % f["low_max"], "<= VIL %.3f V" % f["vil_min"],
         f["low_max"] <= f["vil_min"])
    print("  margin %.3f V" % (f["vil_min"] - f["low_max"]))
    line("contact current, peak at press", "%.2f mA" % (f["contact_peak"] * 1e3),
         "<= %.0f mA (DS-1024)" % (CONTACT_I * 1e3), f["contact_peak"] <= CONTACT_I)
    print("  steady while held %.2f mA; contact voltage %.2f V against %.0f V DC (DS-1024)"
          % (f["contact_steady"] * 1e3, VDD[2], CONTACT_V))
    print("  D601 leakage %.0f nA x R601: %.2f mV off the released node (IRM, Table 6 p4)"
          % (I_LEAK_ESD * 1e9, f["esd_drop"] * 1e3))
    line("D601 stand-off against the button node", "%.3f V" % VDD[2], "<= VRWM %.1f V" % VRWM_ESD,
         VDD[2] <= VRWM_ESD)
    print("  margin to VBR min %.1f V: %.2f V (AN5612 3.1.2 asks for a good margin on VBR)"
          % (VBR_ESD_MIN, VBR_ESD_MIN - VDD[2]))
    line("BTN after a whole strike's charge lands in C601", "%.2f V" % (VDD[2] + f["esd_rise"]),
         "<= VDD + %.1f V = %.2f V (DS-1187)" % (VIN_ABS_ABOVE, VDD[0] + VIN_ABS_ABOVE),
         VDD[2] + f["esd_rise"] <= VDD[0] + VIN_ABS_ABOVE)
    print("  current toward the pin at the 11 V clamp, through R602: %.2f mA, which C601 takes; FT pins have no"
          " positive injection path (DS-1194, DS-1274)" % (f["pin_inject"] * 1e3))
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("check: %s" % ("FAIL " + ", ".join(fails) if fails else "all inside"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
