"""Project footprints and 3D box models, made from the makers' drawings (DC-120). Written here (BR-03-02),
Python 3 standard library only. gen_sch.py calls write_all() before it places a part, so the schematic
points at footprints that exist; scripts/checks/footprint_check.py compares every pad with the drawing.

Each FOOTPRINTS entry holds the drawing's figures with their source. Coordinates in mm, KiCad's board
frame (x right, y down), seen from the top. 3D models are simple boxes at the drawing's maximum body size
(schematic.md, Parts not in the KiCad libraries, step 3), written as VRML in KiCad's 0.1 inch unit.
"""
import os
import uuid

LIB = "blinky"                       # the project footprint library: hardware/blinky.pretty
NS = uuid.UUID("9d1c2f7e-3a55-4c0b-8e61-0b5f2c7a4d10")

# name: dict(descr, pads [(number, kind, x, y, w, h, drill)], body (x0, y0, x1, y1), height, source)
FOOTPRINTS = {
    "DC-044D-2.5A-2.0-SMT": {
        "descr": "XKB DC-044D-2.5A-2.0-SMT barrel jack, 2.0 mm pin; pads from the maker drawing X-DC-044D-2.5A-2.0-SMT "
                 "rev A1, P.C.B LAYOUT (DS-820, DS-821); origin at the body centre on the jack axis; pad numbers are "
                 "the drawing's contact numbers 2, 3, 4 (reading: the single pad is contact 4, the centre pin; DC-122 "
                 "joins 2 and 3 to the return, so their order does not matter); not final until the ST8 check (DC-120)",
        # contact 2 at depth 6.80, contact 3 at depth 10.40, both on the two-pad side, inner edge 5.50 from the axis,
        # 2.00 x 3.00; contact 4 at depth 10.40 on the other side (reading: inner edge 3.00 from the axis); the
        # depth is measured from the body's rear edge, 11.60 deep; the body centre is at depth 5.80
        "pads": [("2", "smd", 6.80 - 5.80, -7.00, 2.00, 3.00, 0),
                 ("3", "smd", 10.40 - 5.80, -7.00, 2.00, 3.00, 0),
                 ("4", "smd", 10.40 - 5.80, 4.50, 2.00, 3.00, 0),
                 ("", "np_thru_hole", 2.60 - 5.80, -4.80, 1.60, 1.60, 1.60),
                 ("", "np_thru_hole", 3.80 - 5.80, 0.00, 1.60, 1.60, 1.60)],
        # body 11.60 deep x 9.50 wide, the axis 6.00 from the two-pad side (front view); height 7.00
        "body": (-5.80, -6.00, 5.80, 3.50), "height": 7.00,
        "source": "DS-820, DS-821; peg holes 1.60 mm for the 1.40 mm pegs (own figure: the drawing gives no hole, DS-824)",
    },
    # BR-04-08: J101 through-hole jack (DC-193). The drawing's P.C.B layout (DS-1554) has the jack's front face on
    # its top line, depth increasing down the page; turned here so the mouth is at -x like the SMD jack before it:
    # x = depth - 5.80 (the body centre at half the 11.60 depth), y = -(drawing's lateral X, right positive).
    "DC-044A-2.5A-2.0": {
        "descr": "XKB DC-044A-2.5A-2.0 through-hole barrel jack, 2.0 mm pin, 5.5 x 2.1 mm plug; holes from the maker "
                 "drawing DC-044A-2.5A-2.0 rev A2, P.C.B layout (DS-1554, DS-1555): contacts 4 (centre pin), 3, 2 in a "
                 "row 10.50 behind the front face, the two cover lugs 5 at 3.00, the plastic peg at 4.10; origin at "
                 "the body centre on the jack axis, mouth at -x; plated slots widened for the maker's hole "
                 "tolerance (DC-193, BR-04-08)",
        # contacts: maker slot 1.6 x 0.8 for 1.40 +/- 0.10 x 0.30 terminals; drawn 1.8 x 0.8 so the slot at the
        # fab's -0.15 mm slot tolerance still passes a 1.50 mm terminal (own figure); pad ring 0.40 (pth_annular 0.254)
        "pads": [("4", "thru_hole", 10.50 - 5.80, 3.40, 2.60, 1.60, (1.80, 0.80)),
                 ("3", "thru_hole", 10.50 - 5.80, 0.00, 2.60, 1.60, (1.80, 0.80)),
                 ("2", "thru_hole", 10.50 - 5.80, -5.20, 2.60, 1.60, (1.80, 0.80)),
                 # cover lugs: maker slot 2.0 x 0.5 for the 1.40 x 0.20 lugs; drawn 2.0 x 0.6, off the fab's 0.5 floor
                 ("5", "thru_hole", 3.00 - 5.80, 3.65, 2.80, 1.40, (2.00, 0.60)),
                 ("5", "thru_hole", 3.00 - 5.80, -6.15, 2.80, 1.40, (2.00, 0.60)),
                 # peg: the maker's 2.0 x 2.0 square cannot be drilled; the peg is 1.40 +/- 0.10 wide (front view)
                 # and square (bottom view, by scale), so at most 2.12 mm across its corners: a 2.20 mm round hole
                 ("", "np_thru_hole", 4.10 - 5.80, 0.00, 2.20, 2.20, 2.20)],
        # body 10.20 +/- 0.30 wide (lugs at 6.15 and 3.65 from the axis), 11.60 +/- 0.30 deep, 7.30 high
        # (X.xx +/- 0.20): at the maximum, the front face kept on the front line
        "body": (-5.80, -6.54, 6.10, 3.97), "height": 7.50,
        "silk_front_clear": 0.30,       # no silk within this of the mouth's face: it sits on the board edge (FD-441)
        "source": "DS-1554, DS-1555, DS-1556; slot widths and the peg hole own figures (BR-04-08)",
    },
    "L_Bourns_SRP1038A": {
        "descr": "Bourns SRP1038A-100M shielded inductor, lead frame terminal; pads from the maker's Recommended "
                 "Layout (DS-1064): 13.6 mm outside to outside, 5.4 mm gap, 3.5 mm high, so 4.1 x 3.5 mm pads; "
                 "body 11.0 x 10.0 x 3.8 mm (DS-1063); no polarity (DS-1048)",
        "pads": [("1", "smd", -(13.6 / 2 - 4.1 / 2), 0.0, 4.10, 3.50, 0),
                 ("2", "smd", 13.6 / 2 - 4.1 / 2, 0.0, 4.10, 3.50, 0)],
        "body": (-5.75, -5.30, 5.75, 5.30), "height": 4.00,        # maximum: 11.0 + 0.5, 10.0 + 0.3, 3.8 + 0.2
        "source": "DS-1063, DS-1064",
    },
    "Fuse_Littelfuse_1812L": {
        "descr": "Littelfuse 1812L series PTC, 1812L075/33DR; pads from the maker's Pad Layout (DS-861): 1.78 x 3.15 mm, "
                 "3.45 mm apart between inner edges; body A 4.73 x B 3.41 x C 1.55 mm maximum (DS-860)",
        "pads": [("1", "smd", -(3.45 / 2 + 1.78 / 2), 0.0, 1.78, 3.15, 0),
                 ("2", "smd", 3.45 / 2 + 1.78 / 2, 0.0, 1.78, 3.15, 0)],
        "body": (-4.73 / 2, -3.41 / 2, 4.73 / 2, 3.41 / 2), "height": 1.55,
        "source": "DS-860, DS-861",
    },
    # BR-03-08: the 3V3 supply, SWD header and User controls frames
    "SOT-89-3_TabNoNet": {
        "descr": "HT7333-A SOT89 with the tab land apart from pad 2 and on no net (DC-090, DC-109): KiCad 10 "
                 "Package_TO_SOT_SMD:SOT-89-3 pads 1, 2 and 3 kept as they are (that footprint cites a Microchip "
                 "drawing; Holtek gives no land pattern, DS-589), and its pad 2 shape split: the lead land stays "
                 "pad 2, the tab land becomes pad 'tab' with a 0.30 mm gap; not final until Holtek's package "
                 "document is read (DC-090)",
        # pad 1 (-1.95, -1.5) 1.3 x 0.9; pad 2 lead land: KiCad's anchor rect (-1.8625, 0) 1.475 x 0.9;
        # tab land: KiCad's polygon x -1.125 to 2.0, y +/-0.8665, less 0.30 mm at its lead end
        "pads": [("1", "smd", -1.95, -1.5, 1.3, 0.9, 0),
                 ("2", "smd", -1.8625, 0.0, 1.475, 0.9, 0),
                 ("3", "smd", -1.95, 1.5, 1.3, 0.9, 0),
                 ("tab", "smd", (-0.825 + 2.0) / 2, 0.0, 2.0 + 0.825, 1.733, 0)],
        # body at Holtek's maximum: C 2.70 lead edge to tab edge, A 4.70 across the leads, I 1.60 high (DS-572..581)
        "body": (-1.35, -2.35, 1.35, 2.35), "height": 1.60,
        "model": "${KICAD10_3DMODEL_DIR}/Package_TO_SOT_SMD.3dshapes/SOT-89-3.step",
        "source": "KiCad SOT-89-3 pads; Holtek outline DS-572 to DS-582; DC-090",
    },
    "PinHeader_2x05_P1.27mm_Amphenol_20021121": {
        "descr": "Amphenol 20021121-00010C4LF 2 x 5 1.27 mm SMD header without post; pads from the maker's "
                 "RECOMMENDED PCB LAYOUT (DS-1039): 0.76 wide, 6.30 outside to outside, 2.40 inside, 1.27 pitch, "
                 "so 1.95 x 0.76 mm pads at +/-2.175 mm; odd pins one row, pin 2 beside pin 1 (DS-1036); the "
                 "post holes are for the product with post only, so none; drawing turned 90 degrees, pin 1 top left",
        "pads": [(str(2 * r + c + 1), "smd", (-2.175, 2.175)[c], -2.54 + 1.27 * r, 1.95, 0.76, 0)
                 for r in range(5) for c in range(2)],
        # housing 6.35 x 3.43 mm (DS-1038), height 1.5 + 3.05 mating length
        "body": (-3.43 / 2, -6.35 / 2, 3.43 / 2, 6.35 / 2), "height": 4.55,
        "model": "${KICAD10_3DMODEL_DIR}/Connector_PinHeader_1.27mm.3dshapes/PinHeader_2x05_P1.27mm_Vertical_SMD.step",
        "source": "DS-1036, DS-1038, DS-1039",
    },
    "SW_SPDT_Shouhan_MSK12C02_T4": {
        "descr": "SHOU HAN MSK12C02 slide switch; pads from the maker's mounting reference (DS-1010) as KiCad 10 "
                 "Button_Switch_SMD:SW_SPDT_Shouhan_MSK12C02 places them (the drawing turned 180 degrees), with the "
                 "four mounting tabs numbered 4, the drawing's terminal 4 (DS-997, design/pins.csv), in place of "
                 "KiCad's SH; terminals 0.6 x 1.3 mm, tabs 1.05 x 0.7 mm, post holes 0.85 mm",
        "pads": [("1", "smd", -2.25, -1.95, 0.6, 1.3, 0), ("2", "smd", 0.75, -1.95, 0.6, 1.3, 0),
                 ("3", "smd", 2.25, -1.95, 0.6, 1.3, 0),
                 ("4", "smd", -3.675, -1.1, 1.05, 0.7, 0), ("4", "smd", -3.675, 1.1, 1.05, 0.7, 0),
                 ("4", "smd", 3.675, -1.1, 1.05, 0.7, 0), ("4", "smd", 3.675, 1.1, 1.05, 0.7, 0),
                 ("", "np_thru_hole", -1.5, 0.0, 0.85, 0.85, 0.85), ("", "np_thru_hole", 1.5, 0.0, 0.85, 0.85, 0.85)],
        # body 8 +/- 0.2 long, 2.8 +/- 0.1 deep, 1.4 +/- 0.1 high (DS-1009); the actuator stands 1.45 above it
        "body": (-4.1, -1.45, 4.1, 1.45), "height": 1.5,
        "source": "DS-1009, DS-1010",
    },
    "SW_Push_XKB_TS-1187A_ABCD": {
        "descr": "XKB TS-1187A-B-A-B tact switch; pads from the maker's P.C.B LAYOUT TOP VIEW (DS-1031): 7.0 "
                 "outside and 5.0 inside across, 4.5 outside and 3.0 inside down, so 1.0 x 0.75 mm pads at "
                 "+/-3.0, +/-1.875 mm; numbered with the drawing's terminal letters A (top left), B (top right), "
                 "C (bottom left), D (bottom right), A-B and C-D joined inside (DS-1022)",
        "pads": [("A", "smd", -3.0, -1.875, 1.0, 0.75, 0), ("B", "smd", 3.0, -1.875, 1.0, 0.75, 0),
                 ("C", "smd", -3.0, 1.875, 1.0, 0.75, 0), ("D", "smd", 3.0, 1.875, 1.0, 0.75, 0)],
        # body 5.1 +/- 0.05 square, height code A 1.5 +/- 0.05 mm (DS-1030)
        "body": (-2.575, -2.575, 2.575, 2.575), "height": 1.55,
        "source": "DS-1022, DS-1030, DS-1031",
    },
    # BR-03-10: the LED chain frame
    "LED_SK6805MICRO-J_2.7x2.4mm": {
        "descr": "OPSCO SK6805MICRO-J addressable LED, 2.7 x 2.4 x 1.1 mm; pads from the maker's PCB recommended "
                 "pad size (DS-651, section 6 p5): four 0.75 x 0.4 mm pads, 1.2 mm between the pad columns and "
                 "0.9 mm between the pad rows (inner edges), so centres at +/-0.975, +/-0.65 mm; top view as drawn: "
                 "2 DIN top left, 1 GND top right, 3 VDD bottom left, 4 DOUT bottom right (DS-648, DS-651); pin 1 "
                 "at the chamfered corner (DS-648), marked on the silkscreen. KiCad's LED_SK6805_PLCC4_2.4x2.7mm_P1.3mm "
                 "is not used: its pads are numbered for another part (1 top left) and are 1.0 x 0.6 mm at 2.0 mm",
        "pads": [("2", "smd", -0.975, -0.65, 0.75, 0.4, 0), ("1", "smd", 0.975, -0.65, 0.75, 0.4, 0),
                 ("3", "smd", -0.975, 0.65, 0.75, 0.4, 0), ("4", "smd", 0.975, 0.65, 0.75, 0.4, 0)],
        # body 2.7 x 2.4 x 1.1 mm +/- 0.1 (DS-648, DS-650), at the maximum
        "body": (-1.4, -1.25, 1.4, 1.25), "height": 1.2,
        "pin1": (1.8, -1.5),
        "source": "DS-648, DS-650, DS-651",
    },
}


def n(v):
    s = ("%.4f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def uid(*key):
    return str(uuid.uuid5(NS, "/".join(str(k) for k in key)))


def _line(name, layer, a, b, width):
    return ('\t(fp_line\n\t\t(start %s %s)\n\t\t(end %s %s)\n\t\t(stroke\n\t\t\t(width %s)\n\t\t\t(type solid)\n\t\t)\n'
            '\t\t(layer "%s")\n\t\t(uuid "%s")\n\t)\n' % (n(a[0]), n(a[1]), n(b[0]), n(b[1]), n(width), layer,
                                                       uid(name, layer, a, b)))


def _rect(name, layer, box, width):
    x0, y0, x1, y1 = box
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return "".join(_line(name, layer, a, b, width) for a, b in zip(pts, pts[1:]))


def _clip(seg, boxes):
    """Pieces of an axis-aligned segment that lie outside every box."""
    (ax, ay), (bx, by) = seg
    horiz = ay == by
    lo, hi = (min(ax, bx), max(ax, bx)) if horiz else (min(ay, by), max(ay, by))
    cuts = []
    for x0, y0, x1, y1 in boxes:
        if horiz and y0 <= ay <= y1:
            cuts.append((x0, x1))
        elif not horiz and x0 <= ax <= x1:
            cuts.append((y0, y1))
    pieces, start = [], lo
    for c0, c1 in sorted(cuts):
        if c1 <= start or c0 >= hi:
            continue
        if c0 > start:
            pieces.append((start, c0))
        start = max(start, c1)
    if start < hi:
        pieces.append((start, hi))
    out = []
    for p0, p1 in pieces:
        if p1 - p0 < 0.2:
            continue
        out.append(((p0, ay), (p1, ay)) if horiz else ((ax, p0), (ax, p1)))
    return out


def footprint_text(name, fp, model):
    x0, y0, x1, y1 = fp["body"]
    pad_boxes = [(x - w / 2 - 0.25, y - h / 2 - 0.25, x + w / 2 + 0.25, y + h / 2 + 0.25)
                 for _, _, x, y, w, h, _ in fp["pads"]]
    cx0 = min([x0] + [b[0] + 0.0 for b in pad_boxes]) - 0.25
    cy0 = min([y0] + [b[1] for b in pad_boxes]) - 0.25
    cx1 = max([x1] + [b[2] for b in pad_boxes]) + 0.25
    cy1 = max([y1] + [b[3] for b in pad_boxes]) + 0.25
    smd = all(kind == "smd" for _, kind, *_ in fp["pads"] if _)
    t = '(footprint "%s"\n\t(version 20260206)\n\t(generator "pcbnew")\n\t(generator_version "10.0")\n' % name
    t += '\t(layer "F.Cu")\n\t(descr "%s")\n\t(tags "%s")\n' % (fp["descr"].replace('"', "'"), name)
    for prop, value, at, layer, hide in (("Reference", "REF**", (0, cy0 - 1.0), "F.SilkS", False),
                                         ("Value", name, (0, cy1 + 1.0), "F.Fab", False),
                                         ("Datasheet", "", (0, 0), "F.Fab", True),
                                         ("Description", "", (0, 0), "F.Fab", True)):
        t += ('\t(property "%s" "%s"\n\t\t(at %s %s 0)\n%s\t\t(layer "%s")\n%s\t\t(uuid "%s")\n\t\t(effects\n'
              '\t\t\t(font\n\t\t\t\t(size 1 1)\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n'
              % (prop, value, n(at[0]), n(at[1]), "\t\t(unlocked yes)\n" if hide else "", layer,
                 "\t\t(hide yes)\n" if hide else "", uid(name, prop)))
    tht = any(kind == "thru_hole" for _, kind, *_ in fp["pads"])
    t += "\t(attr %s)\n\t(duplicate_pad_numbers_are_jumpers no)\n" % ("through_hole" if tht else "smd")
    s = 0.11
    edges = [((x0 - s, y0 - s), (x1 + s, y0 - s)), ((x1 + s, y0 - s), (x1 + s, y1 + s)),
             ((x1 + s, y1 + s), (x0 - s, y1 + s)), ((x0 - s, y1 + s), (x0 - s, y0 - s))]
    silk_cuts = list(pad_boxes)
    if fp.get("silk_front_clear") is not None:
        # the mouth's face (-x) sits on the board edge: no silk there, nor within this distance of it
        silk_cuts.append((x0 - 1.0, y0 - 1.0, x0 + fp["silk_front_clear"], y1 + 1.0))
    for e in edges:
        for a, b in _clip(e, silk_cuts):
            t += _line(name, "F.SilkS", a, b, 0.12)
    if fp.get("pin1"):
        # pin 1 mark: a short silkscreen bar outside the body at the pin 1 corner, clear of the pads
        px, py = fp["pin1"]
        t += _line(name, "F.SilkS", (px, py), (px, py + 0.5), 0.12)
        t += _line(name, "F.SilkS", (px, py), (px - 0.5, py), 0.12)
    t += _rect(name, "F.CrtYd", (round(cx0, 2), round(cy0, 2), round(cx1, 2), round(cy1, 2)), 0.05)
    t += _rect(name, "F.Fab", (x0, y0, x1, y1), 0.1)
    t += ('\t(fp_text user "${REFERENCE}"\n\t\t(at 0 0 0)\n\t\t(layer "F.Fab")\n\t\t(uuid "%s")\n\t\t(effects\n'
          '\t\t\t(font\n\t\t\t\t(size 1 1)\n\t\t\t\t(thickness 0.15)\n\t\t\t)\n\t\t)\n\t)\n' % uid(name, "reftext"))
    for i, (num, kind, x, y, w, h, drill) in enumerate(fp["pads"]):
        if kind == "smd":
            t += ('\t(pad "%s" smd rect\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(layers "F.Cu" "F.Mask" "F.Paste")\n'
                  '\t\t(uuid "%s")\n\t)\n' % (num, n(x), n(y), n(w), n(h), uid(name, "pad", i)))
        elif kind == "thru_hole":
            # a plated slot: oval pad round an oval drill (drill = (length along x, width along y))
            dw, dh = drill
            t += ('\t(pad "%s" thru_hole oval\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(drill oval %s %s)\n'
                  '\t\t(layers "*.Cu" "*.Mask")\n\t\t(remove_unused_layers no)\n\t\t(uuid "%s")\n\t)\n'
                  % (num, n(x), n(y), n(w), n(h), n(dw), n(dh), uid(name, "pad", i)))
        else:
            t += ('\t(pad "" np_thru_hole circle\n\t\t(at %s %s)\n\t\t(size %s %s)\n\t\t(drill %s)\n'
                  '\t\t(layers "*.Cu" "*.Mask")\n\t\t(uuid "%s")\n\t)\n' % (n(x), n(y), n(w), n(h), n(drill),
                                                                       uid(name, "pad", i)))
    t += "\t(embedded_fonts no)\n"
    t += ('\t(model "%s"\n\t\t(offset\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n'
          '\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t)\n' % model)
    return t + ")\n"


def box_wrl(fp):
    """A grey box at the body's maximum outline and height, in KiCad's VRML unit (0.1 inch); the model's
    y axis points the other way from the board's."""
    x0, y0, x1, y1 = fp["body"]
    k = 1 / 2.54
    sx, sy, sz = (x1 - x0) * k, (y1 - y0) * k, fp["height"] * k
    cx, cy, cz = (x0 + x1) / 2 * k, -(y0 + y1) / 2 * k, fp["height"] / 2 * k
    return ("#VRML V2.0 utf8\n# box model from the maker's maximum body outline (scripts/footprints.py)\n"
            "Transform {\n  translation %s %s %s\n  children [\n    Shape {\n      appearance Appearance { material "
            "Material { diffuseColor 0.3 0.3 0.32 } }\n      geometry Box { size %s %s %s }\n    }\n  ]\n}\n"
            % (n(cx), n(cy), n(cz), n(sx), n(sy), n(sz)))


def write_all(hw_dir, declare=None):
    """Write hardware/blinky.pretty/<name>.kicad_mod and hardware/blinky.3dshapes/<name>.wrl for every entry.
    Returns the list of paths written; declare(path) is called for each (the build's output list)."""
    pretty = os.path.join(hw_dir, LIB + ".pretty")
    shapes = os.path.join(hw_dir, LIB + ".3dshapes")
    os.makedirs(pretty, exist_ok=True)
    os.makedirs(shapes, exist_ok=True)
    written = []
    for name, fp in sorted(FOOTPRINTS.items()):
        # a stock model of the same outline when the entry names one, else a box at the drawing's maximum
        model = fp.get("model") or "${KIPRJMOD}/%s.3dshapes/%s.wrl" % (LIB, name)
        files = [(os.path.join(pretty, name + ".kicad_mod"), footprint_text(name, fp, model))]
        if not fp.get("model"):
            files.append((os.path.join(shapes, name + ".wrl"), box_wrl(fp)))
        for path, text in files:
            old = open(path, encoding="utf-8").read() if os.path.isfile(path) else None
            if old != text:
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(text)
            written.append(path)
            if declare:
                declare(path)
    return written
