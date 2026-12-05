"""Tests for design/calcs/stackup.py (BR-04-27): pinned outputs from a fixed geometry, the methods against their
published examples, and one planted case per verdict kind (inside, at the margin, outside).

    python3 design/calcs/stackup_test.py

The fixed geometry is the routed board as read by BR-04-27 (board meaning hash 4added8d5b3c1479), trimmed to the
fields stackup.py reads; the vias are given by count. Standard library only; writes nothing. Exit 0 when every test
passes, 1 otherwise.
"""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stackup as s  # noqa: E402
import stackup_geometry as sg  # noqa: E402  (BR-04-32: scan_split; pcbnew only where it imports)


def vias(n_star=0, n_buck=0, n_other=0):
    return ([{"on_star": True, "in_buck_gnd": False}] * n_star + [{"on_star": False, "in_buck_gnd": True}] * n_buck
            + [{"on_star": False, "in_buck_gnd": False}] * n_other)


def net(w, length, v=None, tracks=None):
    return {"min_width": w, "total_length": length, "tracks": tracks or {}, "vias": v or []}


def zone(name_net, layer, area, split):
    return {"net": name_net, "layer": layer, "area": area, "pieces": 1, "significant_pieces": 1, "split_width": split}


FIXED = {
    "board_file": "fixture.kicad_pcb",
    "board_sha256": "0" * 64,
    "board_thickness": 1.6,
    "nets": {
        "/VIN_LEAD": net(0.5, 2.968), "/VIN_JACK": net(0.5, 3.415), "/VIN_FUSED": net(0.5, 9.227),
        "+VIN": net(0.5, 63.479, vias(n_other=4)),
        "+5V": net(0.5, 315.218, vias(n_star=25, n_other=2), {"B.Cu 0.500": {"length": 78.017, "longest": 3.4, "pieces": 77},
                                                             "F.Cu 0.500": {"length": 122.63, "longest": 21.885, "pieces": 69},
                                                             "F.Cu 1.000": {"length": 114.571, "longest": 54.66, "pieces": 8}}),
        "GND": net(0.5, 92.244, vias(n_star=51, n_buck=22, n_other=33)),
        "+3V3": net(0.5, 66.135, vias(n_other=2)),
        "/LED_DIN": net(0.2, 25.241), "/LED_DATA": net(0.25, 13.173), "/SWCLK": net(0.2, 5.486), "/SWDIO": net(0.2, 11.94),
        "Net-(D801-DOUT)": net(0.2, 18.427), "Net-(D848-DOUT)": net(0.2, 24.929),
    },
    "hv_pads": {"/VIN_LEAD": ["FB101.1", "J101.4"], "/VIN_JACK": ["F101.1", "FB101.2"], "/VIN_FUSED": ["D101.2", "F101.2"]},
    "zones": {
        "VIN_BUCK F.Cu": zone("+VIN", "F.Cu", 46.6, 2.15), "SW_BUCK F.Cu": zone("Net-(U201-SW)", "F.Cu", 20.18, 2.74),
        "P5V_BUCK F.Cu": zone("+5V", "F.Cu", 57.77, 1.29), "GND_BUCK F.Cu": zone("GND", "F.Cu", 54.58, 1.58),
        "GND_BUCK_IN F.Cu": zone("GND", "F.Cu", 9.81, 1.9), "GND_B B.Cu (stem part)": zone("GND", "B.Cu", 2767.75, 7.41),
        "GND_B B.Cu (star part)": zone("GND", "B.Cu", 2907.61, 2.23), "P5V_F_STAR F.Cu": zone("+5V", "F.Cu", 2738.65, 4.59),
    },
    "star_plane_overlap_mm2": 2367.61,
    "signal_cover": {"/LED_DATA": {"GND": 13.173}, "/LED_DIN": {"GND": 25.241}, "/SWCLK": {"GND": 4.789, "none": 0.698},
                     "/SWDIO": {"GND": 10.193, "none": 1.747}, "Net-(D801-DOUT)": {"GND": 17.927, "none": 0.5},
                     "Net-(D848-DOUT)": {"+5V": 24.463, "none": 0.467}},
    "hv_gaps": {"+VIN": [{"gap": 0.161, "layer": "B.Cu", "other": "GND"}], "/VIN_LEAD": [{"gap": 0.161, "layer": "F.Cu", "other": "GND"}]},
}

# pinned from the run on the read board (design/calcs/stackup.txt), to 0.5 %
# BR-05-06: the current-driven pins moved with stackup.py's load currents, brought to the saved power_budget.txt
# (+VIN 0.493 to 0.495 A, +5V 0.977 to 0.980 A, +3V3 5.5 to 8.0 mA, +5V without LEDs 32 to 35 mA); geometry unchanged
PINNED = {
    "12 V lead J101 to D101": 0.747, "+VIN tracks D101 to buck": 0.747, "Buck VIN zone": 1.80, "Buck SW zone": 1.39,
    "Buck VOUT zone": 3.12, "Buck GND zone": 2.51, "Buck input GND zone": 2.06, "+5V trunk up the stem": 1.607,
    "+5V trunk entry at C825": 3.495, "Stem GND (back pour)": 0.1758, "Star +5V plane (front)": 0.0509,
    "Star GND plane (back)": 0.1218, "+5V drop to the far LED": 0.0674, "Far LED VDD": 4.785,
    "Vias: buck GND field": 2.30, "Vias: +VIN (each at the full input)": 8.53, "Spacing: 12 V copper (IPC-2221B B2)": 0.161,
    "LED data line: R702 against Z0": 504.9, "_plane_pF": 74.2,
}
PINNED_COUNTS = {"inside": 26, "at the margin": 1, "cannot tell": 1, "info (small)": 1}

FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  (" + detail + ")") if detail else ""))
    if not ok:
        FAILS.append(name)


def near(a, b, rel=0.005):
    return abs(a - b) <= rel * abs(b)


def run(g):
    r = s.analyse(g)
    text, counts = s.render(r, g)
    return r, text, counts


def bisection(count_at, base):
    """The split test as BR-04-27 wrote it (stackup_geometry.py before BR-04-32), kept here as the planted fault."""
    lo, hi = 0.0, 40.0
    while hi - lo > 0.01:
        mid = (lo + hi) / 2.0
        if count_at(mid) == base:
            lo = mid
        else:
            hi = mid
    return round(lo, 2)


def geometry_neck():
    """BR-04-32: the split test on real copper, only where pcbnew imports (KiCad's own Python). Two 5 x 5 mm
    squares joined by a 0.30 mm wide, 1.0 mm long bridge, with a 1.2 mm wide stub on one square that is lost at a
    larger erosion. split_width must read the bridge (0.29 to 0.30 mm), not the stub."""
    if sg.pcbnew is None:
        print("SKIP  geometry neck (pcbnew not importable; run this file with KiCad's Python too)")
        return
    pn = sg.pcbnew

    def box(ps, x0, y0, x1, y1):
        ps.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ps.Append(pn.FromMM(x), pn.FromMM(y))

    ps = pn.SHAPE_POLY_SET()
    box(ps, 0.0, 0.0, 5.0, 5.0)
    for b in ((5.0, 2.35, 6.0, 2.65), (6.0, 0.0, 11.0, 5.0), (11.0, 1.9, 12.6, 3.1)):
        q = pn.SHAPE_POLY_SET()
        box(q, *b)
        ps.BooleanAdd(q)
    w, base = sg.split_width(ps)
    check("geometry: a 0.30 mm bridge between two squares reads as the neck", base == 1 and 0.285 <= w <= 0.30,
          "split %.2f mm, base %d" % (w, base))
    # a separate thin strip (0.2 x 25 mm, 5 mm2, significant) that is lost at a 0.2 mm erosion, before the neck:
    # copper of the same net that net_copper picks up beside a zone (BR-04-32: J501.9 and C501.2 by GND_BUCK)
    q = pn.SHAPE_POLY_SET()
    box(q, 0.0, 8.0, 25.0, 8.2)
    ps.BooleanAdd(q)
    w3, base3 = sg.split_width(ps)
    check("geometry: a lost strip beside the zone is no neck (the bridge still reads)",
          base3 == 2 and 0.285 <= w3 <= 0.30, "split %.2f mm, base %d" % (w3, base3))
    whole = pn.SHAPE_POLY_SET()
    box(whole, 0.0, 0.0, 11.0, 5.0)
    w2, _ = sg.split_width(whole)
    check("geometry: the same copper with no neck reads wider than 2 mm", w2 > 2.0, "split %.2f mm" % w2)


def main():
    # methods against their published examples
    check("IPC-2152 fit: 10 A at 20 C gives 513.1 sq mil (smps-us record's own example)",
          abs(s.area_ipc2152(10.0, 20.0) - 513.1) < 0.5, "%.1f" % s.area_ipc2152(10.0, 20.0))
    a = 0.25 * 0.035
    dt = s.rise_ipc2221(1.0, a)
    back = 0.048 * dt ** 0.44 * (a / (s.MIL * s.MIL)) ** 0.725
    check("IPC-2221 rise solved back to its current", near(back, 1.0, 1e-9), "%.6f A" % back)
    check("IPC-2152 fit rise solved back to its area", near(s.area_ipc2152(1.0, s.rise_ipc2152(1.0, a)), a / s.MIL ** 2, 1e-6))
    z, ee = s.hammerstad(0.5, 1.5, 4.6)
    check("Hammerstad against TI SCAA082A Table 2 / 1.3.2 (0.5 mm, 1.5 mm, 4.6: 105 ohm, eps_eff 3.046), within 5 %",
          near(z, 105.0, 0.05) and near(ee, 3.046, 0.05), "%.1f ohm, %.3f" % (z, ee))
    check("resistivity at 20 C is rho20", near(s.rho(20.0), 1.72e-8, 1e-12))

    # verdict banding
    check("verdict inside (max)", s.verdict(5.0, 10.0, "max")[1] == "inside")
    check("verdict at the margin (max)", s.verdict(9.0, 10.0, "max")[1] == "at the margin")
    check("verdict outside (max)", s.verdict(11.0, 10.0, "max")[1] == "outside")
    check("verdict inside (min)", s.verdict(5.0, 3.7, "min")[1] == "inside")
    check("verdict at the margin (min)", s.verdict(4.0, 3.7, "min")[1] == "at the margin")
    check("verdict outside (min)", s.verdict(3.5, 3.7, "min")[1] == "outside")

    # pinned outputs from the fixed geometry
    r, text, counts = run(FIXED)
    for k, v in sorted(PINNED.items()):
        got = r.facts[k][0]
        check("pinned %s = %s" % (k, v), near(got, v), "%.4g" % got)
    check("pinned verdict counts %s" % PINNED_COUNTS, counts == PINNED_COUNTS, str(counts))
    check("the one item at the margin is the +VIN vias", r.facts["Vias: +VIN (each at the full input)"][2] == "at the margin")
    r2, text2, _ = run(copy.deepcopy(FIXED))
    check("two runs give the same text", text == text2)
    check("summary sits above the detail", text.index("SUMMARY") < text.index("DETAIL"))
    check("the paragraph names the warmest path from the results", "+5V trunk entry at C825" in text)

    # planted cases: one per verdict kind on the board's own items
    g = copy.deepcopy(FIXED)
    g["nets"]["+5V"]["tracks"]["F.Cu 1.000"]["length"] = 114.571
    g["zones"]["GND_B B.Cu (stem part)"]["split_width"] = 0.12      # a stem ground cut to a sliver
    r, _, counts = run(g)
    check("planted: stem GND cut to 0.12 mm is outside", r.facts["Stem GND (back pour)"][2] == "outside",
          "%.1f C" % r.facts["Stem GND (back pour)"][0])
    check("planted: an outside item is counted (exit 1)", counts.get("outside", 0) >= 1)
    g = copy.deepcopy(FIXED)
    g["hv_gaps"]["+VIN"][0]["gap"] = 0.11
    r, _, _ = run(g)
    check("planted: a 0.11 mm 12 V gap is at the margin", r.facts["Spacing: 12 V copper (IPC-2221B B2)"][2] == "at the margin")
    g["hv_gaps"]["+VIN"][0]["gap"] = 0.08
    r, _, _ = run(g)
    check("planted: a 0.08 mm 12 V gap is outside", r.facts["Spacing: 12 V copper (IPC-2221B B2)"][2] == "outside")
    g = copy.deepcopy(FIXED)
    g["zones"]["P5V_BUCK F.Cu"]["split_width"] = 0.40
    r, _, _ = run(g)
    v = r.facts["Buck VOUT zone"]
    check("planted: the VOUT zone necked to 0.40 mm is outside", v[2] == "outside", "%.1f C" % v[0])
    g = copy.deepcopy(FIXED)
    g["nets"]["/SWDIO"]["total_length"] = 19.0
    r, _, _ = run(g)
    check("planted: a 19 mm SWD line is at the margin", r.facts["SWD SWDIO: length against 'a few cm'"][2] == "at the margin")
    g["nets"]["/SWDIO"]["total_length"] = 30.0
    r, _, _ = run(g)
    check("planted: a 30 mm SWD line is outside", r.facts["SWD SWDIO: length against 'a few cm'"][2] == "outside")
    # BR-04-32 (FD-678): the split scan, upward from zero, on planted piece counts. The neck: one piece until a
    # 0.26 mm erosion, two from 0.27 mm (the neck has split it), back to one from 1.0 mm (a piece falls under the
    # floor), none from 2.0 mm. The old bisection probed 1.25 mm, read the base count and landed near 2.0 mm.
    def planted_counts(w):
        return 1 if w <= 0.265 else 2 if w < 1.0 else 1 if w < 2.0 else 0
    got = sg.scan_split(planted_counts, 1)
    check("planted: the split scan finds a 0.26 mm neck that a later lost piece hides", abs(got - 0.26) < 0.006,
          "%.2f mm" % got)
    old = bisection(planted_counts, 1)
    check("planted: the old bisection misses that neck (the fault FD-678 names)", old > 1.0, "%.2f mm" % old)
    check("planted: no change below the top gives the top", sg.scan_split(lambda w: 1, 1, top=3.0) == 3.0)
    check("planted: a change in the first coarse step gives a fine width",
          sg.scan_split(lambda w: 1 if w <= 0.03 else 2, 1) == 0.03)
    check("planted: a change at the first fine step gives 0", sg.scan_split(lambda w: 2, 1) == 0.0)
    g = copy.deepcopy(FIXED)
    g["zones"]["GND_BUCK F.Cu"]["split_width"] = got
    r, _, counts = run(g)
    v = r.facts["Buck GND zone"]
    check("planted: the buck GND zone necked to the scanned %.2f mm is outside" % got, v[2] == "outside",
          "%.1f C" % v[0])
    check("planted: that neck is counted outside (exit 1)", counts.get("outside", 0) >= 1)
    geometry_neck()

    g = copy.deepcopy(FIXED)
    del g["zones"]["SW_BUCK F.Cu"]
    try:
        run(g)
        check("planted: a missing zone is refused", False)
    except KeyError:
        check("planted: a missing zone is refused", True)

    print("stackup_test: %d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
