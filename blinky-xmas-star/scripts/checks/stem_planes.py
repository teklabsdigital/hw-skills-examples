"""Project check: the back ground plane under the stem is one piece with no neck under 2.0 mm (DC-229, DC-230).

    python3 scripts/checks/stem_planes.py [--project DIR] [--board FILE] [--y-top MM] [--neck MM]

The rows CN-040, CN-072, CN-101 and CN-103 are scoped to the stem by DC-229 (their datasheet sources speak of the
ground under the stem's parts); CN-121 holds the star. board_check.py's plane_one_piece has no area clip, so this
check runs the same neck test on the B.Cu fill of zone GND_B clipped to the stem: board x 84 to 116, from y-top
(default 136.0, the junction) down to the board's foot. It uses board_check's raster, erode and pieces helpers
unchanged; the fill is shrunk by half the neck, and pieces under (neck/4)^2 mm2 are crumbs between holes, not
counted, as in board_check. It reads the fills saved in the board file (run after a build, which pours them).

The board is <name>.kicad_pcb in the project's KiCad folder (hardware/) unless --board names one.
Exit codes: 0 one piece; 1 more than one piece; 2 bad input (no board, no zone GND_B, no B.Cu fill).

Written in this project: BR-04-20 wrote it (FD-564). It uses the project's hwskills/board_check.py, read only.
"""
import argparse
import glob
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hwskills"))
import board_check as bc  # noqa: E402

X_LO, X_HI, Y_FOOT = 84.0, 116.0, 231.5


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", default=os.path.dirname(os.path.dirname(HERE)))
    ap.add_argument("--board")
    ap.add_argument("--y-top", type=float, default=136.0)
    ap.add_argument("--neck", type=float, default=2.0)
    a = ap.parse_args()
    path = a.board
    if not path:
        found = sorted(glob.glob(os.path.join(a.project, "hardware", "*.kicad_pcb")))
        path = found[0] if found else None
    if not path or not os.path.isfile(path):
        print("no board file (give --board)")
        return 2
    b = bc.Board(path)
    zs = [z for z in b.zones if z["name"] == "GND_B"]
    if not zs or not zs[0]["fills"].get("B.Cu"):
        print("no zone GND_B with a B.Cu fill in %s (pour it first)" % path)
        return 2
    fills = zs[0]["fills"]["B.Cu"]
    neck = a.neck
    box = (0.0, a.y_top, 200.0, Y_FOOT)        # from x 0 so no span starts left of the box (raster's c0 >= 0) ...
    step = max(0.01, min(0.05, neck / 8.0))
    k = max(1, int(round(neck / 2.0 / step)))
    c_lo, c_hi = int(X_LO / step), int(X_HI / step)               # ... then masked to the stem's columns
    mask = ((1 << (c_hi - c_lo)) - 1) << c_lo
    whole = [m & mask for m in bc.raster([s.pts for s in fills], box, step)]
    area = sum(bin(m).count("1") for m in whole) * step * step
    print("GND_B on B.Cu, clipped to x %.0f to %.0f, y %.2f to %.2f: %.1f mm2 of fill, %d fill polygons in the zone"
          % (X_LO, X_HI, box[1], box[3], area, len(fills)))
    print("unshrunk: %d pieces" % len(bc.pieces(whole)))
    found = bc.pieces(bc.erode(whole, k))
    crumb = (neck / 4.0) ** 2
    parts = [(n * step * step, bb) for n, bb in found if n * step * step >= crumb]
    print("shrunk by half of neck:%s mm: %d pieces (%d crumbs under %.3f mm2 not counted)" % (
        neck, len(parts), len(found) - len(parts), crumb))
    for ar, (r0, c0, r1, c1) in parts[:8]:
        print("  piece %.1f mm2 at (%.2f, %.2f)-(%.2f, %.2f)" % (
            ar, box[0] + c0 * step, box[1] + r0 * step, box[0] + (c1 + 1) * step, box[1] + (r1 + 1) * step))
    ok = len(parts) == 1
    print("stem verdict: %s" % ("PASS, one piece" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
