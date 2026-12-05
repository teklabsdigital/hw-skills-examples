#!/usr/bin/env python3
"""extract_leds.py - read the 50 LED positions and the board outline from
the KiCad board file, for the visual previewer (Python 3 standard library
only; the board file is only read).

    python3 sim/extract_leds.py BOARD.kicad_pcb INSTRUCTIONS.md OUT.json

How the chain index is found (instructions.md, "LED chain" / the LED map):
  1. Every footprint D801..D850 gives its reference, position (at x y
     angle, millimetres, KiCad's top view: x right, y down) and its copper
     layer (F.Cu = front, B.Cu = back).
  2. The chain is traced by the nets: the first LED is the one whose pad 2
     (DIN) is on the net /LED_DIN; the next is the LED whose DIN net is the
     previous LED's pad 4 (DOUT) net, and so on. Pad 2 = DIN and pad 4 =
     DOUT are as the footprint's own description states (SK6805MICRO-J,
     DS-648, DS-651).
  3. Cross-checks, printed and stored in the JSON:
     - the net order against the D-number order (D801 first ...);
     - chain LEDs 1..25 are on the front and 26..50 on the back;
     - LED 25 + q is the back LED behind front LED 26 - q (nearest front
       LED in the board plane);
     - five LEDs per star point with the third at the tip (farthest from
       the star centre).
"""
import json
import math
import re
import sys


def tokenize(text):
    tok = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')
    for m in tok.finditer(text):
        yield m.group(0)


def parse(text):
    stack = [[]]
    for t in tokenize(text):
        if t == "(":
            stack.append([])
        elif t == ")":
            done = stack.pop()
            stack[-1].append(done)
        elif t.startswith('"'):
            stack[-1].append(t[1:-1].replace('\\"', '"'))
        else:
            stack[-1].append(t)
    return stack[0][0]


def child(node, name):
    for c in node:
        if isinstance(c, list) and c and c[0] == name:
            return c
    return None


def children(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def arc_points(start, mid, end, n=16):
    (x1, y1), (x2, y2), (x3, y3) = start, mid, end
    d = 2 * (x1 * (y2 - y3) + x2 * (y3 - y1) + x3 * (y1 - y2))
    if abs(d) < 1e-12:
        return [start, end]
    ux = ((x1 * x1 + y1 * y1) * (y2 - y3) + (x2 * x2 + y2 * y2) * (y3 - y1) +
          (x3 * x3 + y3 * y3) * (y1 - y2)) / d
    uy = ((x1 * x1 + y1 * y1) * (x3 - x2) + (x2 * x2 + y2 * y2) * (x1 - x3) +
          (x3 * x3 + y3 * y3) * (x2 - x1)) / d
    r = math.hypot(x1 - ux, y1 - uy)
    a1 = math.atan2(y1 - uy, x1 - ux)
    a2 = math.atan2(y2 - uy, x2 - ux)
    a3 = math.atan2(y3 - uy, x3 - ux)

    def ccw(a, b):
        return (b - a) % (2 * math.pi)
    # go from a1 to a3 through a2
    if ccw(a1, a2) <= ccw(a1, a3):
        sweep = ccw(a1, a3)
    else:
        sweep = -ccw(a3, a1)
    return [(ux + r * math.cos(a1 + sweep * i / n), uy + r * math.sin(a1 + sweep * i / n))
            for i in range(n + 1)]


def main():
    board, instr, out = sys.argv[1:4]
    root = parse(open(board, encoding="utf-8").read())
    leds = {}
    for fp in children(root, "footprint"):
        ref = None
        for p in children(fp, "property"):
            if len(p) > 2 and p[1] == "Reference":
                ref = p[2]
        if ref is None or not re.fullmatch(r"D8[0-9][0-9]", ref):
            continue
        n = int(ref[1:])
        if not 801 <= n <= 850:
            continue
        at = child(fp, "at")
        layer = child(fp, "layer")[1]
        pads = {}
        for pad in children(fp, "pad"):
            net = child(pad, "net")
            if net is not None:
                pads[pad[1]] = net[-1]
        leds[ref] = {
            "ref": ref,
            "x": float(at[1]),
            "y": float(at[2]),
            "angle": float(at[3]) if len(at) > 3 else 0.0,
            "side": "front" if layer == "F.Cu" else "back",
            "layer": layer,
            "din": pads.get("2"),
            "dout": pads.get("4"),
        }
    if len(leds) != 50:
        sys.exit(f"expected 50 LEDs D801..D850, found {len(leds)}")

    # Chain by nets.
    by_din = {}
    for ref, d in leds.items():
        by_din.setdefault(d["din"], []).append(ref)
    chain = []
    net = "/LED_DIN"
    while net in by_din:
        if len(by_din[net]) != 1:
            sys.exit(f"net {net} feeds {by_din[net]}")
        ref = by_din[net][0]
        if ref in chain:
            sys.exit("loop in the LED chain")
        chain.append(ref)
        net = leds[ref]["dout"]
    if len(chain) != 50:
        sys.exit(f"chain traced from /LED_DIN covers {len(chain)} LEDs, not 50")
    last_dout = leds[chain[-1]]["dout"]

    # Outline (Edge.Cuts lines and arcs at board level).
    outline = []
    for kind in ("gr_line", "gr_arc"):
        for g in children(root, kind):
            lay = child(g, "layer")
            if lay is None or lay[1] != "Edge.Cuts":
                continue
            s = child(g, "start")
            e = child(g, "end")
            p0 = (float(s[1]), float(s[2]))
            p1 = (float(e[1]), float(e[2]))
            if kind == "gr_line":
                pts = [p0, p1]
            else:
                m = child(g, "mid")
                pts = arc_points(p0, (float(m[1]), float(m[2])), p1)
            outline.append([[round(x, 4), round(y, 4)] for x, y in pts])

    # Cross-checks.
    checks = {}
    d_order = sorted(leds, key=lambda r: int(r[1:]))
    checks["chain_equals_D_number_order"] = chain == d_order
    checks["front_1_to_25_back_26_to_50"] = all(
        leds[r]["side"] == ("front" if i < 25 else "back") for i, r in enumerate(chain))
    fx = [leds[r]["x"] for r in chain[:25]]
    fy = [leds[r]["y"] for r in chain[:25]]
    cx = sum(fx) / 25.0
    cy = sum(fy) / 25.0
    behind_ok = True
    worst = 0.0
    for q in range(1, 26):
        back = leds[chain[25 + q - 1]]
        dist = [(math.hypot(back["x"] - leds[r]["x"], back["y"] - leds[r]["y"]), i + 1)
                for i, r in enumerate(chain[:25])]
        dmin, nearest = min(dist)
        partner = 26 - q
        dp = next(dd for dd, i in dist if i == partner)
        worst = max(worst, dp)
        if nearest != partner:
            behind_ok = False
    checks["back_25_plus_q_behind_front_26_minus_q"] = behind_ok
    checks["largest_front_back_partner_distance_mm"] = round(worst, 2)
    radius = [math.hypot(leds[r]["x"] - cx, leds[r]["y"] - cy) for r in chain[:25]]
    tips = [3 + 5 * k for k in range(5)]
    tip_ok = all(radius[t - 1] == max(radius[5 * k:5 * k + 5]) for k, t in enumerate(tips))
    checks["third_of_each_five_is_the_tip"] = tip_ok
    # Direction round the outline as seen from the front (y down on screen).
    ang = [math.atan2(leds[r]["y"] - cy, leds[r]["x"] - cx) for r in chain[:25]]
    turn = sum(((ang[i + 1] - ang[i] + math.pi) % (2 * math.pi)) - math.pi for i in range(24))
    checks["front_direction_seen_from_front"] = "clockwise" if turn > 0 else "anticlockwise"
    checks["instructions_md_has_led_map"] = "LED map" in open(instr, encoding="utf-8").read()

    result = {
        "source": "hardware/blinky.kicad_pcb (footprints D801-D850, Edge.Cuts)",
        "method": ("chain order traced by nets: /LED_DIN into pad 2 (DIN), pad 4 (DOUT) into the "
                   "next LED's pad 2; cross-checked against D-number order and the LED map in "
                   "firmware/instructions.md"),
        "units": "mm, KiCad top view (x right, y down); back LEDs are mirrored in x for the view "
                 "from behind by the previewer",
        "chain_end_net": last_dout,
        "centre": [round(cx, 4), round(cy, 4)],
        "checks": checks,
        "leds": [dict(chain=i + 1, ref=r, x=leds[r]["x"], y=leds[r]["y"], angle=leds[r]["angle"],
                      side=leds[r]["side"]) for i, r in enumerate(chain)],
        "outline": outline,
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=1)
        f.write("\n")
    print(f"extract_leds: 50 LEDs, chain {chain[0]} -> {chain[-1]} (end net {last_dout}), "
          f"{len(outline)} outline pieces -> {out}")
    for k, v in checks.items():
        print(f"  {k}: {v}")
    bad = [k for k in ("front_1_to_25_back_26_to_50", "back_25_plus_q_behind_front_26_minus_q",
                       "third_of_each_five_is_the_tip") if not checks[k]]
    if bad:
        print("  WARNING: LED map check failed: " + ", ".join(bad))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
