"""Project check: a named copper zone's poured area stays at or under a limit (DC-243 (2), CN-034).

    python3 scripts/checks/zone_area.py [--project DIR] [--board FILE] [--no-repour]
                                        [--constraint CN-nnn] [--zone NAME] [--layer L]
                                        [--limit MM2] [--max-track MM]

board_check.py's fill_area holds a least area; this check holds a greatest one, for copper that must stay compact
(the buck's switch node, zone SW_BUCK). For each copper layer of the zone (or the one --layer names), the areas of
the zone's filled polygons on that layer are summed (KiCad saves each fill as fractured outlines, so the sum is
the poured area) and compared with the limit in mm2. Several copper zones with the same name are summed together.

--max-track MM also holds the total length of track of the zone's net on those layers to MM, so copper of the
net added outside the zone as track is caught too. The net's vias on those layers are printed (not judged).

With --constraint the zone, layer and track cap come from that row's objects in design/constraints.csv
(zone:<name>; layer:<L>; track:<mm>) and the limit from its limit column; a flag given on the command line
wins over the row. The board is <name>.kicad_pcb in the project's KiCad folder unless --board names one. As
board_check.py does, the zones are poured again first on a copy by kicad-cli (the board file is never written);
--no-repour reads the fills saved in the file.

Exit codes: 0 within the limit; 1 over the limit (area or track); 2 bad input (no board, no such zone or row,
no limit, the zone not on the layer, or no fill to measure).

Written in this project: BR-04-25 wrote it (DC-243 (2), DC-252). It uses the project's hwskills/board_check.py
(Board, InputError, repour) and hwcommon.py (find_project, read_table, split_list), read only. Tests: scripts/checks/test_zone_area.py.
"""
import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hwskills"))
import board_check as bc  # noqa: E402
import hwcommon  # noqa: E402

EPS = 1e-6


def row_settings(design, cid):
    """(zone, layer, track cap, limit) from one constraints.csv row; None where the row does not say."""
    rows = [r for r in hwcommon.read_table(os.path.join(design, "constraints.csv")) if r["id"] == cid]
    if not rows:
        raise bc.InputError("%s is not in design/constraints.csv" % cid)
    zone = layer = track = None
    for item in hwcommon.split_list(rows[0]["objects"]):
        key, _, val = item.partition(":")
        key, val = key.strip(), val.strip()
        if key == "zone" and val:
            zone = val
        elif key == "layer" and val:
            layer = val
        elif key == "track" and val:
            track = float(val)
    limit = rows[0]["limit"].strip()
    limit = float(limit) if limit not in ("", "-") else None
    if not zone:
        raise bc.InputError("%s names no zone:<name> in its objects" % cid)
    return zone, layer, track, limit


def measure(b, zone, layer, limit, max_track):
    """(ok, lines) for one zone on its layers."""
    zones = [z for z in b.zones if z["name"] == zone and not z["keepout"]]
    if not zones:
        raise bc.InputError("no copper zone named %r on the board" % zone)
    layers = []
    for z in zones:
        for l in z["layers"]:
            if l in b.copper and l not in layers:
                layers.append(l)
    if layer:
        if layer not in layers:
            raise bc.InputError("zone %r is not on %s (it is on %s)" % (zone, layer, ", ".join(layers) or "no copper layer"))
        layers = [layer]
    nets = sorted(set(z["net"] for z in zones))
    ok, lines = True, []
    for l in layers:
        fills = [s for z in zones for s in z["fills"].get(l, [])]
        if not fills:
            raise bc.InputError("zone %r has no fill on %s to measure (pour it, or leave out --no-repour)" % (zone, l))
        area = sum(s.area() for s in fills)
        good = area <= limit + EPS
        ok &= good
        lines.append("zone %r (%s) on %s: %.2f mm2 poured in %d pieces%s (limit at most %g mm2)%s" % (
            zone, ", ".join(nets), l, area, len(fills), "" if len(zones) == 1 else ", %d zones of that name" % len(zones),
            limit, "" if good else "  TOO LARGE"))
        ts = [t for t in b.tracks if t["net"] in nets and t["layer"] == l]
        length = sum(t["length"] for t in ts)
        vias = [v for v in b.vias if v["net"] in nets and l in v["layers"]]
        line = "track of %s on %s: %d pieces, %.2f mm; vias %d" % (", ".join(nets), l, len(ts), length, len(vias))
        if max_track is not None:
            tgood = length <= max_track + EPS
            ok &= tgood
            line += " (track at most %g mm)%s" % (max_track, "" if tgood else "  TOO LONG")
        lines.append(line)
    return ok, lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project", default=".", help="the project root (default: the current folder)")
    ap.add_argument("--board", help="board file (default <name>.kicad_pcb in the KiCad folder)")
    ap.add_argument("--no-repour", action="store_true", help="read the fills saved in the file")
    ap.add_argument("--constraint", metavar="CN-nnn", help="take the zone, layer, track cap and limit from this row")
    ap.add_argument("--zone", help="the zone's name")
    ap.add_argument("--layer", help="one copper layer of the zone (default: each of its layers)")
    ap.add_argument("--limit", type=float, help="the greatest poured area, mm2")
    ap.add_argument("--max-track", type=float, metavar="MM", help="the greatest total track of the zone's net on those layers")
    a = ap.parse_args(argv)
    tmp = None
    try:
        paths = hwcommon.find_project(a.project)
        zone = layer = track = limit = None
        if a.constraint:
            zone, layer, track, limit = row_settings(paths["design"], a.constraint)
        zone = a.zone or zone
        layer = a.layer or layer
        track = a.max_track if a.max_track is not None else track
        limit = a.limit if a.limit is not None else limit
        if not zone:
            raise bc.InputError("name the zone (--zone NAME) or --constraint CN-nnn")
        if limit is None:
            raise bc.InputError("give the limit in mm2 (--limit, or the row's limit column)")
        board_path = a.board or paths["pcb"]
        if not board_path or not os.path.isfile(board_path):
            raise bc.InputError("no board file at %s (pass --board)" % (board_path or paths["hardware"]))
        b = bc.Board(board_path)
        note = "fills as saved in the file"
        if not a.no_repour and b.zones:
            cli = None
            try:
                import kicad_env
                cli = kicad_env.find_kicad_cli()
            except ImportError:
                pass
            if cli:
                copy, _, tmp = bc.repour(board_path, cli)
                b = bc.Board(copy)
                note = "zones poured again on a copy by kicad-cli (the board file is not changed)"
            else:
                note = "kicad-cli not found: fills as saved in the file, which may be stale"
        print("board: %s; %s" % (os.path.basename(board_path), note))
        ok, lines = measure(b, zone, layer, limit, track)
        for line in lines:
            print("    " + line)
        print("zone_area %s: %s" % (a.constraint or "ad hoc", "PASS" if ok else "FAIL"))
        return 0 if ok else 1
    except (bc.InputError, hwcommon.ProjectError, OSError, ValueError) as e:
        print("zone_area: %s" % e, file=sys.stderr)
        return 2
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
