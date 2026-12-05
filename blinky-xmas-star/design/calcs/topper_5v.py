"""Worst case: the +5V feed and its ground return from the buck on the stem, through the neck, to the 50
SK6805MICRO-J on both faces of the tree-topper star (DC-174, DC-175). Serves FR-01, FR-02. Rows: DS-621 (VDD 3.7
to 5.5 V), DS-622 and DS-623 (DIN thresholds), DS-624 and DS-626 (LED currents, through power_budget.py),
DS-625 (PWM about 1 kHz, typical only), DS-638 (decoupling at each LED), DS-116 and DS-047 (buck current limit
and hiccup), DS-189 (Eq. 17 compensation).

Written here (BR-04-04), standard library only. It changes no other calc: it imports power_budget.py and
led_data.py for their figures. The figures below the import are the geometry and copper this unit assumes for a
board not yet placed; each is a range, and the result is given at the cautious end. The rules unit turns the
widths into constraints (DC-177: every wide or power net gets a track_width minimum in the rule file).

BR-04-12 (FD-479): the star's closed +5V rings (DC-181) are replaced by DC-201's two planes: on the star the front
copper is one solid +5V plane and the back copper one solid GND plane, each a closed frame round the hollow star,
fed at the neck (the +5V plane at C825's +5V pad from the 1.0 mm trunk, CN-102; the GND plane joined to the stem's
back ground across the neck). The front plane feeds both faces (each back capacitor's +5V pad takes a via to it,
DC-210), and the back plane returns both. Each plane is modelled as a band of the frame's own width less the LED
row, round the frame's centre line, carrying the whole LED current spread evenly round it.

Run: python3 design/calcs/topper_5v.py   (exit 1 when a check fails at the cautious end with the widths
proposed in W_PROPOSED)
"""
import math
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import power_budget as budget  # noqa: E402
import led_data  # noqa: E402

# name: (min, nominal, max), source
I_LED_FULL = budget.led_current(1.0, 2)           # 50 LEDs at full white, maximum corner (DS-624, DS-626)
I_LED_CAP = budget.led_current(budget.CAP, 2)     # average at the 25 % firmware cap (DC-073 item 3)
# At the cap the LED drivers still switch their full current, at a duty of 25 % (DS-625: PWM about 1 kHz,
# typical only). Whether the 50 LEDs' PWM phases line up is not published, so the cautious instantaneous
# current under the cap is the full-white current (a reading, marked own).
I_PEAK_UNDER_CAP = I_LED_FULL
V5 = budget.V5                                    # (4.86, 4.98, 5.12) V, power_budget.py
VDD_MIN = 3.7                                     # DS-621
DROP_TARGET = 0.25                                # own figure: 5 % of 5 V, so the far LEDs see the colour the
                                                  # near ones do; not a datasheet limit
RHO_CU_20 = 1.72e-8                               # ohm m, copper at 20 C (from memory, not verified)
ALPHA_CU = 0.00393                                # per K (from memory, not verified)
T_COPPER = 80.0                                   # C, cautious copper temperature on a warm star (own)
T_CU = (60e-6, 70e-6, 70e-6)                      # m: 2 oz = 2 x 35 um (datasheets/jlcpcb_copper-weight_2026-12-03.txt
                                                  # line 138, '1oz copper = copper thickness of 35 um'); own 60 um low end
H_DIEL = 1.46e-3                                  # m: 1.6 mm board (DC-172) less two 70 um coppers (own)
ER = 4.5                                          # FR-4 Dk about 4.5 (datasheets/jlcpcb_stackup_2-layer_2026-12-03.txt line 87)
STEM_RUN = (0.112, 0.115, 0.120)                  # m: the +5V trunk from L201 up the stem's right edge and through
                                                  # the neck's opening to C825, as routed (BR-04-20, FD-560): the
                                                  # series path L201.2 to C825.1 is 114.871 mm (board_check
                                                  # path_width CN-102 on hardware/blinky.kicad_pcb, board
                                                  # 6dbef3a5a88e1390); low 112 mm (less the runs inside the two
                                                  # pads), cautious 120 mm
STAR_R, STAR_RI = 65.72e-3, 25.10e-3              # m: star tip and inner radius at 125 mm (design/calcs/board_area.txt)
import board_area  # noqa: E402  (the outline's and the frame's figures; BR-04-07, BR-04-10)
# The planes (DC-201) on the hollow star (DC-188): on each face the plane's unbroken band runs from just inside the
# LED row to the cutout's edge clearance (board_area.STACK_INNER, the frame stack for the planes, BR-04-10): from
# LED_INSET + LED_PAD_INNER + the pad clearance to FRAME_WIDTH less the edge clearance. Outward of the LED row the
# plane is cut by the data and /BUCK_EN lanes and the capacitors, so it is not counted (cautious). The cautious band
# also loses one via's clearance hole (a via of the other net, 0.81 mm plus two 0.16 mm clearances, at each element).
assert [n for n, _, _ in board_area.STACK_INNER][0].startswith("clearance, LED inner pad"), "STACK_INNER changed"
assert [n for n, _, _ in board_area.STACK_INNER][3].startswith("copper to the cutout"), "STACK_INNER changed"
PLANE_FROM = board_area.LED_INSET + board_area.LED_PAD_INNER + board_area.STACK_INNER[0][1]   # mm from the edge
PLANE_TO = board_area.FRAME_WIDTH - board_area.STACK_INNER[3][1]                              # mm from the edge
VIA_HOLE = board_area.STACK_INNER[1][1] + 2 * board_area.STACK_INNER[2][1]                     # mm
PLANE_W = ((PLANE_TO - PLANE_FROM - VIA_HOLE) * 1e-3, (PLANE_TO - PLANE_FROM) * 1e-3)         # m: cautious, full
PLANE_INSET = (PLANE_FROM + PLANE_TO) / 2                                                       # mm, centre line
# the band's centre line is the outline's lines moved in by PLANE_INSET: its length is the outline's scaled by
# (d - inset) / d, d the edge lines' distance from the centre (the cutout is drawn the same way, board_area.py)
INSET = (board_area.line_distance() - PLANE_INSET) / board_area.line_distance()
GND_STEM_W = 15e-3                                # m: own: the solid back ground under the stem (DC-174) taken as
                                                  # 15 mm wide after slots, half the 30 mm stem
W_PROPOSED = {"stem +5V": 1.0e-3, "star +5V plane": PLANE_W[0], "star GND plane": PLANE_W[0]}
FEED = "closed"                                   # each plane a closed frame fed at the neck (DC-201: the data chain
                                                  # open at the neck so each plane stays whole; CN-104, CN-121)
C_LED_EACH = 100e-9 * 0.9                         # C801 to C850 CC0805KRX7R9BB104 X7R 50 V at 5 V: own 10 % loss
                                                  # (the 50 V part barely moves at 5 V; no curve saved for it)
C_BULK_NOM = 22e-6                                # proposed star-entry bulk: CL21A226MAQNNNE, as C203, C204
C_BULK_BIAS = 1 - 0.523                           # datasheets/CL21A226MAQNNNE_dc-bias.txt: -52.3 % at 5.116 V
C_BULK_TOL = 0.80                                 # M tolerance, -20 % (part number letter M)
ESR_CERAMIC = 0.005                               # own, as buck_parts.py (not published)
R5, GAIN_K, F_SW_MIN = 14.0e3, 4.67e3, 450e3      # buck_parts.py: R204, Eq. 17 constant (DS-189), fSW min (DS-121)
C_OUT_BUCK = 21.5e-6                              # C203 + C204 derated (BR-03-13 cout.txt, design/calcs/sim_buck)
LEFT_OUT = ["the real copper (ST9, ST10): each plane is a band of even width round the frame's centre line; the "
            "plane outward of the LED row, the wider copper at the star's tips and the stem's front ground fill are "
            "not counted (all lower the drop)",
            "the current spread across a plane's width at the feed (taken as even): a narrow feed adds a local "
            "spreading term of the order of rho_s / pi x ln(band / feed), about 0.5 mOhm (own, from memory)",
            "LED current rise time (not published): the dip is bounded by delta-I x sqrt(L/C), the fast-step case",
            "via resistance (about 1 mOhm each for a 0.3 mm via, from memory): small against the tracks",
            "copper thickness and resistivity from memory or the maker's nominal; IPC-2221 heating formula from memory"]


def r_track(length, width, thick):
    rho = RHO_CU_20 * (1 + ALPHA_CU * (T_COPPER - 20.0))
    return rho * length / (width * thick)


def plane_perimeter():
    """Length of a plane's centre line round the hollow star's frame (one face), m."""
    edge = math.sqrt(STAR_R ** 2 + STAR_RI ** 2 - 2 * STAR_R * STAR_RI * math.cos(math.radians(36)))
    return 10 * edge * INSET


def plane_drop(i_total, width, thick, feed):
    """Drop from the feed to the farthest point of one plane carrying i_total spread evenly round it: a closed
    frame fed at one point gives i R / 8 (two halves, each carrying a falling current), an open one (cut once,
    beside the feed) i R / 2, R the whole frame's resistance."""
    k = 8.0 if feed == "closed" else 2.0
    return i_total * r_track(plane_perimeter(), width, thick) / k


def microstrip(width, thick, h=H_DIEL, er=ER):
    """IPC-2141 surface microstrip (from memory, not verified): Z0 ohm, delay s/m, L H/m, C F/m."""
    z0 = 87.0 / math.sqrt(er + 1.41) * math.log(5.98 * h / (0.8 * width + thick))
    tpd = 3.336e-9 * math.sqrt(0.475 * er + 0.67)
    return z0, tpd, z0 * tpd, tpd / z0


def ipc2221_rise(i, width, thick):
    """External track temperature rise, IPC-2221 I = 0.048 dT^0.44 A^0.725, A in mil^2 (from memory)."""
    area = (width / 25.4e-6) * (thick / 25.4e-6)
    return (i / (0.048 * area ** 0.725)) ** (1 / 0.44)


def main():
    fails = []

    def line(name, value, limit, ok):
        print("%-66s %s  limit %s  %s" % (name, value, limit, "inside" if ok else "OUTSIDE"))
        if not ok:
            fails.append(name)

    t = T_CU[0]
    perim = plane_perimeter()
    rho_s = RHO_CU_20 * (1 + ALPHA_CU * (T_COPPER - 20.0)) / t
    print("LED current: full white %.0f mA (per face %.0f mA); 25 %% cap average %.0f mA; instantaneous under the cap"
          " taken as full white (PWM phases not published)" % (I_LED_FULL * 1e3, I_LED_FULL * 5e2, I_LED_CAP * 1e3))
    print("Planes (DC-201): front +5V and back GND, each a closed frame fed at the neck, each carrying all %.0f mA"
          % (I_LED_FULL * 1e3))
    print("  band %.2f to %.2f mm in from the outer edge: %.2f mm wide, %.2f mm less one via hole (cautious);"
          " centre line %.0f mm a face (outline %.0f mm x %.3f)"
          % (PLANE_FROM, PLANE_TO, PLANE_W[1] * 1e3, PLANE_W[0] * 1e3, perim * 1e3, perim / INSET * 1e3, INSET))
    print("  copper %.0f um at %.0f C: %.3f mOhm per square; trunk run %.0f mm cautious (about %.0f mm drawn)"
          % (t * 1e6, T_COPPER, rho_s * 1e3, STEM_RUN[2] * 1e3, STEM_RUN[1] * 1e3))
    print()
    print("Drop to the farthest LED, supply + return, at the full-white current (also the cap's instantaneous peak):")
    print("%-12s %-12s %-10s %10s %10s %10s %10s" % ("stem trunk", "each plane", "planes", "stem", "star", "total",
                                                   "far VDD"))
    for ws in (0.5e-3, 1.0e-3, 2.0e-3):
        for wp in (2.0e-3, PLANE_W[0], PLANE_W[1]):
            for feed in ("closed", "open"):
                r_stem = r_track(STEM_RUN[2], ws, t) + r_track(STEM_RUN[2], GND_STEM_W, t)
                d_stem = I_LED_FULL * r_stem
                d_star = 2 * plane_drop(I_LED_FULL, wp, t, feed)    # the +5V plane and the GND plane alike
                total = d_stem + d_star
                print("%-12s %-12s %-10s %8.0f mV %8.1f mV %8.0f mV %8.2f V" % (
                    "%.1f mm" % (ws * 1e3), "%.2f mm" % (wp * 1e3), feed, d_stem * 1e3, d_star * 1e3, total * 1e3,
                    V5[0] - total))
    print("  'open': a plane cut once beside the feed (a data chain closed round the star; CN-104 and CN-121 fail"
          " it), shown for scale")
    print()
    ws = W_PROPOSED["stem +5V"]
    r_stem = r_track(STEM_RUN[2], ws, t) + r_track(STEM_RUN[2], GND_STEM_W, t)
    d_stem = I_LED_FULL * r_stem
    d_p5 = plane_drop(I_LED_FULL, W_PROPOSED["star +5V plane"], t, FEED)
    d_gnd = plane_drop(I_LED_FULL, W_PROPOSED["star GND plane"], t, FEED)
    total = d_stem + d_p5 + d_gnd
    print("proposed: trunk %.1f mm %.1f mV + stem ground %.1f mV; +5V plane %.1f mV; GND plane %.1f mV (%s)"
          % (ws * 1e3, I_LED_FULL * r_track(STEM_RUN[2], ws, t) * 1e3,
             I_LED_FULL * r_track(STEM_RUN[2], GND_STEM_W, t) * 1e3, d_p5 * 1e3, d_gnd * 1e3, FEED))
    line("proposed widths, two planes fed at the neck: far-LED VDD", "%.2f V" % (V5[0] - total),
         ">= %.1f V (DS-621)" % VDD_MIN, V5[0] - total >= VDD_MIN)
    line("proposed widths, two planes fed at the neck: drop", "%.0f mV" % (total * 1e3),
         "<= %.0f mV (own colour target)" % (DROP_TARGET * 1e3), total <= DROP_TARGET)
    # data reference: ground offset between U701 and LED 1 from the return current on the stem
    dg = I_LED_FULL * r_track(STEM_RUN[2], GND_STEM_W, t)
    vdd1 = V5[0] - I_LED_FULL * r_stem
    line("LED 1 DIN low with the stem ground offset (VOL + 0, offset helps)", "%.2f V" % led_data.BUF_VOL_LIGHT,
         "<= 0.3 VDD = %.2f V (DS-623)" % (0.3 * vdd1), led_data.BUF_VOL_LIGHT <= 0.3 * vdd1)
    line("LED 1 DIN high: buffer VOH less the stem ground offset", "%.2f V" % (led_data.BUF_VOH_LIGHT - dg),
         ">= 0.65 VDD = %.2f V at +5V max (DS-622)" % (0.65 * V5[2]), led_data.BUF_VOH_LIGHT - dg >= 0.65 * V5[2])
    print("  stem ground offset %.1f mV at %.0f mA" % (dg * 1e3, I_LED_FULL * 1e3))
    print()
    print("Track heating (IPC-2221 external, from memory, not verified), 2 oz at %.0f um:" % (t * 1e6))
    wp = W_PROPOSED["star +5V plane"]
    for name, i, w in (("stem +5V, full white", I_LED_FULL, ws), ("+5V plane, each half from the closed feed",
                                                                     I_LED_FULL / 2, wp),
                       ("stem +5V at the buck's 4.5 A peak limit (DS-116; hiccups, DS-047)", 4.5, ws)):
        print("  %-66s %.2f A in %.1f mm: rise %.1f C" % (name, i, w * 1e3, ipc2221_rise(i, w, t)))
    print("  in a short the AP64200 hiccups after 512 cycles at its limit and stays off 8192 cycles (DS-047): the"
          " average is about %.0f %% of the peak" % (100 * 512 / (512 + 8192)))
    print()
    # star-entry bulk: the track inductance between the buck's C203/C204 and the star's capacitors
    z0, tpd, lpm, cpm = microstrip(ws, T_CU[2])
    l_stem = lpm * STEM_RUN[2]
    l_hi = 1.0e-9 * 1e3 * STEM_RUN[2]                  # own: 1 nH/mm where the plane under it is broken
    c_star = 50 * C_LED_EACH
    c_bulk = C_BULK_NOM * C_BULK_BIAS * C_BULK_TOL
    r_loop = r_stem + ESR_CERAMIC
    print("Stem +5V as a microstrip (%.1f mm over the back ground): Z0 %.0f ohm, %.2f nH/mm; own upper %.1f nH/mm"
          % (ws * 1e3, z0, lpm * 1e6, 1.0))
    print("%-34s %9s %9s %9s %6s %18s" % ("star capacitance", "L", "f0", "sqrt(L/C)", "Q", "dip at full step"))
    for label, c in (("50 x 100 nF only", c_star), ("plus 22 uF at the star entry", c_star + c_bulk)):
        for lval in (l_stem, l_hi):
            f0 = 1 / (2 * math.pi * math.sqrt(lval * c))
            zc = math.sqrt(lval / c)
            q = zc / r_loop
            dip = I_LED_FULL * zc
            print("%-34s %6.0f nH %6.0f kHz %6.0f mOhm %6.1f %10.0f mV" % (label, lval * 1e9, f0 / 1e3, zc * 1e3, q,
                                                                          dip * 1e3))
    zc_no = math.sqrt(l_hi / c_star)
    zc_yes = math.sqrt(l_hi / (c_star + c_bulk))
    line("dip at a full-white step, no star-entry bulk, upper L", "%.0f mV" % (I_LED_FULL * zc_no * 1e3),
         "<= %.0f mV (own colour target; a bound, not a simulation)" % (DROP_TARGET * 1e3),
         I_LED_FULL * zc_no <= DROP_TARGET)
    line("dip at a full-white step, with 22 uF at the star entry, upper L", "%.0f mV" % (I_LED_FULL * zc_yes * 1e3),
         "<= %.0f mV (own)" % (DROP_TARGET * 1e3), I_LED_FULL * zc_yes <= DROP_TARGET)
    for label, cout in (("now", C_OUT_BUCK + c_star), ("with the 22 uF", C_OUT_BUCK + c_star + c_bulk)):
        fc = R5 / (GAIN_K * V5[1] * cout)
        line("Eq. 17 crossover, COUT %s %.1f uF (DS-189)" % (label, cout * 1e6), "%.1f kHz" % (fc / 1e3),
             "<= 10 %% of fSW min = %.0f kHz (DS-188)" % (0.1 * F_SW_MIN / 1e3), fc <= 0.1 * F_SW_MIN)
    print("  the star's capacitance sits behind %.0f to %.0f nH; its resonance (above) is far above the crossover,"
          " so the loop sees it only in part" % (l_stem * 1e9, l_hi * 1e9))
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("check: %s" % ("FAIL " + ", ".join(fails) if fails else "all inside"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
