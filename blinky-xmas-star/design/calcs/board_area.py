"""Area budget of the tree-topper: the star with its LEDs on both faces, and the stem below it that carries
every other part on its front. Finds the stem length: the smallest in 5 mm steps at which the parts'
courtyards leave at least 40 percent of the stem's free area for routing. Serves: QC-05, QC-06, FR-01;
DC-174, DC-181. Rows: none (no datasheet instruction; the courtyards are the F.CrtYd of each footprint).

Written here (BR-02-20); BR-03-08 (FD-255) and BR-03-14 (FD-372) changed the parts counted and the star size;
BR-04-06 brought it to the tree-topper of DC-174: the star is fixed at 125 mm (DC-174), so the sweep is now
over the stem's length. Every part in the exported netlist with a footprint is counted, reserved and
not-fitted positions too, with the courtyard read from its footprint file (the project library first, then
KiCad's own), so a part added to the schematic is counted without an edit here.

This file is also the one place the outline's figures live: scripts/gen_pcb.py imports it (geometry()),
so the board and this budget cannot drift apart. Standard library and the project's hwskills/hwcommon.py
(read only).

Frame (the board's, stated at ST8): origin at the star's centre, x to the right, y downwards, seen from the
front (the stem's part side). The star points up; the stem hangs below it.

BR-04-07 made the star hollow (DC-188, DC-189): a star-shaped cutout, the outline's star offset inward by
FRAME_WIDTH, leaves a frame of even width; its width comes from frame_stack(), the stack of copper and parts
one face needs across the frame, with a 10 mm floor; the outer tips are rounded at TIP_RADIUS.

Prints the parts by place, the frame's stack and width, the sweep of stem lengths and the length chosen, and
exits 1 when no length up to MAX_STEM meets the allowance or the frame is not the narrowest whole millimetre
that holds its stack (checks that can fail), 2 when the netlist or a footprint cannot be read.
Run: python3 design/calcs/board_area.py
"""
import csv
import math
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "hwskills"))
import hwcommon  # noqa: E402  (project copy, read only)

HW = os.path.join(ROOT, "hardware")
NETLIST = os.path.join(HW, "blinky.net")

# ---------------------------------------------------------------- the star (DC-174: 125 mm kept from DC-135)
STAR_WIDTH = 125.0    # mm tip to tip, the two side tips of a regular five-point star, point up (DC-135 reading)
RATIO = math.sin(math.radians(18)) / math.sin(math.radians(126))  # regular star: inner / tip radius = 0.382

# ---------------------------------------------------------------- the stem (DC-174)
STEM_WIDTH = 30.0     # mm, "a stem about 30 mm wide" (DC-174)
STEP = 5.0            # mm, length steps (as DC-135's sweep)
START_STEM = 40.0     # mm, where the sweep starts (own)
MAX_STEM = 120.0      # mm, the brief's stop line (BR-04-06: "30 mm by 120 mm")
ROUTING_ALLOWANCE = 0.40  # share of the stem's free area kept for tracks and vias (DC-135's figure, kept)
GAP = 0.5             # mm between courtyards, for hand soldering (own figure, kept from BR-02-20)
EDGE_CLEAR = 0.5      # mm, part courtyards from the board edge (own figure; the maker's copper-to-edge is
                      # 0.2 mm, rule 0.3 mm: design/fab-capabilities.csv edge_clearance)

# ---------------------------------------------------------------- corners and slots (DC-178, DC-174)
INNER_RADIUS = 1.0    # mm, every inner (concave) corner of the outline; the maker's cautious minimum is
                      # 0.5 mm (DC-178; fab-capabilities.csv inner_corner_radius); 1.0 is the top of the
                      # maker's recommended 0.5 to 1.0 mm (own choice); also every corner of the star's cutout
                      # (DC-189: "the cutout's corners and the frame's inner corners at the maker's radius or larger")
TIP_RADIUS = 1.5      # mm, the star's five outer tips (DC-189)

# ---------------------------------------------------------------- the hollow star (DC-188, DC-189)
FRAME_MIN = 10.0      # mm, "no narrower than 10 mm (stiffness and handling of a 1.6 mm frame)" (DC-189)
FRAME_WIDTH = 10.0    # mm, the frame of even width: the narrowest whole millimetre not under FRAME_MIN that holds
                      # frame_stack() (BR-04-07); the cutout is the outline's star offset inward by this
# The stack across the frame on one face, outer edge to cutout edge, at the tightest place (a straight edge, at an
# LED with its capacitor beside it and TH201's enable track passing; planes per DC-201): (item, mm, source). The LED's centre is
# LED_INSET from the outer edge, so the items outside it are fixed by that, not summed.
LED_PAD_INNER = 0.65 + 0.2   # mm, the LED's inner pad row edge from its centre: pads at +/-0.65, 0.4 high
                             # (hardware/blinky.pretty/LED_SK6805MICRO-J_2.7x2.4mm.kicad_mod, DS-651)
STACK_INNER = [
    ("clearance, LED inner pad (DOUT) to the front +5V plane", 0.16, "CN-006 Default clearance"),
    ("+5V plane past the LED (holds a back element's 0.81 mm +5V via, DC-201)", 0.81, "CN-007 via 0.81"),
    ("clearance, via to the back GND plane round it", 0.16, "CN-006"),
    ("copper to the cutout's edge", 0.30, "fab-capabilities.csv edge_clearance rule 0.3"),
]
# Outside the LED centre (fixed by LED_INSET, checked not summed): the capacitor across the frame beside the LED
# (0805 pads 1.0 long at +/-0.95: KiCad Capacitor_SMD C_0805_2012Metric) with the data track passing outside it
STACK_OUTER = [
    ("copper to the outer edge", 0.30, "fab-capabilities.csv edge_clearance rule 0.3"),
    ("/BUCK_EN to TH201 (DC-181), the outermost front lane (DC-201)", 0.20, "CN-005 Default width"),
    ("clearance, /BUCK_EN to the data track", 0.16, "CN-006"),
    ("data track passing the capacitor, in a gap in the plane (DC-201)", 0.20, "CN-005"),
    ("clearance, data track to the capacitor's GND pad", 0.16, "CN-006"),
    ("100 nF 0805 across the frame, GND pad outer, +5V pad inner (its +5V pad joins the plane)", 2.90,
     "C_0805_2012Metric pads"),
]
TIE_WIDTH = 4.8       # mm, the widest zip tie (DC-174)
SLOT_WIDTH = 2.0      # mm, across the tie: a 4.8 mm tie is about 1.3 mm thick (from memory, not verified);
                      # above the maker's 1.0 mm non-plated slot minimum (DC-178)
SLOT_LENGTH = 6.0     # mm overall, rounded ends: tie 4.8 + 2 x 0.2 slot tolerance (DC-178) + 0.8 own margin;
                      # 3.0 x the width, above the maker's preferred 2.5 x (fab-capabilities.csv npth_slot_length)
SLOT_X = 11.0         # mm, grip slot centres at x = +/- this: 3 mm of board outside each slot (own)
SLOT_COPPER_KO = 1.0  # mm copper keep-out round each slot, both layers (BR-04-04 constraint 10, own figure)
CERAMIC_KO = 5.0      # mm, ceramic chip parts from any slot edge (BR-04-04 constraint 9, own figure)
NECK_HALF = 5.0       # mm, the neck band: this far either side of the line where the stem meets the star
UPPER_SLOT_FROM_TOP = 8.0   # mm, upper grip slots' centre below the junction line (own)
LOWER_SLOT_SHARE = 0.35     # lower grip slots' centre at this share of the stem length above its bottom (own)
STRAIN_SLOT_X = 9.5   # mm, the strain-relief slot's centre, right of the jack (DC-128, DC-174)
STRAIN_SLOT_UP = 8.0  # mm, its centre above the stem's bottom edge
JACK_X = -3.0         # mm, J101's body centre left of the stem's centre line, so the slot fits beside

# ---------------------------------------------------------------- the LEDs (DC-175, DC-181)
LED_COUNT = 25        # per face (DC-174)
LED_INSET = 3.0       # mm, LED centres inside the outline (own): the body's edge 1.75 mm from the cut, and at a
                      # 36 degree tip the body clears both edges by about 1.3 mm
BACK_SHIFT = 5.0      # mm, each back LED along the outline from the front LED it would sit behind (DC-181,
                      # BR-04-04 constraint 8: "at least 5 mm"); every back LED moves the same way, clockwise
                      # as seen from the front, so the back face reads as the front turned by 5 mm
FRONT_FIRST = 801     # D801 to D825 on the front, D826 to D850 on the back (DC-175)


def star(width=STAR_WIDTH, ratio=RATIO):
    """Tip radius, inner radius, area, height of a regular five-point star of this tip-to-tip width."""
    r_out = width / (2 * math.sin(math.radians(72)))
    r_in = r_out * ratio
    area = 5 * r_out * r_in * math.sin(math.radians(36))
    height = r_out * (1 + math.cos(math.radians(36)))
    return r_out, r_in, area, height


def star_vertices():
    """The ten corners, top tip first, clockwise as seen from the front, in the board frame (y down)."""
    r_out, r_in = star()[:2]
    pts = []
    for i in range(10):
        a = math.radians(90 - 36 * i)
        r = r_out if i % 2 == 0 else r_in
        pts.append((r * math.cos(a), -r * math.sin(a)))
    return pts


def junction_y(stem_width=STEM_WIDTH):
    """y of the points where the stem's sides meet the edges of the two lower points."""
    v = star_vertices()
    (x0, y0), (x1, y1) = v[5], v[4]          # bottom inner corner, lower-right tip
    t = (stem_width / 2 - x0) / (x1 - x0)
    return y0 + t * (y1 - y0)


def geometry(stem_length):
    """Everything the outline needs, in the board frame: the outline's corners with the radius of each
    inner corner, the slots (centre, length, width, name), and the named areas."""
    v = star_vertices()
    yj = junction_y()
    yb = yj + stem_length
    w = STEM_WIDTH / 2
    corners = [(v[0], TIP_RADIUS), (v[1], INNER_RADIUS), (v[2], TIP_RADIUS), (v[3], INNER_RADIUS),
               (v[4], TIP_RADIUS), ((w, yj), INNER_RADIUS), ((w, yb), 0), ((-w, yb), 0), ((-w, yj), INNER_RADIUS),
               (v[6], TIP_RADIUS), (v[7], INNER_RADIUS), (v[8], TIP_RADIUS), (v[9], INNER_RADIUS)]
    hole = [(p, INNER_RADIUS) for p in inset_star(FRAME_WIDTH)]
    y_up = yj + UPPER_SLOT_FROM_TOP
    y_lo = yb - LOWER_SLOT_SHARE * stem_length
    slots = [((-SLOT_X, y_up), "GRIP_UL"), ((SLOT_X, y_up), "GRIP_UR"),
             ((-SLOT_X, y_lo), "GRIP_LL"), ((SLOT_X, y_lo), "GRIP_LR"),
             ((STRAIN_SLOT_X, yb - STRAIN_SLOT_UP), "STRAIN")]
    half_band = SLOT_LENGTH / 2 + SLOT_COPPER_KO
    areas = {
        "STAR": [(x, y) for x, y in v[:5]] + [(w, yj), (-w, yj)] + [(x, y) for x, y in v[6:]],
        "STEM": [(-w, yj), (w, yj), (w, yb), (-w, yb)],
        "NECK": [(-w - 2, yj - NECK_HALF), (w + 2, yj - NECK_HALF), (w + 2, yj + NECK_HALF), (-w - 2, yj + NECK_HALF)],
        "NECK_LEDS": [(-40, v[5][1] - 6), (40, v[5][1] - 6), (40, yj + 2), (-40, yj + 2)],
        "GRIP_BAND_UPPER": [(-w - 1, y_up - half_band), (w + 1, y_up - half_band), (w + 1, y_up + half_band),
                            (-w - 1, y_up + half_band)],
        "GRIP_BAND_LOWER": [(-w - 1, y_lo - half_band), (w + 1, y_lo - half_band), (w + 1, y_lo + half_band),
                            (-w - 1, y_lo + half_band)],
        "STEM_JACK_END": [(-w, yb - 0.4 * stem_length), (w, yb - 0.4 * stem_length), (w, yb), (-w, yb)],
        # the cutout as a keep-out for everything (BR-04-07), so DRC flags a part, pad or track put in the hole;
        # 1 mm inside the cut on every edge, so its sharp tips stay inside the cutout's rounded tips (a 1.0 mm
        # fillet on a 36 degree tip pulls the cut back 2.24 mm; this area's tips sit 3.24 mm back)
        "STAR_CUTOUT": inset_star(FRAME_WIDTH + 1.0),
    }
    for (cx, cy), name in slots:
        hx, hy = SLOT_WIDTH / 2 + SLOT_COPPER_KO, SLOT_LENGTH / 2 + SLOT_COPPER_KO
        areas["SLOT_KO_" + name] = [(cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)]
        hx, hy = SLOT_WIDTH / 2 + CERAMIC_KO, SLOT_LENGTH / 2 + CERAMIC_KO
        areas["CERAMIC_KO_" + name] = [(cx - hx, cy - hy), (cx + hx, cy - hy), (cx + hx, cy + hy), (cx - hx, cy + hy)]
    return {"corners": corners, "hole": hole, "slots": [(c, SLOT_LENGTH, SLOT_WIDTH, n) for c, n in slots],
            "areas": areas, "junction_y": yj, "bottom_y": yb, "jack": (JACK_X, yb), "leds": leds()}


def line_distance():
    """Distance from the star's centre to each of its edge lines (a regular star's ten edges lie on five lines,
    all this far from the centre): r_out cos 72."""
    return star()[0] * math.cos(math.radians(72))


def round_change(angle, r):
    """Area (mm2) a fillet of radius r takes off a convex corner of this interior angle (degrees); the same
    figure is added when the corner is concave and the angle is the void's."""
    half = math.radians(angle) / 2
    return r * r * (1 / math.tan(half) - (math.pi / 2 - half))


def face_area(frame=FRAME_WIDTH):
    """(solid star mm2, hollow star mm2) of one face, sharp lines; the hollow one with the drawn roundings: the
    five tips at TIP_RADIUS take area off (36 degree corners), the five outer inner corners at INNER_RADIUS add
    it (108 degree void), the cutout's five tips add it back to the frame (36 degree void) and its five inner
    corners take it off (108 degree corners). The cutout is the star scaled by (d - frame) / d."""
    solid = star()[2]
    d = line_distance()
    s = (d - frame) / d
    hollow = solid * (1 - s * s)
    hollow += 5 * (-round_change(36, TIP_RADIUS) + round_change(108, INNER_RADIUS)
                   + round_change(36, INNER_RADIUS) - round_change(108, INNER_RADIUS))
    return solid, hollow


def frame_stack():
    """(needed width mm, outer part mm, inner part mm): the stack on one face across the frame at its tightest
    place. The LED's centre is LED_INSET in (carried); the inner part runs from the LED's inner pad edge to the
    cutout's edge; the outer part must fit inside LED_INSET plus the capacitor reaching past the LED's line."""
    inner = LED_INSET + LED_PAD_INNER + sum(w for _, w, _ in STACK_INNER)
    outer = sum(w for _, w, _ in STACK_OUTER)
    # the capacitor's +5V pad reaches the plane: the outer stack ends inside the plane's edge past the LED
    ring_out = LED_INSET + LED_PAD_INNER + STACK_INNER[0][1]
    return max(inner, outer), outer, inner, ring_out


def frame_width():
    """The narrowest whole millimetre, not under FRAME_MIN, that holds frame_stack()."""
    need = frame_stack()[0]
    return max(FRAME_MIN, math.ceil(need - 1e-9))


def dist_seg(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def dist_poly(p, poly):
    return min(dist_seg(p, poly[k], poly[(k + 1) % len(poly)]) for k in range(len(poly)))


def inset_star(inset=LED_INSET):
    """The star's ten corners moved inward so every edge lies `inset` mm inside the outline's edge (each
    edge line offset toward the centre, neighbours intersected); same order as star_vertices()."""
    v = star_vertices()
    lines = []
    for k in range(10):
        (ax, ay), (bx, by) = v[k], v[(k + 1) % 10]
        dx, dy = bx - ax, by - ay
        n = math.hypot(dx, dy)
        nx, ny = -dy / n, dx / n
        if nx * -ax + ny * -ay < 0:               # the normal toward the centre's side
            nx, ny = -nx, -ny
        lines.append(((ax + nx * inset, ay + ny * inset), (dx / n, dy / n)))
    out = []
    for k in range(10):
        (p1, d1), (p2, d2) = lines[k - 1], lines[k]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


def leds():
    """The 50 LEDs (DC-175, DC-181): [(ref, x, y, (tx, ty), back)], (tx, ty) the unit direction the data runs
    (DIN to DOUT). The path is the inset outline, clockwise as seen from the front, from the bottom inner
    corner (the neck). Front position p (1 to 25) is D800+p at 0.5 + (p - 1) steps along it, one step being
    2/5 of an edge, so each point carries five, its tip LED in the middle (DC-175) and LED 1 and 25 flank the
    neck (DC-181). Back LED D825+q sits behind front position 26 - q (BR-04-04 section 10's map), moved
    BACK_SHIFT mm on along the path, and its data runs the other way round as seen from the front, so
    clockwise as seen from the back."""
    w = inset_star()
    order = [w[(5 + k) % 10] for k in range(11)]          # neck corner, lower-left tip, ... back to the neck
    edge = math.dist(order[0], order[1])
    step = 2 * edge / 5
    total = 10 * edge

    def at(t):
        t %= total
        k = min(int(t // edge), 9)
        a, b = order[k], order[k + 1]
        u = (t - k * edge) / edge
        d = ((b[0] - a[0]) / edge, (b[1] - a[1]) / edge)
        if abs(u) < 1e-9 or abs(u - 1) < 1e-9:            # on a corner: the mean of the two edges
            j = k if abs(u) < 1e-9 else k + 1
            p, n = order[j - 1] if j else order[9], order[j + 1] if j < 10 else order[1]
            c = order[j]
            d1 = ((c[0] - p[0]) / edge, (c[1] - p[1]) / edge)
            d2 = ((n[0] - c[0]) / edge, (n[1] - c[1]) / edge)
            m = math.hypot(d1[0] + d2[0], d1[1] + d2[1])
            d = ((d1[0] + d2[0]) / m, (d1[1] + d2[1]) / m)
        return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, d

    out = []
    for p in range(1, LED_COUNT + 1):
        x, y, d = at((0.5 + (p - 1)) * step)
        out.append(("D%d" % (FRONT_FIRST - 1 + p), x, y, d, False))
    for q in range(1, LED_COUNT + 1):
        x, y, d = at((0.5 + (LED_COUNT - q)) * step + BACK_SHIFT)
        out.append(("D%d" % (FRONT_FIRST - 1 + LED_COUNT + q), x, y, (-d[0], -d[1]), True))
    return out


# ---------------------------------------------------------------- courtyards of the parts drawn
def courtyard(path):
    """Width and height (mm) of the F.CrtYd extent of a footprint file (lines, rectangles, polygons, circles)."""
    xs, ys = [], []
    for node in hwcommon.read_sexpr(path):
        if not (isinstance(node, list) and node and str(node[0]) in ("fp_line", "fp_rect", "fp_poly", "fp_circle",
                                                                     "fp_arc")):
            continue
        if hwcommon.value(node, "layer") != "F.CrtYd":
            continue
        pts = []
        for key in ("start", "end", "mid", "center"):
            p = hwcommon.first(node, key)
            if p:
                pts.append((float(p[1]), float(p[2])))
        for pl in hwcommon.find(node, "pts"):
            for xy in hwcommon.find(pl, "xy"):
                pts.append((float(xy[1]), float(xy[2])))
        if str(node[0]) == "fp_circle" and len(pts) >= 2:
            (cx, cy), (ex, ey) = pts[-2], pts[-1]
            r = math.hypot(ex - cx, ey - cy)
            pts += [(cx - r, cy - r), (cx + r, cy + r)]
        xs += [p[0] for p in pts]
        ys += [p[1] for p in pts]
    if not xs:
        raise ValueError("no F.CrtYd in %s" % path)
    return max(xs) - min(xs), max(ys) - min(ys)


def place_of(ref):
    """Where a part goes on the tree-topper: the LEDs and their capacitors on the star's faces (DC-174),
    TH201 on the star's front (DC-181), every other part on the stem's front (DC-174)."""
    m = re.match(r"^([A-Z]+)(\d+)$", ref)
    if m and m.group(1) in ("D", "C") and 801 <= int(m.group(2)) <= 850:
        return "star"
    if ref == "TH201":
        return "star"
    return "stem"


def parts():
    """[(ref, place, footprint, (w, h))] for every netlist part with a footprint."""
    comps, _ = hwcommon.read_netlist(NETLIST)
    out, cache = [], {}
    for ref in sorted(comps, key=hwcommon.ref_key):
        fp = comps[ref].get("footprint", "")
        if not fp:
            continue
        if fp not in cache:
            path, where = hwcommon.resolve_footprint(fp, HW)
            if path is None:
                raise ValueError("%s %s: footprint not found (%s)" % (ref, fp, where))
            cache[fp] = courtyard(path)
        out.append((ref, place_of(ref), fp, cache[fp]))
    return out


def used(plist, gap):
    return sum((w + gap) * (h + gap) for _, _, _, (w, h) in plist)


def stem_free(length):
    """The stem's area for parts: its rectangle less the edge strips, the two grip bands (no parts, where
    the ties cross both faces) and the strain-relief slot's copper keep-out. The neck above the junction
    line is not counted (routing room, and no ceramic parts in the neck band)."""
    rect = STEM_WIDTH * length
    edge = 2 * length * EDGE_CLEAR + STEM_WIDTH * EDGE_CLEAR
    band = 2 * STEM_WIDTH * (SLOT_LENGTH + 2 * SLOT_COPPER_KO)
    strain = (SLOT_WIDTH + 2 * SLOT_COPPER_KO) * (SLOT_LENGTH + 2 * SLOT_COPPER_KO)
    return rect - edge - band - strain, rect, edge, band, strain


# ---------------------------------------------------------------- the floor plan (BR-04-10)
# The zones, channels and keep-outs of design/floorplan.csv live here, in the star frame, so the outline, the
# zones and the per-zone area budget cannot drift apart. `--write-floorplan` writes design/floorplan.csv in KiCad
# board millimetres (the star frame moved by ORIGIN); a plain run fails when the table on disk differs.
ORIGIN = (100.0, 100.0)    # board mm of the star frame's origin; scripts/gen_pcb.py stops if its ORIGIN differs
FLOORPLAN = os.path.join(ROOT, "design", "floorplan.csv")
STEM_RIGHT_LANE = 12.5     # x (mm) right of which the button and controller zones hold no part: the +5V
                           # trunk's lane runs inside those zones along the right edge (own; routing room)
Y_LEDDRV_BUTTON = 56.5     # y where the LED-driver and button zones end and the controller zone starts (own)
Y_MCU_BUCK = 70.5          # y where the controller zone ends and the buck zone starts (own)
BUCK_TOP_STEP = [(-9.8, 69.55), (-0.8, 69.55), (-0.8, 69.75), (4.2, 69.75)]   # DC-221 (BR-04-18): the buck zone's top
                           # edge drawn up round the free strip above U201 that DC-216 gave the input capacitors, as
                           # design/floorplan.csv holds it (BR-04-20, FD-565: carried into this script)
X_LEDDRV_BUTTON = (-4.0, -4.0)   # the LED-driver zone ends, the button zone starts (own); /LED_DIN rises at the line
TH_SPOT_Y = (-54.0, -49.5)       # TH201 on the top point's left edge, below D813, clear of the back LEDs D838 and D839 (own)
TH_SPOT_DEPTH = 3.85             # mm in from the outline: to the LEDs' inner pad edge (LED_INSET + LED_PAD_INNER)
TRUNK_X = 13.85            # the trunk's centre on the stem's right edge: 1.0 mm wide, 0.35 mm from the right grip
                           # slots' copper keep-out (x 9 to 13) and 0.65 mm from the cut edge
TRUNK_NECK_X = 0.5         # where the trunk goes up through the neck: inside the data chain's opening (DC-201),
                           # 3.5 mm right of /LED_DIN (x -3.5)
C825_5V = (4.55, 23.53)    # C825's +5V pad as via_sites.py places it (3.2 mm ahead of D825, +5V pad inward):
                           # the trunk's end, where it meets the front plane (DC-204); placement may move it
LANE_BUCK_EN = (0.3, 0.5)  # /BUCK_EN's lane, mm in from the outline: outermost on the front (DC-201), as frame_stack()
LANE_DATA = (0.66, 5.2)    # the LEDs, their capacitors, vias and data hops: 0.16 mm inside the /BUCK_EN lane (frame_stack())


def zone_of(ref):
    """The floor-plan zone of a designator, by the schematic's block numbers (design/modules.csv)."""
    m = re.match(r"^([A-Z]+)(\d+)$", ref)
    if not m:
        return None
    pre, num = m.group(1), int(m.group(2))
    if ref == "TH201":
        return "TH201_SPOT"
    if num // 100 == 8 and pre in ("D", "C"):
        return "STAR_LEDS"
    if ref == "SW601":
        return "INPUT"                  # the power switch at the jack end (CN-001, CN-002, CN-112)
    return {1: "INPUT", 2: "BUCK", 4: "MCU", 5: "MCU", 6: "BUTTON", 7: "LEDDRV", 8: "LEDDRV",
            9: "MCU"}.get(num // 100)


def _edge_at(a, b, y):
    """The point on the line a-b at height y."""
    t = (y - a[1]) / (b[1] - a[1])
    return a[0] + t * (b[0] - a[0]), y


def _line_x(a, b, x):
    t = (x - a[0]) / (b[0] - a[0])
    return x, a[1] + t * (b[1] - a[1])


def _offset(path, d):
    """The polyline moved d mm to its left (miter joins; paths here turn by right angles or less)."""
    out = []
    n = len(path)
    for i in range(n):
        segs = []
        if i > 0:
            segs.append((path[i - 1], path[i]))
        if i < n - 1:
            segs.append((path[i], path[i + 1]))
        lines = []
        for a, b in segs:
            ux, uy = unit_v(a, b)
            lines.append(((a[0] - uy * d, a[1] + ux * d), (ux, uy)))
        if len(lines) == 1:
            p, _ = lines[0]
            q = path[i]
            ux, uy = lines[0][1]
            out.append((q[0] - uy * d, q[1] + ux * d))
            continue
        (p1, d1), (p2, d2) = lines
        den = d1[0] * d2[1] - d1[1] * d2[0]
        if abs(den) < 1e-9:
            q = path[i]
            out.append((q[0] - d1[1] * d, q[1] + d1[0] * d))
            continue
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * t, p1[1] + d1[1] * t))
    return out


def unit_v(a, b):
    n = math.dist(a, b)
    return (b[0] - a[0]) / n, (b[1] - a[1]) / n


def band(path, width):
    """A closed corridor of this width round a centre polyline (first point repeated at the end)."""
    left, right = _offset(path, width / 2), _offset(path, -width / 2)
    pts = left + right[::-1]
    return pts + [pts[0]]


def frame_lane(d_out, d_in, open_at_neck):
    """A band of the frame between d_out and d_in mm in from the outline, all the way round (a slit at the neck
    when open_at_neck, so the polygon is simple), as a closed point list starting at the neck."""
    a, b = inset_star(d_out), inset_star(d_in)
    order = [5, 6, 7, 8, 9, 0, 1, 2, 3, 4, 5]
    outer = [a[k] for k in order]
    inner = [b[k] for k in order]
    if open_at_neck:      # leave out the first and last 4 mm either side of the neck corner
        outer[0] = _toward(outer[0], outer[1], 4.0)
        outer[-1] = _toward(outer[-1], outer[-2], 4.0)
        inner[0] = _toward(inner[0], inner[1], 4.0)
        inner[-1] = _toward(inner[-1], inner[-2], 4.0)
    pts = outer + inner[::-1]
    return pts + [pts[0]]


def _toward(a, b, dist):
    ux, uy = unit_v(a, b)
    return a[0] + ux * dist, a[1] + uy * dist


def buck_en_path(d, g):
    """/BUCK_EN's centre at d mm in from the outline: from TH201's spot down the top point's left edge, round the
    upper-left and lower-left points, into the stem's left edge at the junction, and down it to SW601."""
    w = inset_star(d)
    y_th = sum(TH_SPOT_Y) / 2
    start = _edge_at(w[9], w[0], y_th)
    junction = _line_x(w[6], w[5], -STEM_WIDTH / 2 + d)
    return [start, w[9], w[8], w[7], w[6], junction, (-STEM_WIDTH / 2 + d, g["bottom_y"] - 8.0)]


def th_spot():
    """TH201's spot: a quadrilateral on the top point's left edge, from the outline in to TH_SPOT_DEPTH."""
    v = star_vertices()
    e1, e2 = _edge_at(v[9], v[0], TH_SPOT_Y[0]), _edge_at(v[9], v[0], TH_SPOT_Y[1])
    ux, uy = unit_v(v[0], v[9])           # down the edge
    nx, ny = -uy, ux                      # toward the star's inside (+x side of this edge)
    if nx < 0:
        nx, ny = -nx, -ny
    i1 = (e1[0] + nx * TH_SPOT_DEPTH, e1[1] + ny * TH_SPOT_DEPTH)
    i2 = (e2[0] + nx * TH_SPOT_DEPTH, e2[1] + ny * TH_SPOT_DEPTH)
    return [e1, e2, i2, i1], (e1, e2, i2, i1)


def rect(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


# Bypass capacitors (DC-204, the user's habit): each belongs to a named IC power pin and is joined straight to it,
# on the same layer, with no via between; the supply's via or plane comes in at the capacitor (plane, cap, pin), and
# the capacitor's GND pad goes straight down to the ground plane by its own via. Pins from hardware/blinky.net;
# (zone, capacitor, IC pin, net, spot beside the pin, entry order: 1 is reached first from the supply, the last
# is next to the pin; 0 is not a supply bypass). The ICs are not placed yet: spots are given
# against the pins in the orientation the zone notes plan.
BYPASS = [
    ("BUCK", "C201", "U201.2", "+VIN", "beside pin 2 (VIN) at one pad gap, as C1 in AP64200 Figure 34 (CN-013, "
     "CN-022), GND pad toward the exposed pad's ground", 6),
    ("BUCK", "C202", "U201.2", "+VIN", "next to C201 on the same +VIN copper, away from the pin (CN-013)", 5),
    ("BUCK", "C210", "U201.2", "+VIN", "next out along the +VIN copper", 4),
    ("BUCK", "C211", "U201.2", "+VIN", "next out", 3),
    ("BUCK", "C212", "U201.2", "+VIN", "next out", 2),
    ("BUCK", "C213", "U201.2", "+VIN", "outermost, where the +VIN feed from the input zone comes in", 1),
    ("BUCK", "C205", "U201.1", "Net-(U201-BST)", "bootstrap, beside pin 1 (BST) within 1.5 mm (CN-023), its other "
     "pad to pin 8 (SW) across the package end; not a supply bypass, listed so the pin pair is named", 0),
    ("MCU", "C401", "U401.2", "+5V", "beside pin 2 (VIN); +5V from the buck output reaches C401 first", 1),
    ("MCU", "C402", "U401.3", "+3V3", "beside pin 3 (VOUT); the regulator's output leaves through C402 to the "
     "+3V3 copper (pin, cap, load)", 1),
    ("MCU", "C903", "U901.4", "+3V3", "outward of C901 on the same +3V3 track (4.7 uF bulk, DS-1329)", 1),
    ("MCU", "C901", "U901.4", "+3V3", "beside pins 2 to 4 on the button side (pins 1 to 3 unused), +3V3 pad "
     "nearest pin 4 within 1.0 mm (CN-069), last before the pin", 2),
    ("LEDDRV", "C701", "U701.5", "+5V", "beside pin 5 (VCC); +5V reaches C701 first (CN-050)", 1),
    ("STAR_LEDS", "C801 to C850", "D801.3 to D850.3", "+5V", "on its LED's own face, about 3.2 mm ahead along the "
     "chain, across the frame, +5V pad inward, a track to the LED's VDD pad (CN-048); front: the +5V plane joins "
     "the capacitor's +5V pad, not the LED's VDD pad; back: the +5V via at the capacitor's +5V pad", 1),
]


def bypass_check(table=None):
    """Problems in the bypass table against the netlist: each capacitor's pad on the IC pin's net (the C8nn range
    expanded: C8nn to D8nn.3), the capacitor and the IC in the row's zone (zone_of). Empty when all hold."""
    _, nets = hwcommon.read_netlist(NETLIST)
    on = {}
    for name, pins in nets.items():
        for p in pins:
            on.setdefault(str(p[0]), set()).add((str(p[1]), name))
    pairs = []
    for zone, cap, pin, net, _, _ in (BYPASS if table is None else table):
        if cap == "C801 to C850":
            pairs += [(zone, "C%d" % k, "D%d.3" % k, net) for k in range(801, 851)]
        else:
            pairs.append((zone, cap, pin, net))
    bad = []
    for zone, cap, pin, net in pairs:
        ic, num = pin.split(".")
        if (num, net) not in on.get(ic, set()):
            bad.append("%s is not on %s" % (pin, net))
        if net not in [n for _, n in on.get(cap, set())]:
            bad.append("%s has no pad on %s" % (cap, net))
        for ref in (cap, ic):
            if zone_of(ref) != zone:
                bad.append("%s is in zone %s, not %s" % (ref, zone_of(ref), zone))
    return bad


def bypass_note(zone):
    rows = [r for r in BYPASS if r[0] == zone]
    if not rows:
        return ""
    by_pin = {}
    for _, cap, pin, net, spot, order in rows:
        by_pin.setdefault(pin, []).append((order, cap, spot))
    parts = []
    for pin, caps in by_pin.items():
        caps.sort()
        entry = [c for o, c, _ in caps if o]
        text = "; ".join("%s %s" % (c, s) for _, c, s in caps)
        if len(entry) > 1:
            text += "; entry: supply, %s, %s" % (", ".join(entry), pin)
        parts.append("%s: %s" % (pin, text))
    return "; bypass (DC-204): " + " | ".join(parts)


def nets_of_chain():
    """(front hops, back hops, front-to-back hop, chain end) net names from the netlist: the nets on the DOUT pin
    (4) of the front LEDs D801 to D824, of the back LEDs D826 to D849, of D825, and of D850."""
    _, nets = hwcommon.read_netlist(NETLIST)
    front, back, hop, end = [], [], [], []
    for name, pins in sorted(nets.items()):
        for p in pins:
            m = re.match(r"^D(\d+)$", str(p[0]))
            if not m or str(p[1]) != "4" or not 801 <= int(m.group(1)) <= 850:
                continue
            k = int(m.group(1))
            (front if k <= 824 else hop if k == 825 else back if k <= 849 else end).append((k, name))
    return [n for _, n in sorted(front)], [n for _, n in sorted(back)], [n for _, n in hop], [n for _, n in end]


def floorplan(length):
    """[(kind, name, layer, points in the star frame, nets, order, note)]."""
    g = geometry(length)
    yj, yb = g["junction_y"], g["bottom_y"]
    areas = g["areas"]
    up = areas["GRIP_BAND_UPPER"]
    lo = areas["GRIP_BAND_LOWER"]
    up_top, up_bot = up[0][1], up[2][1]
    lo_top, lo_bot = lo[0][1], lo[2][1]
    w = STEM_WIDTH / 2
    spot, (e1, e2, i2, i1) = th_spot()
    star = list(areas["STAR"])
    k = star.index(next(p for p in star if abs(p[0] - star_vertices()[9][0]) < 1e-9 and
                        abs(p[1] - star_vertices()[9][1]) < 1e-9))
    star_notched = star[:k + 1] + [e2, i2, i1, e1] + star[k + 1:]
    xl, xb = X_LEDDRV_BUTTON
    rows = [
        ("zone", "STAR_LEDS", "", star_notched, "", "",
         "the star's two planes (DC-201): front copper a solid +5V plane, back copper a solid GND plane; the 50 LEDs "
         "and their 100 nF on both faces (DC-174, DC-175, DC-197: as approved, not moved), each front LED and "
         "capacitor with one via to GND, each back one with one via to +5V; one zone for both faces, since a part "
         "is counted in one zone by its centre; the cutout is no board (STAR_CUTOUT); TH201's spot notched out"),
        ("zone", "TH201_SPOT", "", spot, "", "",
         "TH201 on the front with a via to the back GND plane (DC-201, CN-003): the top point, farthest from the "
         "neck along the frame and highest on the tree, beside D813 on the D812 side, clear of the back LEDs D838 "
         "and D839 (own estimate; thermal_topper.py is a two-node model with no hottest point on the frame; "
         "judged at the board review, BD-33)"),
        ("zone", "LEDDRV", "", [(-w, yj), (X_LEDDRV_BUTTON[0] + 3.0, yj), (X_LEDDRV_BUTTON[0] + 3.0, up_top),
                                (xl, up_top), (xl, Y_LEDDRV_BUTTON), (-w, Y_LEDDRV_BUTTON)], "", "",
         "LED data buffer U701 with C701, R701, R702 and TP701 below the upper grip band, by the neck; the chain "
         "end R801 and TP801 in the strip between the junction line and the band (resistor and pad, no ceramic: "
         "CN-058); TP701 out of the grip band (CN-118)"),
        ("zone", "BUTTON", "", rect(xb, up_bot, w, Y_LEDDRV_BUTTON), "", "",
         "the pattern button SW602 with D601, R601, R602 and C601, next to the controller (/BTN at most 20 mm, "
         "CN-132; /BTN_SW at most 20 mm, CN-095); C601 out of the slot's ceramic keep-out (CN-058); parts left of "
         "x = %.1f mm (board %.1f), the +5V trunk's lane" % (STEM_RIGHT_LANE, STEM_RIGHT_LANE + ORIGIN[0])),
        ("zone", "MCU", "", rect(-w, Y_LEDDRV_BUTTON, w, Y_MCU_BUCK), "", "",
         "the 3.3 V LDO U401 (C401, C402, TP401), the controller U901 (C901 to C903, R901, R902) and the SWD "
         "header J501 (R501, C501), out of the grip and slot bands (CN-118); 5 mm from the buck (CN-073); U901 "
         "turned so pins 11 to 20 face the LED driver and J501 and pins 1 to 10 the button; parts left of the "
         "trunk's lane"),
        ("zone", "BUCK", "", [(-w, Y_MCU_BUCK), (BUCK_TOP_STEP[0][0], Y_MCU_BUCK)] + BUCK_TOP_STEP +
         [(BUCK_TOP_STEP[-1][0], Y_MCU_BUCK), (w, Y_MCU_BUCK), (w, lo_top), (-w, lo_top)], "", "",
         "top edge drawn round the free strip above U201 that DC-216 gave the input capacitors, so C201, C202 and "
         "R201 sit inside the zone (DC-221, BR-04-18; C202's step at y 169.75 stays below U401's courtyard at "
         "169.745); the AP64200 buck U201 with L201, its input capacitors (C201, C202, C210 to C213), output capacitors, "
         "feedback, compensation, RT, enable divider and TP201; L201 on the right, where the +5V trunk starts"),
        ("zone", "INPUT", "", rect(-w, lo_bot, w, yb), "", "",
         "input and protection at the jack end: J101 (fixed), FB101, F101, D101, D102, C101 (not fitted), "
         "TP101, TP102 and the power switch SW601 (CN-001, CN-002, CN-112, CN-124)"),
    ]
    rows = [r[:6] + (r[6] + bypass_note(r[1]),) for r in rows]
    front, back, hop, end = nets_of_chain()
    # up the right edge, left along the strip just below the junction line, up through the neck where the data
    # chain is open (DC-201), so it crosses no data hop (a path to D825's VDD from the right crosses D824 to D825),
    # and into the front plane at C825's +5V pad (DC-204: the supply enters at a capacitor)
    trunk = [(8.0, Y_MCU_BUCK + 12.0), (TRUNK_X, Y_MCU_BUCK + 12.0), (TRUNK_X, yj + 0.5), (TRUNK_NECK_X, yj + 0.5),
             (TRUNK_NECK_X, 22.6), C825_5V]
    outline_pts = [p for p, _ in g["corners"]]
    led_din = [(-5.0, up_bot + 4.0), (-3.5, up_bot + 2.0), (-3.5, 30.0), (-5.6, 25.8)]
    en_out = buck_en_path(LANE_BUCK_EN[0], g)
    en_in = buck_en_path(LANE_BUCK_EN[1], g)
    en_band = en_out + en_in[::-1]
    rows += [
        ("channel", "+5V feed (trunk)", "F.Cu", band(trunk, 1.6), "+5V", 1,
         "1.0 mm fixed track (CN-102, FD-447) from L201 up the stem's right edge, past the upper right slot outside "
         "its keep-out, left along the strip below the junction line, up through the neck where the data chain is "
         "open, so it crosses no data hop, and into the front +5V plane at C825's +5V pad (DC-201, DC-204); no "
         "via; about 83 mm"),
        ("channel", "/LED_DIN", "F.Cu", band(led_din, 0.8), "/LED_DIN", 2,
         "from R702 straight up between the upper grip slots and through the neck into a gap in the front +5V "
         "plane to D801's DIN; about 30 mm (CN-107 200 mm); over the back GND (CN-109)"),
        ("channel", "LED data, front", "F.Cu", frame_lane(LANE_DATA[0], LANE_DATA[1], True), ";".join(front), 3,
         "D801 to D825 LED to LED in a gap in the front +5V plane, the chain open at the neck so the plane stays "
         "whole (DC-201); hops at most 25 mm (CN-049)"),
        ("channel", "LED data, back", "B.Cu", frame_lane(LANE_DATA[0], LANE_DATA[1], True), ";".join(back), 4,
         "D826 to D850 the other way round (DC-175), in a gap in the back GND plane, open at the neck (DC-201)"),
        ("channel", "front to back hop", "", rect(1.0, 21.5, 7.5, 27.5) + [(1.0, 21.5)], ";".join(hop), 5,
         "D825 DOUT to D826 DIN through one via, at most 25 mm (CN-049)"),
        ("channel", "chain end", "", band([(-10.0, 28.6), (-8.5, 32.0), (-8.5, yj + 2.0)], 1.2), ";".join(end), 5,
         "D850 DOUT (back) through one via in the neck to R801 in the strip below the junction line, at most "
         "25 mm (CN-049); no via in the grip band (CN-116)"),
        ("channel", "/BUCK_EN", "F.Cu", en_band + [en_band[0]], "/BUCK_EN", 6,
         "TH201 to U201 EN and on to SW601: the outermost lane of the front, in a gap in the +5V plane (DC-201), "
         "round the left half of the star to the junction, then down the stem's left edge outside the left grip "
         "slots; 2 mm from the SW node and L201 (CN-031, CN-037); the front vias keep 1.07 mm in from the outline "
         "so the lane stays clear"),
        ("channel", "+VIN feed", "F.Cu", band([(3.0, lo_bot + 3.0), (3.0, lo_top - 1.0), (0.0, lo_top - 4.0)], 1.4),
         "+VIN", 7,
         "D101 and D102 up between the lower grip slots to the buck's input capacitors, 0.5 mm (CN-010); no via in "
         "the band (CN-116)"),
        ("channel", "+5V plane, front", "F.Cu", frame_lane(0.3, FRAME_WIDTH - 0.3, False), "+5V", 8,
         "the star's front copper, one solid +5V plane (DC-201), joined to the trunk at the neck; gaps only for the "
         "data hops, /LED_DIN, /BUCK_EN, the front GND vias and the back LEDs' pads' vias of other nets; the "
         "front of the stem stays parts, tracks and GND fill (DC-174), so the plane ends at the junction line"),
        ("channel", "GND plane, back", "B.Cu", outline_pts + [outline_pts[0]], "GND", 9,
         "the back copper one solid GND plane over the star (DC-201) and the stem (DC-174), joined across the full "
         "30 mm of the neck, one piece round the slots (CN-040, CN-121); gaps only for the back data hops, the back "
         "+5V vias and the front-to-back and chain-end vias; poured last"),
    ]
    for name in ("SLOT_KO_GRIP_UL", "SLOT_KO_GRIP_UR", "SLOT_KO_GRIP_LL", "SLOT_KO_GRIP_LR", "SLOT_KO_STRAIN"):
        rows.append(("keepout", name, "", areas[name], "", "",
                     "the slot and 1 mm of copper keep-out round it, both layers (CN-115)"))
    rows.append(("keepout", "STAR_CUTOUT", "", areas["STAR_CUTOUT"], "", "",
                 "the hollow star's cutout, 1 mm inside the cut (CN-127)"))
    for name in ("GRIP_BAND_UPPER", "GRIP_BAND_LOWER"):
        rows.append(("keepout", name, "B.Cu", areas[name], "", "",
                     "where the ties cross the stem: no part (CN-117), no via (CN-116), no copper but the ground "
                     "fill on the back; front tracks cross between and outside the slots (on B.Cu only, so the "
                     "planned front crossings are not counted)"))
    return rows


def _chosen_length():
    """The stem length of the sweep in main() (the same rule as scripts/gen_pcb.py stem_length())."""
    total = used([p for p in parts() if p[1] == "stem"], GAP)
    length = START_STEM
    while length <= MAX_STEM + 1e-9:
        if 1 - total / stem_free(length)[0] >= ROUTING_ALLOWANCE:
            return length
        length += STEP
    raise ValueError("no stem length up to %.0f mm meets the allowance" % MAX_STEM)


def floorplan_csv(length):
    out = ["kind,name,layer,area,nets,order,note"]
    for kind, name, layer, pts, nets, order, note in floorplan(length):
        area_txt = ";".join("%.3f %.3f" % (x + ORIGIN[0], y + ORIGIN[1]) for x, y in pts)
        cells = [kind, name, layer, area_txt, nets, str(order), note]
        out.append(",".join('"%s"' % c if ("," in c or ";" in c or '"' in c) else c for c in cells))
    return "\n".join(out) + "\n"


def inside(p, poly):
    x, y = p
    c = False
    n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def zone_budget(length, plist, step=0.2):
    """[(zone, free mm2, parts with gap mm2, fill share, refs)] for the stem's zones: free area by a grid of step
    mm inside the zone and the stem, less the edge strip, the grip bands, the slot keep-outs and J101's courtyard
    box (fixed); the demand is each zone's parts' courtyards with GAP, as the stem's sweep counts them."""
    g = geometry(length)
    areas = g["areas"]
    w = STEM_WIDTH / 2
    jw, jh = next((wh for ref, _, _, wh in plist if ref == "J101"), (0.0, 0.0))
    jack = rect(JACK_X - jw / 2, g["bottom_y"] - jh, JACK_X + jw / 2, g["bottom_y"])
    blocked = [areas[n] for n in areas if n.startswith("SLOT_KO_") or n.startswith("GRIP_BAND_")] + [jack]
    rows = [r for r in floorplan(length) if r[0] == "zone" and r[1] not in ("STAR_LEDS", "TH201_SPOT")]
    out = []
    for _, name, _, poly, _, _, _ in rows:
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        n_free = 0
        y = min(ys) + step / 2
        while y < max(ys):
            x = min(xs) + step / 2
            while x < max(xs):
                if (-w + EDGE_CLEAR <= x <= w - EDGE_CLEAR and g["junction_y"] <= y <= g["bottom_y"] - EDGE_CLEAR
                        and inside((x, y), poly) and not any(inside((x, y), b) for b in blocked)):
                    n_free += 1
                x += step
            y += step
        free = n_free * step * step
        refs = [p for p in plist if zone_of(p[0]) == name and p[0] != "J101"]
        need = used(refs, GAP)
        out.append((name, free, need, need / free if free else float("inf"), [p[0] for p in refs]))
    return out


def main():
    if "--write-floorplan" in sys.argv[1:]:
        with open(FLOORPLAN, "w") as f:
            f.write(floorplan_csv(_chosen_length()))
        print("wrote %s" % os.path.relpath(FLOORPLAN, ROOT))
        return 0
    try:
        plist = parts()
    except (OSError, ValueError) as e:
        print("cannot read the parts: %s" % e)
        return 2
    stem = [p for p in plist if p[1] == "stem"]
    starp = [p for p in plist if p[1] == "star"]
    r_out, r_in, s_area, s_height = star()
    print("Parts counted from %s: %d with a footprint (reserved and not-fitted positions included)"
          % (os.path.relpath(NETLIST, ROOT), len(plist)))
    print("  on the star (LEDs and their capacitors on both faces, TH201 on the front): %d, with gap %.0f mm2"
          % (len(starp), used(starp, GAP)))
    print("  on the stem's front: %d, courtyards %.0f mm2, with gap %.0f mm2"
          % (len(stem), used(stem, 0.0), used(stem, GAP)))
    by_fp = {}
    for ref, place, fp, (w, h) in plist:
        f = by_fp.setdefault((place, fp), [0, w, h])
        f[0] += 1
    print("Courtyards read (place, footprint: count x width x height mm):")
    for (place, fp), (n, w, h) in sorted(by_fp.items()):
        print("  %s, %s: %d x %.2f x %.2f" % (place, fp, n, w, h))
    print()
    per_face = used(starp, GAP) / 2
    solid, hollow = face_area()
    print("Star: %.0f mm tip to tip across the sharp lines, tip radius %.2f mm, inner radius %.2f mm, height %.1f mm;"
          " solid %.0f mm2 a face; hollow (DC-188) with a %.0f mm frame %.0f mm2 a face (%.0f %% of solid); parts "
          "with gap about %.0f mm2 a face (%.1f %% of the frame)" % (STAR_WIDTH, r_out, r_in, s_height, solid,
                                                                     FRAME_WIDTH, hollow, 100 * hollow / solid,
                                                                     per_face, 100 * per_face / hollow))
    tip_back = TIP_RADIUS / math.sin(math.radians(18)) - TIP_RADIUS
    print("  tips rounded %.1f mm (DC-189): each tip %.2f mm shorter, so %.1f mm across the side tips as cut"
          % (TIP_RADIUS, tip_back, STAR_WIDTH - 2 * tip_back * math.cos(math.radians(18))))
    d = line_distance()
    s = (d - FRAME_WIDTH) / d
    print("  cutout: the star offset %.1f mm inward (scale %.4f): tip radius %.2f mm, inner radius %.2f mm, "
          "corners rounded %.1f mm" % (FRAME_WIDTH, s, r_out * s, r_in * s, INNER_RADIUS))
    need, outer, inner, ring_out = frame_stack()
    print("Frame stack on one face, outer edge to cutout, at an LED with its capacitor beside it (DC-189):")
    print("  LED centre %.2f mm in (LED_INSET), inner pad edge %.2f mm" % (LED_INSET, LED_INSET + LED_PAD_INNER))
    at = LED_INSET + LED_PAD_INNER
    for name, wid, src in STACK_INNER:
        print("  %6.2f to %6.2f mm  %-66s %s" % (at, at + wid, name, src))
        at += wid
    at = 0.0
    for name, wid, src in STACK_OUTER:
        print("  %6.2f to %6.2f mm  %-66s %s" % (at, at + wid, name, src))
        at += wid
    print("  needed %.2f mm (inner run %.2f; outer run %.2f reaches the plane's edge past the LED at %.2f); narrowest whole "
          "mm not under %.0f: %d mm; drawn %.1f mm" % (need, inner, outer, ring_out, FRAME_MIN, frame_width(),
                                                     FRAME_WIDTH))
    fit_ok = FRAME_WIDTH == frame_width() and outer <= ring_out + 0.5
    hole_poly = inset_star(FRAME_WIDTH)
    outline_poly = star_vertices()
    worst_in = min((dist_poly((x, y), hole_poly), ref) for ref, x, y, _, _ in leds())
    worst_out = min((dist_poly((x, y), outline_poly), ref) for ref, x, y, _, _ in leds())
    print("  LED centres: nearest the cutout's sharp line %.2f mm (%s), nearest the outer sharp line %.2f mm (%s)"
          % (worst_in[0], worst_in[1], worst_out[0], worst_out[1]))
    led_ok = worst_in[0] >= FRAME_WIDTH - LED_INSET - 1e-6
    print("frame check: %s" % ("pass" if fit_ok and led_ok else "FAIL"))
    yj = junction_y()
    print("Stem: %.0f mm wide; its sides meet the lower points' edges at y = %.2f mm (%.2f mm below the star's "
          "bottom inner corner); length measured from that line to the bottom edge" % (STEM_WIDTH, yj, yj - r_in))
    print("Gap %.2f mm; routing allowance %d %% of the stem's free area; own figures: courtyard to edge %.1f mm, "
          "grip bands 2 x %.0f x %.0f mm, strain slot keep-out %.0f x %.0f mm"
          % (GAP, round(100 * ROUTING_ALLOWANCE), EDGE_CLEAR, STEM_WIDTH, SLOT_LENGTH + 2 * SLOT_COPPER_KO,
             SLOT_WIDTH + 2 * SLOT_COPPER_KO, SLOT_LENGTH + 2 * SLOT_COPPER_KO))
    total = used(stem, GAP)
    print("%8s %10s %10s %9s %9s" % ("length", "stem mm2", "free mm2", "used", "routing"))
    chosen, length = None, START_STEM
    while length <= MAX_STEM + 1e-9:
        free = stem_free(length)[0]
        left = 1 - total / free
        ok = left >= ROUTING_ALLOWANCE
        print("%6.0f mm %10.0f %10.0f %7.1f %% %7.1f %%%s" % (length, STEM_WIDTH * length, free, 100 * total / free,
                                                             100 * left, "  meets" if ok else "  OVER"))
        if ok and chosen is None:
            chosen = length
        if chosen is not None and length >= chosen + 2 * STEP:
            break
        length += STEP
    print()
    if chosen is None:
        print("no stem length up to %.0f mm leaves %d %% for routing: OVER" % (MAX_STEM, round(100 * ROUTING_ALLOWANCE)))
        return 1
    free, rect, edge, band, strain = stem_free(chosen)
    g = geometry(chosen)
    print("Stem length: %.0f mm (smallest in %.0f mm steps meeting the allowance)" % (chosen, STEP))
    print("  stem %.0f mm2; taken out: edges %.0f, grip bands %.0f, strain slot %.0f; free %.0f mm2; parts with gap "
          "%.0f mm2 = %.1f %%, routing %.1f %%" % (rect, edge, band, strain, free, total, 100 * total / free,
                                                   100 * (1 - total / free)))
    tip_back = TIP_RADIUS / math.sin(math.radians(18)) - TIP_RADIUS
    side = STAR_WIDTH - 2 * tip_back * math.cos(math.radians(18))
    print("  board as cut (tips rounded): %.1f mm tall (top tip y = %.2f, stem bottom y = %.2f), %.1f mm wide; "
          "%.0f mm and %.1f mm across the sharp lines" % (g["bottom_y"] + r_out - tip_back, -r_out + tip_back,
                                                          g["bottom_y"], side, STAR_WIDTH, g["bottom_y"] + r_out))
    print("Left out: the ceramic parts' 5 mm keep-out round the slots and the neck band (only ceramic parts are "
          "kept out, and resistors, ICs and test pads may sit there); the jack's plug outside the outline (the jack "
          "points down out of the bottom edge, so no strip is kept on the board); silkscreen; the floor plan's "
          "channels (BR-04-08)")
    print()
    print("Floor plan (BR-04-10): the stem's zones, parts with gap %.1f mm against the zone's free area (inside the "
          "0.5 mm edge strip, less the grip bands, the slot keep-outs and J101's courtyard box; grid %.1f mm)"
          % (GAP, 0.2))
    zb = zone_budget(chosen, plist)
    print("%-8s %9s %9s %7s %8s  %s" % ("zone", "free mm2", "parts", "fill", "routing", "parts"))
    for name, free, need, fill, refs in zb:
        print("%-8s %9.0f %9.0f %6.1f %% %6.1f %%  %s" % (name, free, need, 100 * fill, 100 * (1 - fill),
                                                       " ".join(sorted(refs, key=hwcommon.ref_key))))
    tf, tn = sum(z[1] for z in zb), sum(z[2] for z in zb)
    print("%-8s %9.0f %9.0f %6.1f %% %6.1f %%" % ("stem", tf, tn, 100 * tn / tf, 100 * (1 - tn / tf)))
    stray = [p[0] for p in plist if zone_of(p[0]) is None]
    counted = set(r for z in zb for r in z[4]) | {"J101"}
    lost = [p[0] for p in stem if p[0] not in counted]
    print("parts with no zone: %s; stem parts in no stem zone: %s" % (", ".join(stray) or "none", ", ".join(lost) or "none"))
    star_refs = [p for p in plist if zone_of(p[0]) in ("STAR_LEDS", "TH201_SPOT")]
    print("STAR_LEDS and TH201_SPOT: %d parts, with gap %.0f mm2 over two faces of %.0f mm2 (%.1f %%)"
          % (len(star_refs), used(star_refs, GAP), 2 * hollow, 100 * used(star_refs, GAP) / (2 * hollow)))
    zone_ok = not stray and not lost
    bad_bp = bypass_check()
    print("bypass (DC-204): %d rows (the last covers C801 to C850); each capacitor on its pin's net and in its IC's "
          "zone: %s" % (len(BYPASS), "; ".join(bad_bp) or "yes"))
    for zone, cap, pin, net, spot, order in BYPASS:
        print("  %-9s %-13s %-17s %-15s entry %s" % (zone, cap, pin, net, order or "-"))
    zone_ok = zone_ok and not bad_bp
    try:
        with open(FLOORPLAN) as f:
            on_disk = f.read()
    except OSError:
        on_disk = ""
    same = on_disk == floorplan_csv(chosen)
    print("design/floorplan.csv: %s" % ("matches this script's floor plan" if same else
                                        "DIFFERS from this script's floor plan (run with --write-floorplan)"))
    return 0 if fit_ok and led_ok and zone_ok and same else 1


if __name__ == "__main__":
    sys.exit(main())
