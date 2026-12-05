"""Board generator for the blinky tree-topper (references/board.md, Board generator). Written here (BR-04-06),
on the skill's pcblib.py GenBoard (hwskills/, Apache-2.0, hw-skills 0.3.0), run by `python3 hwskills/build.py
board` with KiCad's Python: scripts/gen_pcb.py <name>.net <name>.kicad_pcb, from the KiCad folder.

Stages:
  1. rules and project file: GenBoard writes them through project_settings.py from design/fab-capabilities.csv
     and design/constraints.csv; the stack-up from design/stackup.csv;
  2. the outline (ST8): the 125 mm star, point up, its tips rounded 1.5 mm (DC-189), with the stem below it, every
     inner corner rounded; the star hollow (DC-188): a star-shaped cutout, the outline's star offset inward by
     board_area.FRAME_WIDTH, every corner rounded, as a closed contour on Edge.Cuts; the four zip-tie slots and
     the strain-relief slot as closed contours on Edge.Cuts; the named rule areas the constraints read (slot
     copper keep-outs, grip bands, neck band, ceramic keep-outs, star and stem; STAR is the outline's star, and
     the cutout inside it is no board: the Edge.Cuts contour and DRC's copper-to-edge rule keep everything off it);
  3. fixed parts: J101 (the through-hole DC-044A-2.5A-2.0, DC-193), mouth down on the stem's bottom edge; the
     50 LEDs on the star's outline, 25 per face (DC-175, DC-181; positions from board_area.leds()), each turned
     so its data runs DIN to DOUT along the chain, with its supply pad toward the star's centre;
  4. (the silkscreen, once set here, is now the last stage, 8);
  5. the floor plan (BR-04-10): the zones, channels and keep-outs of design/floorplan.csv on the review layers
     User.1 "Zones" and User.2 "Channels" (pcblib review_layers()), never plotted; the table is written by
     design/calcs/board_area.py --write-floorplan from the same geometry as the outline;
  6. placement (BR-04-14): every stem part from the table STEM, each LED's 100 nF beside its VDD pad
     (cap_geometry()), TH201 in TH201_SPOT, and the no-fill rule areas of DC-214 over each front LED's VDD pad and
     its planned track to the capacitor;
  7. routing (BR-04-18): the datasheet-drawn and hand-planned copper laid first as fixed copper (buck_copper(),
     stem_copper(), en_copper(), mcu_copper(), led_copper()), and the star's whole data chain, its GND vias and
     /BUCK_EN round the star (star_chain(), BR-04-20, DC-229, DC-230); the planes (the star's front +5V,
     the back GND over star and stem, the stem's front GND fill, DC-201, DC-174, DC-225); the router's keep-outs
     (grip-band vias, CN-151's back boxes, DC-227); the grid router for the rest; GND stitching vias beside the
     router's back crossings; the back crossings logged for the report;
  8. the silkscreen (BR-04-19, silkscreen()): no designator printed, each once on its fab layer (DC-258); the J101
     range, polarity symbol and words and the J501 pin 1 mark on the front (DC-259, DC-260); the board name and the
     licence block on the back (DC-254, DC-255); Arial Bold throughout (DC-256, DC-257); every footprint silk
     drawing at least the maker's 0.15 mm line width (FD-708, DC-283).

Every figure of the outline comes from design/calcs/board_area.py (geometry()), the one place they live, and the
stem length is the one that script finds; a change there moves the board with it.

Frame: origin at the star's centre, x right, y down, seen from the front; KiCad board coordinates are that frame
moved by ORIGIN (one conversion, in GenBoard). The outline's own check reads KiCad's board polygon back: one
outline, six holes (the five slots and the star's cutout), the area of the drawn shape.

DRC: run here after routing (finish(drc_check=True), zones poured again); 0 violations and 0 unconnected are
expected.
"""
import importlib.util
import math
import os
import sys

import pcblib
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
_spec = importlib.util.spec_from_file_location("board_area", os.path.join(ROOT, "design", "calcs", "board_area.py"))
area = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(area)

ORIGIN = (100.0, 100.0)     # KiCad board mm of the star's centre: the whole board lies at positive coordinates
EDGE_WIDTH = 0.15           # mm, Edge.Cuts line (the maker's outline article: about 0.15 to 0.20 mm)
TITLE, REVISION, DATE = "blinky tree-topper", "1", "2026-12-03"
FINISH = "ENIG"             # DC-178
DRAWING = "User.Drawings"  # the rule areas' outlines and names, for the engineer; never plotted to the maker
NAMED = ("STAR", "STEM", "NECK", "NECK_LEDS", "GRIP_BAND_UPPER", "GRIP_BAND_LOWER", "STEM_JACK_END")


def stem_length():
    """The stem length board_area.py chooses (its sweep, silent)."""
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        plist = area.parts()
    total = area.used([p for p in plist if p[1] == "stem"], area.GAP)
    length = area.START_STEM
    while length <= area.MAX_STEM + 1e-9:
        if 1 - total / area.stem_free(length)[0] >= area.ROUTING_ALLOWANCE:
            return length
        length += area.STEP
    raise pcblib.PcbError("board_area.py finds no stem length up to %.0f mm" % area.MAX_STEM)


def unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    return dx / n, dy / n


def fillet(p, a, b, r):
    """(start, mid, end) of the arc of radius r rounding corner p between neighbours a and b."""
    u1, u2 = unit(p, a), unit(p, b)
    cos_full = max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1]))
    half = math.acos(cos_full) / 2
    d = r / math.tan(half)
    bis = unit((0, 0), (u1[0] + u2[0], u1[1] + u2[1]))
    c = (p[0] + bis[0] * r / math.sin(half), p[1] + bis[1] * r / math.sin(half))
    t1 = (p[0] + u1[0] * d, p[1] + u1[1] * d)
    t2 = (p[0] + u2[0] * d, p[1] + u2[1] * d)
    mid = (c[0] - bis[0] * r, c[1] - bis[1] * r)
    return t1, mid, t2, c


def arc_points(t1, c, t2, mid, steps=180):
    """Points along an arc from t1 to t2 through mid, for the area check."""
    a1 = math.atan2(t1[1] - c[1], t1[0] - c[0])
    a2 = math.atan2(t2[1] - c[1], t2[0] - c[0])
    am = math.atan2(mid[1] - c[1], mid[0] - c[0])
    r = math.hypot(t1[0] - c[0], t1[1] - c[1])
    span = (a2 - a1) % (2 * math.pi)
    if not (0 <= (am - a1) % (2 * math.pi) <= span):
        span -= 2 * math.pi
    return [(c[0] + r * math.cos(a1 + span * k / steps), c[1] + r * math.sin(a1 + span * k / steps))
            for k in range(steps + 1)]


def shoelace(pts):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))) / 2


class Outline:
    """Edge.Cuts drawn as segments and true arcs, with the polygon it encloses kept for the area check."""

    def __init__(self, gb):
        self.gb, self.poly = gb, []

    def seg(self, a, b):
        s = pcbnew.PCB_SHAPE(self.gb.board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(self.gb.pt(*a))
        s.SetEnd(self.gb.pt(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(pcblib.MM(EDGE_WIDTH))
        self.gb.board.Add(s)

    def arc(self, a, m, b):
        s = pcbnew.PCB_SHAPE(self.gb.board)
        s.SetShape(pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(self.gb.pt(*a), self.gb.pt(*m), self.gb.pt(*b))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(pcblib.MM(EDGE_WIDTH))
        self.gb.board.Add(s)

    def closed(self, corners):
        """corners: [((x, y), radius)], radius 0 for a sharp corner."""
        n = len(corners)
        ends = []
        for i, (p, r) in enumerate(corners):
            a, b = corners[i - 1][0], corners[(i + 1) % n][0]
            if r:
                t1, mid, t2, c = fillet(p, a, b, r)
                ends.append((t1, t2, mid, c))
            else:
                ends.append((p, p, None, None))
        pts = []
        for i in range(n):
            t1, t2, mid, c = ends[i]
            if mid is not None:
                self.arc(t1, mid, t2)
                pts += arc_points(t1, c, t2, mid)
            else:
                pts.append(t1)
            nxt = ends[(i + 1) % n][0]
            self.seg(t2, nxt)
        return pts

    def slot(self, centre, length, width):
        cx, cy = centre
        h, rr = (length - width) / 2, width / 2
        top, bot = (cx, cy - h), (cx, cy + h)
        self.seg((cx - rr, cy - h), (cx - rr, cy + h))
        self.seg((cx + rr, cy - h), (cx + rr, cy + h))
        self.arc((cx - rr, cy - h), (cx, cy - h - rr), (cx + rr, cy - h))
        self.arc((cx - rr, cy + h), (cx, cy + h + rr), (cx + rr, cy + h))
        return (length - width) * width + math.pi * rr * rr


def check_outline(gb, want_area, holes):
    poly = pcbnew.SHAPE_POLY_SET()
    ok = gb.board.GetBoardPolygonOutlines(poly, False)
    count = poly.OutlineCount() if ok else 0
    got_holes = poly.HoleCount(0) if count == 1 else -1
    got = poly.Area() / 1e12 if ok else 0.0
    line = ("outline read back: %d closed outline, %d holes, %.2f mm2 (drawn %.2f mm2)"
            % (count, got_holes, got, want_area))
    gb.log(line)
    if count != 1 or got_holes != holes or abs(got - want_area) > 0.5:
        gb.problems.append("outline: " + line)


def led_way(pads, t, back):
    """(DOUT ahead of DIN along the chain direction t, VDD on the star's inner side of GND) from the pads'
    positions {number: (x, y)} in the star frame. The star's inside lies to the right of the front chain
    (clockwise as seen from the front, y down) and to the left of the back chain, which runs the other way."""
    tx, ty = t
    ahead = (pads["4"][0] - pads["2"][0]) * tx + (pads["4"][1] - pads["2"][1]) * ty > 0
    nx, ny = (ty, -tx) if back else (-ty, tx)
    inner = (pads["3"][0] - pads["1"][0]) * nx + (pads["3"][1] - pads["1"][1]) * ny > 0
    return ahead, inner


def place_leds(gb, leds):
    """The LEDs at board_area.leds()'s places. The footprint's data runs along its +x (pad 2 DIN at -x, pad 4
    DOUT at +x) with pad 1 GND at -y and pad 3 VDD at +y; a front part is turned to the chain's direction, a
    back part is turned to its mirror image first, since the flip negates y. Each placed part is read back:
    DOUT must lie ahead of DIN along the chain and VDD on the star's inner side of GND, or it is a problem."""
    for ref, x, y, (tx, ty), back in leds:
        rot = math.degrees(math.atan2(ty, tx) if back else math.atan2(-ty, tx))
        rot = round(rot, 3) % 360
        fp = gb.place(ref, round(x, 4), round(y, 4), rot=rot, back=back)
        pads = dict((p.GetNumber(), (pcblib.TO(p.GetPosition().x) - ORIGIN[0],
                                     pcblib.TO(p.GetPosition().y) - ORIGIN[1])) for p in fp.Pads())
        ahead, inner = led_way(pads, (tx, ty), back)
        gb.log("%s %s at %.3f %.3f, %.1f deg%s" % (ref, "back" if back else "front", x, y, rot,
                                                   "" if ahead and inner else "  WRONG WAY"))
        if not (ahead and inner):
            gb.problems.append("%s: DIN to DOUT not along the chain, or VDD not toward the centre" % ref)
        if back:
            # pcblib's label placer works on the front only and puts a label it cannot place on F.Fab, which
            # leaves a back part's mirrored designator on a front layer; a back LED's designator goes on B.Fab
            fp.Reference().SetLayer(pcbnew.B_Fab)
            gb.label_refs_kept.add(ref)


# ---- Placement (BR-04-14, ST9) ----
# Every part not fixed above, in the zone design/floorplan.csv gives it, in KiCad board mm (the star's centre at
# ORIGIN): (x, y, rotation). Rotations of the two-pad parts: 0 puts pad 1 left, 180 right, 90 below, 270 above.
# BUCK follows AP64200 Figure 34 turned 270 degrees: pins 1 to 4 along the top from right to left, 5 to 8 along the
# bottom from left to right; C201 as C1 (BR-04-16, DC-216): across the top of pins 1 and 2, its +VIN pad over pin 2
# and its GND pad beyond the pin-1 end, centre just inside the zone edge and body in the free strip above U201;
# C205 as C3 (CN-023): beyond the pin-1 end, BST pad level with pin 1, SW pad toward the body's centre line (its SW
# end by via, DS-218), so the GND copper from C201 wraps round it to the exposed pad; C202 next out, GND pad beside
# C201's, +VIN pad toward the +VIN feed; C204 as C2 (BR-04-23, DC-244, DC-249): beyond C205 between C202, C210 and
# C203, turned 90, GND pad up on the top GND copper, +5V pad down on the +5V zone; C210 to C213 (BR-04-31, DC-272 (3),
# CN-114: long axis across the stem) one column of four right of C204 and L201, each +VIN pad left on one +VIN spine
# (toward pin 2, CN-137), each GND pad right on a GND column with its via (CN-145), C213 lowest where the +VIN feed
# from the DC-223 hop comes in; L201 below pin 8 (CN-015); the
# feedback, compensation and RT parts round pins 4 to 6 (CN-017, CN-027, CN-028), C206 turned to 180 and R204 to
# 90 in place (BR-04-20, DC-229: C206.2 beside R203.2 joins the pad's top GND, C206.1 above R204.2, so no back hop
# is needed for the compensation node, CN-029, FD-556, FD-563); the enable parts on the left
# by the /BUCK_EN lane. MCU: U901 turned 180 degrees (pins 11 to 20 toward J501 and the LED driver), its bypass
# column on the button side (CN-066, CN-069, CN-070). INPUT in the order of CN-055 from J101.4: FB101, F101, D101,
# then D102 by D101's cathode (CN-057); F101 and SW601 5 mm from the buck (CN-053, CN-124); C101 (not fitted, the
# filter option) as far from L201, U201 and D101 as the +VIN copper allows (DC-212).
# BR-04-31: the input bank's column. Courtyards (4.69 x 2.39 mm) 104.255 to 108.945: right of L201's courtyard
# (104.095) and C204's (101.425), rows 2.4 mm apart from y 172.2 (below C202's courtyard) to 181.8 (above TP201's)
BANK_X = 106.6
BANK_VIN_X, BANK_GND_X = BANK_X - 1.475, BANK_X + 1.475      # pad 1 (+VIN) left, pad 2 (GND) right at rotation 0
BANK_ROWS = (173.4, 175.8, 178.2, 180.6)                     # C210, C211, C212, C213
STEM = {
    # INPUT
    # FB101 turned to 180 (BR-04-31, DC-272 (3), CN-114): long axis across the stem, /VIN_LEAD pad right toward
    # J101.4, /VIN_JACK pad left toward F101.1; 0.7 mm left so its right pad stays out of the strain slot's ceramic
    # keep-out (x 103.5 up, CN-058)
    "FB101": (101.0, 216.0, 180), "F101": (98.0, 211.5, 180), "D101": (100.5, 203.6, 180),
    "D102": (108.0, 203.6, 0), "C101": (109.8, 212.2, 0), "TP101": (105.6, 207.3, 0), "TP102": (113.0, 206.8, 0),
    "SW601": (88.6, 223.0, 90),
    # BUCK
    "U201": (94.5, 175.56, 270), "L201": (98.5, 186.41, 270),
    # BR-04-32 (DC-274 (2), BR-04-31 option A): C214, the 100 nF HF input capacitor, in C201's old place, +VIN
    # pad over pin 2, GND pad on the top GND copper; C201 moved up above pin 2's two +VIN vias (they stay) and
    # 0.5 mm right, so its courtyard clears C209's at the EN pin; the +VIN copper runs over C201 to C202
    "C214": (96.085, 170.94, 0), "C201": (97.11, 167.75, 0),
    "C202": (101.76, 170.97, 180), "C203": (98.8, 177.56, 180),
    "C204": (100.4, 174.75, 90), "C205": (98.34, 173.75, 270), "R201": (92.0, 171.055, 180),
    "R203": (90.22, 175.56, 180), "C206": (90.2, 177.61, 180), "R204": (91.95, 180.79, 90),
    "R202": (89.9, 180.79, 90), "C207": (89.9, 184.2, 90), "C208": (91.95, 184.2, 270),
    "C210": (BANK_X, BANK_ROWS[0], 0), "C211": (BANK_X, BANK_ROWS[1], 0), "C212": (BANK_X, BANK_ROWS[2], 0),
    "C213": (BANK_X, BANK_ROWS[3], 0),
    # BR-04-32 (DC-274 (3), BR-04-31 option (a), blind FD-05): C209 at EN pin 3, across the stem above the pin,
    # its /BUCK_EN pad on pin 3's lane (one straight track to the pin, DC-204), its GND pad left with its own via;
    # the +3V3 run moved up round it (mcu_copper)
    "R206": (87.2, 178.0, 90), "C209": (92.915, 168.9, 180), "R205": (87.2, 186.5, 90), "TP201": (107.0, 184.0, 0),
    # MCU
    "U901": (100.0, 160.8, 180), "C902": (105.9, 159.25, 0), "C901": (105.9, 161.46, 0),
    "C903": (105.9, 163.47, 0), "J501": (89.8, 163.5, 0), "R901": (92.6, 158.3, 90), "R902": (94.6, 158.3, 90),
    "R501": (87.6, 157.6, 0), "C501": (88.0, 167.95, 0), "U401": (104.0, 167.1, 180),
    "C402": (109.5, 165.6, 0), "C401": (109.5, 168.05, 0), "TP401": (110.5, 163.0, 0),
    # BUTTON
    "SW602": (105.5, 152.3, 0), "D601": (99.4, 150.8, 180), "R602": (99.6, 153.3, 0), "R601": (111.0, 150.4, 90),
    "C601": (99.6, 155.4, 180),
    # LEDDRV
    "U701": (93.0, 153.5, 180), "R702": (89.8, 150.3, 90), "C701": (89.8, 154.2, 90), "TP701": (87.4, 152.0, 0),
    "R701": (93.3, 150.8, 180), "R801": (91.5, 138.2, 0), "TP801": (88.0, 138.2, 0),
}
# KiCad 10 ships no model for Package_SO:Diodes_SO-8EP; the parts table names this stock model of the same 3.9 x 4.9 mm
# body and 2.41 mm exposed-pad width as its stand-in (model_checked "no (stand-in)")
MODEL_STANDINS = {"Diodes_SO-8EP": ("${KICAD10_3DMODEL_DIR}/Package_SO.3dshapes/"
                                    "SOIC-8-1EP_3.9x4.9mm_P1.27mm_EP2.41x3.81mm.step",
                                    "stock SOIC-8-1EP, same 3.9 x 4.9 mm body, the parts table's stand-in")}
# Each LED's 100 nF, in the LED's own frame (DIN to DOUT along +x, GND to VDD along +y), +5V pad toward the VDD pad.
# The floor plan drew it 3.2 mm ahead; there its +5V pad is 3.08 mm from the VDD pin, over CN-048's 2.0 mm, and the
# DOUT pad and the LED's courtyard keep it from coming nearer. Two places meet CN-048:
#   "behind": centre (-3.0, 0.7), across the frame, +5V pad (-3.0, 1.65) on the star's inner side, GND pad
#             outward; 0.97 mm from the VDD pad, courtyards 0.17 mm apart; 0.7 mm in from the LED's line so the
#             courtyard keeps CN-059's 1.0 mm from the outline. The default.
#   "in":     centre (0, +2.6), along the frame, +5V pad (-0.95, 2.6) in front of the VDD pad, GND pad in front of
#             DOUT; 0.91 mm from the VDD pad. For the LEDs at the five outer points, where the frame narrows to the
#             tip and "behind" falls off the board; by the neck, where "behind" lands in the NECK band (CN-058); and
#             for one back LED of each pair that flanks a point, where the two "behind" courtyards would overlap.
CAP_OFF = 0.95
CAP_IN = ("D802", "D803", "D808", "D813", "D818", "D823", "D827", "D829", "D834", "D839", "D844", "D849", "D850")
CAP_PLACES = {"behind": ((-3.0, 0.7), (-3.0, 0.7 + CAP_OFF), (-3.0, 0.7 - CAP_OFF)),
              "in": ((0.0, 2.6), (-CAP_OFF, 2.6), (CAP_OFF, 2.6))}       # centre, pad 1 (+5V), pad 2 (GND)
CAP_IN_AT = {"D813": (0.5, 2.6)}    # C813 0.5 mm toward DOUT, clear of TH201's courtyard (TH201_SPOT is fixed)
# BR-04-20 (DC-230, CN-121): at each of the five outer points the back plane past the tip-window back LED (D828, D833,
# D838, D843, D848) reaches the rest of the star only between that LED's capacitor and the next back LED's capacitor
# (C829, C834, C839, C844, C849); their +5V pads were 1.64 mm apart, under the 2.4 mm a 2.0 mm neck needs at the 0.2 mm
# zone clearance. Each is nudged 0.49 mm (under the brief's 0.5 mm): the "behind" capacitor outward, the "in"
# capacitor toward its LED's DOUT end; the pads are then 2.48 mm apart, and the "behind" capacitor's +5V via moves
# off that gap to the LED's side of the pad (CAP_TIP_VIA).
CAP_NUDGE = 0.49
for _r_ in ("D829", "D834", "D839", "D844", "D849"):
    CAP_IN_AT[_r_] = (CAP_NUDGE, 2.6)
CAP_BEHIND_AT = dict((_r_, (-3.0, 0.7 - CAP_NUDGE)) for _r_ in ("D828", "D833", "D838", "D843", "D848"))
CAP_TIP_VIA = (0.9, 1.0)        # from the "behind" capacitor's +5V pad centre, LED frame
VDD_TRACK_W = 0.5               # +5V is in the Power class (CN-010)
FILL_CLEAR = 0.2                # mm kept free of fill round the VDD pad and its track (DC-214)


def cap_place(ref):
    return "in" if ref in CAP_IN else "behind"


def cap_geometry(ref):
    """(centre, pad 1, pad 2) of the LED's capacitor in the LED frame."""
    if ref in CAP_IN_AT:
        x, y = CAP_IN_AT[ref]
        return (x, y), (x - CAP_OFF, y), (x + CAP_OFF, y)
    if ref in CAP_BEHIND_AT:
        x, y = CAP_BEHIND_AT[ref]
        return (x, y), (x, y + CAP_OFF), (x, y - CAP_OFF)
    return CAP_PLACES[cap_place(ref)]


def vdd_track(ref):
    """The planned track from the LED's VDD pad (-0.975, 0.65) straight to 0.275 mm inside the capacitor's +5V pad
    (LED frame), which the no-fill area of DC-214 covers; the routing unit lays it."""
    _, p1, _ = cap_geometry(ref)
    if cap_place(ref) == "behind":
        return [(-0.975, 0.65), (p1[0] + 0.45, p1[1])]
    return [(-0.975, 0.65), (-0.975, p1[1] - 0.45)]


def _pads_at(fp):
    return dict((p.GetNumber(), (pcblib.TO(p.GetPosition().x), pcblib.TO(p.GetPosition().y))) for p in fp.Pads())


def _turn(gb, fp, want, rots):
    """Turn fp to the first of rots that puts each pad of want {number: (x, y) board mm} there; else a problem."""
    for r in rots:
        fp.SetOrientationDegrees(r % 360)
        got = _pads_at(fp)
        if all(math.hypot(got[n][0] - x, got[n][1] - y) < 0.005 for n, (x, y) in want.items()):
            return r % 360
    gb.problems.append("%s: no turn puts its pads where they belong" % fp.GetReference())
    return None


def place_stem(gb):
    for ref in sorted(STEM):
        x, y, rot = STEM[ref]
        fp = gb.place(ref, x, y, rot=rot, frame="board")
        # pcblib's check_models swaps in the stand-in on a copy of the model list (iterating fp.Models() in Python
        # yields copies), so the saved board kept the missing file; the stand-in is written by index here
        stand = MODEL_STANDINS.get(str(fp.GetFPID().GetLibItemName()))
        if stand:
            ms = fp.Models()
            for i in range(len(ms)):
                ms[i].m_Filename = stand[0]
    gb.log("stem: %d parts placed from the placement table" % len(STEM))


def place_led_caps(gb, leds):
    """C801 to C850 (DC-204, CN-048): on its LED's own face, at the place cap_geometry() gives;
    the LED frame is the footprint's own (DIN to DOUT along +x, GND to VDD along +y), read through _part_xy, so the
    same numbers hold on both faces. Each part is turned until its pads read back there."""
    for ref, _, _, _, back in leds:
        cref = "C" + ref[1:]
        (cx, cy), p1, p2 = cap_geometry(ref)
        c = gb._part_xy(ref, cx, cy)
        want = {"1": gb._part_xy(ref, *p1), "2": gb._part_xy(ref, *p2)}
        base = gb.fps[ref].GetOrientation().AsDegrees()
        fp = gb.place(cref, round(c[0], 4), round(c[1], 4), rot=0, back=back, frame="board")
        r = _turn(gb, fp, want, [base + 90, base - 90, base, base + 180])
        if back:
            fp.Reference().SetLayer(pcbnew.B_Fab)
            gb.label_refs_kept.add(cref)
        gb.log("%s %s %s at %.3f %.3f, %s deg" % (cref, "back" if back else "front", cap_place(ref), c[0], c[1],
                                                  "?" if r is None else "%.1f" % r))


def place_th201(gb):
    """TH201 on the front at the centre of TH201_SPOT (DC-201, CN-134), its axis down the top point's left edge,
    pad 1 (/BUCK_EN) toward the tip, pad 2 (GND) away from it."""
    spot, _ = area.th_spot()
    sc = (sum(p[0] for p in spot) / 4, sum(p[1] for p in spot) / 4)
    v = area.star_vertices()
    dx, dy = unit(v[9], v[0])            # toward the tip
    half = 0.9125                        # R_0805 pads at +/-0.9125
    want = {"1": (sc[0] + ORIGIN[0] + half * dx, sc[1] + ORIGIN[1] + half * dy),
            "2": (sc[0] + ORIGIN[0] - half * dx, sc[1] + ORIGIN[1] - half * dy)}
    fp = gb.place("TH201", round(sc[0], 4), round(sc[1], 4), rot=0)
    base = math.degrees(math.atan2(dy, -dx))
    r = _turn(gb, fp, want, [base, base + 180, -base, 180 - base])
    gb.log("TH201 front at %.3f %.3f (star frame), %s deg" % (sc[0], sc[1], "?" if r is None else "%.1f" % r))


def vdd_keepouts(gb, leds):
    """DC-214 (DC-210 (a) as built): a no-fill rule area on F.Cu over each front LED's VDD pad and the planned
    track to its capacitor's +5V pad, FILL_CLEAR round both, so the front +5V fill meets the LED's VDD only through
    the capacitor's pad. LED frame: the VDD pad (-0.975, 0.65), 0.75 x 0.4, and the track vdd_track(); the area
    is the box round both (it holds a straight track between any two of its points) grown by FILL_CLEAR; it ends
    FILL_CLEAR past the track's end, 0.275 mm inside the capacitor's +5V pad, so the fill still meets the far
    0.45 mm of that pad. The back needs
    none: the back fill is GND, and a back LED's VDD and its capacitor's +5V pad are +5V, which a GND fill never
    joins."""
    hw, c = VDD_TRACK_W / 2, FILL_CLEAR
    n = 0
    for ref, _, _, _, back in leds:
        if back:
            continue
        (ax, ay), (bx, by) = vdd_track(ref)
        x0 = min(-0.975 - 0.375, min(ax, bx) - hw) - c
        x1 = max(-0.975 + 0.375, max(ax, bx) + hw) + c
        y0 = min(0.65 - 0.2, min(ay, by) - hw) - c
        y1 = max(0.65 + 0.2, max(ay, by) + hw) + c
        pts = [gb._part_xy(ref, lx, ly) for lx, ly in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        gb.rule_area("VDD_NOFILL_%s" % ref, [(round(x, 4), round(y, 4)) for x, y in pts], layers=("F.Cu",),
                     tracks=False, vias=False, pads=False, fills=True, footprints=False, frame="board",
                     drawing=None)
        n += 1
    gb.log("DC-214: %d no-fill rule areas on F.Cu over the front LEDs' VDD pads and tracks; back: none needed" % n)


# ---- Routing (BR-04-18, ST10) ----
# Fixed copper in KiCad board mm, laid before the router runs (references/board.md, Datasheet-drawn nets): the
# AP64200 core per Figure 34 (DS-209, DS-217 to DS-228; DC-221: C205's SW link on top), the +5V trunk of CN-102
# (1.0 mm, locked), the stem's +5V branches (the +5V plane lies on the star only, so a stem +5V pad cannot drop to
# it), the bypass tracks of DC-204, the DC-210 (a) vias, and the back crossings DC-223 and DC-227 allow, each with
# GND stitching vias beside it. Every track end on a pad sits on the pad's anchor.
W_PWR, W_SIG, W_TRUNK, W_PIN = 0.5, 0.25, 1.0, 0.8
# L201.2 to C825.1 along channel 1 (CN-102); the trunk comes into C825.1 from the side away from D825's VDD
# track (no turn sharper than 90 degrees) and ends 0.95 mm from the anchor, inside C825's courtyard, with a
# 0.5 mm stub into the pad to 0.65 mm from it (CN-102 allows the narrowing inside C825): ended on the anchor it
# touched the VDD track there, a join round the capacitor for through_cap.py (CN-048, CN-138)
TRUNK = [(98.5, 191.16), (113.85, 191.16), (113.85, 136.5), (100.5, 136.5), (100.5, 123.6), (109.98, 123.6),
         (113.582, 126.748), (112.408, 128.366), (110.75, 127.163)]
TRUNK_STUB = [(110.75, 127.163), (110.507, 126.987)]
# DC-223: the one +VIN hop, under the trunk's start, right of L201's body (F.Fab edge x 103.8; courtyard 104.095),
# DC-227 'none under L201' (BR-04-20, DC-229, FD-563: at x 103.5 it lay 0.3 mm inside the body)
HOP_VIN = ((104.8, 189.3), (104.8, 192.9))
# BR-04-31 (DC-266, DC-272 (2)): a second via beside each end of the hop, on the hop's own line inside its box
# (CN-163), each 0.2 mm or more clear of the +5V trunk (y 190.66 to 191.66 on F.Cu); joined to the end via on both
# layers, so each end of the hop carries the input current through two vias
HOP_VIN_2 = ((104.8, 190.05), (104.8, 192.3))
VINF_MARKER = (95.385, 207.0)   # end of F101.2's track inside VINF_D101 (BR-04-31), the router's marker via
VIN_VIAS = ((95.135, 169.33), (96.3, 169.45))                   # CN-020 (DS-215): two +VIN vias within 3 mm of pin 2
# BR-04-32: the GND vias of the moved C201.2 (below its pad, 0.245 mm off it) and of C214.2 (right of its pad)
# (CN-145, DC-204: the cap's ground pad straight to ground at the cap); C209.2's via above its pad (C209 at EN)
CAP_GND_VIAS_32 = ((98.585, 169.3), (98.2, 171.2))
C209_GND_VIA = (91.965, 167.76)
EP_VIAS = [(x, y) for y in (174.75, 175.56, 176.37) for x in (93.2, 94.07, 94.93, 95.8)]   # CN-019, CN-030, CN-033
# BR-04-31 (DC-272 (7), FD-644, blind FD-02): the exposed pad's vias have no mask on the back (open there, so a
# hand build can feed solder from below); the front keeps the board's setting (tented)
EP_VIAS_OPEN_BACK = True
STEM_BOX = (85.0, 138.0, 115.0, 219.0)                         # CN-151
STEM_GND_OUTLINE = [(85.0, 136.6), (115.0, 136.6), (115.0, 231.0), (85.0, 231.0)]   # the stem's front GND fill (DC-225)
# boxes where the back may hold non-GND copper (DC-227): each crossing's own box, with the router's one
HOP_3V3 = ((86.69, 159.4), (91.0, 159.4))                       # DC-227: +3V3 to R901.1 under J501's SWDIO line
HOP_NRST = ((94.3, 163.75), (101.3, 160.3))                     # DC-227: /NRST from J501.10 to U901.6 (FD-550)
# DC-250 (BR-04-23): the divider's +5V sense takes off at L201.2; on top it cannot keep 1.0 mm from L201's body
# (CN-026) past the +VIN line from R205.1, so it drops to B.Cu by a via beside L201.2's pad, below the body (F.Fab
# bottom y 192.16), runs left under no body, SW copper or hot loop, and comes up 1.3 mm left of the body
SENSE_VIAS = ((96.25, 192.8), (91.5, 190.3))                    # +5V: beside L201.2, and up to C207.1 and R202.1
SENSE_BACK = [SENSE_VIAS[0], (92.85, 192.8), SENSE_VIAS[1]]     # 6.2 mm of B.Cu track
SENSE_STITCH = ((92.6, 190.4), (91.6, 189.2))                   # GND beside the run (DC-227's stitching)
ALLOWED_BACK = {"HOP_VIN": (104.2, 188.7, 105.4, 193.5),
                "VIN_VIAS": (94.6, 168.8, 96.8, 169.9), "HOP_NRST": (92.6, 156.8, 104.3, 167.0),
                "HOP_3V3": (86.2, 158.9, 91.5, 159.9),
                "SENSE_A": (92.0, 192.3, 96.8, 193.3), "SENSE_B": (91.0, 189.8, 93.15, 192.3)}
# y bands where a stitching via may not go: the stem-top strip and the two grip bands (CN-116), each with half
# a via and a margin
NO_VIA_BANDS = ((137.6 - 0.6, 138.1 + 0.6), (140.0 - 0.6, 148.0 + 0.6), (193.75 - 0.6, 201.75 + 0.6))
ROUTER_BACK = ("HOP_NRST",)     # the one box the router may lay back copper in (FD-550: /NRST, U901 to J501)
ROUTE_BUDGET = 1800             # s, the router's time budget (no BR-04-03 figure for a board this size)


def seg(net, pts, width, layer="F.Cu"):
    return {"net": net, "layer": layer, "width": width, "points": pts}


def via(net, at):
    return {"net": net, "via": at}


# ---- The buck's copper as zones (BR-04-21, DC-232) ----
# AP64200 Figure 34 (datasheet p23) draws every node of the converter as a filled copper shape, not a track: GND
# under the exposed pad with its via field, VIN at the VIN pin with two vias, SW from the SW pin to the inductor,
# VOUT at the inductor and the output capacitor, and the small nodes BST, COMP, FB and RT/CLK as small shapes
# joining their parts. Every shape's corners are cut at 45 degrees with straight edges (read from the page
# render; the cut is about 0.20 mm on the large shapes, 0.29 mm on SW and about 0.4 mm on the pad-sized shapes
# at the figure's own 1.27 mm pin pitch, read from graph). Each zone below is that node drawn round the parts as
# placed, as boxes joined into one outline, clear of the other nets' boxes (the fill keeps the clearance); each
# has its own priority above GND_F_STEM's 1, pads joined solid.
# AP64200 layout item 7 ('Add as many vias as possible around both the GND pin and under the GND plane'): the
# GND vias added to the 12 in the pad, each where a 0.81 mm via lies wholly inside the buck's GND fill or the
# stem's front GND fill within 6.6 mm of the pad's centre, 0.2 mm from every other net on the back, 0.15 mm off
# every pad and 0.95 mm from every other via (about Figure 34's via pitch); found on a trial pour by the unit's
# scratch via_field.py (BR-04-21). None on the SW copper; none in the pad beyond its 12 (Figure 34 draws 9).
BUCK_GND_VIAS = [(96.85, 175.55), (96.85, 174.6), (95.2, 179.4), (90.3, 174.5), (95.8, 180.15), (95.2, 180.9),
                 (90.05, 172.25), (99.7, 172.7), (95.95, 181.5), (90.0, 171.3), (89.1, 172.05), (95.2, 182.1),
                 (100.65, 172.7)]
# BR-04-23: (99.75, 173.25) and (100.3, 172.45) moved to y 172.7 with (101.2, 173.075) of buck_copper(), a row at
# 0.95 mm pitch 0.195 mm above C204.2's pad, so no via lies in the pad (none of the three is within CN-019's 3 mm)
BUCK_CORNER = "chamfer"     # the corner style of the buck zones and GND_F_STEM: "chamfer" (Figure 34) or "fillet"
BUCK_ZONE_CLEAR = 0.2       # mm, as the star planes (DC-230); KiCad's 0.5 mm default is chosen by no row
SW_NET, RT_NET = "Net-(U201-SW)", "Net-(U201-RT{slash}CLK)"
# (name, net, priority, corner mm, boxes (x0, y0, x1, y1) in board mm). The corner: 0.2 mm as the figure's large
# shapes; 0.3 mm on SW as the figure's SW shape; the small nodes 0.2 mm, as their lanes are 0.6 to 1.1 mm wide
# where the figure's pad-sized shapes are about 1.3 mm (a 0.4 mm cut would take most of a lane's end).
BUCK_ZONES = [
    # GND (DS-220, DS-224, CN-025, CN-029): C201.2 and C202.2 with the via between; down the right of C205;
    # between C205's pads to the exposed pad; the pad, pin 7 and C203.2; R201.2 with its via,
    # joined to the pad's left side; C204.2 below the top GND, right of C205; R203.2 and C206.2 (R2's and C5's
    # ground ends) down the left from R201.2's copper through C204's old place (BR-04-23: these were the separate
    # zone GND_BUCK_FB, joined by a track to C204.2 there; one zone now, as two same-priority zones may not overlap)
    # BR-04-31: C210.2 and C211.2 are on the bank's GND column now. The place C210 left (right of C204) stays bare:
    # GND copper there joins the top GND, whose only top-copper way to the pad is the 0.5 mm strip between C205's
    # pads, and design/calcs/stackup.py then reads that strip as the zone's neck (19.8 C, outside; tried in build 3)
    # BR-04-32 (DC-274 (1), FD-677): C201.2 up above the moved C201 with its via; C214.2 in the top GND; the strip
    # between C205's pads now runs on to x 99.75 under the right-hand box, so the two boxes meet over the whole
    # strip (they met on a 0.1 x 0.25 mm corner at (99.35, 173.6), the 0.26 mm neck); the strip itself is the
    # 0.9 mm gap between C205's pads less 0.2 mm each side, and nothing on F.Cu can make it wider while C205's
    # SW end joins the SW copper on top (DC-221)
    ("GND_BUCK", "GND", 2, 0.2, [(96.9, 166.7, 99.25, 170.1), (96.4, 170.0, 101.0, 172.1),
                                 (99.3, 172.0, 103.7, 173.7),
                                 (96.9, 173.45, 99.75, 174.05),
                                 (96.2, 173.95, 97.45, 176.75), (92.7, 174.2, 96.3, 176.95),
                                 (94.7, 176.9, 95.6, 178.85), (97.2, 176.4, 98.4, 178.3),
                                 # BR-04-32: the join from R201.2's column to the pad's left side runs from
                                 # x 90.5 (was 91.4: the boxes met on a 0.35 mm corner, a 0.43 mm neck)
                                 (90.5, 170.3, 91.75, 174.15), (90.5, 173.9, 92.9, 174.7),
                                 (99.55, 173.6, 101.6, 174.5),
                                 (88.7, 172.6, 90.6, 174.45), (88.7, 174.35, 89.9, 178.4)]),
    # GND: the bank's column, C210.2 to C213.2 with a via each (CN-145; BR-04-31)
    ("GND_BUCK_IN", "GND", 2, 0.2, [(107.2, 172.3, 109.75, 181.85)]),
    # +VIN (DS-209, DS-215, CN-013, CN-022, CN-137): the top area over C201 and C202 with pin 2's two vias, as
    # large as the parts allow (U401's tab above, the +3V3 and /BUCK_EN lines to the left); C201.1 down to pin 2;
    # from C202.1 down the bank's spine past C210.1 to C213.1 (BR-04-31), its left edge 0.25 mm clear of L201's
    # body line (x 103.8)
    # BR-04-32 (DC-274 (2)): C201.1 and pin 2's two vias in one column with C214.1 and pin 2; over C201 and
    # down its right side to the old band to C202.1 (C201.2's GND goes down between, to the top GND)
    ("VIN_BUCK", "+VIN", 3, 0.2, [(94.5, 165.1, 96.85, 169.95), (94.5, 169.8, 95.75, 173.4),
                                  (94.5, 165.1, 101.6, 166.55), (99.45, 165.1, 101.6, 169.85),
                                  (99.45, 168.4, 104.0, 169.85),
                                  (102.6, 169.8, 103.9, 171.9), (103.85, 170.1, 106.0, 172.2),
                                  (104.05, 172.1, 106.0, 181.75)]),
    # SW (DS-219, CN-024, CN-034): no larger than its pads need: pin 8 straight down and into L201.1's top
    # corner (0.85 mm into the pad, as the 0.8 mm track did), and C205.2 down between C203's pads (where the
    # track ran)
    ("SW_BUCK", SW_NET, 4, 0.3, [(97.615, 174.2, 99.065, 175.2), (98.55, 175.1, 99.05, 179.7),
                                 (96.75, 179.61, 100.25, 183.71), (96.0, 177.3, 96.85, 178.9),
                                 (96.0, 178.8, 97.6, 179.7)]),
    # +5V (DS-211, DS-220, CN-140): C204.1 and C203.1 down the lane right of L201.1 to L201.2 (BR-04-23: C204.1 on
    # its own box above C203.1); and below L201's body to the sense line's via beside L201.2 (DC-250)
    ("P5V_BUCK", "+5V", 5, 0.2, [(99.55, 175.0, 101.6, 176.95), (99.25, 176.85, 103.3, 178.3),
                                 (100.75, 178.2, 103.3, 190.4), (96.75, 189.11, 100.8, 193.21),
                                 (95.75, 192.3, 96.85, 193.21)]),
    # BST (DS-218): pin 1 to C205.1
    ("BST_BUCK", "Net-(U201-BST)", 6, 0.2, [(96.0, 172.3, 99.07, 173.3), (96.0, 173.2, 96.81, 173.82)]),
    # RT/CLK (DS-223): pin 4 up to R201.1
    ("RT_BUCK", RT_NET, 7, 0.2, [(92.15, 170.3, 93.45, 173.5), (92.19, 173.4, 93.0, 173.82)]),
    # COMP (DS-222): pin 6 down to R204.1 and C208.1
    ("COMP_BUCK", "Net-(U201-COMP)", 8, 0.2, [(93.45, 177.3, 94.3, 179.0), (94.0, 178.8, 94.6, 183.8),
                                              (91.2, 181.15, 94.6, 183.8)]),
    # C206.1 to R204.2 (the compensation pair's middle)
    ("CRC_BUCK", "Net-(C206-Pad1)", 9, 0.2, [(90.65, 176.885, 91.65, 178.4), (91.25, 178.3, 91.95, 179.4),
                                             (91.25, 179.3, 92.65, 180.4)]),
    # FB (DS-212, DS-240): pin 5 to R203.1 only, along the pad's left side; R202.2 and C207.2 stay on their
    # tracks through the 0.9 and 0.65 mm gaps between the COMP pair's pads and the GND pads
    ("FB_BUCK", "Net-(U201-FB)", 10, 0.2, [(90.62, 174.86, 91.645, 176.26), (91.6, 175.3, 92.55, 176.3),
                                           (91.9, 176.2, 92.55, 177.4), (92.19, 177.3, 93.0, 178.81)]),
]


# BR-04-31 (DC-272 (4), FD-640): D101's terminals on F.Cu copper as zones, as large as the space allows, for the SS34's
# rating on '0.2x0.2" (5.0x5.0mm) copper pad areas' (DS-882, CN-054). +VIN: from D101.1 right over D102.1, down past
# TP101 to C101.1 (right of F101's courtyard, left of D102.2 and C101.2); /VIN_FUSED: from D101.2 left and down,
# stopped 1.5 mm above F101's courtyard so the fuse is not set into the diode's copper (CN-001, FD-641: F101 runs near
# its hold current and the diode is the input's warmest part); both from D101's courtyard top (y 201.8), below the
# lower grip band. Same corners and clearance as the buck zones, pads joined solid.
INPUT_ZONES = [
    ("VIN_D101", "+VIN", 2, 0.2, [(100.9, 201.8, 108.3, 206.3), (102.3, 206.2, 108.3, 209.3),
                                  (103.9, 209.2, 108.3, 213.3)]),
    ("VINF_D101", "/VIN_FUSED", 2, 0.2, [(93.0, 201.8, 100.1, 207.6)]),
]


def input_zones(gb):
    for name, net, prio, mm, boxes in INPUT_ZONES:
        z = gb.zone(net, "F.Cu", box_union(boxes), name=name, priority=prio, islands="always", connection="solid",
                    clearance=BUCK_ZONE_CLEAR, frame="board")
        corners(z, mm)
        gb.log("input zone %s (%s): priority %d, %s %.1f mm, outline %.2f mm2" % (
            name, net, prio, BUCK_CORNER, mm, z.Outline().Area() / 1e12))


def box_union(boxes):
    """One outline [(x, y)] in board mm: the union of the boxes, checked one piece with no hole."""
    u = None
    for x0, y0, x1, y1 in boxes:
        p = pcbnew.SHAPE_POLY_SET()
        p.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            p.Append(pcblib.MM(x), pcblib.MM(y))
        if u is None:
            u = p
        else:
            u.BooleanAdd(p)
    if u.OutlineCount() != 1 or u.HoleCount(0):
        raise pcblib.PcbError("buck zone boxes %r: %d pieces, %d holes (want one piece, no hole)"
                              % (boxes, u.OutlineCount(), u.HoleCount(0) if u.OutlineCount() else 0))
    o = u.Outline(0)
    return [(pcblib.TO(o.CPoint(i).x), pcblib.TO(o.CPoint(i).y)) for i in range(o.PointCount())]


def corners(z, mm):
    """BUCK_CORNER on one zone object (pcblib's zone() returns it; hwskills/ is not edited)."""
    z.SetCornerSmoothingType(pcbnew.ZONE_SETTINGS.CORNER_SMOOTHING_CHAMFER if BUCK_CORNER == "chamfer"
                             else pcbnew.ZONE_SETTINGS.CORNER_SMOOTHING_FILLET)
    z.SetCornerRadius(pcblib.MM(mm))


def buck_zones(gb):
    """BUCK_ZONES drawn, each corner cut (BUCK_CORNER); the areas logged."""
    for name, net, prio, mm, boxes in BUCK_ZONES:
        z = gb.zone(net, "F.Cu", box_union(boxes), name=name, priority=prio, islands="always", connection="solid",
                    clearance=BUCK_ZONE_CLEAR, frame="board")
        corners(z, mm)
        gb.log("buck zone %s (%s): priority %d, %s %.1f mm, outline %.2f mm2" % (
            name, net, prio, BUCK_CORNER, mm, z.Outline().Area() / 1e12))


def buck_copper():
    """U201's core, AP64200 Figure 34 (pad anchors from the placed board; report BR-04-18 section 4c). The
    converter's own nodes are zones (BUCK_ZONES, BR-04-21); what stays here is copper only a track or a via
    can be: the +VIN feed from the DC-223 hop, the back links, the FB lines to R202 and C207, the divider's +5V
    sense from L201.2 (DC-250), the GND joins boxed in by the feedback parts, and the vias."""
    G, VIN, P5 = "GND", "+VIN", "+5V"
    rows = [
        # (BR-04-21: C201.1 to pin 2, the top +VIN join and the bank's joins are VIN_BUCK)
        # beside L201's body (F.Fab edge x 103.8, top y 180.61) at x 104.3, its edge 0.25 mm clear of the body line,
        # up into C213.1 at the foot of the bank's +VIN spine (BR-04-31; before, it went in to x 104.03 past the
        # old C212.2, FD-566)
        seg(VIN, [HOP_VIN[0], (104.3, 188.8), (104.3, BANK_ROWS[3] + 0.825), (BANK_VIN_X, BANK_ROWS[3])], W_PWR),
        seg(VIN, [HOP_VIN[1], (104.8, 194.0), (104.8, 200.5), (103.5, 201.5), (102.5, 203.6)], W_PWR),
        # BR-04-31 (DC-266): the second via at each end of the hop, joined to the first on the top
        seg(VIN, [HOP_VIN[0], HOP_VIN_2[0]], W_PWR),
        seg(VIN, [HOP_VIN[1], HOP_VIN_2[1]], W_PWR),
        # R205.1 (the enable divider's top) to the hop's foot (the router's join met the hop's line at 86 degrees)
        seg(VIN, [(87.2, 187.412), (93.8, 194.0), (104.8, 194.0)], W_PWR),
        # the input side: D101.1 to D102.1, TP101 and C101 (the router's joins overlapped the hop's track)
        seg(VIN, [(102.5, 203.6), (106.0, 203.6)], W_PWR),
        seg(VIN, [(106.0, 203.6), (105.6, 207.3)], W_PWR),
        seg(VIN, [(105.6, 207.3), (107.1, 208.8), (107.1, 212.2)], W_PWR),
        # BR-04-31: F101.2 up into D101's /VIN_FUSED zone (VINF_D101), with a marker via at the track's end for the
        # router (it counts a pad or a via in a zone, not a track's end), taken out after routing as U701's is
        seg("/VIN_FUSED", [(95.385, 211.5), VINF_MARKER], W_PWR),
        via("/VIN_FUSED", VINF_MARKER),
        # (BR-04-21: the top GND, the pad's joins, BST, SW, FB at the pin, COMP, C206.1 to R204.2 and +5V from
        # C203.1 to L201.2 are BUCK_ZONES)
        # (BR-04-23: R203.2 joins the top GND by GND_BUCK, so its track to C204.2's old place is gone)
        seg(G, [(91.95, 185.15), (93.2, 185.4)], W_PWR),                                 # C208.2 to its via
        # FB from R203.1 down through the gap of C206's pads to R202.2, R202.2 to C207.2 in the channel: placed
        # further apart than in Figure 34, through 0.9 and 0.65 mm gaps where only a track fits (FD-549, DC-229)
        seg("Net-(U201-FB)", [(91.132, 175.56), (90.2, 176.6), (90.2, 179.0), (89.9, 179.877)], W_SIG),
        seg("Net-(U201-FB)", [(89.9, 179.877), (90.925, 180.4), (90.925, 182.7), (89.9, 183.25)], 0.2),
        # the divider's top (R202.1, C207.1): its +5V sense from L201.2 (DC-250; CN-026), by P5V_BUCK to the via
        # beside L201.2's pad, the back run (SENSE_BACK) and up 1.3 mm left of L201's body to C207.1, then round
        # C207.2 (FB) to R202.1 on the lane the left output capacitor's feed used (BR-04-23: that feed is gone, C204
        # sits on the +5V zone)
        seg(P5, [SENSE_VIAS[1], (89.9, 188.7), (89.9, 185.15)], W_PWR),                  # to C207.1
        seg(P5, [(89.9, 185.15), (88.338, 185.15), (88.338, 181.702), (89.9, 181.702)], W_PWR),   # R202.1
        seg(P5, SENSE_BACK, W_PWR, "B.Cu"),                                              # DC-250
        seg(VIN, [HOP_VIN[0], HOP_VIN[1]], W_PWR, "B.Cu"),                               # DC-223
        seg(VIN, [VIN_VIAS[0], VIN_VIAS[1]], W_PWR, "B.Cu"),                             # DC-227: pin 2's vias
        # GND pads boxed in by the /BUCK_EN parts: each its own via
        seg(G, [(87.2, 175.9), (87.2, 177.088)], W_PWR),                                 # R206.2
        # BR-04-32: C209.2 at the EN pin, shut in by the +3V3 run above and /BUCK_EN below, to its via above
        seg(G, [(91.965, 168.9), C209_GND_VIA], W_PWR),
    ]
    rows += [via(VIN, p) for p in HOP_VIN + HOP_VIN_2 + VIN_VIAS]
    rows += [via(P5, p) for p in SENSE_VIAS]
    rows += [via(G, p) for p in SENSE_STITCH]                                           # DC-250, as DC-227
    # the bank's GND vias (CN-145): one 0.6 mm right of each GND pad's edge, level with it (BR-04-31; they replace
    # (105.35, 171.55), (105.35, 181.45) and (107.75, 181.45) of the old bank)
    bank_gnd = [(round(BANK_GND_X + 1.175, 3), y) for y in BANK_ROWS]
    rows += [via(G, p) for p in EP_VIAS + BUCK_GND_VIAS + bank_gnd + [(91.12, 172.2), (99.185, 170.9),
                                          (101.6, 172.7), (93.2, 185.4),
                                          (106.1, 189.3), (106.1, 192.9), (103.4, 192.9),   # these three: DC-223 hop
                                          (87.2, 175.9), C209_GND_VIA] + list(CAP_GND_VIAS_32)]
    return rows


def ep_open_back(gb, fixed):
    """EP_VIAS_OPEN_BACK (BR-04-31): each of U201's exposed-pad vias without mask on B.Cu (KiCad's per-via
    tenting, back 'not tented'); the front keeps the board's setting. Every one of the 12 must be found."""
    if not EP_VIAS_OPEN_BACK:
        return
    want = set((round(x, 3), round(y, 3)) for x, y in EP_VIAS)
    ids = set(t.m_Uuid.AsString() for t in fixed)
    done = set()
    for t in gb.board.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T or t.m_Uuid.AsString() not in ids or t.GetNetname() != "GND":
            continue
        p = t.GetPosition()
        at = (round(pcblib.TO(p.x), 3), round(pcblib.TO(p.y), 3))
        if at in want:
            v = t if hasattr(t, "SetBackTentingMode") else pcbnew.Cast_to_PCB_VIA(t)
            v.SetBackTentingMode(pcbnew.TENTING_MODE_NOT_TENTED)
            done.add(at)
    if done != want:
        gb.problems.append("EP vias not found to open on the back: %s" % sorted(want - done))
    gb.log("U201 exposed pad: %d vias open on the back (no mask), front as the board (tented)" % len(done))


def en_copper():
    """/BUCK_EN on the stem (left open by the router in a trial, BR-04-18): U201.3 up round R201, down the left
    edge past R206, C209 and R205 to SW601.2; the router joins TH201's line from the star to it."""
    EN = "/BUCK_EN"
    return [
        # the edge lane x 85.45 from the stem's top, 0.2 mm (0.35 mm to the edge, as the router laid it in a
        # trial; left to the router, it later took a 9.6 mm back hop under U901)
        # BR-04-32 (DC-274 (3)): pin 3 straight up to C209.1 (DC-204); the lane leaves that line at y 170.05,
        # under C209.2 and over R201 (was y 169.9, under the +3V3 run's old place)
        seg(EN, [(93.865, 173.062), (93.865, 168.9)], 0.2),
        seg(EN, [(93.865, 170.05), (87.5, 170.05), (85.45, 172.1)], 0.2),
        seg(EN, [(85.45, 137.4), (85.45, 222.25), (86.65, 222.25)], 0.2),
        seg(EN, [(85.45, 178.912), (87.2, 178.912)], 0.2),                                # R206.1
        seg(EN, [(85.45, 185.588), (87.2, 185.588)], 0.2),                                # R205.2
    ]


def mcu_copper():
    """U701, U901 and J501 (left open or thin by the router in a trial, BR-04-18): /LED_DATA out of U701
    between its two GND pins; U701's, C701's, D601's, C901's, C903's, C501's and SW601's GND pads each with a
    via (CN-145, CN-099, CN-129, CN-084, CN-062);
    +3V3 from U401 through C903 and C901 to U901.4 (CN-071, CN-069, CN-043); R901.1 over the DC-227 +3V3 hop;
    J501's SWDIO to its pull-up R501; U901.5 (VSS), shut in by pin 4's +3V3, pin 6's /NRST and C901.1, joins the
    front fill under the body (solid), with a GND via there (100.6, 161.125)."""
    G, P3, LD, SD, NR = "GND", "+3V3", "/LED_DATA", "/SWDIO", "/NRST"
    rows = [
        seg(LD, [(94.15, 153.5), (95.9, 153.5), (95.9, 159.825), (97.138, 159.825)], W_SIG),
        seg(LD, [(95.9, 153.5), (95.9, 151.7), (95.0, 150.8), (94.213, 150.8)], W_SIG),
        seg(G, [(94.15, 152.55), (93.0, 151.65), (92.388, 150.8)], W_PWR),               # U701.3, R701.2
        seg(G, [(94.15, 154.45), (94.6, 154.9), (94.6, 157.387)], W_PWR),                # U701.1, R902.2
        seg(G, [(88.5, 153.6), (89.8, 153.25)], W_PWR),                                  # C701.2
        seg(G, [(96.95, 150.8), (98.15, 150.8)], W_PWR),                                 # D601.2
        seg(G, [(106.85, 161.46), (108.0, 161.46)], W_PWR),                              # C901.2
        seg(G, [(106.85, 163.47), (107.9, 163.3)], W_PWR),                               # C903.2
        seg(G, [(88.95, 167.95), (89.8, 166.8)], W_PWR),                                 # C501.2
        # J501's GND pins on one spine between the columns, to the two vias there (their spokes were starved)
        seg(G, [(89.8, 161.6), (89.8, 166.8)], W_PWR),
        seg(G, [(87.625, 162.23), (89.8, 162.23)], W_PWR),
        seg(G, [(87.625, 163.5), (89.8, 163.5)], W_PWR),
        seg(G, [(87.625, 166.04), (89.8, 166.04)], W_PWR),
        seg(G, [(97.4, 155.4), (98.65, 155.4)], W_PWR),                                  # C601.2
        seg(G, [(87.5, 219.325), (89.7, 219.325)], W_PWR),                               # SW601.4
        seg(P3, [(102.862, 161.775), (104.6, 161.775), (104.95, 161.46)], W_PWR),        # U901.4 to C901.1
        seg(P3, [(104.95, 161.46), (104.95, 163.47)], W_PWR),                            # C901.1 to C903.1
        seg(P3, [(104.95, 163.47), (104.95, 164.6), (105.95, 165.6)], W_PWR),            # C903.1 to U401.3
        seg(P3, [(105.95, 165.6), (108.025, 165.6)], W_PWR),                             # U401.3 to C402.1
        seg(P3, [(108.025, 165.6), (108.8, 164.825), (108.8, 163.55), (110.5, 163.0)], W_PWR),  # C402.1, TP401
        seg(P3, [(110.5, 163.0), (111.0, 162.5), (111.0, 151.312)], W_PWR),              # TP401 to R601.1
        # from C903 under U901 and round J501's foot to C501.1, then up the edge to J501.1 (the router laid
        # these 0.2 mm, under the plane-links minimum)
        # BR-04-32 (DC-274 (3)): moved up round C209 at the EN pin: under J501's foot at y 166.9, down at x 90.7
        # (0.245 mm clear of C501.2's via), and on to C501.1 as before (was down x 94.0 to y 169.2)
        seg(P3, [(104.95, 164.6), (95.0, 164.6), (94.0, 165.6), (94.0, 166.4), (93.5, 166.9), (90.7, 166.9),
                 (90.7, 168.7), (90.2, 169.2), (87.05, 169.2), (87.05, 167.95)], W_PWR),
        seg(P3, [(87.625, 160.96), (86.5, 160.96), (86.05, 161.41), (86.05, 167.45), (86.55, 167.95),
                 (87.05, 167.95)], W_PWR),
        seg(P3, [(86.688, 157.6), HOP_3V3[0], (87.625, 160.96)], W_PWR),                 # R501.1, J501.1
        seg(P3, [HOP_3V3[1], (92.6, 159.213)], W_PWR),                                   # R901.1
        seg(P3, [HOP_3V3[0], HOP_3V3[1]], W_PWR, "B.Cu"),                                # DC-227
        seg(SD, [(91.975, 160.96), (91.6, 160.2), (89.6, 160.2), (88.513, 159.113), (88.513, 157.6)], W_SIG),
        # U901's left-hand fan-out, top to bottom (the router left one of them open in each of two trials):
        # PA11 to R902.1, PA12 up between R901 and R902, SWDIO and SWCLK to J501 below it, 0.2 mm
        # (0.17 mm to J501.4's end)
        seg("Net-(U901-PA11_[PA9])", [(97.138, 161.125), (96.2, 161.125), (94.6, 159.525), (94.6, 159.213)], 0.2),
        seg("Net-(U901-PA12_[PA10])", [(97.138, 161.775), (94.2, 161.775), (93.6, 161.175), (93.6, 158.3),
                                       (92.6, 157.387)], 0.2),
        seg(SD, [(97.138, 162.425), (96.2, 162.425), (95.975, 162.2), (94.0, 162.2), (93.225, 161.425),
                 (93.225, 160.96), (91.975, 160.96)], 0.2),
        # SWCLK 0.5 mm clear of the /NRST via (CN-086)
        seg("/SWCLK", [(97.138, 163.075), (96.3, 163.075), (95.925, 162.7), (93.6, 162.7), (93.2, 162.3),
                       (91.975, 162.23)], 0.2),
        # DC-227: the /NRST hop (FD-550), J501.10 up beside J501 to a via, under U901 on the back to a via
        # under its body, out to pin 6 (the router left J501.10 open in a trial)
        seg(NR, [(91.975, 166.04), (93.35, 166.04), (93.35, 164.7), HOP_NRST[0]], W_SIG),
        seg(NR, [HOP_NRST[0], (97.75, 160.3), HOP_NRST[1]], W_SIG, "B.Cu"),
        seg(NR, [HOP_NRST[1], (102.862, 160.475)], W_SIG),
    ]
    rows += [via(P3, p) for p in HOP_3V3]
    rows += [via(NR, p) for p in HOP_NRST]
    rows += [via(G, p) for p in [(93.0, 151.65), (94.6, 155.9), (88.5, 153.6), (96.95, 150.8), (108.0, 161.46),
                                 (107.9, 163.3), (89.8, 166.8), (88.6, 219.325), (100.6, 161.125), (97.4, 155.4),
                                 (89.8, 157.6), (89.8, 161.6)]]          # last two: stitching the +3V3 hop
    return rows


def stem_copper():
    """The +5V trunk (CN-102) and the stem's +5V branches; U401's ground island (CN-041, CN-042, DC-225)."""
    P5, G = "+5V", "GND"
    return [
        seg(P5, TRUNK, W_TRUNK),
        seg(P5, TRUNK_STUB, W_PWR),
        seg(P5, [(107.0, 184.0), (107.0, 191.16)], W_PWR),                                # TP201
        seg(P5, [(108.025, 168.05), (107.2, 167.1), (105.862, 167.1)], W_PWR),           # C401.1 to U401.2
        seg(P5, [(108.025, 168.05), (109.5, 168.05), (109.5, 164.2), (113.85, 164.2)], W_PWR),
        # U701 from the star: down the stem's edge from the front plane's outer strip at the stem's top
        # (star_chain(); BR-04-20: from C850's +5V via it crossed both data lines on the frame)
        seg(P5, [(U701_X, 155.9), (89.8, 155.9), (89.8, 155.15)], W_PWR),
        seg(P5, [(89.8, 155.15), (91.85, 155.15), (91.85, 154.45)], W_PWR),
        seg(G, [(105.95, 168.6), (106.6, 169.6), (110.975, 169.6), (110.975, 168.05)], W_PWR),
        seg(G, [(110.975, 168.05), (110.975, 165.6)], W_PWR),
        via(G, (108.45, 169.6)), via(G, (110.0, 169.6)),
    ]


# ---- The star's data chain as fixed copper (BR-04-20, DC-229, DC-230) ----
# Every hop is laid here, not by the router, on the LED path's own frame: s mm along the inset path (clockwise as
# seen from the front, from the neck corner; board_area.leds()), d mm in from the outline. Front LED p sits at
# s_p = (p - 0.5) steps, its back partner D(851-p) at s_p + 5 (DC-181). Each front hop leaves DOUT, drops to
# D_CROSS, passes the back partner over its solid GND pad, turns in between its two pad rows (D_MID) and out at
# S_TURN past it, and runs on at D_FRONT to the next DIN. Each back hop leaves DOUT, drops at S_BACK before its
# DOUT column to D_BACK and runs at D_BACK to the next DIN. So each window holds one right-angle crossing (the
# back hop's drop under the front hop's D_CROSS run), and nowhere else does a data line of one face lie over the
# other face's data line (DC-229, DC-230). At the five outer points (DC-189), in the window just past the point
# the tip capacitor's GND pad lies over the back hop's usual drop: there the back hop drops through its own LED's
# middle (TIP_DROP before the LED's centre) and the front hop turns in just past it (TIP_TURN); and round the
# point the back hop cuts across at TIP_CUT up the bisector, not round the rounding (round it a tip hop is
# 29.5 mm, over CN-049's 25 mm).
STAR_ZONE_CLEAR = 0.2      # DC-230: both star planes
W_DATA = 0.2
# D_TIP_OUT: out of a tip LED's DOUT the front hop runs under the tip capacitor's GND pad (its corner reaches
# d 2.2, C813's 1.73)
D_BACK, D_FRONT, D_CROSS, D_MID, D_TIP_OUT, D_EN = 0.85, 1.5, 2.4, 2.95, 1.4, 0.4
TIP_DROP, TIP_TURN = 0.3, 0.2
S_TURN, S_BACK = 1.75, 1.65
TH_JOG = (196.2, 199.73, 3.9)   # the front hop D812 to D813 steps in over TH201 (s from, s to, d)
TH_VIA_D = 3.1                  # TH201.2's GND via (CN-106)
U701_VIA = (13.0, 1.0)          # (s, d): U701's +5V via into the front plane's outer strip at the stem's top
U701_RUN_D = 0.9                # its track to the stem's left lane, under the D801 to D802 hop
U701_X = 86.2
EN_X = 85.45                    # /BUCK_EN's stem lane (en_copper)
D825_HOP_Y = 125.078            # D825 DOUT to its via, board-level under the trunk's y 123.6 run
D826_DROP_X = 103.71            # D826's back hop drops board-vertical, square to the D825 hop
CHAIN_END_VIA_D = 0.95
# the outer points (DC-189): the front +5V fill stops TIP_NOFILL mm up the bisector from the sharp vertex and the
# back GND fill TIP_NOFILL_B, so no lobe of either plane hangs beyond the tip LED on sub-2 mm passages (CN-104,
# CN-121); the strip of front fill left from there to the LED's outer pads covers the back hop's cut. The tip
# LED's GND via in the LED's centre between its four pads (vias are tented), since the wedge has no back fill to
# join; the tip capacitor's GND via between the LED's inner pads and the capacitor (LED frame), clear of the back
# partner's DOUT pad and of TH201's step at the top point
TIP_NOFILL, TIP_NOFILL_B, TIP_CUT = 8.1, 8.2, 8.45
TIP_CAP_VIA = (0.0, 1.25)


class StarPath:
    """The LED path (board_area.inset_star(), clockwise from the neck corner) in board mm."""

    def __init__(self):
        w = area.inset_star()
        self.order = [(w[(5 + k) % 10][0] + ORIGIN[0], w[(5 + k) % 10][1] + ORIGIN[1]) for k in range(11)]
        self.edge = math.dist(self.order[0], self.order[1])
        self.t, self.n = [], []
        for k in range(10):
            a, b = self.order[k], self.order[k + 1]
            tx, ty = (b[0] - a[0]) / self.edge, (b[1] - a[1]) / self.edge
            self.t.append((tx, ty))
            self.n.append((-ty, tx))          # toward the frame's inside

    def k_of(self, s):
        return min(max(int(s // self.edge), 0), 9)

    def P(self, s, d, k=None):
        k = self.k_of(s) if k is None else k
        (ax, ay), (tx, ty), (nx, ny) = self.order[k], self.t[k], self.n[k]
        u = s - k * self.edge
        return (ax + u * tx + (d - 3) * nx, ay + u * ty + (d - 3) * ny)

    def sd(self, p, k):
        (ax, ay), (tx, ty), (nx, ny) = self.order[k], self.t[k], self.n[k]
        return k * self.edge + (p[0] - ax) * tx + (p[1] - ay) * ty, 3 + (p[0] - ax) * nx + (p[1] - ay) * ny

    def tip(self, j):
        """(sharp vertex V, inward bisector b, across unit m toward edge B) of the outer point at corner j."""
        v = area.star_vertices()[(5 + j) % 10]
        V = (v[0] + ORIGIN[0], v[1] + ORIGIN[1])
        b = unit(V, self.order[j])
        m = (b[1], -b[0])
        nb = self.order[j + 1]
        if m[0] * (nb[0] - V[0]) + m[1] * (nb[1] - V[1]) < 0:
            m = (-m[0], -m[1])
        return V, b, m

    def cut(self, j, d, at):
        """Where the lines d mm in from the two edges at outer point j meet the cross line `at` mm up the
        bisector from the sharp vertex: [on the edge before, on the edge after]."""
        V, b, _ = self.tip(j)
        out = []
        for k in (j - 1, j):
            (ax, ay), (tx, ty), (nx, ny) = self.order[k], self.t[k], self.n[k]
            q0 = (ax + (d - 3) * nx - V[0], ay + (d - 3) * ny - V[1])
            u = (at - (q0[0] * b[0] + q0[1] * b[1])) / (tx * b[0] + ty * b[1])
            out.append((ax + u * tx + (d - 3) * nx, ay + u * ty + (d - 3) * ny))
        return out

    def corner(self, j, d, cut=None):
        """The line d mm in from the outline round corner j: the mitre point, or at an outer point closer in than
        its rounding (DC-189), an arc on the rounding's centre, or with `cut`, straight across the point there."""
        if j % 2 == 1 and cut is not None:
            return self.cut(j, d, cut)
        if j % 2 == 1 and d < area.TIP_RADIUS:
            V, b, _ = self.tip(j)
            c = area.TIP_RADIUS / math.sin(math.radians(18))
            cx, cy = V[0] + b[0] * c, V[1] + b[1] * c
            r = area.TIP_RADIUS - d
            a0 = math.atan2(-self.n[j - 1][1], -self.n[j - 1][0])
            a1 = math.atan2(-self.n[j][1], -self.n[j][0])
            da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
            return [(cx + r * math.cos(a0 + da * i / 12), cy + r * math.sin(a0 + da * i / 12)) for i in range(13)]
        w = area.inset_star(d)[(5 + j) % 10]
        return [(w[0] + ORIGIN[0], w[1] + ORIGIN[1])]

    def along(self, s1, s2, d, cut=None):
        """The line at d from s1 to s2 (either way), its corners on the way."""
        lo, hi = sorted((s1, s2))
        js = [j for j in range(1, 10) if lo < j * self.edge < hi]
        pts = [self.P(s1, d)]
        for j in (js if s2 > s1 else js[::-1]):
            c = self.corner(j, d, cut)
            pts += c if s2 > s1 else c[::-1]
        return pts + [self.P(s2, d)]


def _r(pts):
    return [(round(x, 4), round(y, 4)) for x, y in pts]


def star_chain(gb, leds):
    """The star's data chain, its GND vias and /BUCK_EN round the star, as fixed copper (board mm), and the
    tip wedges kept free of the front fill; returns (rows, no-fill polygons, crossings planned)."""
    sp = StarPath()
    step = 2 * sp.edge / 5
    sfront = dict(("D%d" % (800 + p), (p - 0.5) * step) for p in range(1, 26))
    tips = dict(("D%d" % (800 + p), 2 * ((p - 3) // 5) + 1) for p in (3, 8, 13, 18, 23))

    def pad(ref, num):
        for p in gb.fps[ref].Pads():
            if p.GetNumber() == num:
                q = p.GetPosition()
                return (pcblib.TO(q.x), pcblib.TO(q.y)), p.GetNetname()
        raise pcblib.PcbError("%s.%s: no such pad" % (ref, num))

    def s_of(xy, s_near):
        return sp.sd(xy, sp.k_of(s_near))[0]

    rows, nofill, crossings = [], [], []
    G = "GND"
    # front hops D801 to D824 (D825's is the neck hop below)
    for p in range(1, 25):
        a, b = "D%d" % (800 + p), "D%d" % (801 + p)
        sa, sb_ = sfront[a], sfront[b]
        sB = sa + area.BACK_SHIFT
        dout, net = pad(a, "4")
        din, _ = pad(b, "2")
        pts = [dout]
        if a in tips:
            sd_out = sp.sd(dout, tips[a])[0]
            pts += [sp.P(sd_out + 0.4, D_TIP_OUT, tips[a]), sp.P(sB + TIP_TURN, D_TIP_OUT),
                    sp.P(sB + TIP_TURN, D_MID)]
            crossings.append((net, "front", sB - TIP_DROP, D_TIP_OUT))
        else:
            pts += [sp.P(sa + S_TURN, 3.65), sp.P(sa + S_TURN, D_CROSS), sp.P(sB, D_CROSS), sp.P(sB, D_MID)]
            crossings.append((net, "front", sB - S_BACK, D_CROSS))
        pts += [sp.P(sB + S_TURN, D_MID), sp.P(sB + S_TURN, D_FRONT)]
        s_run = sB + S_TURN
        if a == "D812":
            j0, j1, jd = TH_JOG
            pts += [sp.P(j0, D_FRONT), sp.P(j0, jd), sp.P(j1, jd), sp.P(j1, D_FRONT)]
            s_run = j1
        if b in tips:
            k = tips[b] - 1
            si = sp.sd(din, k)[0]
            pts += [sp.P(si, D_FRONT, k), din]
        else:
            si = s_of(din, sb_)
            pts += sp.along(s_run, si, D_FRONT)[1:] + [din]
        rows.append(seg(net, _r(pts), W_DATA))
    # back hops D826 to D849 (D826 to D827 drops board-vertical under the neck hop)
    for p in range(2, 26):
        a, b = "D%d" % (851 - p), "D%d" % (852 - p)
        sB = sfront["D%d" % (800 + p)] + area.BACK_SHIFT
        sBp = sfront["D%d" % (799 + p)] + area.BACK_SHIFT
        dout, net = pad(a, "4")
        din, _ = pad(b, "2")
        si = s_of(din, sBp)
        if a == "D826":
            k = sp.k_of(sB)
            (ax, ay), (tx, ty), (nx, ny) = sp.order[k], sp.t[k], sp.n[k]
            u = (D826_DROP_X - ax - (D_BACK - 3) * nx) / tx
            s0 = k * sp.edge + u
            pts = [dout] + sp.along(s0, si, D_BACK) + [din]
            crossings.append((net, "back", s0, D_BACK))
        else:
            so = s_of(dout, sB)
            s0 = sB - TIP_DROP if "D%d" % (800 + p) in tips else so - (S_BACK - 0.975)
            pts = [dout, sp.P(s0, 3.65)] + sp.along(s0, si, D_BACK, TIP_CUT) + [din]
        rows.append(seg(net, _r(pts), W_DATA, "B.Cu"))
    # the neck: D825 DOUT on the front, under the trunk, to a via and up to D826 DIN on the back
    dout, net = pad("D825", "4")
    din, _ = pad("D826", "2")
    hv = (round(din[0] + 0.346, 4), D825_HOP_Y)
    rows += [seg(net, _r([dout, hv]), W_DATA), via(net, hv),
             seg(net, _r([hv, (hv[0], din[1] + 0.344), din]), W_DATA, "B.Cu")]
    crossings.append((net, "front", D826_DROP_X, None))
    # the chain's end: D850 DOUT on the back, under the D801 hop, to a via and down the stem's top to R801
    dout, net = pad("D850", "4")
    so = s_of(dout, sfront["D801"] + area.BACK_SHIFT)
    ev = sp.P(so - (S_BACK - 0.975), CHAIN_END_VIA_D)
    r801, _ = pad("R801", "1")
    rows += [seg(net, _r([dout, sp.P(so - (S_BACK - 0.975), 3.65), ev]), W_DATA, "B.Cu"), via(net, _r([ev])[0]),
             seg(net, _r([ev, (ev[0], 136.0), (r801[0], 136.0 + (ev[0] - r801[0])), r801]), W_DATA)]
    # U701's +5V (stem_copper takes it on from the lane's foot): a via into the front plane's outer strip below
    # the D801 hop, between the chain's end and D850's DIN (the router counts a plane piece joined by a pad or
    # a via, not by a track's end), then under the D801 to D802 hop to the stem's left lane
    k0 = 0
    (ax, ay), (tx, ty), (nx, ny) = sp.order[k0], sp.t[k0], sp.n[k0]
    s_x = (U701_X - ax - (U701_RUN_D - 3) * nx) / tx
    uv = _r([sp.P(*U701_VIA)])[0]
    rows += [via("+5V", uv), seg("+5V", _r([uv, sp.P(U701_VIA[0] + 1.3, U701_RUN_D), sp.P(s_x, U701_RUN_D),
                                            (U701_X, 155.9)]), W_PWR)]
    gb.u701_via = uv
    # /LED_DIN all on the front, from R702 up to D801 DIN, over the back GND (CN-109)
    src, _ = pad("R702", "2")
    din, _ = pad("D801", "2")
    rows.append(seg("/LED_DIN", _r([src, (din[0], src[1] - (din[0] - src[0])), din]), W_DATA))
    # GND vias (CN-106): each front LED's GND pad, each front capacitor's, TH201's
    for ref, _, _, _, back in leds:
        if back:
            continue
        g, _ = pad(ref, "1")
        if ref in tips:
            V, bb, m = sp.tip(tips[ref])
            q = gb.fps[ref].GetPosition()
            v = (pcblib.TO(q.x), pcblib.TO(q.y))
            for x, layer, tag in ((TIP_NOFILL, "F.Cu", "F"), (TIP_NOFILL_B, "B.Cu", "B")):
                nofill.append(("TIP_NOFILL_%s_%s" % (tag, ref), layer, _r([
                    (V[0] - 3 * bb[0], V[1] - 3 * bb[1]),
                    (V[0] + x * bb[0] + 5 * m[0], V[1] + x * bb[1] + 5 * m[1]),
                    (V[0] + x * bb[0] - 5 * m[0], V[1] + x * bb[1] - 5 * m[1])])))
        else:
            sg = s_of(g, sfront[ref])
            v = sp.P(sg, 1.70)
        v = _r([v])[0]
        rows += [seg(G, _r([g, v]), W_PWR), via(G, v)]
        cref = "C" + ref[1:]
        _, _, p2 = cap_geometry(ref)
        if ref in tips:
            lv = TIP_CAP_VIA
        else:
            lv = (-4.18, p2[1]) if cap_place(ref) == "behind" else (p2[0], p2[1] + 1.18)
        cg, _ = pad(cref, "2")
        cv = _r([gb._part_xy(ref, *lv)])[0]
        rows += [seg(G, _r([cg, cv]), W_PWR), via(G, cv)]
    t2, _ = pad("TH201", "2")
    s2 = s_of(t2, 197.0)
    tv = _r([sp.P(s2, TH_VIA_D)])[0]
    rows += [seg(G, _r([t2, tv]), W_PWR), via(G, tv)]
    # /BUCK_EN from TH201.1 out to D_EN, round the left half of the star to the stem's left lane (en_copper)
    t1, _ = pad("TH201", "1")
    s1 = s_of(t1, 199.0)
    k0 = 0
    (ax, ay), (tx, ty), (nx, ny) = sp.order[k0], sp.t[k0], sp.n[k0]
    s_j = (EN_X - ax - (D_EN - 3) * nx) / tx
    # into the stem's lane across, then down (straight from the edge into the lane it turned 126 degrees)
    en = sp.along(s1, s_j + 0.6, D_EN)
    rows.append(seg("/BUCK_EN", _r([t1] + en + [(EN_X, en[-1][1]), (EN_X, 137.4)]), W_DATA))
    crossings.append(("/BUCK_EN", "front", s1, D_BACK))
    gb.log("star chain: %d fixed rows, %d tip no-fill areas, %d crossings planned" % (
        len(rows), len(nofill), len(crossings)))
    for net, face, s, d in crossings:
        gb.log("star chain: crossing planned, %s (%s) at s %.2f%s" % (net, face, s,
                                                                        "" if d is None else ", d %.2f" % d))
    return rows, nofill, crossings


def pad_joins(gb, leds):
    """The front LEDs' VDD pads sit in the DC-214 no-fill areas, so a thermal join to the +5V plane is never
    made: no zone connection, or KiCad reports a starved thermal; the front capacitors' +5V pads joined solid
    (spokes were starved beside their own VDD tracks in trials; DC-204: the supply enters at the capacitor)."""
    for ref, _, _, _, back in leds:
        if not back:
            for p in gb.fps[ref].Pads():
                if p.GetNumber() == "3":
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_NONE)
            for p in gb.fps["C" + ref[1:]].Pads():
                if p.GetNumber() == "1":
                    p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)


def led_copper(gb, leds):
    """Each LED's VDD track to its capacitor's +5V pad (DC-204, the planned track of vdd_track() ended on the pad's
    anchor); on the back, the capacitor's +5V via of DC-210 (a), off the pad by a short link (CN-105, CN-152)."""
    rows = []
    for ref, _, _, _, back in leds:
        _, p1, _ = cap_geometry(ref)
        a, b = vdd_track(ref)
        rows.append({"net": "+5V", "layer": "B.Cu" if back else "F.Cu", "width": VDD_TRACK_W, "part": ref,
                     "points": [a, b, p1]})
        if back:
            if ref in CAP_BEHIND_AT:
                v = (p1[0] + CAP_TIP_VIA[0], p1[1] + CAP_TIP_VIA[1])
            else:
                v = (p1[0], p1[1] + 1.1) if cap_place(ref) == "behind" else (p1[0], p1[1] + 1.3)
            # the link leaves from 0.6 mm off the anchor, on the pad's far side from the VDD track: from the
            # anchor it touched the VDD track's end, a join round the capacitor for through_cap.py (CN-048)
            rows.append({"net": "+5V", "layer": "B.Cu", "width": VDD_TRACK_W, "part": ref,
                         "points": [(p1[0], p1[1] + 0.6), v]})
            rows.append({"net": "+5V", "via": v, "part": ref})
    return rows


def boxes_minus(outer, holes):
    """Rectangles covering outer less the hole rectangles, slab by slab (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = outer
    ys = sorted(set([y0, y1] + [v for h in holes for v in (h[1], h[3]) if y0 < v < y1]))
    out = []
    for a, b in zip(ys, ys[1:]):
        cuts = sorted((h[0], h[2]) for h in holes if h[1] <= a and h[3] >= b)
        x = x0
        for c0, c1 in cuts:
            if c0 > x:
                out.append((x, a, c0, b))
            x = max(x, c1)
        if x < x1:
            out.append((x, a, x1, b))
    return out


def planes(gb):
    """DC-201: the star's front +5V plane and the one back GND plane over star and stem (CN-040, CN-104), from
    the floor plan's channel outlines; the back capacitors' GND pads joined solid (CN-153)."""
    rows = dict((r.get("name", ""), r["points"]) for r in gb.floorplan["rows"])
    # DC-230: both planes at 0.2 mm zone clearance (KiCad's default of 0.5 mm was chosen by no row or decision);
    # GND_B is one zone over star and stem (CN-121), so the stem's back fill takes the same figure
    gb.zone("+5V", "F.Cu", rows["+5V plane, front"], name="P5V_F_STAR", islands="always", frame="board",
            clearance=STAR_ZONE_CLEAR)
    # the back LEDs' GND pads joined solid too: the front data line passes over each one's GND pad on its way
    # through the LED's middle (star_chain), and a thermal relief there would leave it over no plane
    solid = ["C%d.2" % n for n in range(826, 851)] + ["D%d.1" % n for n in range(826, 851)]
    # GND_B is drawn as the board's whole box (the floor plan's back outline is the board's own outline, and the
    # fill stops at Edge.Cuts and the slots' keep-outs anyway): a zone that covers the board lets the router drop
    # a via anywhere, without testing each grid cell against the zone (pcblib _plane_mask)
    bb = gb.board.GetBoardEdgesBoundingBox()
    x0, y0, x1, y1 = (pcblib.TO(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
    _ = rows["GND plane, back"]
    gb.zone("GND", "B.Cu", [(x0 - 1, y0 - 1), (x1 + 1, y0 - 1), (x1 + 1, y1 + 1), (x0 - 1, y1 + 1)], name="GND_B",
            islands="always", solid_pads=solid, frame="board", clearance=STAR_ZONE_CLEAR)


def keepouts(gb):
    """FD-554 (DC-225): rule areas the router reads. CN-151: no tracks on the stem's back but in the boxes DC-227
    allows; the router's own box (HOP_NRST) and the fixed crossings' boxes are left out."""
    boxes = boxes_minus(STEM_BOX, [ALLOWED_BACK[k] for k in sorted(ALLOWED_BACK)])
    for k, (x0, y0, x1, y1) in enumerate(boxes):
        gb.rule_area("STEM_BACK_KO_%d" % (k + 1), [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layers=("B.Cu",),
                     tracks=True, vias=False, pads=False, fills=False, footprints=False, frame="board",
                     drawing=None)
    # a strip along the box's top edge kept free of vias, so a via of a back data hop at the neck stays wholly
    # above y 138.0 (in a trial /LED_DIN's via reached 0.14 mm into the box)
    x0, y0, x1, _ = STEM_BOX
    gb.rule_area("STEM_TOP_NO_VIA", [(x0, y0 - 0.4), (x1, y0 - 0.4), (x1, y0 + 0.1), (x0, y0 + 0.1)],
                 layers=("F.Cu", "B.Cu"), tracks=False, vias=True, pads=False, fills=False, footprints=False,
                 frame="board", drawing=None)
    gb.log("CN-151: %d back keep-out boxes; allowed boxes %s" % (len(boxes), ", ".join(
        "%s %s" % (k, ALLOWED_BACK[k]) for k in sorted(ALLOWED_BACK))))
    return boxes


def front_ground(gb):
    """DC-225 (FD-553): the stem's front GND fill, drawn before routing as fixed copper, so the stem's GND pads
    join it on top (the router drops no stub from them; the pads a via row names have their own vias in the
    fixed copper); clear of the input loop and the SW node (a hole over C201, C202, C205, C203 and L201.1) and
    of U401's single ground point (CN-041: a hole round U401, C401 and C402); U201's exposed pad joined solid
    (CN-032)."""
    outline = STEM_GND_OUTLINE
    hot = [(96.4, 168.9), (104.7, 168.9), (104.7, 184.2), (96.4, 184.2)]
    u401 = [(104.8, 164.2), (112.1, 164.2), (112.1, 170.3), (104.8, 170.3)]
    # BR-04-32: the strip between pin 2's +VIN column and C214.2, left of the hot hole, where this fill left a
    # 0.1 mm sliver beside GND_BUCK (build 1)
    c214 = [(95.75, 169.95), (96.39, 169.95), (96.39, 172.25), (95.75, 172.25)]
    # solid: the exposed pad (CN-032) and the pads whose spokes were starved in a trial (fine-pitch neighbours)
    solid = ("U201.9", "J501.3", "J501.5", "J501.9", "R902.2", "SW601.3", "U901.5", "C601.2")
    # BR-04-21: the GND pads in the buck's GND zones, joined solid there, are solid to this fill too (a thermal
    # relief of this fill round a pad the buck zone already covers starves: KiCad's DRC, starved_thermal)
    solid += ("U201.7", "C201.2", "C214.2", "C202.2", "C203.2", "C204.2", "C206.2", "C210.2", "C211.2", "C212.2",
              "C213.2",
              "R201.2", "R203.2")
    z = gb.zone("GND", "F.Cu", outline, name="GND_F_STEM", islands="always", solid_pads=solid, holes=(hot, u401, c214),
                priority=1, frame="board")
    # BR-04-21 (DC-232): the hole round the hot loop borders the buck zones, so its corners are cut as theirs
    corners(z, 0.2)
    buck_zones(gb)
    input_zones(gb)


def stitch_crossings(gb, fixed_ids):
    """DC-227: GND vias beside each back crossing the router laid (non-GND B.Cu track on the stem): for each such
    track, a via 1.2 mm to either side of its middle where it clears every other net by the via rules."""
    b = gb.board
    gnd = b.FindNet("GND")
    clear = pcblib.MM(0.2)
    rv = pcblib.MM(0.405)
    added = []
    items = list(b.GetTracks()) + [p for fp in b.GetFootprints() for p in fp.Pads()]
    for t in list(b.GetTracks()):
        if t.Type() != pcbnew.PCB_TRACE_T or t.GetLayer() != pcbnew.B_Cu or t.GetNetname() == "GND" \
                or t.m_Uuid.AsString() in fixed_ids:
            continue
        s, e = t.GetStart(), t.GetEnd()
        mx, my = pcblib.TO((s.x + e.x) // 2), pcblib.TO((s.y + e.y) // 2)
        if not (STEM_BOX[0] < mx < STEM_BOX[2] and STEM_BOX[1] < my < STEM_BOX[3]):
            continue
        dx, dy = pcblib.TO(e.x - s.x), pcblib.TO(e.y - s.y)
        n = math.hypot(dx, dy) or 1.0
        for side in (1, -1):
            px, py = mx - side * dy / n * 1.2, my + side * dx / n * 1.2
            if any(y0 <= py <= y1 for y0, y1 in NO_VIA_BANDS):
                continue
            c = pcbnew.SHAPE_CIRCLE(pcbnew.VECTOR2I(pcblib.MM(px), pcblib.MM(py)), rv)
            hit = False
            for it in items + added:
                if it.GetNetname() == "GND":
                    continue
                for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if it.IsOnLayer(layer) and it.GetEffectiveShape(layer).Collide(c, clear):
                        hit = True
                        break
                if hit:
                    break
            if hit or not b.GetBoardEdgesBoundingBox().Contains(pcbnew.VECTOR2I(pcblib.MM(px), pcblib.MM(py))):
                continue
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(pcblib.MM(round(px, 3)), pcblib.MM(round(py, 3))))
            v.SetWidth(pcblib.MM(0.81))
            v.SetDrill(pcblib.MM(0.3))
            v.SetNet(gnd)
            b.Add(v)
            added.append(v)
    gb.log("DC-227: %d GND stitching vias beside the router's back crossings" % len(added))
    return added


def stitch_front(gb):
    """The stem's front GND fill is cut into pieces by the routed tracks: each piece with no GND via or plated
    hole gets one, where a via disc fits inside the piece (so it keeps the fill's clearance to every other net on
    F.Cu) and clears every other net's copper on B.Cu, outside the grip bands (CN-116). Pieces left without one
    are logged."""
    b = gb.board
    gnd = b.FindNet("GND")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    rv, clear = 0.405, 0.2
    joins = [t.GetPosition() for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == "GND"]
    joins += [p.GetPosition() for fp in b.GetFootprints() for p in fp.Pads()
              if p.GetNetname() == "GND" and p.GetDrillSize().x > 0]
    back = [t for t in b.GetTracks() if t.GetNetname() != "GND" and t.IsOnLayer(pcbnew.B_Cu)]
    back += [p for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetname() != "GND" and p.IsOnLayer(pcbnew.B_Cu)]
    added, left = [], []
    for z in b.Zones():
        if z.GetZoneName() != "GND_F_STEM":
            continue
        fill = z.GetFilledPolysList(pcbnew.F_Cu)
        for k in range(fill.OutlineCount()):
            piece = pcbnew.SHAPE_POLY_SET()
            piece.AddOutline(fill.Outline(k))
            for h in range(fill.HoleCount(k)):
                piece.AddHole(fill.Hole(k, h))
            if any(piece.Contains(p) for p in joins + [v.GetPosition() for v in added]):
                continue
            bb = fill.Outline(k).BBox()
            x0, y0, x1, y1 = (pcblib.TO(v) for v in (bb.GetLeft(), bb.GetTop(), bb.GetRight(), bb.GetBottom()))
            done = False
            y = y0 + rv
            while y <= y1 - rv and not done:
                x = x0 + rv
                while x <= x1 - rv and not done:
                    if any(a <= y <= c for a, c in NO_VIA_BANDS):
                        x += 0.1
                        continue
                    ring = [(x + (rv + 0.02) * math.cos(a * math.pi / 8), y + (rv + 0.02) * math.sin(a * math.pi / 8))
                            for a in range(16)] + [(x, y)]
                    if all(piece.Contains(pcbnew.VECTOR2I(pcblib.MM(px), pcblib.MM(py))) for px, py in ring):
                        c = pcbnew.SHAPE_CIRCLE(pcbnew.VECTOR2I(pcblib.MM(x), pcblib.MM(y)), pcblib.MM(rv))
                        if not any(it.GetEffectiveShape(pcbnew.B_Cu).Collide(c, pcblib.MM(clear)) for it in back):
                            v = pcbnew.PCB_VIA(b)
                            v.SetPosition(pcbnew.VECTOR2I(pcblib.MM(round(x, 2)), pcblib.MM(round(y, 2))))
                            v.SetWidth(pcblib.MM(0.81))
                            v.SetDrill(pcblib.MM(0.3))
                            v.SetNet(gnd)
                            b.Add(v)
                            added.append(v)
                            done = True
                    x += 0.1
                y += 0.1
            if not done:
                left.append("%.1f %.1f %.1f %.1f (%.1f mm2)" % (x0, y0, x1, y1, fill.Outline(k).Area() / 1e12))
    gb.log("front GND fill: %d stitching vias in pieces that had none%s" % (
        len(added), "; pieces with no room for one: " + ", ".join(left) if left else ""))
    for v in added:
        p = v.GetPosition()
        gb.log("front stitch: via GND at %.2f %.2f" % (pcblib.TO(p.x), pcblib.TO(p.y)))
    return added


def tidy(gb, fixed_ids):
    """Router pieces that lie wholly along another piece of the same net and layer (no wider than it), and
    pieces of no length, are taken out: board_check artefacts lists them as duplicate tracks."""
    b = gb.board
    tracks = [t for t in b.GetTracks() if t.Type() == pcbnew.PCB_TRACE_T]

    def on(p, t):
        s, e = t.GetStart(), t.GetEnd()
        dx, dy = e.x - s.x, e.y - s.y
        n = dx * dx + dy * dy
        k = 0.0 if n == 0 else max(0.0, min(1.0, ((p.x - s.x) * dx + (p.y - s.y) * dy) / float(n)))
        return math.hypot(p.x - (s.x + k * dx), p.y - (s.y + k * dy)) <= 1000      # 1 um

    gone = set()
    for u in tracks:
        if u.m_Uuid.AsString() in fixed_ids:
            continue
        if u.GetStart() == u.GetEnd():
            gone.add(id(u))
            continue
        for t in tracks:
            if t is u or id(t) in gone or t.GetNetCode() != u.GetNetCode() or t.GetLayer() != u.GetLayer():
                continue
            if t.GetWidth() >= u.GetWidth() and on(u.GetStart(), t) and on(u.GetEnd(), t):
                gone.add(id(u))
                break
    for u in tracks:
        if id(u) in gone:
            b.Remove(u)
    gb.log("tidy: %d router pieces lying along others or of no length taken out" % len(gone))


def report_back(gb):
    """Every non-GND copper item on the stem's back, for the report and CN-151's boxes."""
    for t in gb.board.GetTracks():
        if t.GetNetname() == "GND" or not t.IsOnLayer(pcbnew.B_Cu):
            continue
        p = t.GetPosition() if t.Type() == pcbnew.PCB_VIA_T else t.GetStart()
        x, y = pcblib.TO(p.x), pcblib.TO(p.y)
        if STEM_BOX[0] <= x <= STEM_BOX[2] and STEM_BOX[1] <= y <= STEM_BOX[3]:
            if t.Type() == pcbnew.PCB_VIA_T:
                gb.log("back: via %s at %.3f %.3f" % (t.GetNetname(), x, y))
            else:
                e = t.GetEnd()
                gb.log("back: track %s %.3f %.3f to %.3f %.3f, %.2f mm" % (
                    t.GetNetname(), x, y, pcblib.TO(e.x), pcblib.TO(e.y), pcblib.TO(t.GetLength())))


# ---- Silkscreen (BR-04-19, ST10) ----
# The plan as the user left it: no reference designator on either silk layer, each kept once on its part's fab layer
# for the assembly drawing (DC-258); the only labels are at the power plug J101 and the programming header J501
# (DC-259, DC-260); the board name and the licence block on the back (DC-254, DC-255); every text in Arial Bold
# (DC-256, DC-257). Heights are the least at which KiCad's DRC finds no Arial Bold glyph thinner than the maker's
# 0.15 mm (text_thickness, design/fab-capabilities.csv silk_text_thickness), read glyph by glyph (BR-04-19): capitals,
# digits and signs pass at 1.2 mm ('1' and 'R' fail at 1.0, '6' at 1.3), lower case only at 1.7 mm (n and h fail at
# 1.6). Every text reads from the bottom of the stem (angle 0); the back is mirrored. Positions come from the placed
# parts and the outline, so a moved part takes its label with it.
SILK_FONT = "Arial"
SILK_H, SILK_T = 1.2, 0.17      # mm: the front labels (capitals and digits); the stroke field is unused by an outline font
NAME_H = BACK_H = 1.7           # mm, the board name and the licence lines on the back (lower case)
SILK_W = 0.2                    # mm, the polarity symbol's lines, above the maker's 0.15 mm (fab-capabilities)
# the least line width of a footprint's own silk drawings (outlines, pin-1 and polarity marks: KiCad's library draws
# them 0.12 mm): the maker's "Minimum Line Width >=0.15mm" (design/fab-capabilities.csv silk_text_thickness); every
# footprint silk line, arc, circle and polygon thinner than this is drawn at it, on both faces (FD-708, DC-283)
SILK_LINE_MIN = 0.15
# the exception: U201's filled pin-1 triangle is drawn as fill only, with no stroke, since at 0.15 mm its ink came
# 0.125 mm from C205's outline, under the 0.15 mm silk clearance (FD-712, DC-284)
SILK_FILL_ONLY = ("U201",)
SILK_GAP = 0.6                  # mm between a label's ink and the part it names
LINE_PITCH = 1.9                # mm between the centres of two 1.2 mm lines
SILK_EDGE = 0.8                 # mm kept between a back line's ink and the stem's long edges (a wider line wraps)
# DC-260: the adaptor range the board is shown to run over, rounded inward to whole volts (report BR-04-19 section 10):
# low 10 V: below 9.75 V the heat guard's coolest trip falls under the 55 C running ceiling of DC-145 (buck_en.py's
# trip band; the fuse-hold bound alone gives 8.9 V); high 12 V: at +VIN 12.82 V the open SW601 sees 9.6 V at a 0 C
# board, its 12 V DC rating (DS-1002) at the 80 % rule of DC-057 (buck_en.py's v_en)
INPUT_RANGE = (10, 12)
BACK_LINES = ("CERN-OHL-P-2.0 License", "Copyright (c) 2026 Teklabs Digital")      # DC-254, DC-255


def _bbox_mm(items):
    bs = [i.GetBoundingBox() for i in items]
    return (min(pcblib.TO(b.GetLeft()) for b in bs), min(pcblib.TO(b.GetTop()) for b in bs),
            max(pcblib.TO(b.GetRight()) for b in bs), max(pcblib.TO(b.GetBottom()) for b in bs))


def _court(fp):
    c = fp.GetCourtyard(pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd).BBox()
    return (pcblib.TO(c.GetLeft()), pcblib.TO(c.GetTop()), pcblib.TO(c.GetRight()), pcblib.TO(c.GetBottom()))


def _text(gb, s, x, y, side="F", h=SILK_H, justify="centre"):
    return gb.silk_text(s, x, y, side=side, height=h, thickness=SILK_T, font=SILK_FONT, bold=True, justify=justify,
                        angle=0, frame="board")


def _ink(t):
    sp = pcbnew.SHAPE_POLY_SET()
    t.TransformShapeToPolygon(sp, t.GetLayer(), 0, pcbnew.FromMM(0.002), pcbnew.ERROR_INSIDE)
    b = sp.BBox()
    return (pcblib.TO(b.GetLeft()), pcblib.TO(b.GetTop()), pcblib.TO(b.GetRight()), pcblib.TO(b.GetBottom()))


def _centre_ink(t, x, y):
    """Move t so its ink box is centred on (x, y) board mm (an outline font's ink sits off its anchor)."""
    b = _ink(t)
    p = t.GetPosition()
    t.SetPosition(pcbnew.VECTOR2I(p.x + pcbnew.FromMM(x - (b[0] + b[2]) / 2), p.y + pcbnew.FromMM(y - (b[1] + b[3]) / 2)))


def _silk_line(gb, a, b):
    s = pcbnew.PCB_SHAPE(gb.board)
    s.SetShape(pcbnew.SHAPE_T_SEGMENT)
    s.SetLayer(pcbnew.F_SilkS)
    s.SetWidth(pcbnew.FromMM(SILK_W))
    s.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(a[0]), pcbnew.FromMM(a[1])))
    s.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(b[0]), pcbnew.FromMM(b[1])))
    gb.board.Add(s)


def polarity_symbol(gb, cx, cy):
    """IEC 60417-5926, centre positive, centred on (cx, cy) board mm: the outer C (open to the right) joined on the
    left to '-', the centre dot joined through the C's mouth to '+'; signs in Arial Bold, lines SILK_W wide."""
    r, dot, run, gap = 0.85, 0.3, 0.9, 0.2
    arc = pcbnew.PCB_SHAPE(gb.board)
    arc.SetShape(pcbnew.SHAPE_T_ARC)
    arc.SetLayer(pcbnew.F_SilkS)
    arc.SetWidth(pcbnew.FromMM(SILK_W))
    a0, a1 = math.radians(40), math.radians(320)        # from the upper lip round the left to the lower lip
    p = lambda a: pcbnew.VECTOR2I(pcbnew.FromMM(cx + r * math.cos(a)), pcbnew.FromMM(cy - r * math.sin(a)))
    arc.SetArcGeometry(p(a0), p(math.radians(180)), p(a1))
    gb.board.Add(arc)
    d = pcbnew.PCB_SHAPE(gb.board)
    d.SetShape(pcbnew.SHAPE_T_CIRCLE)
    d.SetLayer(pcbnew.F_SilkS)
    d.SetFilled(True)
    d.SetWidth(pcbnew.FromMM(SILK_W))
    d.SetCenter(pcbnew.VECTOR2I(pcbnew.FromMM(cx), pcbnew.FromMM(cy)))
    d.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(cx + dot - SILK_W / 2), pcbnew.FromMM(cy)))
    gb.board.Add(d)
    _silk_line(gb, (cx + dot, cy), (cx + r + run, cy))               # dot to '+'
    _silk_line(gb, (cx - r, cy), (cx - r - run, cy))                 # C to '-'
    plus = _text(gb, "+", 0, 0)
    pb = _ink(plus)
    _centre_ink(plus, cx + r + run + SILK_W / 2 + gap + (pb[2] - pb[0]) / 2, cy)
    minus = _text(gb, "-", 0, 0)
    mb = _ink(minus)
    _centre_ink(minus, cx - r - run - SILK_W / 2 - gap - (mb[2] - mb[0]) / 2, cy)
    return _bbox_mm([arc, d, plus, minus])


def silkscreen(gb, g):
    """Designators to the fab layer once, the J101 and J501 labels on the front, the name and licence on the back."""
    fab_only = widened = 0
    for fp in gb.board.GetFootprints():
        fab = pcbnew.B_Fab if fp.IsFlipped() else pcbnew.F_Fab
        fp.Value().SetVisible(False)
        own = [t for t in fp.GraphicalItems() if t.Type() == pcbnew.PCB_TEXT_T and t.GetText() == "${REFERENCE}"
               and t.GetLayer() == fab and t.IsVisible()]
        ref = fp.Reference()
        ref.SetLayer(fab)
        ref.SetVisible(not own)         # the footprint's own centred fab text names the part when it has one
        fab_only += 1
        for t in fp.GraphicalItems():   # no footprint text on silk (DC-258)
            if t.Type() == pcbnew.PCB_TEXT_T and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                t.SetVisible(False)
            elif t.Type() == pcbnew.PCB_SHAPE_T and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) \
                    and fp.GetReference() in SILK_FILL_ONLY and t.GetShape() == pcbnew.SHAPE_T_POLY \
                    and t.IsSolidFill():
                t.SetWidth(0)                                   # fill only (FD-712, DC-284)
                gb.log("silk: %s's filled silk polygon drawn with no stroke (FD-712, DC-284)" % fp.GetReference())
            elif t.Type() == pcbnew.PCB_SHAPE_T and t.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS) \
                    and t.GetWidth() < pcbnew.FromMM(SILK_LINE_MIN):
                t.SetWidth(pcbnew.FromMM(SILK_LINE_MIN))     # FD-708, DC-283
                widened += 1
    gb.log("silk: %d footprint silk drawings widened to %.2f mm (FD-708, DC-283)" % (widened, SILK_LINE_MIN))
    gb.label_refs_kept.update(gb.fps)

    # J101: the range and the polarity symbol over the jack, centred on its body; the words beside the jack mouth,
    # under the strain slot, left-aligned at the jack's courtyard
    j = gb.fps["J101"]
    jc = _court(j)
    body = _bbox_mm([s for s in j.GraphicalItems() if s.GetLayer() == pcbnew.F_Fab and s.Type() == pcbnew.PCB_SHAPE_T])
    jx = (body[0] + body[2]) / 2
    fb_left = min(pcblib.TO(p.GetBoundingBox().GetLeft()) for p in gb.fps["FB101"].Pads())
    sym_y = jc[1] - SILK_GAP - 1.0                      # the symbol's centre: its C is 1.7 mm tall
    rng = _text(gb, "%d-%dV DC" % INPUT_RANGE, 0, 0)
    rb = _ink(rng)
    x_mid = min(jx, fb_left - 0.15 - SILK_GAP / 2 - (rb[2] - rb[0]) / 2)
    _centre_ink(rng, x_mid, sym_y - 1.0 - LINE_PITCH / 2 - 0.2)
    sb = polarity_symbol(gb, x_mid, sym_y)
    gb.log("silk J101: '%d-%dV DC' centred at %.2f, polarity symbol %.2f %.2f to %.2f %.2f"
           % (INPUT_RANGE + (x_mid,) + sb))
    strain = [c for c, L, w, name in g["slots"] if name == "STRAIN"][0]
    s_len = [L for c, L, w, name in g["slots"] if name == "STRAIN"][0]
    y0 = strain[1] + ORIGIN[1] + s_len / 2               # the strain slot's lower end, board mm
    y1 = g["bottom_y"] + ORIGIN[1]                       # the board's bottom edge
    for k, s in enumerate(("CENTRE +", "SLEEVE -")):
        t = _text(gb, s, 0, 0, justify="left")
        b = _ink(t)
        _centre_ink(t, jc[2] + SILK_GAP + (b[2] - b[0]) / 2, (y0 + y1) / 2 + (k - 0.5) * LINE_PITCH)
    # J501 pin 1: '1' level with pad 1, outboard of it
    p1 = [p for p in gb.fps["J501"].Pads() if p.GetNumber() == "1"][0]
    pb = p1.GetBoundingBox()
    one = _text(gb, "1", 0, 0)
    ob = _ink(one)
    _centre_ink(one, pcblib.TO(pb.GetLeft()) - 0.15 - 0.2 - (ob[2] - ob[0]) / 2, pcblib.TO(pb.GetCenter().y))

    # the back block, centred on the stem between the lower grip slots and the jack's pads, mirrored
    grip = [c[1] + ORIGIN[1] + L / 2 for c, L, w, name in g["slots"] if name.startswith("GRIP_L")]
    jack_top = min(pcblib.TO(p.GetBoundingBox().GetTop()) for p in j.Pads())
    mid = (max(grip) + jack_top) / 2
    room = area.STEM_WIDTH - 2 * SILK_EDGE
    lines = []
    for s, h in [("%s rev %s" % (TITLE, REVISION), NAME_H)] + [(s, BACK_H) for s in BACK_LINES]:
        words, cur = s.split(" "), ""
        for w in words:     # wrap at a space when a line is wider than the stem allows
            trial = (cur + " " + w).strip()
            t = _text(gb, trial, 0, 0, side="B", h=h)
            wide = _ink(t)[2] - _ink(t)[0] > room
            gb.board.Remove(t)
            if wide and cur:
                lines.append((cur, h))
                cur = w
            else:
                cur = trial
        lines.append((cur, h))
    pitch = 0.5
    made = []
    for s, h in lines:
        t = _text(gb, s, 0, 0, side="B", h=h)
        made.append((t, _ink(t)))
    # equal gaps between the lines' ink, from the top of capitals to the foot of descenders
    total = sum(b[3] - b[1] for _, b in made) + pitch * (len(made) - 1)
    y = mid - total / 2
    for t, b in made:
        _centre_ink(t, ORIGIN[0], y + (b[3] - b[1]) / 2)
        y += (b[3] - b[1]) + pitch
    gb.log("silk back: %s" % " | ".join(s for s, _ in lines))
    gb.log("silk: %d designators on the fab layer only (DC-258); back block centred at %.2f %.2f"
           % (fab_only, ORIGIN[0], mid))


def main():
    if len(sys.argv) < 3:
        print("usage: gen_pcb.py <netlist> <board> [--waive DC-nnn]")
        return 2
    netlist, board = sys.argv[1], sys.argv[2]
    length = stem_length()
    g = area.geometry(length)
    gb = pcblib.GenBoard(board, netlist, seed=1, origin=ORIGIN, title=TITLE, revision=REVISION, date=DATE,
                         model_standins=MODEL_STANDINS)
    gb.log("stem length %.0f mm (design/calcs/board_area.py); junction y %.2f, bottom y %.2f (star frame)"
           % (length, g["junction_y"], g["bottom_y"]))

    # outline and slots
    ol = Outline(gb)
    pts = ol.closed(g["corners"])
    hole = ol.closed(g["hole"])          # the star's cutout (DC-188), every corner rounded (DC-189)
    slot_area = sum(ol.slot(c, L, w) for c, L, w, _ in g["slots"])
    gb.log("cutout: frame %.1f mm, cutout area %.2f mm2" % (area.FRAME_WIDTH, shoelace(hole)))
    check_outline(gb, shoelace(pts) - shoelace(hole) - slot_area, len(g["slots"]) + 1)
    for c, L, w, name in g["slots"]:
        gb.log("slot %s: centre %.2f %.2f, %.1f x %.1f mm (board %.3f %.3f)"
               % (name, c[0], c[1], L, w, c[0] + ORIGIN[0], c[1] + ORIGIN[1]))

    # named rule areas: copper keep-outs round the slots; the others only name an area for the rules and checks
    # (KiCad 10 names the drawing layer User.Drawings; pcblib's default "Dwgs.User" is no layer there)
    for name, poly in sorted(g["areas"].items()):
        if name.startswith("SLOT_KO_"):
            gb.rule_area(name, poly, tracks=True, vias=True, pads=True, fills=True, footprints=False,
                         drawing=DRAWING)
        elif name == "STAR_CUTOUT":         # the hollow star's cutout (DC-188): nothing may be put in it
            gb.rule_area(name, poly, tracks=True, vias=True, pads=True, fills=True, footprints=True,
                         drawing=DRAWING)
        elif name.startswith("CERAMIC_KO_") or name in NAMED:
            # the grip bands keep vias out (CN-116): the router reads a rule area, not the rule file's
            # intersectsArea rule (FD-554, DC-225)
            gb.rule_area(name, poly, tracks=False, vias=name.startswith("GRIP_BAND_"), pads=False, fills=False,
                         footprints=False,
                         drawing=None if name in ("STAR", "STEM") else DRAWING)
        else:
            raise pcblib.PcbError("area %s: no rule for it in gen_pcb.py" % name)

    # J101: body front on the bottom edge, mouth down (footprint mouth at -x, so 90 degrees)
    jx, _ = g["jack"]
    # place_by_edge reads the edge as the outline's box less 0.05 mm (a 0.1 mm line); the line here is wider, so
    # the half-width difference is added back and the body front lands on the line's centre, the cut edge
    fp = gb.place_by_edge("J101", "bottom", (EDGE_WIDTH - 0.1) / 2, jx, rot=90)
    for p in sorted(fp.Pads(), key=lambda q: q.GetNumber()):
        q = p.GetPosition()
        gb.log("J101 pad %s at %.3f %.3f (star frame %.3f %.3f)" % (p.GetNumber() or "(hole)", pcblib.TO(q.x),
               pcblib.TO(q.y), pcblib.TO(q.x) - ORIGIN[0], pcblib.TO(q.y) - ORIGIN[1]))

    place_leds(gb, g["leds"])

    # placement (BR-04-14): the stem from the table, the LEDs' capacitors, TH201, and the DC-214 no-fill areas
    place_stem(gb)
    place_led_caps(gb, g["leds"])
    place_th201(gb)
    vdd_keepouts(gb, g["leds"])

    # the floor plan (BR-04-10): design/floorplan.csv, written by design/calcs/board_area.py --write-floorplan, drawn
    # on User.1 "Zones" and User.2 "Channels" for the engineer's review; never plotted to the maker
    if tuple(area.ORIGIN) != tuple(ORIGIN):
        gb.problems.append("design/calcs/board_area.py ORIGIN %r differs from this script's %r: the floor plan's "
                           "board coordinates would be wrong" % (area.ORIGIN, ORIGIN))
    gb.review_layers()

    # routing (BR-04-18): fixed copper, planes and the router's keep-outs, the router, then the stitching of the
    # router's back crossings and the stem's front GND fill
    chain, nofill, _ = star_chain(gb, g["leds"])
    fixed = gb.fixed_copper(buck_copper() + stem_copper() + en_copper() + mcu_copper() + chain, frame="board")
    fixed += gb.fixed_copper(led_copper(gb, g["leds"]))
    ep_open_back(gb, fixed)
    for name, layer, pts in nofill:
        gb.rule_area(name, pts, layers=(layer,), tracks=False, vias=False, pads=False, fills=True,
                     footprints=False, frame="board", drawing=None)
    pad_joins(gb, g["leds"])
    planes(gb)
    front_ground(gb)
    keepouts(gb)
    # no second look: in a trial it moved nine star data lines from back hops to the front and cut the
    # star's +5V plane into seven pieces
    res = gb.route(budget=ROUTE_BUDGET, refine=False)
    gb.log("router: %s" % ", ".join("%s %s" % (k, res[k]) for k in sorted(res) if k not in ("failed", "notes")))
    fixed_ids = set(t.m_Uuid.AsString() for t in fixed)
    fixed_not_nrst = set(t.m_Uuid.AsString() for t in fixed if t.GetNetname() != "/NRST")
    # U701's +5V via told the router its piece reaches the front plane (the router counts a pad or a via in the
    # zone, not a track's end); joined on F only, KiCad's DRC would call it dangling, so it is taken out now and
    # the track's end joins the fill
    for who, net, (ux, uy) in (("U701's +5V", "+5V", gb.u701_via), ("F101.2's /VIN_FUSED", "/VIN_FUSED",
                                                                       VINF_MARKER)):
        for t in list(gb.board.GetTracks()):
            q = t.GetPosition()
            if t.Type() == pcbnew.PCB_VIA_T and t.GetNetname() == net and \
                    abs(pcblib.TO(q.x) - ux) < 0.001 and abs(pcblib.TO(q.y) - uy) < 0.001:
                gb.board.Remove(t)
                gb.log("%s: the router's marker via at %.3f %.3f taken out" % (who, ux, uy))
    # the fixed /NRST hop is stitched the same way as the router's crossings (its far end lies under U901)
    stitch_crossings(gb, fixed_not_nrst)
    tidy(gb, fixed_ids)
    stitch_front(gb)
    report_back(gb)

    # silkscreen (BR-04-19): pcblib's label placer is not used (FD-509); silkscreen() sets every text itself
    silkscreen(gb, g)
    rc = gb.finish(drc_check=True, labels=False)
    # pcblib writes the stack-up with the finish "HAL lead-free"; this board is ENIG (DC-178), so the stack-up of
    # design/stackup.csv is written again with its finish (the mask rows are not in the table: the maker gives no
    # mask figures for two layers, so KiCad's 0.01 mm and 3.3 stay; no controlled line uses them)
    layers, mask, _ = pcblib.stackup_from_table(gb.design)
    pcblib.patch_stackup(gb.path, layers, finish=FINISH, mask=mask or (0.01, 3.3))
    gb.log("stack-up written with the finish %s (DC-178)" % FINISH)
    return rc


if __name__ == "__main__":
    sys.exit(main())
