"""Tests of scripts/checks/silk_labels.py: one planted fault of each kind in a copy of the built board, and every
option.

    python3 scripts/checks/test_silk_labels.py [--board FILE] [--table CSV]

The clean board (default the project's built board) must pass; each planted copy must fail, with the kind the case
plants among its failures and no kind outside the case's allowed set. The copies are written to a folder of
their own in the project's scratch folder and removed afterwards. --table is passed through to the check (the staged CN-123 row
while it is not yet filed). Needs KiCad's Python for the planting; under another Python it runs itself again under
KiCad's. Exit 0 when every case gives its expected result.

Written in this project (BR-04-19).
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
try:
    import pcbnew
except ImportError:
    sys.path.insert(0, os.path.join(ROOT, "hwskills"))
    import kicad_env
    sys.exit(subprocess.call([kicad_env.kicad_python(), "-I", os.path.abspath(__file__)] + sys.argv[1:]))

MM, TO = pcbnew.FromMM, pcbnew.ToMM
CHECK = os.path.join(HERE, "silk_labels.py")
OUT = os.path.join(ROOT, ".hwtmp", "test_silk_labels")


def text(b, s, layer=None):
    for d in b.GetDrawings():
        if d.Type() == pcbnew.PCB_TEXT_T and d.GetText() == s and (layer is None or d.GetLayer() == layer):
            return d
    raise KeyError("no text %r on the board" % s)


def move_ink_to(t, x, y):
    sp = pcbnew.SHAPE_POLY_SET()
    t.TransformShapeToPolygon(sp, t.GetLayer(), 0, MM(0.002), pcbnew.ERROR_INSIDE)
    r = sp.BBox()
    p = t.GetPosition()
    t.SetPosition(pcbnew.VECTOR2I(p.x + MM(x) - (r.GetLeft() + r.GetRight()) // 2,
                                  p.y + MM(y) - (r.GetTop() + r.GetBottom()) // 2))


def pad_centre(b, ref, num):
    p = [q for q in b.FindFootprintByReference(ref).Pads() if q.GetNumber() == num][0].GetPosition()
    return TO(p.x), TO(p.y)


def body_centre(b, ref):
    fp = b.FindFootprintByReference(ref)
    rs = [g.GetBoundingBox() for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_Fab and
          g.Type() == pcbnew.PCB_SHAPE_T]
    return (TO(min(r.GetLeft() for r in rs)) + TO(max(r.GetRight() for r in rs))) / 2, \
        (TO(min(r.GetTop() for r in rs)) + TO(max(r.GetBottom() for r in rs))) / 2


def stem_via(b):
    for t in b.GetTracks():
        p = t.GetPosition()
        if t.Type() == pcbnew.PCB_VIA_T and 150 < TO(p.y) < 195 and 88 < TO(p.x) < 112:
            return TO(p.x), TO(p.y)
    raise KeyError("no via on the stem")


def symbol_shapes(b, shape):
    return [d for d in b.GetDrawings() if d.Type() == pcbnew.PCB_SHAPE_T and d.GetLayer() == pcbnew.F_SilkS and
            d.GetShape() == shape]


def p_designator(b):
    t = b.FindFootprintByReference("J101").Reference()
    t.SetLayer(pcbnew.F_SilkS)
    t.SetVisible(True)


def p_angle180(b):
    text(b, "1").SetTextAngleDegrees(180)


def p_angle270(b):
    text(b, "SLEEVE -").SetTextAngleDegrees(270)


def p_mirror(b):
    text(b, "CERN-OHL-P-2.0 License").SetMirrored(False)


def p_font(b):
    text(b, "1").SetFontProp("Times New Roman")


def p_stroke(b):
    t = text(b, "10-12V DC")
    t.SetBold(False)
    t.SetFontProp("Arial")
    t.SetTextSize(pcbnew.VECTOR2I(MM(1.0), MM(1.0)))


def p_height(b):
    t = text(b, "CENTRE +")
    t.SetTextSize(pcbnew.VECTOR2I(MM(0.9), MM(0.9)))


def p_width(b):
    lines = symbol_shapes(b, pcbnew.SHAPE_T_SEGMENT)
    lines[0].SetWidth(MM(0.1))


def p_pad(b):
    move_ink_to(text(b, "SLEEVE -"), *pad_centre(b, "FB101", "1"))


def p_mask(b):
    t = text(b, "SLEEVE -")
    sp = pcbnew.SHAPE_POLY_SET()
    t.TransformShapeToPolygon(sp, t.GetLayer(), 0, MM(0.002), pcbnew.ERROR_INSIDE)
    r = sp.BBox()
    s = pcbnew.PCB_SHAPE(b)
    s.SetShape(pcbnew.SHAPE_T_RECT)
    s.SetLayer(pcbnew.F_Mask)
    s.SetFilled(True)
    s.SetWidth(0)
    s.SetStart(pcbnew.VECTOR2I(r.GetLeft() + MM(0.5), r.GetTop() + MM(0.2)))
    s.SetEnd(pcbnew.VECTOR2I(r.GetLeft() + MM(1.0), r.GetTop() + MM(0.6)))
    b.Add(s)


def p_via(b):
    move_ink_to(text(b, "1"), *stem_via(b))


def p_edge(b):
    t = text(b, "SLEEVE -")
    sp = pcbnew.SHAPE_POLY_SET()
    t.TransformShapeToPolygon(sp, t.GetLayer(), 0, MM(0.002), pcbnew.ERROR_INSIDE)
    r = sp.BBox()
    move_ink_to(t, TO(r.GetLeft() + r.GetRight()) / 2, TO(r.GetTop() + r.GetBottom()) / 2 + 1.5)


def p_label(b):
    c = text(b, "CENTRE +")
    sp = pcbnew.SHAPE_POLY_SET()
    c.TransformShapeToPolygon(sp, c.GetLayer(), 0, MM(0.002), pcbnew.ERROR_INSIDE)
    r = sp.BBox()
    move_ink_to(text(b, "SLEEVE -"), TO(r.GetLeft() + r.GetRight()) / 2, TO(r.GetBottom()) + 0.55)


def p_body(b):
    x, y = body_centre(b, "L201")
    move_ink_to(text(b, "1"), x, y)


def p_near(b):
    move_ink_to(text(b, "1"), 100.0, 205.0)


def p_required(b):
    b.Remove(text(b, "SLEEVE -"))


def p_symbol(b):
    for d in symbol_shapes(b, pcbnew.SHAPE_T_ARC):
        b.Remove(d)


def p_back(b):
    for d in list(b.GetDrawings()):
        if d.Type() == pcbnew.PCB_TEXT_T and "Teklabs" in d.GetText():
            b.Remove(d)


def p_swap(b):
    back = sorted([d for d in b.GetDrawings() if d.Type() == pcbnew.PCB_TEXT_T and d.GetLayer() == pcbnew.B_SilkS],
                  key=lambda d: d.GetPosition().y)
    p0, p1 = back[0].GetPosition(), back[1].GetPosition()
    back[0].SetPosition(p1)
    back[1].SetPosition(p0)


# name: (planter, kind wanted in the failures, kinds allowed)
CASES = [
    ("designator printed", p_designator, "designator", {"designator"}),
    ("text at 180 degrees", p_angle180, "angle", {"angle"}),
    ("text at 270 degrees", p_angle270, "angle", {"angle", "label", "pad", "mask", "via", "body", "edge", "near"}),
    ("back text not mirrored", p_mirror, "mirror", {"mirror"}),
    ("text not in Arial", p_font, "font", {"font"}),
    ("Arial regular, thin stroke", p_stroke, "stroke", {"font"}),
    ("text under the height", p_height, "height", {"font", "label"}),
    ("symbol line too thin", p_width, "width", {"width"}),
    ("text on a pad", p_pad, "pad", {"pad", "mask", "label", "body", "via", "near"}),
    ("mask opening under a text", p_mask, "mask", {"mask"}),
    ("text on a via", p_via, "via", {"via", "pad", "mask", "label", "body", "near"}),
    ("text over the edge", p_edge, "edge", {"edge", "near"}),
    ("text on another text", p_label, "label", {"label"}),
    ("text on a part's body", p_body, "body", {"body", "pad", "mask", "via", "label", "near"}),
    ("fixed label far from its part", p_near, "near", {"near", "via", "pad", "mask", "label", "body"}),
    ("fixed label missing", p_required, "required", {"required"}),
    ("polarity symbol missing", p_symbol, "polarity symbol", {"required"}),
    ("back licence line missing", p_back, "back text", {"required"}),
    ("back line in the wrong order", lambda b: p_swap(b), "back text", {"required", "label"}),
]
KINDS = ("designator", "angle", "mirror", "font", "width", "pad", "mask", "via", "edge", "label", "body", "near",
         "required")


def run_check(board, extra, table):
    cmd = [sys.executable, "-I", CHECK, "--board", board] + (["--table", table] if table else []) + extra
    r = subprocess.run(cmd, capture_output=True, text=True)
    fails = [l for l in r.stdout.splitlines() if l.startswith("FAIL ")]
    kinds = set()
    for l in fails:
        why = l.split(": ", 1)[1] if ": " in l else l
        for part in why.split("; "):
            k = part.split(":", 1)[0].strip()
            if k in KINDS:
                kinds.add(k)
    return r.returncode, fails, kinds, r.stdout


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--board", default=os.path.join(ROOT, "hardware", "blinky.kicad_pcb"))
    a.add_argument("--table")
    a.add_argument("--plant", nargs=2, help=argparse.SUPPRESS)     # internal: case number and output board
    args = a.parse_args()
    if args.plant:          # one case planted in a fresh process (repeated LoadBoard in one process is not reliable)
        b = pcbnew.LoadBoard(args.board)
        CASES[int(args.plant[0])][1](b)
        pcbnew.SaveBoard(args.plant[1], b)
        return 0
    os.makedirs(OUT, exist_ok=True)
    bad = []
    rc, fails, kinds, out = run_check(args.board, [], args.table)
    print("%s clean board: exit %d, %d failures" % ("ok  " if rc == 0 else "FAIL", rc, len(fails)))
    if rc != 0:
        bad.append("clean board")
        print(out)
    for k, (name, plant, want, allowed) in enumerate(CASES):
        path = os.path.join(OUT, "case%02d.kicad_pcb" % k)
        subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--board", args.board, "--plant", str(k),
                        path], capture_output=True, text=True)
        rc, fails, kinds, out = run_check(path, [] if plant is p_stroke else ["--no-drc"], args.table)
        hit = any(want in f for f in fails)
        extra = kinds - allowed
        ok = rc == 1 and hit and not extra
        print("%s %-34s exit %d, %d failures, kinds %s%s" % ("ok  " if ok else "FAIL", name, rc, len(fails),
              ",".join(sorted(kinds)), "" if not extra else " (not allowed: %s)" % ",".join(sorted(extra))))
        if not ok:
            bad.append(name)
            print(out)
    # options
    opts = [("--font Times New Roman fails every text", ["--font", "Times New Roman"], 1, "font"),
            ("--symbol J501: no symbol near J501", ["--symbol", "J501"], 1, "polarity symbol"),
            ("--clearance 3 fails", ["--clearance", "3", "--no-drc"], 1, "pad"),
            ("--edge 4 fails", ["--edge", "4", "--no-drc"], 1, "edge"),
            ("--constraint CN-999: bad input", ["--constraint", "CN-999"], 2, "no row"),
            ("--verbose prints the passes", ["--verbose", "--no-drc"], 0, "pass text"),
            ("--no-drc skips KiCad's DRC", ["--no-drc"], 0, "silk_labels: 0 failed")]
    for name, extra_args, want_rc, want in opts:
        rc, fails, kinds, out = run_check(args.board, extra_args, args.table)
        ok = rc == want_rc and want in out
        print("%s option %-40s exit %d" % ("ok  " if ok else "FAIL", name, rc))
        if not ok:
            bad.append(name)
            print(out)
    rc = subprocess.run([sys.executable, "-I", CHECK, "--board", args.board, "--table", "/nonexistent.csv"],
                        capture_output=True, text=True).returncode
    print("%s option --table missing file: exit %d" % ("ok  " if rc == 2 else "FAIL", rc))
    if rc != 2:
        bad.append("--table")
    rc = subprocess.run([sys.executable, "-I", CHECK, "--project", OUT] + (["--table", args.table] if args.table
                        else []), capture_output=True, text=True).returncode
    print("%s option --project with no board: exit %d" % ("ok  " if rc == 2 else "FAIL", rc))
    if rc != 2:
        bad.append("--project")
    shutil.rmtree(OUT, ignore_errors=True)
    print("test_silk_labels: %d cases failed%s" % (len(bad), (": " + ", ".join(bad)) if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
