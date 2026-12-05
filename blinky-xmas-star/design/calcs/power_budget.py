"""Current budget per rail and per state. Serves: FR-01, FR-02, FR-05, QC-08. Rows: DS-624, DS-626, DS-642,
DS-786, DS-787, DS-376, DS-541, DS-538, DS-116, DS-025, DS-128, DS-129, DS-836, DS-876.

Written here (BR-02-20), standard library only. Worst case at the high corner of each figure the
datasheets give; a figure the datasheet gives only as typical is marked so, and an own allowance is
marked own. Exits 1 when a rail's worst current passes its source's rating (a check that can fail).
Run: python3 design/calcs/power_budget.py
"""
import sys

# name: (min, nominal, max), source
LED_N = 50                                  # DC-072
I_COLOUR = (4.7e-3, 5.0e-3, 6.3e-3)         # SK6805MICRO-J IDOUT per colour, DS-624 (Rev B/1 p6)
I_LED_STATIC = 0.5e-3                       # SK6805MICRO-J static IDD at 4.5 V, DS-626: typical only, no maximum published
CAP = 0.25                                  # night brightness cap, firmware, marked default (DC-073 item 3, DC-068)
I_BUF = 10e-6 + 1.5e-3                      # 74AHCT1G125 ICC max -40..85 C (DS-786) + delta ICC per input at 3.4 V (DS-787)
I_MCU = 6.3e-3                              # STM32C011F6P6 at 48 MHz: 6.28 mA estimate (BR-03-05, staged electrical-19:
                                            # IDD(Run) max 4.10 mA, DS13866 Table 27, + 2.09 mA peripherals, own); BR-03-08
I_MCU_ALLOW = 1.0e-3                        # own allowance: the probe's VTref sense input (BR-03-08, design/calcs/ldo_3v3.py)
I_PULLS_3V3 = 3.4 / 10e3 * 2 + 3.4 / 100e3  # R601 button pull-up when pressed and R701 LED_DATA pull-down when high (10 kOhm,
                                            # DC-057), R501 SWDIO pull-up 100 kOhm (BR-03-08); at the 3.4 V rail maximum.
                                            # R901 (PA12 pull-up, DC-159, BR-03-10) carries only pin leakage: PA12 is an
                                            # input or analog pin, never driven (design/calcs/mcu_supply.py)
I_LDO_Q = 7.0e-6                            # HT7333-A ISS max, DS-541
I_GUARD = 0.0                               # the 5 V guard is removed (DC-133, BR-03-02)

V5 = (4.86, 4.98, 5.12)                     # +5V from 0.8 V +/- 1 % (DS-124) and 52.3 k / 10 k at 1 %: worker corners, the ST5 script sets them
VIN_LOW = 12.0 * 0.95 - 0.55                # own: a 12 V adaptor at -5 % less the SS34 0.55 V maximum at 3 A (DS-876); adaptor not read (TC-027)
VIN_HIGH = 24.0                             # regulated 24 V adaptor survived (DC-067, DC-111)
EFF = {"12V": {0.03: 0.89, 0.27: 0.92, 1.0: 0.935}, "24V": {0.03: 0.81, 0.27: 0.86, 1.0: 0.90}}
# AP64200 efficiency, read from graph DS-128 (VIN 12 V) and DS-129 (24 V), each less 1 point for the reading
I_SHDN = 1e-6                               # AP64200 ISHDN, DS-025: typical only
EN_DIV = 178e3                              # EN divider top resistor R205, set in design/calcs/buck_en.py (R_TOP, BR-03-02)

LIMITS = {
    "+5V": 2.5,                             # AP64200 IPEAK_LIMIT minimum 2.5 A (DS-116); the load is compared with it
    "+3V3": 0.250,                          # HT7333-A IOUT(MAX) 250 mA (DS-538)
    "+VIN": 0.66,                           # 1812L075/33 hold current at 40 C, 0.66 A (DS-836), the 40 C design basis (DC-067)
}
LEFT_OUT = ["LED static current maximum (none published)", "microcontroller peripheral currents (own 2.09 mA over the "
            "4.10 mA IDD(Run) max at 85 C, DS-1213)",
"inductor ripple in the peak current (ST5, SC-12)",
            "adaptor output range (TC-027)"]


def led_current(level, corner):
    """level: share of full white per colour (0 = dark)."""
    return LED_N * (3 * level * I_COLOUR[corner] + I_LED_STATIC)


def three_v3():
    return I_MCU + I_MCU_ALLOW + I_PULLS_3V3 + I_LDO_Q


def eff(vin_key, i):
    pts = sorted(EFF[vin_key].items())
    for a, b in zip(pts, pts[1:]):
        if a[0] <= i <= b[0]:
            return a[1] + (b[1] - a[1]) * (i - a[0]) / (b[0] - a[0])
    return pts[0][1] if i < pts[0][0] else pts[-1][1]


STATES = [("dark, microcontroller running", 0.0), ("night, at the 25 % cap", CAP), ("full white (no cap)", 1.0)]

if __name__ == "__main__":
    fails = []
    i33 = three_v3()
    print("+3V3 load: %.1f mA (microcontroller %.1f typical + %.1f own allowance, pulls %.1f)  limit %.0f mA"
          % (i33 * 1e3, I_MCU * 1e3, I_MCU_ALLOW * 1e3, I_PULLS_3V3 * 1e3, LIMITS["+3V3"] * 1e3))
    if i33 > LIMITS["+3V3"]:
        fails.append("+3V3")
    print("HT7333-A dissipation at +5V high and full +3V3 load: %.0f mW (Power Consumption 500 mW, DS-534)"
          % ((V5[2] - 3.201) * i33 * 1e3))
    print()
    print("%-32s %9s %9s %11s %11s" % ("state", "+5V typ", "+5V max", "+VIN at %.1f V" % VIN_LOW, "+VIN at 24 V"))
    print("%-32s %9s %9s %11s %11s" % ("off (SW601 off, adaptor in)", "0", "0", "%.0f uA" % ((I_SHDN + VIN_LOW / EN_DIV) * 1e6),
                                       "%.0f uA" % ((I_SHDN + VIN_HIGH / EN_DIV) * 1e6)))
    for name, level in STATES:
        typ = led_current(level, 1) + I_BUF + i33 + I_GUARD
        mx = led_current(level, 2) + I_BUF + i33 + I_GUARD
        p_out = V5[2] * mx
        i_low = p_out / eff("12V", mx) / VIN_LOW
        i_high = p_out / eff("24V", mx) / VIN_HIGH
        print("%-32s %7.0f mA %7.0f mA %9.0f mA %9.0f mA" % (name, typ * 1e3, mx * 1e3, i_low * 1e3, i_high * 1e3))
        if mx > LIMITS["+5V"]:
            fails.append("+5V " + name)
        if i_low > LIMITS["+VIN"]:
            fails.append("+VIN " + name)
    full = led_current(1.0, 2) + I_BUF + i33 + I_GUARD
    print()
    print("+5V worst %.0f mA against the buck's minimum peak current limit %.1f A (DS-116): %.0f %%"
          % (full * 1e3, LIMITS["+5V"], 100 * full / LIMITS["+5V"]))
    i_in = V5[2] * full / eff("12V", full) / VIN_LOW
    print("+VIN worst %.0f mA against the polyfuse hold current at 40 C %.2f A (DS-836): %.0f %%"
          % (i_in * 1e3, LIMITS["+VIN"], 100 * i_in / LIMITS["+VIN"]))
    print("SS34 loss at that current: under %.2f W (0.55 V maximum at 3 A, DS-876)" % (0.55 * i_in))
    print("Left out: " + "; ".join(LEFT_OUT))
    if fails:
        print("OVER: " + ", ".join(fails))
        sys.exit(1)
    print("all rails inside their source's rating")
