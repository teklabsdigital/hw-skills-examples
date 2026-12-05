"""Footprint check: every pad of the footprints the drawn frames use (Power input, Buck 5V: BR-03-02; 3V3
supply, SWD header, User controls, LED data buffer: BR-03-08; LED chain, Microcontroller: BR-03-10; the
through-hole jack and its plated slots and peg hole: BR-04-08), read from the .kicad_mod file, printed beside
the maker's drawing figure, and compared. Written here (BR-03-02, extended BR-03-08 and BR-03-10), Python 3 standard
library only.

    python3 scripts/checks/footprint_check.py [--root DIR]      check; exit 1 on a difference over 0.01 mm
    python3 scripts/checks/footprint_check.py --self-test       planted faults: each must be caught

The drawing figures are typed here from the compliance rows (not read from scripts/footprints.py), so a
slip in either place shows. "match" entries must agree pad for pad (project footprints made from the
drawing, DC-120). "compare" entries are stock KiCad footprints: each difference from the maker's suggested
land pattern is printed and listed, and fails only when a pad is missing or the pitch differs.
"""
import argparse
import os
import re
import sys

KICAD_FP = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/footprints"
HALF = lambda outside, gap: (outside + gap) / 4.0     # pad centre from outside-to-outside and gap  # noqa: E731

# footprint: (mode, {pad: (x, y, w, h)}, source); pads given as the drawing gives them, centre and size in mm
DRAWING = {
    "blinky:DC-044D-2.5A-2.0-SMT": ("match", {
        "2": (1.00, -7.00, 2.00, 3.00),     # depth 6.80 from the rear edge, body centre 5.80; 5.50 + 3.00 / 2 from the axis
        "3": (4.60, -7.00, 2.00, 3.00),     # depth 10.40
        "4": (4.60, 4.50, 2.00, 3.00),      # depth 10.40, other side; inner edge 3.00 (reading)
    }, "DS-820 (P.C.B LAYOUT: 3-2.00 x 3.00, 6.80, 10.40, 5.50, 4.80)"),
    # BR-04-08: the through-hole jack (DC-193). Drawing frame: front face on the layout's top line, depth down,
    # lateral X right; footprint x = depth - 5.80, y = -X. Pad sizes are own figures (slot + ring), checked below
    "blinky:DC-044A-2.5A-2.0": ("match", {
        "4": (10.50 - 5.80, 3.40, 2.60, 1.60),      # 10.50 behind the front, 3.40 left of the axis
        "3": (10.50 - 5.80, 0.00, 2.60, 1.60),      # on the axis
        "2": (10.50 - 5.80, -5.20, 2.60, 1.60),     # 5.20 right of the axis
        "5": [(3.00 - 5.80, 3.65, 2.80, 1.40), (3.00 - 5.80, -6.15, 2.80, 1.40)],   # cover lugs 3.65 and 6.15
    }, "DS-1554 (P.C.B layout: 3-1.6x0.8 at 10.50, 3.40, 5.20; 2-2.0x0.5 at 3.00, 3.65, 6.15; 2.0x2.0 at 4.10)"),
    "blinky:L_Bourns_SRP1038A": ("match", {
        "1": (-HALF(13.6, 5.4), 0.0, (13.6 - 5.4) / 2, 3.5),
        "2": (HALF(13.6, 5.4), 0.0, (13.6 - 5.4) / 2, 3.5),
    }, "DS-1064 (13.6 outside, 5.4 gap, 3.5 high)"),
    "blinky:Fuse_Littelfuse_1812L": ("match", {
        "1": (-HALF(3.45 + 2 * 1.78, 3.45), 0.0, 1.78, 3.15),
        "2": (HALF(3.45 + 2 * 1.78, 3.45), 0.0, 1.78, 3.15),
    }, "DS-861 (1.78 x 3.15, 3.45 between inner edges)"),
    "Package_SO:Diodes_SO-8EP": ("match", dict(
        [(str(i + 1), (-(6.5 - 1.505) / 2, -1.905 + 1.27 * i, 1.505, 0.802)) for i in range(4)]
        + [(str(8 - i), ((6.5 - 1.505) / 2, -1.905 + 1.27 * i, 1.505, 0.802)) for i in range(4)]
        + [("9", (0.0, 0.0, 2.613, 3.502))]),
        "DS-234 and DS-250 (C 1.270, X 0.802, X1 3.502, Y 1.505, Y1 2.613, Y2 6.500)"),
    "Diode_SMD:D_SMA:SS34": ("compare", {
        "1": (-3.93 / 2, 0.0, 1.52, 1.68), "2": (3.93 / 2, 0.0, 1.52, 1.68),
    }, "DS-887 (A 1.68, B 1.52, C 3.93, D 2.41, E 5.45)"),
    "Diode_SMD:D_SMA:SMAJ24A": ("compare", {
        "1": (-(2.30 / 2 + 2.10 / 2), 0.0, 2.10, 1.80), "2": (2.30 / 2 + 2.10 / 2, 0.0, 2.10, 1.80),
    }, "DS-941 (I 1.800 min length, J 2.100 min width, K 2.300 max gap; reading: width along the body)"),
    # BR-03-08 frames
    "blinky:SOT-89-3_TabNoNet": ("match", {
        "1": (-1.95, -1.5, 1.3, 0.9), "2": (-1.8625, 0.0, 1.475, 0.9), "3": (-1.95, 1.5, 1.3, 0.9),
        "tab": ((-0.825 + 2.0) / 2, 0.0, 2.0 + 0.825, 2 * 0.8665),
    }, "no maker land (DS-589): KiCad 10 SOT-89-3 pads 1 to 3; its tab polygon x -1.125 to 2.0, y +/-0.8665, "
       "less 0.30 mm at the lead end (DC-090)"),
    "blinky:PinHeader_2x05_P1.27mm_Amphenol_20021121": ("match", dict(
        [(str(2 * r + 1), (-(6.30 + 2.40) / 4, -2.54 + 1.27 * r, (6.30 - 2.40) / 2, 0.76)) for r in range(5)]
        + [(str(2 * r + 2), ((6.30 + 2.40) / 4, -2.54 + 1.27 * r, (6.30 - 2.40) / 2, 0.76)) for r in range(5)]),
        "DS-1039 (0.76 wide, 1.27 pitch, 6.30 outside, 2.40 inside), DS-1036 (odd pins one row)"),
    "blinky:SW_SPDT_Shouhan_MSK12C02_T4": ("match", {
        "1": (-2.25, -(2.6 - 1.3 / 2), 0.6, 1.3), "2": (0.75, -(2.6 - 1.3 / 2), 0.6, 1.3),
        "3": (2.25, -(2.6 - 1.3 / 2), 0.6, 1.3),
        "4": [(sx * (8.4 + 6.3) / 4, sy * 2.2 / 2, (8.4 - 6.3) / 2, 0.7) for sx in (-1, 1) for sy in (-1, 1)],
    }, "DS-1010 (terminals 0.6 x 1.3 at 1.5 and 3 pitch, 0.75 off centre, end 2.6 from the tab line; tabs "
       "1.05 x 0.7, 8.4 outside, 6.3 inside, 2.2 apart), drawing turned 180 degrees"),
    "blinky:SW_Push_XKB_TS-1187A_ABCD": ("match", {
        "A": (-(7.0 + 5.0) / 4, -(4.5 + 3.0) / 4, (7.0 - 5.0) / 2, (4.5 - 3.0) / 2),
        "B": ((7.0 + 5.0) / 4, -(4.5 + 3.0) / 4, (7.0 - 5.0) / 2, (4.5 - 3.0) / 2),
        "C": (-(7.0 + 5.0) / 4, (4.5 + 3.0) / 4, (7.0 - 5.0) / 2, (4.5 - 3.0) / 2),
        "D": ((7.0 + 5.0) / 4, (4.5 + 3.0) / 4, (7.0 - 5.0) / 2, (4.5 - 3.0) / 2),
    }, "DS-1031 (7.0 outside, 5.0 inside across; 4.5 outside, 3.0 inside down), letters DS-1022"),
    "Diode_SMD:D_SOD-323_HandSoldering": ("compare", {
        "1": (-2.2 / 2, 0.0, 0.6, 0.6), "2": (2.2 / 2, 0.0, 0.6, 0.6),
    }, "PESD5V0U1UA Fig. 7 p8, reflow footprint (lands 0.6 x 0.6 at 2.2 centres; pin 1 K, Table 2)"),
    # BR-03-10 frames: LED chain and Microcontroller
    "blinky:LED_SK6805MICRO-J_2.7x2.4mm": ("match", {
        "2": (-(1.2 / 2 + 0.75 / 2), -(0.9 / 2 + 0.4 / 2), 0.75, 0.4),   # DIN top left
        "1": ((1.2 / 2 + 0.75 / 2), -(0.9 / 2 + 0.4 / 2), 0.75, 0.4),    # GND top right
        "3": (-(1.2 / 2 + 0.75 / 2), (0.9 / 2 + 0.4 / 2), 0.75, 0.4),    # VDD bottom left
        "4": ((1.2 / 2 + 0.75 / 2), (0.9 / 2 + 0.4 / 2), 0.75, 0.4),     # DOUT bottom right
    }, "DS-651 (pads 0.75 x 0.4, 1.2 between columns, 0.9 between rows), top view DS-648"),
    "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm": ("compare", dict(
        [(str(i + 1), (-(7.10 + 4.40) / 4, -2.925 + 0.65 * i, (7.10 - 4.40) / 2, 0.40)) for i in range(10)]
        + [(str(20 - i), ((7.10 + 4.40) / 4, -2.925 + 0.65 * i, (7.10 - 4.40) / 2, 0.40)) for i in range(10)]),
        "DS-1314 (Figure 35 p88: 1.35 x 0.40 pads, 0.65 pitch, 7.10 outside, 4.40 inside), drawing turned 90 "
        "degrees, pin 1 top left"),
}

# plated slots: the maker's hole (length, width) each drill must be at least, and the ring each pad must keep
# round its drill (design/fab-capabilities.csv pth_annular, 2 oz: 0.254 mm)
DRILLS = {
    "blinky:DC-044A-2.5A-2.0": {"2": (1.6, 0.8), "3": (1.6, 0.8), "4": (1.6, 0.8), "5": (2.0, 0.5)},
}
RING_MIN = 0.254
# non-plated holes: the least diameter that passes the part's peg
NPTH_MIN = {
    "blinky:DC-044A-2.5A-2.0": [2.12],      # peg 1.40 + 0.10 square, its diagonal (DS-1555, DS-1556)
}

# footprints of the drawn frames with no maker land pattern read: printed, never passed silently
NOT_CHECKED = {
    "Package_TO_SOT_SMD:SC-74A-5_1.55x2.9mm_P0.95mm": "U701 74AHCT1G125GV (SOT753): no land pattern row; the "
    "datasheet gives the SOT753 outline only and the maker's footprint document was not read (BR-03-08)",
}


def pads_of(path):
    text = open(path, encoding="utf-8").read()
    out = {}
    for m in re.finditer(r'\(pad "([^"]*)" (smd|thru_hole|np_thru_hole) \w+\s*\(at ([-\d.]+) ([-\d.]+)[^)]*\)\s*'
                         r'\(size ([-\d.]+) ([-\d.]+)\)', text):
        if m.group(1):
            out.setdefault(m.group(1), []).append(tuple(float(m.group(i)) for i in (3, 4, 5, 6)))
    return out


def holes_of(path):
    """{pad: [(drill length, drill width, pad w, pad h)]} for plated pads, and [drill] for non-plated ones."""
    text = open(path, encoding="utf-8").read()
    plated, npth = {}, []
    for m in re.finditer(r'\(pad "([^"]*)" (thru_hole|np_thru_hole) \w+\s*\(at [^)]*\)\s*'
                         r'\(size ([-\d.]+) ([-\d.]+)\)\s*\(drill (?:oval )?([-\d.]+)(?: ([-\d.]+))?\)', text):
        w, h, a = float(m.group(3)), float(m.group(4)), float(m.group(5))
        b = float(m.group(6)) if m.group(6) else a
        if m.group(2) == "thru_hole":
            plated.setdefault(m.group(1), []).append((a, b, w, h))
        else:
            npth.append(a)
    return plated, npth


def check_holes(root, drills=None, npth_min=None, out=print, ring_min=RING_MIN):
    drills = DRILLS if drills is None else drills
    npth_min = NPTH_MIN if npth_min is None else npth_min
    fails = []
    for fp in sorted(set(drills) | set(npth_min)):
        path = path_of(fp, root)
        if not os.path.isfile(path):
            fails.append("%s: footprint file not found" % fp)
            continue
        plated, npth = holes_of(path)
        for num, (ml, mw) in sorted(drills.get(fp, {}).items()):
            if num not in plated:
                fails.append("%s pad %s: no plated hole" % (fp, num))
            for a, b, w, h in plated.get(num, []):
                ring = min((w - a) / 2, (h - b) / 2)
                ok = a >= ml - 1e-6 and b >= mw - 1e-6 and ring >= ring_min - 1e-6
                out("  %s pad %s: drill %.2f x %.2f (maker %.2f x %.2f), ring %.3f (least %.3f)  %s"
                    % (fp, num, a, b, ml, mw, ring, ring_min, "ok" if ok else "FAIL"))
                if not ok:
                    fails.append("%s pad %s: drill %.2f x %.2f under the maker's %.2f x %.2f or ring %.3f under %.3f"
                                 % (fp, num, a, b, ml, mw, ring, ring_min))
        for least in npth_min.get(fp, []):
            fit = [d for d in npth if d >= least - 1e-6]
            out("  %s non-plated holes %s: least %.2f  %s" % (fp, npth, least, "ok" if fit else "FAIL"))
            if not fit:
                fails.append("%s: no non-plated hole of %.2f mm or more for the peg" % (fp, least))
    return fails


def path_of(fp, root):
    lib, name = fp.split(":")[:2]
    if lib == "blinky":
        return os.path.join(root, "hardware", "blinky.pretty", name + ".kicad_mod")
    return os.path.join(KICAD_FP, lib + ".pretty", name + ".kicad_mod")


def check(root, drawing=DRAWING, out=print):
    fails = []
    for fp, (mode, want, source) in drawing.items():
        path = path_of(fp, root)
        out("%s (%s; %s)" % (fp, mode, source))
        if not os.path.isfile(path):
            fails.append("%s: footprint file not found" % fp)
            continue
        have = pads_of(path)
        for num in sorted(set(have) | set(want), key=lambda s: (len(s), s)):
            got = sorted(have.get(num, []))
            # a pad number may repeat (joined mounting tabs): the drawing then gives a list, compared in order
            exp = want.get(num)
            exp = sorted(exp) if isinstance(exp, list) else ([exp] if exp else [])
            if not exp or len(got) != len(exp):
                fails.append("%s pad %s: %d in the footprint, %d in the drawing" % (fp, num, len(got), len(exp)))
                continue
            for g, d in zip(got, exp):
                off = [w for w, a, b in zip(("x", "y", "width", "height"), g, d) if abs(a - b) > 0.01]
                # a stock footprint may be turned: compare sizes either way round
                if mode == "compare" and off and abs(g[2] - d[3]) <= 0.01 and abs(g[3] - d[2]) <= 0.01:
                    off = [w for w in off if w in ("x", "y")]
                out("  pad %-3s footprint %7.3f %7.3f %6.3f x %-6.3f  drawing %7.3f %7.3f %6.3f x %-6.3f  %s"
                    % ((num,) + g + tuple(d) + ("same" if not off else "differs: " + ", ".join(off),)))
                if off and mode == "match":
                    fails.append("%s pad %s: %s differ from the drawing" % (fp, num, ", ".join(off)))
                elif off:
                    out("    listed: the stock footprint differs from the maker's land pattern (%s)" % ", ".join(off))
        if mode == "compare":
            xs = sorted(v[0][0] for v in have.values())
            dx = sorted(v[0] for v in want.values())
            out("  pad centre spacing: footprint %.3f, drawing %.3f" % (xs[-1] - xs[0], dx[-1] - dx[0]))
    for fp, why in NOT_CHECKED.items():
        out("%s (not checked: %s)" % (fp, why))
    return fails


def self_test(root):
    import copy
    results = []
    quiet = lambda *a: None  # noqa: E731
    results.append(("as drawn passes", check(root, out=quiet) == []))
    planted = copy.deepcopy(DRAWING)
    m, want, s = planted["blinky:L_Bourns_SRP1038A"]
    want["1"] = (want["1"][0] + 0.2,) + want["1"][1:]                    # pad moved 0.2 mm
    results.append(("moved inductor pad caught", any("L_Bourns" in f for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    planted["blinky:DC-044D-2.5A-2.0-SMT"][1]["5"] = (0, 0, 1, 1)        # a pad the footprint lacks
    results.append(("missing jack pad caught", any("pad 5" in f for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    planted["blinky:Fuse_Littelfuse_1812L"][1]["2"] = (2.615, 0.0, 1.125, 3.4)   # KiCad's stock 1812 pad size
    results.append(("wrong fuse pad size caught", any("Fuse" in f for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    planted["blinky:SW_SPDT_Shouhan_MSK12C02_T4"][1]["4"].pop()          # one tab fewer in the drawing
    results.append(("extra tab pad caught", any("MSK12C02" in f and "pad 4" in f
                                                for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    t = planted["blinky:SW_SPDT_Shouhan_MSK12C02_T4"][1]["4"]
    t[0] = (t[0][0], t[0][1] + 0.3) + t[0][2:]                            # one tab moved 0.3 mm
    results.append(("moved tab pad caught", any("MSK12C02" in f for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    planted["blinky:PinHeader_2x05_P1.27mm_Amphenol_20021121"][1]["2"] = (-2.175, -2.54, 1.95, 0.76)  # rows swapped
    results.append(("header pin 2 on the wrong row caught", any("Amphenol" in f for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    planted["blinky:SOT-89-3_TabNoNet"][1]["tab"] = (0.0, 0.0, 3.25, 1.733)     # tab land run into pad 2
    results.append(("tab land size caught", any("TabNoNet" in f for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    del planted["blinky:SW_Push_XKB_TS-1187A_ABCD"][1]["D"]              # a pad the drawing lacks
    results.append(("extra button pad caught", any("TS-1187A" in f and "pad D" in f
                                                   for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    w = planted["blinky:LED_SK6805MICRO-J_2.7x2.4mm"][1]
    w["1"], w["2"] = w["2"], w["1"]                                       # GND and DIN swapped (KiCad's pad 1 corner)
    results.append(("LED pads 1 and 2 swapped caught", any("SK6805" in f for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRAWING)
    w = planted["blinky:LED_SK6805MICRO-J_2.7x2.4mm"][1]
    w["3"] = (-1.0, 0.65, 1.0, 0.6)                                       # KiCad's stock pad size and place
    results.append(("LED stock pad size caught", any("SK6805" in f for f in check(root, planted, quiet))))
    # BR-04-08: the through-hole jack
    results.append(("jack holes as drawn pass", check_holes(root, out=quiet) == []))
    planted = copy.deepcopy(DRAWING)
    planted["blinky:DC-044A-2.5A-2.0"][1]["2"] = (4.70, 5.20, 2.60, 1.60)  # contact 2 on the wrong side
    results.append(("jack contact 2 mirrored caught", any("DC-044A" in f for f in check(root, planted, quiet))))
    planted = copy.deepcopy(DRILLS)
    planted["blinky:DC-044A-2.5A-2.0"]["5"] = (2.0, 0.7)                  # lug slot under a wider maker slot
    results.append(("jack lug drill too small caught", any("pad 5" in f for f in check_holes(root, planted, out=quiet))))
    planted = copy.deepcopy(DRILLS)
    planted["blinky:DC-044A-2.5A-2.0"]["3"] = (2.2, 0.8)                  # a maker slot longer than the drill
    results.append(("jack contact drill too short caught", any("pad 3" in f for f in check_holes(root, planted, out=quiet))))
    results.append(("jack pad ring under the fab's caught",
                    any("ring" in f for f in check_holes(root, out=quiet, ring_min=0.45))))
    results.append(("jack peg hole too small caught",
                    any("peg" in f for f in check_holes(root, npth_min={"blinky:DC-044A-2.5A-2.0": [2.3]}, out=quiet))))
    for name, ok in results:
        print("%-38s %s" % (name, "pass" if ok else "FAIL"))
    return 0 if all(ok for _, ok in results) else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir))
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    if a.self_test:
        return self_test(root)
    fails = check(root)
    print("plated slots and peg holes (BR-04-08)")
    fails += check_holes(root)
    for f in fails:
        print("FAIL " + f)
    print("footprint_check: %s" % ("pass" if not fails else "FAIL (%d)" % len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
