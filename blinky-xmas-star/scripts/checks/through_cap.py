"""Project check: the supply reaches each named pin only through its bypass capacitor (DC-204, DC-210 (a), DC-214).

    python3 scripts/checks/through_cap.py [--project DIR] [--board FILE] [--no-repour]
                                          [--constraint CN-nnn] [REF.PIN=CAP ...]

For each pin, on each copper layer of the pin's pad: the capacitor's pads are taken out of the pin net's copper,
and the copper still joined to the pin may hold the pin's own pad and tracks only. A fill, a via or another pad
joined to it fails: the supply then reaches the pin without passing the capacitor. A track that meets a fill
within half its width of the capacitor's pad meets it at the pad, which is allowed.

The pins come from the command line, or with --constraint from the REF.PIN=CAP items of that row's objects in
design/constraints.csv (other items, such as direct:yes, are left out). The board is <name>.kicad_pcb in the
project's KiCad folder unless --board names one. As board_check.py does, the zones are poured again first on a
copy by kicad-cli (the board file is never written); --no-repour reads the fills saved in the file.

A pin with nothing joined to it but its pad passes and says "no track yet": the track itself is CN-048's.
Exit codes: 0 every pin passes; 1 a pin fails; 2 bad input (no such pad, no such row, no pins, no board).

Written in this project: BR-04-15 wrote the prototype, BR-04-17 made it a project check (options, repour,
--constraint, test). It uses the project's hwskills/board_check.py (Board, Shape, distance, repour), read only.
Tests: scripts/checks/test_through_cap.py, with the planted board scripts/checks/through_cap_plant.kicad_pcb.
"""
import argparse
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "hwskills"))
import board_check as bc  # noqa: E402
import hwcommon  # noqa: E402

PAIR_RE = re.compile(r"^([A-Za-z]{1,4}\d+[A-Za-z]?)\.([^=\s]+)=([A-Za-z]{1,4}\d+[A-Za-z]?)$")


def pairs_from(texts):
    """[(ref, num, cap)] from REF.PIN=CAP items; other items are skipped."""
    out = []
    for t in texts:
        m = PAIR_RE.match(t.strip())
        if m:
            out.append(m.groups())
    return out


def pairs_from_row(design, cid):
    rows = [r for r in hwcommon.read_table(os.path.join(design, "constraints.csv")) if r["id"] == cid]
    if not rows:
        raise bc.InputError("%s is not in design/constraints.csv" % cid)
    found = pairs_from(rows[0]["objects"].split(";"))
    if not found:
        raise bc.InputError("%s names no REF.PIN=CAP item in its objects" % cid)
    return found


def check_pin(b, ref, num, cap):
    """(ok, text) for one pin."""
    p = b.pad(ref, num)
    if p is None:
        raise bc.InputError("no pad %s.%s on the board" % (ref, num))
    if not any(q["ref"] == cap for q in b.pads):
        raise bc.InputError("no part %s on the board" % cap)
    net = p["net"]
    bad, joined = [], 0
    for layer in p["layers"]:
        if layer not in b.copper:
            continue
        its = [it for it in b.items(net, layer) if not (it[0] == "pad" and b.pads[it[1]]["ref"] == cap)]
        cap_shapes = [q["shape"] for q in b.pads if q["ref"] == cap and q["net"] == net and layer in q["layers"]]
        start = [k for k, it in enumerate(its) if it[0] == "pad" and b.pads[it[1]]["ref"] == ref
                 and b.pads[it[1]]["num"] == num]

        def track_fill_touch(ti, fill):
            """The track meets the fill away from the capacitor's pad."""
            t = b.tracks[ti]
            r = t["width"] / 2.0
            for a, c in zip(t["pts"], t["pts"][1:]):
                L = max(((c[0] - a[0]) ** 2 + (c[1] - a[1]) ** 2) ** 0.5, 1e-9)
                k = max(1, int(L / 0.02))
                for s in range(k + 1):
                    q = (a[0] + (c[0] - a[0]) * s / k, a[1] + (c[1] - a[1]) * s / k)
                    disc = bc.Shape([q], False, r)
                    if any(bc.distance(disc, cs, bc.EPS) <= bc.EPS for cs in cap_shapes):
                        continue
                    if bc.distance(disc, fill, bc.EPS) <= bc.EPS:
                        return True
            return False

        seen, todo = set(start), list(start)
        while todo:
            i = todo.pop()
            for j, it in enumerate(its):
                if j in seen:
                    continue
                a, c = its[i][2], it[2]
                if bc.boxes_near(a.box, c.box, bc.EPS) and bc.distance(a, c, bc.EPS) <= bc.EPS:
                    kinds = (its[i][0], it[0])
                    if kinds == ("track", "fill") and not track_fill_touch(its[i][1], c):
                        continue
                    if kinds == ("fill", "track") and not track_fill_touch(it[1], a):
                        continue
                    seen.add(j)
                    todo.append(j)
        joined += len(seen) - len(start)
        for j in seen:
            kind, key, _ = its[j]
            if kind == "fill":
                bad.append("fill of zone %r on %s" % (b.zones[key[0]]["name"], layer))
            elif kind == "via":
                bad.append("via on %s" % layer)
            elif kind == "pad" and not (b.pads[key]["ref"] == ref and b.pads[key]["num"] == num):
                bad.append("pad %s.%s on %s" % (b.pads[key]["ref"], b.pads[key]["num"], layer))
    pin = "%s.%s=%s (%s)" % (ref, num, cap, net)
    if bad:
        return False, "FAIL %s: joined to the pin without passing %s: %s" % (pin, cap, "; ".join(sorted(set(bad))))
    if not joined:
        return True, "PASS %s: no track yet; nothing but the pad" % pin
    return True, "PASS %s: the supply reaches the pin only through %s" % (pin, cap)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pins", nargs="*", help="REF.PIN=CAP items")
    ap.add_argument("--project", default=".", help="the project root (default: the current folder)")
    ap.add_argument("--board", help="board file (default <name>.kicad_pcb in the KiCad folder)")
    ap.add_argument("--no-repour", action="store_true", help="read the fills saved in the file")
    ap.add_argument("--constraint", metavar="CN-nnn", help="take the REF.PIN=CAP items from this row's objects")
    a = ap.parse_args(argv)
    tmp = None
    try:
        paths = hwcommon.find_project(a.project)
        board_path = a.board or paths["pcb"]
        if not board_path or not os.path.isfile(board_path):
            raise bc.InputError("no board file at %s (pass --board)" % (board_path or paths["hardware"]))
        pins = pairs_from(a.pins)
        if len(pins) != len(a.pins):
            raise bc.InputError("write each pin as REF.PIN=CAP: %s" % ", ".join(
                t for t in a.pins if not PAIR_RE.match(t.strip())))
        if a.constraint:
            pins += pairs_from_row(paths["design"], a.constraint)
        if not pins:
            raise bc.InputError("name the pins (REF.PIN=CAP) or --constraint CN-nnn")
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
        failed = 0
        for ref, num, cap in pins:
            ok, text = check_pin(b, ref, num, cap)
            failed += not ok
            print(text)
        print("through_cap: %d passed, %d failed" % (len(pins) - failed, failed))
        return 1 if failed else 0
    except (bc.InputError, hwcommon.ProjectError, OSError, ValueError) as e:
        print("through_cap: %s" % e, file=sys.stderr)
        return 2
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
