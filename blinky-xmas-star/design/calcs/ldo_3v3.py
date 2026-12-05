"""Worst case: the +3V3 rail from U401 HT7333-A on +5V (3V3 supply frame). Serves FR-04, FR-09.
Rows: DS-523, DS-524, DS-534, DS-537, DS-538, DS-539, DS-540, DS-541, DS-542, DS-549, DS-550, DS-551, DS-552;
loads: STM32C011F6P6 (staged rows electrical-19, electrical-44 of design/passes/STM32C011F6P6_electrical.csv),
the pulls of the SWD header, User controls and LED data buffer frames (design/calcs/button.py, led_data.py).

Written here (BR-03-08), standard library only, with hwskills/worstcase.py. The generator's sheet comments
read the figures from here.
Run: python3 design/calcs/ldo_3v3.py   (exit 1 when any check is outside its limit)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, "hwskills"))
sys.path.insert(0, HERE)
from worstcase import report, extremes  # noqa: E402
import buck_fb  # noqa: E402

# +5V into VIN: the buck's worst case (design/calcs/buck_fb.py, 4.852 to 5.119 V)
_lo, _nom, _hi = extremes(buck_fb.result, buck_fb.INPUTS)[:3]
VIN = (_lo, _nom, _hi)
VOUT_SPEC = (3.201, 3.300, 3.399)      # DS-537 at VIN 4.3 V, IOUT 40 mA, 25 C
LOAD_REG_MAX = 0.090                   # DS-539: 45 typ, 90 max mV over 1 to 80 mA (applied as a +/- band)
LINE_REG_MAX = 0.3e-2                  # DS-524: 0.3 %/V max, 4.3 V <= VIN <= 12 V, at 40 mA
TEMPCO_TYP = 0.7e-3                    # DS-542: +/-0.7 mV/C, typical only
T_AMB = (0.0, 25.0, 40.0)              # design basis 0 to 40 C (DC-067); the board near the LEDs runs warmer
VDROP_TYP = 0.090                      # DS-540: 90 mV typical at 40 mA, no maximum published
ISS_MAX = 7.0e-6                       # DS-541
IOUT_MAX = 0.250                       # DS-538
P_RATING = 0.500                       # DS-534 Power Consumption
DERATE_P = 0.50                        # DC-057: at most 50 % of a power rating
VIN_BRIEF = 5.25                       # BR-03-08 brief: dissipation asked at 5.25 V in (5 V + 5 %)

# +3V3 loads (A): (min, nominal, max)
I_MCU = (1.9e-3, 4.5e-3, 6.3e-3)       # STM32C011F6P6: 6.28 mA estimate at 48 MHz (staged electrical-19: IDD(Run)
                                       # max 4.10 mA, DS13866 Table 27 p40, + 2.09 mA peripherals, BR-03-05 own);
                                       # min: 12 MHz reset clock, 1.90 mA max (staged electrical-45)
R_PULL = 10e3                          # R601 button pull-up and R701 LED_DATA pull-down, 10 kOhm (DC-057)
R_SWDIO = 100e3                        # R501 SWDIO pull-up (RM0490 30.5.1: 100 kOhm recommended by Arm)
I_VTREF = 1e-3                         # own allowance: the probe's VTref sense input (J-Link figure not read)
RAIL_MAX = 3.6                         # STM32C011F6P6 VDD operating max (staged electrical-28, Table 23)
RAIL_MIN = 2.0                         # STM32C011F6P6 VDD operating min (same row)
LEFT_OUT = ["tempco is typical only (DS-542)", "dropout has no maximum (DS-540)",
            "load regulation is given at VIN 4.3 V only and applied unchanged at 4.85 to 5.12 V",
            "output current limit and short-circuit current (not published, DS-530, DS-554)",
            "the probe's VTref input current (own 1 mA allowance)"]


def loads(corner):
    """+3V3 load in A at corner 0 (least) or 2 (most): the microcontroller, the button pull-up while pressed,
    the LED_DATA pull-down while the pin is high, the SWDIO pull-up while the probe holds SWDIO low, VTref."""
    if corner == 0:
        return I_MCU[0]
    return I_MCU[2] + 3.4 / R_PULL + 3.4 / R_PULL + 3.4 / R_SWDIO + I_VTREF


INPUTS = {
    "vspec": VOUT_SPEC,
    "load": (-LOAD_REG_MAX, 0.0, LOAD_REG_MAX),
    "vin": VIN,
    # the tempco's sign is not given: a +/- band over the largest step from 25 C in the design basis
    "temp": (-TEMPCO_TYP * 25.0, 0.0, TEMPCO_TYP * 25.0),
}


def result(v):
    """VOUT = spec band + load regulation + line regulation from the 4.3 V test point + tempco from 25 C."""
    line = v["vspec"] * LINE_REG_MAX * (v["vin"] - 4.3)
    return v["vspec"] + v["load"] + line + v["temp"]


C_NOM, C_TOL = 10e-6, 10       # C401, C402: CL31B106KBHNNNE 10 uF +/-10 % X7R 50 V (design/parts.csv)
DC_BIAS = os.path.join(HERE, os.pardir, os.pardir, "datasheets", "CL31B106KBHNNNE_dc-bias.txt")


def dc_bias_change(v):
    """Capacitance change in percent at v volts DC, from the maker's curve (25 C, 1 kHz), linear between points."""
    pts = []
    for ln in open(DC_BIAS, encoding="utf-8"):
        parts = ln.strip().split(",")
        if len(parts) == 2:
            try:
                pts.append((float(parts[0]), float(parts[1])))
            except ValueError:
                pass
    pts.sort()
    for (v0, c0), (v1, c1) in zip(pts, pts[1:]):
        if v0 <= v <= v1:
            return c0 + (c1 - c0) * (v - v0) / (v1 - v0)
    raise ValueError("%.2f V is outside the curve" % v)


def effective_c(v):
    """Lowest capacitance at v volts: tolerance minimum and the DC-bias loss (temperature not counted)."""
    return C_NOM * (1 - C_TOL / 100.0) * (1 + dc_bias_change(v) / 100.0)


def dissipation():
    i = loads(2)
    return (VIN[2] - (VOUT_SPEC[0] - LOAD_REG_MAX)) * i + VIN[2] * ISS_MAX, i


def main():
    fails = []
    ok = report("+3V3 rail (V)", result, INPUTS, (RAIL_MIN, RAIL_MAX), left_out=LEFT_OUT)
    if not ok:
        fails.append("rail")
    p, i = dissipation()
    print("+3V3 load: %.2f mA max (microcontroller %.2f, button pull-up pressed %.2f, LED_DATA pull-down high %.2f, "
          "SWDIO pull-up %.3f, VTref allowance %.1f); %.2f mA least" % (
              i * 1e3, I_MCU[2] * 1e3, 3.4 / R_PULL * 1e3, 3.4 / R_PULL * 1e3, 3.4 / R_SWDIO * 1e3, I_VTREF * 1e3,
              loads(0) * 1e3))
    share = i / IOUT_MAX
    print("load against IOUT(MAX) %.0f mA (DS-538): %.1f %% (flag above 80 %%)" % (IOUT_MAX * 1e3, 100 * share))
    if share > 0.8:
        fails.append("load share")
    print("U401 dissipation at +5V %.3f V: %.1f mW against %.0f mW (DC-057: 50 %% of 500 mW, DS-534): %.1f %%"
          % (VIN[2], p * 1e3, P_RATING * DERATE_P * 1e3, 100 * p / (P_RATING * DERATE_P)))
    if p > P_RATING * DERATE_P:
        fails.append("dissipation")
    # the brief's figure (BR-03-08: 'LDO dissipation at 5.25 V in'), above the buck's worst case, as a cautious bound
    p525 = (VIN_BRIEF - (VOUT_SPEC[0] - LOAD_REG_MAX)) * i + VIN_BRIEF * ISS_MAX
    print("U401 dissipation at %.2f V in (the brief's figure; the buck's worst case is %.3f V): %.1f mW, %.1f %% of %.0f mW"
          % (VIN_BRIEF, VIN[2], p525 * 1e3, 100 * p525 / (P_RATING * DERATE_P), P_RATING * DERATE_P * 1e3))
    if p525 > P_RATING * DERATE_P:
        fails.append("dissipation at %.2f V" % VIN_BRIEF)
    head = VIN[0] - VOUT_SPEC[2]
    print("headroom +5V min %.3f V less VOUT max %.3f V = %.3f V against dropout %.0f mV typical at 40 mA (DS-540; "
          "no maximum): %.1f x" % (VIN[0], VOUT_SPEC[2], head, VDROP_TYP * 1e3, head / VDROP_TYP))
    if head < 2 * VDROP_TYP:
        fails.append("headroom")
    print("VIN %.3f V against the 12 V operating maximum (DS-523) and 14 V absolute maximum (DS-521): %.0f %%"
          % (VIN[2], 100 * VIN[2] / 14.0))
    lo, _, hi = extremes(result, INPUTS)[:3]
    print("C401 at VIN %.2f V: %.2f uF least; C402 at VOUT %.2f V: %.2f uF least (10 uF -10 %%, DC-bias curve "
          "datasheets/CL31B106KBHNNNE_dc-bias.txt at 25 C; temperature drift not counted); the datasheet's figure "
          "draws 10 uF and gives no minimum or ESR range (DS-546, DS-547, DS-556)"
          % (VIN[2], effective_c(VIN[2]) * 1e6, hi, effective_c(hi) * 1e6))
    print("short circuit on +3V3: not computable; the HT7333-A datasheet gives no current limit (DS-530, DS-554)")
    print("check: %s" % ("FAIL " + ", ".join(fails) if fails else "all inside"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
