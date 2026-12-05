"""Project check: the silkscreen as the label sweep set it (CN-123; DC-254 to DC-260).

    python3 scripts/checks/silk_labels.py [--project DIR] [--board FILE] [--constraint CN-123]
                                          [--table CSV] [--clearance MM] [--edge MM] [--font NAME]
                                          [--symbol REF] [--verbose] [--no-drc]

The plan it holds the board to:
  designator  no part's designator (or any footprint text) is printed on F.SilkS or B.SilkS (DC-258); that each is
              on its fab layer once is board_check.py silk's;
  required    each fixed label of the constraint (label:REF=text) once on the silkscreen, within its near: of the
              part's courtyard; the IEC 60417-5926 polarity symbol (a silk arc, a filled silk dot and the '+' and '-'
              texts) within near: of the part named by --symbol (default J101); the board name and the licence lines on
              B.SilkS, read top to bottom, exactly TITLE rev REVISION then BACK_LINES of scripts/gen_pcb.py, read from
              its text (the generator is the one place they are written); a line may wrap at a space.
Each visible silk text (KiCad's own outline of it, font included) and each board-level silk drawing is tested:
  angle       a text drawn at an absolute 0 or 90 degrees (read from the bottom or the right of the stem as it hangs);
  mirror      text on B.SilkS mirrored, text on F.SilkS not;
  font        a text in the named font (default Arial, DC-256) and bold (DC-257), at least the constraint's height:
              tall, and no stroke under the maker's silk line width (design/fab-capabilities.csv silk_text_thickness):
              the outline shrunk by half that width (less 1 um) keeps every piece it had, and KiCad's own DRC
              (kicad-cli, run on the board, not saved) reports no text_thickness or text_height item on silk, since
              KiCad also finds thin joins inside a glyph's loop that split nothing (--no-drc skips this part);
  width       a drawing's line at least that width (a filled shape passes);
  pad, mask   clear of every copper pad and hole on its side, and of every solder-mask opening on its side (pads with
              their mask margin, mask drawings, mask zones), by the clearance;
  via         clear of every via by the clearance;
  edge        inside the outline, the slots and the star's cutout by the edge clearance;
  label       clear of every other silk text and drawing on its layer, and every footprint's silk drawing, by the
              clearance;
  body        off every part's body on its side (the box of its fab-layer drawing); a neighbour's courtyard margin is
              allowed (DC-257).
The board is <name>.kicad_pcb in the project's KiCad folder (design/status.md "KiCad folder:") unless --board names
one. The constraint gives near:, height: and the label: items; its limit is the clearance unless --clearance is
given; --edge defaults to the clearance.
Exit codes: 0 every item passes; 1 an item fails; 2 bad input.

It needs KiCad's Python (pcbnew): under another Python it runs itself again under KiCad's, found by the project's
hwskills/kicad_env.py. Written in this project (BR-04-19) on KiCad 10.0.8's pcbnew API.
Tests: scripts/checks/test_silk_labels.py plants one fault of each kind in copies of the built board.
"""
import argparse
import csv
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

try:
    import pcbnew
except ImportError:
    sys.path.insert(0, os.path.join(ROOT, "hwskills"))
    import kicad_env
    py = kicad_env.kicad_python()
    if os.path.abspath(py) == os.path.abspath(sys.executable):
        sys.exit("silk_labels: pcbnew cannot be imported, even under %s" % py)
    sys.exit(subprocess.call([py, "-I", os.path.abspath(__file__)] + sys.argv[1:]))

TO, MM = pcbnew.ToMM, pcbnew.FromMM
ERR = MM(0.002)
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def kicad_folder(project):
    try:
        with open(os.path.join(project, "design", "status.md"), encoding="utf-8") as f:
            for line in f:
                if line.startswith("KiCad folder:"):
                    return line.split(":", 1)[1].strip().rstrip("/")
    except OSError:
        pass
    return "hardware"


def constraint(project, cid, table=None):
    path = table or os.path.join(project, "design", "constraints.csv")
    for r in read_csv(path):
        if r.get("id") == cid:
            return r
    raise ValueError("no row %s in %s" % (cid, path))


def objects(text):
    out = {}
    for item in text.split(";"):
        k, sep, v = item.strip().partition(":")
        if sep:
            out.setdefault(k.strip(), []).append(v.strip())
    return out


def fab_figure(project, name):
    for r in read_csv(os.path.join(project, "design", "fab-capabilities.csv")):
        if list(r.values())[0] == name:
            return float(re.match(r"[\d.]+", list(r.values())[1]).group(0))
    raise ValueError("no row %s in design/fab-capabilities.csv" % name)


def back_texts(project):
    """The board name and licence lines as scripts/gen_pcb.py writes them."""
    import ast
    with open(os.path.join(project, "scripts", "gen_pcb.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    found = {}
    for node in tree.body:          # module-level constants only, read as literals (nothing is run)
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                names = [e.id for e in tgt.elts] if isinstance(tgt, ast.Tuple) else [getattr(tgt, "id", None)]
                try:
                    val = ast.literal_eval(node.value)
                except ValueError:
                    continue
                vals = list(val) if isinstance(tgt, ast.Tuple) else [val]
                found.update(zip(names, vals))
    if not all(k in found for k in ("TITLE", "REVISION", "BACK_LINES")):
        raise ValueError("scripts/gen_pcb.py: TITLE, REVISION or BACK_LINES not found")
    return ["%s rev %s" % (found["TITLE"], found["REVISION"])] + list(found["BACK_LINES"])


def poly_of(item, layer, extra=0.0):
    if item.Type() in (pcbnew.PCB_TEXT_T, pcbnew.PCB_FIELD_T):
        return _text_poly(item)
    sp = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(sp, layer, MM(extra) if extra else 0, ERR, pcbnew.ERROR_OUTSIDE)
    sp.Simplify()
    return sp


def grown(sp, d):
    q = pcbnew.SHAPE_POLY_SET(sp)
    if d > 0:
        q.Inflate(MM(d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ERR)
    elif d < 0:
        q.Deflate(MM(-d), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ERR)
    q.Simplify()
    return q


def meets(a, b):
    q = pcbnew.SHAPE_POLY_SET(a)
    q.BooleanIntersection(b)
    return q.OutlineCount() > 0 and q.Area() > 1e3          # more than 0.001 mm2 (nm2)


def box(sp):
    r = sp.BBox()
    return (TO(r.GetLeft()), TO(r.GetTop()), TO(r.GetRight()), TO(r.GetBottom()))


def gap(a, c):
    return math.hypot(max(a[0] - c[2], c[0] - a[2], 0.0), max(a[1] - c[3], c[1] - a[3], 0.0))


def rect(x0, y0, x1, y1):
    c = pcbnew.SHAPE_LINE_CHAIN()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        c.Append(MM(x), MM(y))
    c.SetClosed(True)
    sp = pcbnew.SHAPE_POLY_SET()
    sp.AddOutline(c)
    return sp


def run(args):
    project = os.path.abspath(args.project)
    folder = os.path.join(project, kicad_folder(project))
    board_path = args.board or os.path.join(folder, [n for n in sorted(os.listdir(folder))
                                                     if n.endswith(".kicad_pcb")][0])
    row = constraint(project, args.constraint, args.table)
    objs = objects(row["objects"])
    near = float((objs.get("near") or ["3"])[0])
    height = float((objs.get("height") or ["0"])[0])
    clr = args.clearance if args.clearance is not None else float(row.get("limit") or 0.15)
    edge = args.edge if args.edge is not None else clr
    stroke = fab_figure(project, "silk_text_thickness")
    fixed = []
    for item in objs.get("label", []):
        ref, _, text = item.partition("=")
        fixed.append((ref.strip(), text.strip()))
    backs = back_texts(project)

    b = pcbnew.LoadBoard(board_path)
    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline, False)
    side_layers = {"F": (pcbnew.F_SilkS, pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_CrtYd, pcbnew.F_Fab),
                   "B": (pcbnew.B_SilkS, pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_CrtYd, pcbnew.B_Fab)}
    pads, masks, bodies, fp_silk, courts = ({"F": [], "B": []} for _ in range(5))
    vias = [(poly_of(t, pcbnew.F_Cu), "via at %.2f %.2f" % (TO(t.GetPosition().x), TO(t.GetPosition().y)))
            for t in b.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    printed = []
    for fp in b.GetFootprints():
        ref = fp.GetReference()
        for s, (silk, cu, mask, crt, fab) in side_layers.items():
            for p in fp.Pads():
                what = "%s.%s" % (ref, p.GetNumber() or "hole")
                hole = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
                if p.IsOnLayer(cu) or hole:
                    sp = poly_of(p, cu) if p.IsOnLayer(cu) else pcbnew.SHAPE_POLY_SET()
                    if sp.OutlineCount() == 0:
                        p.TransformHoleToPolygon(sp, 0, ERR, pcbnew.ERROR_OUTSIDE)
                    pads[s].append((sp, what))
                if p.IsOnLayer(mask):
                    sp = pcbnew.SHAPE_POLY_SET()
                    p.TransformShapeToPolygon(sp, mask, max(p.GetSolderMaskExpansion(mask), 0), ERR,
                                              pcbnew.ERROR_OUTSIDE)
                    masks[s].append((sp, "mask opening of " + what))
            for g in fp.GraphicalItems():
                if g.Type() == pcbnew.PCB_SHAPE_T and g.GetLayer() == silk:
                    fp_silk[s].append((poly_of(g, silk), "%s's silk drawing" % ref))
                if g.Type() == pcbnew.PCB_SHAPE_T and g.GetLayer() == mask:
                    masks[s].append((poly_of(g, mask), "%s's mask drawing" % ref))
            rs = [g.GetBoundingBox() for g in fp.GraphicalItems()
                  if g.Type() == pcbnew.PCB_SHAPE_T and g.GetLayer() == fab]
            if rs:
                bodies[s].append((rect(min(TO(r.GetLeft()) for r in rs), min(TO(r.GetTop()) for r in rs),
                                       max(TO(r.GetRight()) for r in rs), max(TO(r.GetBottom()) for r in rs)),
                                  ref))
            cy = fp.GetCourtyard(crt)
            if cy.OutlineCount():
                courts[s].append((ref, box(cy)))
        for t in [fp.Reference(), fp.Value()] + [g for g in fp.GraphicalItems() if g.Type() == pcbnew.PCB_TEXT_T]:
            if t.IsVisible() and t.GetLayer() in SILK:
                printed.append("%s text %r on %s" % (ref, t.GetText(), t.GetLayerName()))
    for d in b.GetDrawings():
        for s, (silk, cu, mask, crt, fab) in side_layers.items():
            if d.GetLayer() == mask:
                masks[s].append((poly_of(d, mask), "mask drawing"))
    for z in b.Zones():
        for s, (silk, cu, mask, crt, fab) in side_layers.items():
            if not z.GetIsRuleArea() and z.IsOnLayer(mask):
                masks[s].append((pcbnew.SHAPE_POLY_SET(z.Outline()), "mask zone"))

    items = [d for d in b.GetDrawings() if d.GetLayer() in SILK and
             (d.Type() != pcbnew.PCB_TEXT_T or d.IsVisible())]
    polys = []
    for d in items:
        polys.append(poly_of(d, d.GetLayer()))
    bad = [(p, "designator: printed on the silkscreen (DC-258: no designator on silk)") for p in printed]

    def court_of(ref):
        for s in ("F", "B"):
            for r, c in courts[s]:
                if r == ref:
                    return c
        return None

    for i, d in enumerate(items):
        s = "B" if d.GetLayer() == pcbnew.B_SilkS else "F"
        is_text = d.Type() == pcbnew.PCB_TEXT_T
        name = "%s %s at %.2f %.2f" % ("text %r" % d.GetText() if is_text else "drawing (%s)" % d.GetShapeStr(),
                                        d.GetLayerName(), TO(d.GetPosition().x), TO(d.GetPosition().y))
        sp = polys[i]
        fails = []
        if is_text:
            ang = round(d.GetDrawRotation().AsDegrees(), 3) % 360
            if min(abs(ang - a) for a in (0, 90, 360)) > 0.01:
                fails.append("angle: drawn at %g degrees (0 or 90 only)" % ang)
            if d.IsMirrored() != (s == "B"):
                fails.append("mirror: %s on %s" % ("mirrored" if d.IsMirrored() else "not mirrored", d.GetLayerName()))
            if args.font and (d.GetFontName() != args.font or not d.IsBold()):
                fails.append("font: %r%s, not %s Bold (DC-256, DC-257)"
                             % (d.GetFontName() or "KiCad stroke font", " bold" if d.IsBold() else "", args.font))
            if TO(d.GetTextHeight()) < height - 1e-6:
                fails.append("font: height %.3f mm, under %.3f mm" % (TO(d.GetTextHeight()), height))
            if sp.OutlineCount() and grown(sp, -(stroke / 2 - 0.001)).OutlineCount() != sp.OutlineCount():
                fails.append("font: a stroke thinner than %.2f mm splits or loses a glyph" % stroke)
        elif not d.IsSolidFill() and TO(d.GetWidth()) < stroke - 1e-6:
            fails.append("width: line %.3f mm, under %.2f mm" % (TO(d.GetWidth()), stroke))
        big = grown(sp, clr)
        for poly, what in pads[s]:
            if meets(big, poly):
                fails.append("pad: within %.2f mm of %s" % (clr, what))
        for poly, what in masks[s]:
            if meets(big, poly):
                fails.append("mask: within %.2f mm of the %s" % (clr, what))
        for poly, what in vias:
            if meets(big, poly):
                fails.append("via: within %.2f mm of the %s" % (clr, what))
        off = grown(sp, edge)
        off.BooleanSubtract(outline)
        if off.OutlineCount() and off.Area() > 1e3:
            fails.append("edge: within %.2f mm of the board edge, a slot or the cutout, or off the board" % edge)
        for j, d2 in enumerate(items):
            if not is_text and d2.Type() != pcbnew.PCB_TEXT_T:
                continue        # board drawings that meet make one figure (the polarity symbol's C, dot and lines)
            if j != i and d2.GetLayer() == d.GetLayer() and meets(big, polys[j]):
                fails.append("label: within %.2f mm of %s" % (clr, "text %r" % d2.GetText()
                                                              if d2.Type() == pcbnew.PCB_TEXT_T else "a silk drawing"))
        for poly, what in fp_silk[s]:
            if meets(big, poly):
                fails.append("label: within %.2f mm of %s" % (clr, what))
        for poly, ref in bodies[s]:
            if meets(sp, poly):
                fails.append("body: on %s's body" % ref)
        if fails:
            bad.append((name, "; ".join(fails)))
        elif args.verbose:
            print("    pass %s" % name)

    # required items
    texts = [(d, polys[i]) for i, d in enumerate(items) if d.Type() == pcbnew.PCB_TEXT_T]
    for ref, text in fixed:
        found = [(d, p) for d, p in texts if d.GetText() == text and d.GetLayer() == pcbnew.F_SilkS]
        if len(found) != 1:
            bad.append(("label %r for %s" % (text, ref), "required: %d on F.SilkS (one wanted)" % len(found)))
            continue
        c = court_of(ref)
        dd = gap(box(found[0][1]), c) if c else 99
        if dd > near + 1e-6:
            bad.append(("label %r for %s" % (text, ref), "near: %.2f mm from %s's courtyard (at most %s)"
                        % (dd, ref, near)))
    c = court_of(args.symbol)
    shapes = [(d, polys[i]) for i, d in enumerate(items) if d.Type() != pcbnew.PCB_TEXT_T and
              d.GetLayer() == pcbnew.F_SilkS and c and gap(box(polys[i]), c) <= near + 1e-6]
    arcs = [d for d, p in shapes if d.GetShape() == pcbnew.SHAPE_T_ARC]
    dots = [d for d, p in shapes if d.GetShape() == pcbnew.SHAPE_T_CIRCLE and d.IsSolidFill()]
    signs = [d.GetText() for d, p in texts if d.GetText() in ("+", "-") and d.GetLayer() == pcbnew.F_SilkS and c and
             gap(box(p), c) <= near + 1e-6]
    if not (arcs and dots and "+" in signs and "-" in signs):
        bad.append(("polarity symbol at %s" % args.symbol, "required: %d arcs, %d filled dots, signs %s within %s mm "
                    "(an arc, a dot, '+' and '-' wanted)" % (len(arcs), len(dots), signs or "none", near)))
    back = [d for d, p in texts if d.GetLayer() == pcbnew.B_SilkS]
    got = " ".join(d.GetText() for d in sorted(back, key=lambda d: d.GetPosition().y))
    if got != " ".join(backs):
        bad.append(("back text", "required: B.SilkS reads %r from the top, %r wanted (a line may wrap at a space)"
                    % (got, " ".join(backs))))
    if not args.no_drc:
        for desc in drc_text_items(board_path):
            bad.append((desc, "font: KiCad's DRC finds a glyph stroke under the minimum (text_thickness)"))
    print("silk_labels: %s; %d silk items, %d printed footprint texts; clearance %.2f mm, edge %.2f mm, near %s mm, "
          "height %s mm, stroke %.2f mm, font %s Bold" % (os.path.relpath(board_path, project), len(items),
                                                         len(printed), clr, edge, near, height, stroke, args.font))
    for name, why in bad:
        print("FAIL %s: %s" % (name, why))
    print("silk_labels: %d failed" % len(bad))
    return 1 if bad else 0


def drc_text_items(board_path):
    """KiCad's own DRC on the board (not saved): its text_thickness and text_height items on the silk layers. KiCad
    tests an outline font glyph by glyph; it finds thin joins (an arch meeting a stem) that the split test above
    does not, since a thin join inside a loop splits nothing."""
    sys.path.insert(0, os.path.join(ROOT, "hwskills"))
    import json
    import kicad_env
    out = os.path.join(ROOT, ".hwtmp", "silk_labels")
    os.makedirs(out, exist_ok=True)
    rep = os.path.join(out, "drc-%s.json" % os.path.splitext(os.path.basename(board_path))[0])
    subprocess.run([kicad_env.kicad_cli(), "pcb", "drc", "--format", "json", "--severity-all", "-o", rep, board_path],
                   capture_output=True, text=True)
    with open(rep, encoding="utf-8") as f:
        data = json.load(f)
    found = []
    for v in data.get("violations", []):
        if v.get("type") in ("text_thickness", "text_height"):
            found += [i.get("description", "") for i in v.get("items", []) if "Silkscreen" in i.get("description", "")]
    return found


def _text_poly(t):
    # the glyphs' own ink: for a text, KiCad 10's TransformShapeToPolygon gives one box round the ink, not the glyphs
    sp = pcbnew.SHAPE_POLY_SET()
    t.TransformTextToPolySet(sp, 0, ERR, pcbnew.ERROR_INSIDE)
    sp.Simplify()
    return sp


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--project", default=ROOT)
    a.add_argument("--board")
    a.add_argument("--constraint", default="CN-123")
    a.add_argument("--table", help="the constraints table (default design/constraints.csv)")
    a.add_argument("--clearance", type=float)
    a.add_argument("--edge", type=float)
    a.add_argument("--font", default="Arial")
    a.add_argument("--symbol", default="J101")
    a.add_argument("--verbose", action="store_true")
    a.add_argument("--no-drc", action="store_true", help="skip KiCad's DRC stroke test (faster)")
    args = a.parse_args()
    try:
        return run(args)
    except (OSError, ValueError, KeyError, IndexError) as e:
        print("silk_labels: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
