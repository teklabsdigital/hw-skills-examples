"""Geometry extractor for the stack-up analysis (design/calcs/stackup.py). Serves: QC-02, QC-05, QC-08 (DC-264).

    <KiCad's Python> design/calcs/stackup_geometry.py <board.kicad_pcb> <out.json>

Run with KiCad's own Python (it imports pcbnew). It reads the board's copper only and writes one JSON file; it
never writes the board. What it reads, per net named below: the tracks by layer and width (total length, pieces,
longest piece), the vias (position, drill, diameter, and whether each sits on the star or the stem), the copper
zones (net, layer, poured area, pieces, and the split width: the widest erosion at which the pour's significant
pieces stay as many as before, so the narrowest neck that every path through the pour must cross), the overlap of
the star's front +5V pour and the back GND pour, the share of each signal track that lies over a pour on the other
layer, and the least copper-to-copper gap between each 12 V net and any other net on the same layer.

Written in this project by BR-04-27 (own code); the split test scans upward from zero since BR-04-32 (FD-678). pcbnew calls used: LoadBoard, GetTracks, Zones, Footprints, Pads,
GetFilledPolysList, SHAPE_POLY_SET (Deflate, BooleanIntersection, Area, Outline, Contains, BBox), SHAPE_SEGMENT,
GetEffectiveShape, Collide. Numbers are rounded to 0.001 mm (0.01 mm2), and every list is sorted, so the JSON is
the same bytes for the same board.
"""
import hashlib
import json
import math
import os
import sys

try:
    import pcbnew
except ImportError:         # BR-04-32: stackup_test.py imports scan_split under plain Python; main() needs pcbnew
    pcbnew = None

HV_NETS = ["/VIN_LEAD", "/VIN_JACK", "/VIN_FUSED", "+VIN"]
POWER_NETS = HV_NETS + ["Net-(U201-SW)", "+5V", "GND", "+3V3"]
SIGNAL_PREFIX = ("/LED_", "/SWCLK", "/SWDIO", "Net-(D8")
STAR_ZONE = "P5V_F_STAR"          # its outline marks the star (vias inside it are on the star)
BUCK_GND_ZONES = ("GND_BUCK", "GND_BUCK_IN")
SIG_FRACTION = 0.05               # a pour piece counts in the split test when it holds 5 % of the pour or more
SIG_FLOOR_MM2 = 1.0               # ... and at least 1 mm2
GAP_REACH_MM = 1.0                # gaps over this are not resolved (reported as "> 1.0")
STEP_MM = 0.25                    # sampling step along a signal track for the plane-coverage figure
SCAN_COARSE_MM = 0.05             # BR-04-32 (FD-678): the split scan's step upward from zero ...
SCAN_FINE_MM = 0.01               # ... and its step inside the first coarse step that differs
SCAN_TOP_MM = 40.0                # the scan stops here (the old bisection's top)


def mm(v):
    return round(pcbnew.ToMM(v), 3)


def mm2(v):
    return round(v / 1e12, 2)


def layer_name(b, lid):
    return b.GetLayerName(lid)


def significant(ps, floor):
    """Pieces of a SHAPE_POLY_SET whose outline area is at least floor (nm2)."""
    return sum(1 for i in range(ps.OutlineCount()) if abs(ps.Outline(i).Area()) >= floor)


def net_copper(b, fill, net, lid):
    """The fill joined with the same net's pads and tracks on that layer that reach into the fill's box.

    A pad with thermal spokes, or a pad the fill flows round, is copper the current uses; the fill alone would
    show a false neck there."""
    whole = pcbnew.SHAPE_POLY_SET(fill)
    box = fill.BBox()
    box.Inflate(pcbnew.FromMM(1.0))
    extra = pcbnew.SHAPE_POLY_SET()
    err = pcbnew.FromMM(0.002)
    for fp in b.Footprints():
        for p in fp.Pads():
            if p.GetNetname() == net and p.IsOnLayer(lid) and box.Intersects(p.GetBoundingBox()):
                p.TransformShapeToPolygon(extra, lid, 0, err, pcbnew.ERROR_INSIDE)
    for t in b.GetTracks():
        if t.GetNetname() == net and t.IsOnLayer(lid) and box.Intersects(t.GetBoundingBox()):
            t.TransformShapeToPolygon(extra, lid, 0, err, pcbnew.ERROR_INSIDE)
    whole.Unfracture()
    if extra.OutlineCount():
        whole.BooleanAdd(extra)
    return whole


def scan_split(count_at, base, coarse=SCAN_COARSE_MM, fine=SCAN_FINE_MM, top=SCAN_TOP_MM):
    """The widest erosion (mm, to `fine`) before the count of significant pieces first differs from base,
    scanning the erosion upward from zero: in `coarse` steps to the first width that differs, then in `fine`
    steps inside that last coarse step. count_at(w) gives the count at erosion w (mm). Standard library only, so
    stackup_test.py tests it with planted counts.

    BR-04-32 (FD-678): this replaces a bisection between 0 and 40 mm, which assumed the count changes once. It
    does not: a neck splits the copper (the count rises), and further erosion makes pieces fall under the floor
    (it falls again), so a probe past the neck can read the base count and the bisection lands past the neck
    (BR-04-31: GND_BUCK read 1.58 mm while a 0.26 mm neck stood between C205's pads). The first change on the way
    up is the narrowest neck (or the first piece lost, which also ends the scan, as the bisection's test did)."""
    good = 0.0
    while True:
        w = round(good + coarse, 4)
        if w > top + 1e-9:
            return round(good, 2)
        if count_at(w) != base:
            break
        good = w
    bad = round(good + coarse, 4)
    w = good
    while True:
        nxt = round(w + fine, 4)
        if nxt >= bad - 1e-9 or count_at(nxt) != base:
            return round(w, 2)
        w = nxt


def split_width(whole):
    """Widest erosion (mm, to 0.01) at which the largest piece of the copper stays one significant piece, found
    by scan_split (upward from zero; BR-04-32, FD-678). Returns (width, significant pieces of the whole copper).

    Only the largest piece is eroded (BR-04-32): net_copper adds every same-net pad and track in the fill's box,
    so a small piece of other copper (a connector's GND pad beside the zone) can count as significant, and its
    loss under erosion is no neck of the zone. The largest piece ends the scan when it splits in two or more
    significant pieces, or falls under the floor (a strip with no neck: its own width).

    KiCad saves a fill fractured (each hole joined to the outline by a zero-width slit); eroding that would open
    every slit into a cut, so the copper is unfractured first (net_copper). A piece is significant when its
    outline holds at least the floor; the same floor is used before and after the erosion."""
    total = whole.Area()
    floor = max(SIG_FRACTION * total, SIG_FLOOR_MM2 * 1e12)
    base = significant(whole, floor)
    if not whole.OutlineCount():
        return 0.0, base
    big = max(range(whole.OutlineCount()), key=lambda i: abs(whole.Outline(i).Area()))
    main = pcbnew.SHAPE_POLY_SET()
    main.AddOutline(whole.Outline(big))
    for j in range(whole.HoleCount(big)):
        main.AddHole(whole.Hole(big, j))
    if significant(main, floor) != 1:
        return 0.0, base

    def count_at(w):
        c = pcbnew.SHAPE_POLY_SET(main)
        c.Deflate(pcbnew.FromMM(w / 2.0), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, pcbnew.FromMM(0.002))
        return significant(c, floor)

    return scan_split(count_at, 1), base


def gap(shape_a, shape_b):
    """Least distance (mm, to 0.001) between two shapes, or None when over GAP_REACH_MM."""
    if not shape_a.Collide(shape_b, pcbnew.FromMM(GAP_REACH_MM)):
        return None
    lo, hi = 0.0, GAP_REACH_MM
    while hi - lo > 0.0005:
        mid = (lo + hi) / 2.0
        if shape_a.Collide(shape_b, pcbnew.FromMM(mid)):
            hi = mid
        else:
            lo = mid
    return round(hi, 3)


def poly_edges(ps):
    out = []
    for i in range(ps.OutlineCount()):
        chains = [ps.Outline(i)] + [ps.Hole(i, j) for j in range(ps.HoleCount(i))]
        for ch in chains:
            n = ch.PointCount()
            for k in range(n):
                out.append(pcbnew.SHAPE_SEGMENT(ch.CPoint(k), ch.CPoint((k + 1) % n), 0))
    return out


def main(board_path, out_path):
    with open(board_path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    b = pcbnew.LoadBoard(board_path)
    copper = [pcbnew.F_Cu, pcbnew.B_Cu]
    zones = [z for z in b.Zones() if not z.GetIsRuleArea()]
    star = [z for z in zones if z.GetZoneName() == STAR_ZONE][0].Outline()
    buck_gnd = [z.Outline() for z in zones if z.GetZoneName() in BUCK_GND_ZONES]

    nets = {}
    for t in b.GetTracks():
        n = t.GetNetname()
        e = nets.setdefault(n, {"tracks": {}, "vias": []})
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            e["vias"].append({"x": mm(p.x), "y": mm(p.y), "drill": mm(t.GetDrillValue()),
                              "diameter": mm(t.GetWidth(pcbnew.F_Cu)),
                              "on_star": bool(star.Contains(p)),
                              "in_buck_gnd": bool(any(o.Contains(p) for o in buck_gnd))})
        else:
            key = "%s %.3f" % (layer_name(b, t.GetLayer()), pcbnew.ToMM(t.GetWidth()))
            s = e["tracks"].setdefault(key, {"length": 0.0, "pieces": 0, "longest": 0.0})
            ln = pcbnew.ToMM(t.GetLength())
            s["length"] += ln
            s["pieces"] += 1
            s["longest"] = max(s["longest"], ln)
    out_nets = {}
    for n in sorted(nets):
        if n not in POWER_NETS and not n.startswith(SIGNAL_PREFIX):
            continue
        e = nets[n]
        tr = {k: {"length": round(v["length"], 3), "pieces": v["pieces"], "longest": round(v["longest"], 3)}
              for k, v in sorted(e["tracks"].items())}
        widths = sorted(set(float(k.split()[1]) for k in tr))
        vias = sorted(e["vias"], key=lambda v: (v["x"], v["y"]))
        out_nets[n] = {"tracks": tr, "min_width": widths[0] if widths else None,
                       "total_length": round(sum(v["length"] for v in tr.values()), 3),
                       "vias": vias}

    # pads of the 12 V path, for the path description
    pads = {}
    for fp in b.Footprints():
        for p in fp.Pads():
            if p.GetNetname() in HV_NETS:
                pads.setdefault(p.GetNetname(), []).append("%s.%s" % (fp.GetReference(), p.GetNumber()))
    for n in pads:
        pads[n] = sorted(pads[n])

    # zones
    out_zones = {}
    fills = {}
    for z in sorted(zones, key=lambda z: (z.GetZoneName(), z.GetNetname())):
        for lid in z.GetLayerSet().CuStack():
            f = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(lid))
            fills.setdefault((z.GetNetname(), lid), []).append(f)
            name = z.GetZoneName()
            w, base = split_width(net_copper(b, f, z.GetNetname(), lid)) if f.OutlineCount() else (0.0, 0)
            out_zones["%s %s" % (name, layer_name(b, lid))] = {
                "net": z.GetNetname(), "layer": layer_name(b, lid), "area": mm2(f.Area()),
                "pieces": f.OutlineCount(), "significant_pieces": base, "split_width": w}

    # the back GND pour split at the star's outline: the star's ring and the stem's plane, measured apart
    gb = [z for z in zones if z.GetZoneName() == "GND_B"][0]
    gcu = net_copper(b, gb.GetFilledPolysList(pcbnew.B_Cu), "GND", pcbnew.B_Cu)
    star_poly = pcbnew.SHAPE_POLY_SET(star)
    star_poly.Unfracture()
    for part, op in (("star", "BooleanIntersection"), ("stem", "BooleanSubtract")):
        c = pcbnew.SHAPE_POLY_SET(gcu)
        getattr(c, op)(star_poly)
        w, base = split_width(c)
        out_zones["GND_B B.Cu (%s part)" % part] = {
            "net": "GND", "layer": "B.Cu", "area": mm2(c.Area()), "pieces": c.OutlineCount(),
            "significant_pieces": base, "split_width": w}

    # plane pair on the star: front +5V pour over back GND pour
    a = pcbnew.SHAPE_POLY_SET([z for z in zones if z.GetZoneName() == STAR_ZONE][0].GetFilledPolysList(pcbnew.F_Cu))
    g = pcbnew.SHAPE_POLY_SET()
    for f in fills.get(("GND", pcbnew.B_Cu), []):
        g.Append(f)
    a.BooleanIntersection(g)
    overlap = mm2(a.Area())

    # signal tracks over a pour on the other layer
    cover = {}
    for t in b.GetTracks():
        n = t.GetNetname()
        if t.GetClass() == "PCB_VIA" or not n.startswith(SIGNAL_PREFIX):
            continue
        other = pcbnew.B_Cu if t.GetLayer() == pcbnew.F_Cu else pcbnew.F_Cu
        s, e = t.GetStart(), t.GetEnd()
        ln = pcbnew.ToMM(t.GetLength())
        k = max(1, int(math.ceil(ln / STEP_MM)))
        c = cover.setdefault(n, {})
        for i in range(k):
            f = (i + 0.5) / k
            p = pcbnew.VECTOR2I(int(s.x + (e.x - s.x) * f), int(s.y + (e.y - s.y) * f))
            under = "none"
            for (net, lid), fl in sorted(fills.items(), key=lambda kv: (kv[0][0], kv[0][1])):
                if lid == other and any(x.Contains(p) for x in fl):
                    under = net
                    break
            c[under] = c.get(under, 0.0) + ln / k
    out_cover = {n: {k: round(v, 3) for k, v in sorted(c.items())} for n, c in sorted(cover.items())}

    # least gap from each 12 V net to any other net, per layer
    items = []   # (net, layer, shape list, bbox)
    for t in b.GetTracks():
        for lid in copper:
            if t.IsOnLayer(lid):
                items.append((t.GetNetname(), lid, [t.GetEffectiveShape(lid)], t.GetBoundingBox()))
    for fp in b.Footprints():
        for p in fp.Pads():
            for lid in copper:
                if p.IsOnLayer(lid):
                    items.append((p.GetNetname(), lid, [p.GetEffectiveShape(lid)], p.GetBoundingBox()))
    for (net, lid), fl in fills.items():
        for f in fl:
            if f.OutlineCount():
                items.append((net, lid, None, f))
    reach = pcbnew.FromMM(GAP_REACH_MM)
    gaps = {}
    for net in HV_NETS:
        best = {}
        mine = [it for it in items if it[0] == net]
        for (n1, lid, sh1, bb1) in mine:
            shapes1 = sh1 if sh1 is not None else poly_edges(bb1)
            box1 = bb1.BBox() if sh1 is None else bb1
            for (n2, lid2, sh2, bb2) in items:
                if lid2 != lid or n2 == net:
                    continue
                box2 = bb2.BBox() if sh2 is None else bb2
                bx = pcbnew.BOX2I(box1.GetPosition(), box1.GetSize())
                bx.Inflate(reach)
                if not bx.Intersects(box2):
                    continue
                target = sh2[0] if sh2 is not None else bb2
                for s1 in shapes1:
                    d = gap(s1, target)
                    if d is None:
                        continue
                    key = (layer_name(b, lid), n2)
                    if key not in best or d < best[key]:
                        best[key] = d
        gaps[net] = [{"layer": k[0], "other": k[1], "gap": v} for k, v in sorted(best.items(), key=lambda kv: (kv[1], kv[0]))]

    ds = b.GetDesignSettings()
    out = {
        "board_file": os.path.basename(board_path),
        "board_sha256": sha,
        "board_thickness": mm(ds.GetBoardThickness()),
        "nets": out_nets,
        "hv_pads": pads,
        "zones": out_zones,
        "star_plane_overlap_mm2": overlap,
        "signal_cover": out_cover,
        "hv_gaps": gaps,
        "settings": {"significant_fraction": SIG_FRACTION, "significant_floor_mm2": SIG_FLOOR_MM2,
                     "gap_reach_mm": GAP_REACH_MM, "cover_step_mm": STEP_MM,
                     "split_scan_mm": [SCAN_COARSE_MM, SCAN_FINE_MM, SCAN_TOP_MM]},
    }
    with open(out_path, "w") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print("wrote %s: %d nets, %d zones, overlap %.2f mm2" % (out_path, len(out_nets), len(out_zones), overlap))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: stackup_geometry.py <board.kicad_pcb> <out.json>")
    main(sys.argv[1], sys.argv[2])
