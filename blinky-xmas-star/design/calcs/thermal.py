"""Junction temperatures of the dissipating parts at rising ambient (EL-13, FD-371). Serves QC-08 and the heat-guard
decisions DC-132, DC-145. Rows: DS-101 (AP64200 TJ 160 C), DS-155 (thermal estimate), SS34 TJ 125 C.

Written here (BR-03-14) from the schematic review's scratch script (BR-03-11, thermal.py), standard library only.
The loads, efficiencies and dissipations come from the other calcs, so a figure is worked out in one place:
  power_budget.py: the +5V load at the 25 % cap and at full white (maximum corner), +5V maximum, the AP64200
    efficiency read from graph (DS-128, DS-129), +VIN lowest;
  buck_parts.py: the inductor DCR maximum (DS-1052), whose loss is taken off the converter's loss;
  ldo_3v3.py: the HT7333-A dissipation; mcu_supply.py is not needed (the microcontroller dissipates about 20 mW).
Thermal resistances:
  AP64200SP-13: theta_JA 45 C/W, SO-8EP (Standard), datasheets/AP64200SP-13.pdf DS43573 Rev. 2-2 p5,
    "Thermal Resistance (Note 6)"; Note 6: four-layer board, 2 oz copper, minimum recommended pad layout.
    This board has two layers (DC-136), so the maker's figure is optimistic: an own factor of 1.5 is printed beside
    it (marked own, not verified).
  SS34: RJA 70 C/W typical, datasheets/SS34.pdf Rev 2024A5 p1, NOTE 2 (5.0 x 5.0 mm copper pads); TJ -55 to
    +125 C (p1). VF taken at its 3 A maximum 0.55 V (DS-876), cautious at 0.5 A.
  HT7333-A: no theta published (DS-534 gives a 500 mW power consumption only); own 180 C/W for SOT-89 (own).
Limits: AP64200 TJ 160 C (DS-101; thermal shutdown is also 160 C, p6); SS34 TJ 125 C; HT7333-A 150 C (p2).
Exit 1 when any part passes its limit at the design basis of 40 C ambient (DC-067) with the own factor (a check
that can fail). Run: python3 design/calcs/thermal.py
"""
import contextlib
import importlib.util
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(mod)
    return mod


budget, bparts, ldo = load("power_budget"), load("buck_parts"), load("ldo_3v3")

THETA_AP64200 = 45.0      # C/W, DS43573 p5
TWO_LAYER = 1.5           # own factor for a two-layer board against the maker's four-layer test board
THETA_SS34 = 70.0         # C/W, SS34 p1
VF_SS34 = 0.55            # V at 3 A, DS-876 (cautious at 0.5 A)
THETA_HT7333 = 180.0      # C/W, own (none published)
LIMIT = {"AP64200": 160.0, "SS34": 125.0, "HT7333-A": 150.0}
AMBIENTS = (40.0, 50.0, 70.0, 80.0, 90.0)
BASIS = 40.0              # design basis, 0 to 40 C (DC-067)


def loads():
    """(+5V current at the cap, at full white): maximum corner, with the buffer and +3V3 loads."""
    extra = budget.I_BUF + budget.three_v3()
    return budget.led_current(budget.CAP, 2) + extra, budget.led_current(1.0, 2) + extra


def ap64200_loss(vin_key, i):
    vout = budget.V5[2]
    pout = vout * i
    pin = pout / budget.eff(vin_key, i)
    dcr = i ** 2 * bparts.DCR_MAX                      # inductor loss, not in the IC (ripple left out)
    return max(pin - pout - dcr, 0.0)


def rows():
    out = []
    i_cap, i_full = loads()
    for vin_key, vin in (("12V", budget.VIN_LOW), ("24V", budget.VIN_HIGH)):
        for name, i in (("25 % cap", i_cap), ("full white", i_full)):
            p = ap64200_loss(vin_key, i)
            out.append(("AP64200 %s, %s, %.0f mA (%.2f W)" % (vin_key, name, i * 1e3, p), "AP64200",
                        p * THETA_AP64200, p * THETA_AP64200 * TWO_LAYER))
        iin = budget.V5[2] * i_full / budget.eff(vin_key, i_full) / vin
        p_d = VF_SS34 * iin
        out.append(("SS34 at %s, full white (%.2f W)" % (vin_key, p_d), "SS34", p_d * THETA_SS34, p_d * THETA_SS34))
    p_ldo = ldo.dissipation()[0]
    out.append(("HT7333-A (%.0f mW, own theta)" % (p_ldo * 1e3), "HT7333-A", p_ldo * THETA_HT7333,
                p_ldo * THETA_HT7333))
    return out


def main():
    fails = []
    print("Junction temperature in C: maker's theta, and with the own two-layer factor %.1f for the AP64200" % TWO_LAYER)
    print("%-44s %s %7s" % ("part, case", " ".join("%9s" % ("%.0f C" % t) for t in AMBIENTS), "limit"))
    for label, part, rise, rise2 in rows():
        cells = " ".join("%4.0f/%-4.0f" % (t + rise, t + rise2) for t in AMBIENTS)
        print("%-44s %s %7.0f" % (label, cells, LIMIT[part]))
        if BASIS + rise2 > LIMIT[part]:
            fails.append("%s at %.0f C ambient: %.0f C over %.0f C" % (label, BASIS, BASIS + rise2, LIMIT[part]))
    first = []
    for label, part, rise, rise2 in rows():
        first.append((LIMIT[part] - rise2, label))
    t_first, which = min(first)
    print("First limit reached (own factor): %s at %.0f C ambient" % (which, t_first))
    print("Left out: the board's own copper and the star's spread (theta is the maker's test board); the LEDs' own "
          "heat raising the local ambient: on the tree-topper the hottest point is the star, not the buck "
          "(design/calcs/thermal_topper.py), so TH201 sits on the star's front at the hottest point of the placed "
          "board's estimate, with /BUCK_EN and GND run through the neck (DC-181, CN-003), and these junction "
          "figures are the stem's parts only; the star's 58.5 C corner at the 25 percent cap in a 40 C room is "
          "accepted with a bench check at bring-up, the frame 10 mm (DC-192); inductor ripple loss; temperature "
          "effect on efficiency")
    if fails:
        print("OVER: " + "; ".join(fails))
        return 1
    print("all parts inside their limits at %.0f C ambient" % BASIS)
    return 0


if __name__ == "__main__":
    sys.exit(main())
