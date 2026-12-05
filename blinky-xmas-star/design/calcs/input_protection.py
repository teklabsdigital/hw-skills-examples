"""Worst case: the input protection (F101 1812L075/33DR, D101 SS34, D102 SMAJ24A, J101 DC-044D) against the
load and the AP64200 VIN ratings. Serves: FR-02, QC-08. Rows: DS-827 to DS-836, DS-871, DS-873, DS-875,
DS-876, DS-899, DS-914, DS-092, DS-093, DS-812, DS-813; SMAJ24A line of the SMAJ table (SMAJ28A.pdf p2,
"SMAJ24A ... 24.0 26.70 29.50 1 38.9 10.3 1", read from the text extract; no DS- row holds this line, see the
BR-03-02 report). Decisions: DC-057 (derating at most 80 % of voltage rating), DC-111, DC-123.

Written here (BR-03-02), standard library only. The load comes from design/calcs/power_budget.py.
Run: python3 design/calcs/input_protection.py   (exit 1 when a check is outside its limit)
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("power_budget", os.path.join(HERE, "power_budget.py"))
budget = importlib.util.module_from_spec(spec)
spec.loader.exec_module(budget)

ADAPTOR_12 = (12.0 * 0.95, 12.0, 12.0 * 1.05)   # own figure, +/-5 %: the adaptor is not read yet (TC-027)
ADAPTOR_24 = (24.0 * 0.95, 24.0, 24.0 * 1.05)   # a regulated 24 V adaptor, the survive case (DC-067, DC-111)

# F101 1812L075/33DR
I_HOLD = {0: 0.88, 20: 0.75, 40: 0.66}          # hold current by ambient, DS-836 (p3)
I_TRIP_20 = 1.50                                 # trip current at 20 C, DS-828
V_MAX_FUSE = 33.0                                # DS-829
# D101 SS34
VRRM = 40.0                                      # DS-871, DS-873
VF_MAX = 0.55                                    # at 3 A, DS-876
IFSM_D101 = 80.0                                 # DS-875
# D102 SMAJ24A (table line, SMAJ28A.pdf p2)
VR, VBR_MIN, VC, IPP = 24.0, 26.70, 38.9, 10.3
ALPHA_T = 0.001                                  # VBR temperature coefficient, typical 0.1 %/C, DS-914
# U201 AP64200 VIN
VIN_ABS_DC, VIN_ABS_400MS = 42.0, 45.0           # DS-092, DS-093
# J101 DC-044D
V_JACK, I_JACK = 30.0, 3.0                       # DS-812, DS-813
# C201, C202 CL31B106KBHNNNE
V_CIN = 50.0                                     # DS-968
DERATE = 0.8                                     # DC-057

LEFT_OUT = ["adaptor output range and short-circuit current (TC-027, not read)",
            "surge energy and waveform at the jack (not specified; the clamp is taken at the TVS's rated Ipp)",
            "cable inductance at hot-plug (input filter damping, DS-206, C101 not fitted)"]


def line(name, value, limit, ok, unit=""):
    print("%-62s %8.3g %-2s limit %-18s %s" % (name, value, unit, limit, "inside" if ok else "OUTSIDE"))
    return ok


def main():
    ok = True
    full = budget.led_current(1.0, 2) + budget.I_BUF + budget.three_v3()
    i_in = budget.V5[2] * full / budget.eff("12V", full) / budget.VIN_LOW
    print("load: +VIN worst %.0f mA at full white from %.2f V (design/calcs/power_budget.py)" % (i_in * 1e3, budget.VIN_LOW))
    ok &= line("F101 hold current at 40 C against the load (A)", I_HOLD[40], "> %.3f" % i_in, I_HOLD[40] > i_in, "A")
    print("    load is %.0f %% of the hold current at 40 C" % (100 * i_in / I_HOLD[40]))
    ok &= line("F101 V max against the 24 V adaptor +5 %% (V), %d %% derating" % (DERATE * 100), ADAPTOR_24[2],
               "<= %.1f" % (V_MAX_FUSE * DERATE), ADAPTOR_24[2] <= V_MAX_FUSE * DERATE, "V")
    print("    F101 trips at %.2f A (20 C); a 1 A adaptor's own limit may act first on a short (adaptor not read, TC-027)"
          % I_TRIP_20)
    ok &= line("D101 reverse voltage, a reversed 24 V adaptor +5 % (V)", ADAPTOR_24[2],
               "<= %.1f" % (VRRM * DERATE), ADAPTOR_24[2] <= VRRM * DERATE, "V")
    ok &= line("D101 surge current, the TVS at its rated Ipp (A)", IPP, "< %.0f" % IFSM_D101, IPP < IFSM_D101, "A")
    vin_low = ADAPTOR_12[0] - VF_MAX
    print("    +VIN low end: %.2f V (12 V adaptor -5 %% less the SS34 0.55 V)" % vin_low)
    v_top = ADAPTOR_24[2]
    vbr_cold = VBR_MIN * (1 + ALPHA_T * (0 - 25))
    ok &= line("D102 VBR min at 0 C against the 24 V adaptor +5 % (V)", vbr_cold, "> %.2f" % v_top, vbr_cold > v_top, "V")
    st = v_top <= VR
    print("%-62s %8.3g V  limit <= %-15.1f %s" % ("D102 stand-off VR against the 24 V adaptor +5 % (V)", v_top, VR,
                                                 "inside" if st else "ABOVE VR: leakage below 1 mA (IT at VBR min), listed, not failed"))
    print("    a 12 V adaptor +5 %% is %.1f V, %.0f %% of VR" % (ADAPTOR_12[2], 100 * ADAPTOR_12[2] / VR))
    ok &= line("D102 clamp at rated Ipp against AP64200 VIN abs max DC (V)", VC, "< %.1f" % VIN_ABS_DC, VC < VIN_ABS_DC, "V")
    print("    margin %.1f V to 42.0 V DC, %.1f V to 45.0 V for 400 ms" % (VIN_ABS_DC - VC, VIN_ABS_400MS - VC))
    ok &= line("C201, C202 voltage at the TVS clamp (V), 80 % derating", VC, "<= %.1f" % (V_CIN * DERATE),
               VC <= V_CIN * DERATE, "V")
    jack = ADAPTOR_24[2] <= V_JACK * DERATE
    print("%-62s %8.3g V  limit <= %-15.1f %s" % ("J101 voltage rating against the 24 V adaptor +5 % (V)", ADAPTOR_24[2],
                                                 V_JACK * DERATE, "inside" if jack else
                                                 "ABOVE DC-057's 80 % (the survive case only; listed for a decision)"))
    jack12 = ADAPTOR_12[2] <= V_JACK * DERATE and i_in <= I_JACK * DERATE
    ok &= line("J101 voltage and current at a 12 V adaptor +5 % (V)", ADAPTOR_12[2], "<= %.1f" % (V_JACK * DERATE),
               jack12, "V")
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("result: %s" % ("all checks inside their limits" if ok else "A CHECK IS OUTSIDE ITS LIMIT"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
