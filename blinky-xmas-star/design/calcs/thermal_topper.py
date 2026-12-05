"""Board temperature of the tree-topper (DC-174): the 50 LEDs heat the star (both faces), the buck, D101, L201 and
U401 heat the stem, and the neck joins them. Asks: (1) the star at the 25 % cap against DC-145's 55 C running
ceiling; (2) the star at full white (cap lost: a firmware fault) against the LED's Topt 80 C (DS-615); (3) whether
the heat guard TH201 (trip 59.4 to 73.0 C, DC-145; about 58 to 74 C with soldering drift, DC-152) trips before
the star passes 80 C, with TH201 on the stem as now (CN-003) or on the star. Serves QC-02, QC-08; DC-132, DC-145,
DC-152. Rows: DS-615, DS-646 (no LED thermal data), DS-048 (buck shutdown 160 C).

Written here (BR-04-04), standard library only; BR-04-07 takes the star's face from board_area.py, now the hollow
star of DC-188 (3588 mm2 with a 10 mm frame, against 4848 mm2 solid). thermal.py stays as it is: it gives the junction rises over the
board; this script gives the board itself, which thermal.py left out ("the star's spread", "the LEDs' own heat").
Two-node model: star and stem, each losing heat from both faces by h, joined by the neck's copper. Every figure
that is not from a file is marked own or from memory, and each is a range; the corners are all run.
Run: python3 design/calcs/thermal_topper.py   (exit 1 when, at the cautious corner and 40 C, the star passes 80 C
at full white while TH201 on the stem stays below its highest trip, or the star passes 55 C at the cap)
"""
import itertools
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import thermal  # noqa: E402  (loads power_budget, buck_parts, ldo_3v3 itself)

budget, bparts, ldo = thermal.budget, thermal.bparts, thermal.ldo
V5_MAX = budget.V5[2]
H = (10.0, 12.0, 14.0)            # W/m2K per face, natural convection plus radiation from a vertical board in still
                                  # room air (own, from memory, not verified)
import board_area  # noqa: E402  (the outline's figures; BR-04-07)
# m2 a face: the hollow star (DC-188) with its frame of board_area.FRAME_WIDTH, tips and corners rounded as drawn
# (board_area.face_area(); the solid 125 mm star was 4848 mm2). The cutout's own edges (1.6 mm deep) are left
# out, and h is taken as on the solid star (cautious: a narrow frame in open air likely loses heat faster per area,
# from memory, not verified)
STAR_FACE = board_area.face_area()[1] * 1e-6
FIN = (0.8, 1.0)                  # own: share of the star's area as warm as its mean (thin points run cooler)
STEM_FACE = (30e-3 * 70e-3, 30e-3 * 90e-3)   # m2: 30 mm wide, 70 to 90 mm long (DC-174); slots left out
K_CU = 385.0                      # W/mK copper (from memory, not verified)
T_CU = 70e-6                      # 2 oz (datasheets/jlcpcb_copper-weight_2026-12-03.txt line 138)
NECK_W = 30e-3                    # m, the stem's width (DC-174)
NECK_L = (10e-3, 20e-3)           # m, own: the copper path from the star's body to the stem's mean
NECK_COVER = (0.5, 0.9)           # own: share of both copper layers that is ground or +5V copper across the neck
AMB = (25.0, 40.0)                # C: a room, and the design basis (DC-067)
LED_TOPT = 80.0                   # DS-615
RUN_CEIL = 55.0                   # DC-145
TRIP = (59.4, 73.0)               # DC-145; DC-152 widens it to about 58 to 74 C with soldering drift
TRIP_DRIFT = (58.0, 74.0)
LEFT_OUT = ["the hot spot beside U201 and D101 (the stem is one node here)", "light leaving the LEDs (counted as heat,"
            " cautious)", "the tree's branches and the ceiling near the top of the tree", "air moving in the room"]


def powers(level):
    """(star W, stem W) at a brightness level (share of full white), 12 V adaptor, maximum corner."""
    i_led = budget.led_current(level, 2)
    i_5v = i_led + budget.I_BUF + budget.three_v3()
    p_star = V5_MAX * i_led
    p_buck = thermal.ap64200_loss("12V", i_5v)
    iin = V5_MAX * i_5v / budget.eff("12V", i_5v) / budget.VIN_LOW
    p_d101 = thermal.VF_SS34 * iin
    p_l = i_5v ** 2 * bparts.DCR_MAX
    p_ldo = ldo.dissipation()[0]
    return p_star, p_buck + p_d101 + p_l + p_ldo


def solve(p_s, p_t, h, fin, stem, l_neck, cover, amb):
    gs = h * 2 * STAR_FACE * fin
    gt = h * 2 * stem
    gn = K_CU * 2 * T_CU * cover * NECK_W / l_neck
    # gs Ts' + gn (Ts' - Tt') = p_s ; gt Tt' + gn (Tt' - Ts') = p_t
    a, b, c, d = gs + gn, -gn, -gn, gt + gn
    det = a * d - b * c
    ts = (p_s * d - b * p_t) / det
    tt = (a * p_t - c * p_s) / det
    return amb + ts, amb + tt


def corners(level, amb):
    p_s, p_t = powers(level)
    out = []
    for h, fin, stem, l_neck, cover in itertools.product(H, FIN, STEM_FACE, NECK_L, NECK_COVER):
        out.append(solve(p_s, p_t, h, fin, stem, l_neck, cover, amb) + ((h, fin, stem, l_neck, cover),))
    return p_s, p_t, out


def main():
    fails = []

    def line(name, value, limit, ok):
        print("%-70s %s  limit %s  %s" % (name, value, limit, "inside" if ok else "OUTSIDE"))
        if not ok:
            fails.append(name)

    for level, name in ((budget.CAP, "25 % cap"), (1.0, "full white (cap lost)")):
        for amb in AMB:
            p_s, p_t, out = corners(level, amb)
            ts = [o[0] for o in out]
            tt = [o[1] for o in out]
            print("%-22s at %2.0f C: star %.2f W, stem %.2f W; star %.0f to %.0f C, stem %.0f to %.0f C"
                  % (name, amb, p_s, p_t, min(ts), max(ts), min(tt), max(tt)))
    print()
    _, _, cap40 = corners(budget.CAP, 40.0)
    _, _, full40 = corners(1.0, 40.0)
    hot_cap = max(o[0] for o in cap40)
    line("star at the 25 % cap, 40 C, hottest corner", "%.0f C" % hot_cap, "<= %.0f C (DC-145 running ceiling)"
         % RUN_CEIL, hot_cap <= RUN_CEIL)
    stem_cap = max(o[1] for o in cap40)
    line("stem at the 25 % cap, 40 C, hottest corner (no nuisance trip of TH201)", "%.0f C" % stem_cap,
         "< %.0f C (lowest trip with drift, DC-152)" % TRIP_DRIFT[0], stem_cap < TRIP_DRIFT[0])
    # full white: the corner where the star is hottest against its stem
    worst = max(full40, key=lambda o: o[0] - o[1])
    print("full white, 40 C, the corner with the star hottest against the stem: star %.0f C, stem %.0f C"
          " (h %.0f, fin %.1f, stem %.0f mm2, neck %.0f mm, cover %.1f)" % (worst[0], worst[1], worst[2][0],
                                                                      worst[2][1], worst[2][2] * 1e6,
                                                                      worst[2][3] * 1e3, worst[2][4]))
    unguarded = [o for o in full40 if o[0] > LED_TOPT and o[1] < TRIP_DRIFT[1]]
    line("full white, 40 C: corners with the star over 80 C and TH201 on the stem below 74 C", "%d of %d"
         % (len(unguarded), len(full40)), "0 (the guard must trip before the LEDs pass Topt, DC-132)",
         not unguarded)
    star_cap_ok = all(o[0] < TRIP_DRIFT[0] for o in cap40)
    tripped = sum(1 for o in full40 if o[0] >= TRIP_DRIFT[1])
    print("TH201 on the star instead: it reads the star, and its highest trip %.0f C is below Topt %.0f C, so it trips"
          " before the LEDs pass Topt at every corner (full white at 40 C: %d of %d corners reach %.0f C and trip; the"
          " rest stay below it); at the cap, 40 C: no nuisance trip at any corner: %s, margin %.0f C to the lowest"
          " trip" % (TRIP_DRIFT[1], LED_TOPT, tripped, len(full40), TRIP_DRIFT[1],
                     "yes" if star_cap_ok else "NO", TRIP_DRIFT[0] - hot_cap))
    line("TH201 on the star: star at the cap below the lowest trip, 40 C, hottest corner", "%.0f C" % hot_cap,
         "< %.0f C (DC-152)" % TRIP_DRIFT[0], star_cap_ok)
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("check: %s" % ("FAIL " + ", ".join(fails) if fails else "all inside"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
