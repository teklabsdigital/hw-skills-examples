"""Schematic generator for the blinky star: one sheet in labelled frames (DC-057), one frame per module of
design/modules.csv, and a notes frame with the sheet comments. Written here (BR-03-02) on hwskills/schlib.py.

Run by the build: python3 hwskills/build.py sch erc netlist bom

Drawn: Power input and Buck 5V (BR-03-02); 3V3 supply, SWD header, User controls and LED data buffer
(BR-03-08); LED chain and Microcontroller, the button filter resized for hardware debounce (DC-158) and the
firmware page from firmware/instructions.md (BR-03-10); the fix-up after the schematic review: the PA11
pull-down, two more input capacitors and the input filter position (BR-03-14); six input capacitors and the
1206 input link (BR-03-15, DC-169). Every part value, footprint and sourcing field comes from
design/parts.csv; every value worked out by a calculation comes from design/calcs/, and the sheet comments
are generated from the same scripts. Designators come from each module's block in design/modules.csv.
Coordinates are in schlib units of 2.54 mm; y grows downwards.
"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, os.pardir))
sys.path.insert(0, os.path.join(ROOT, "hwskills"))
sys.path.insert(0, HERE)
import schlib  # noqa: E402
import worstcase  # noqa: E402
import footprints  # noqa: E402

CALCS = os.path.join(ROOT, "design", "calcs")

# frames: (title, x0, y0, x1, y1) in U. The title is the module name of design/modules.csv; Notes holds no part.
FRAMES = [
    ("Power input", 0, 0, 54, 50), ("Buck 5V", 56, 0, 150, 50), ("3V3 supply", 152, 0, 204, 50),
    ("SWD header", 0, 54, 48, 100), ("User controls", 50, 54, 100, 100), ("LED data buffer", 102, 54, 150, 100),
    ("Microcontroller", 152, 54, 204, 100), ("LED chain", 0, 104, 204, 196), ("Notes", 208, 0, 308, 196),
]
DRAWN = ("Power input", "Buck 5V", "3V3 supply", "SWD header", "User controls", "LED data buffer", "LED chain",
         "Microcontroller")


def calc(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(CALCS, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def declare(path):
    out = os.environ.get(schlib.OUTPUTS_ENV)
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(path + "\n")


class Drawing:
    """The one sheet, with the module block named per frame. schlib takes a sheet's designator block from
    its sheet file; on one sheet in frames each frame is a module, so the generator names the block of
    the frame it draws in (a gap in schlib, reported by BR-03-02)."""

    def __init__(self, sch):
        self.sch, self.s = sch, sch.root
        self.blocks = dict((m["module"], m) for m in sch.modules)

    def module(self, name):
        self.sch.block_of[self.s.file] = self.blocks[name]

    def no_module(self):
        self.sch.block_of.pop(self.s.file, None)

    def test_pad(self, x, y, designator):
        """A bench test pad with its pin at (x, y), the pad above; a bare copper pad, kept out of the BOM."""
        p = self.s.place("Connector:TestPoint", "TP", None, x, y, designator=designator,
                         ref=(x + 1, y - 2.5, "left"), val=(x + 1, y - 1.5, "left"))
        self.s.items[-1] = self.s.items[-1].replace("(in_bom yes)", "(in_bom no)", 1)
        return p


def jack_symbol(sch, row):
    """DC-044A-2.5A-2.0, through hole (DC-193): the maker's contacts 4 (centre pin), 3 (the switch contact that
    meets 2 with no plug in), 2 (the sleeve spring) and 5 (the cover, a sleeve contact, its two lugs) (DS-1551).
    Contacts 4, 3 and 2 keep the numbers and nets of the SMD jack before it; 5 is new and joins the return."""
    return sch.make_symbol(
        "DC-044A-2.5A-2.0", row["footprint"], row["datasheet"],
        "XKB DC-044A-2.5A-2.0 through-hole barrel jack, 5.5 x 2.1 mm plug, 2.0 mm pin, centre pin contact 4",
        ((-12.7, -6.35), (2.54, 3.81)),
        [("4", "centre pin", "passive", 5.08, 2.54, 180), ("3", "switch contact", "passive", 5.08, 0, 180),
         ("2", "sleeve spring", "passive", 5.08, -2.54, 180), ("5", "cover", "passive", 5.08, -5.08, 180)],
        reference="J")


def ap64200_symbol(sch, row):
    """AP64200SP-13, SO-8EP: pins 1 to 8 and the exposed pad 9 (DS-001, design/pins.csv)."""
    return sch.make_symbol(
        "AP64200SP-13", row["footprint"], row["datasheet"],
        "Diodes AP64200 3.8 to 40 V 2 A synchronous buck, SO-8EP",
        ((-7.62, -10.16), (7.62, 7.62)),
        [("2", "VIN", "power_in", -10.16, 5.08, 0), ("3", "EN", "input", -10.16, 0, 0),
         ("4", "RT/CLK", "input", -10.16, -5.08, 0), ("1", "BST", "passive", 10.16, 5.08, 180),
         ("8", "SW", "power_out", 10.16, 2.54, 180), ("5", "FB", "input", 10.16, -2.54, 180),
         ("6", "COMP", "passive", 10.16, -5.08, 180), ("7", "GND", "power_in", -1.27, -12.7, 90),
         ("9", "EP", "passive", 1.27, -12.7, 90)], reference="U")


def ht7333_symbol(sch, row):
    """HT7333-A, SOT89: pins 1 GND, 2 VIN, 3 VOUT (DS-516, DS-517 to DS-519) and the unnumbered tab, drawn as
    pin 'tab' on no net (DC-090, design/pins.csv)."""
    return sch.make_symbol(
        "HT7333-A", row["footprint"], row["datasheet"],
        "Holtek HT7333-A 3.3 V 250 mA LDO, SOT89; tab on no net (DC-090)",
        ((-7.62, -5.08), (7.62, 2.54)),
        [("2", "VIN", "power_in", -10.16, 0, 0), ("3", "VOUT", "power_out", 10.16, 0, 180),
         ("1", "GND", "power_in", -1.27, -7.62, 90), ("tab", "~", "passive", 3.81, -7.62, 90)], reference="U")


def buffer_symbol(sch, row):
    """74AHCT1G125GV, SOT753: 1 OE (active low), 2 A, 3 GND, 4 Y, 5 VCC (DS-754 to DS-758)."""
    return sch.make_symbol(
        "74AHCT1G125GV", row["footprint"], row["datasheet"],
        "Nexperia 74AHCT1G125 single 3-state buffer, TTL inputs, SOT753",
        ((-5.08, -5.08), (5.08, 5.08)),
        [("2", "A", "input", -7.62, 0, 0), ("1", "~{OE}", "input", -7.62, -2.54, 0),
         ("4", "Y", "output", 7.62, 0, 180), ("5", "VCC", "power_in", 0, 7.62, 270),
         ("3", "GND", "power_in", 0, -7.62, 90)], reference="U")


def swd_header_symbol(sch, row):
    """20021121-00010C4LF 2 x 5: odd contacts on one side, pin 2 beside pin 1 (DS-1036); roles on the sheet."""
    pins = []
    for i in range(5):
        pins.append((str(2 * i + 1), "~", "passive", -7.62, 5.08 - 2.54 * i, 0))
        pins.append((str(2 * i + 2), "~", "passive", 7.62, 5.08 - 2.54 * i, 180))
    return sch.make_symbol(
        "20021121-00010C4LF", row["footprint"], row["datasheet"],
        "Amphenol 20021121-00010C4LF 2 x 5 1.27 mm SMD header, SWD", ((-5.08, -7.62), (5.08, 7.62)), pins,
        reference="J")


def slide_switch_symbol(sch, row):
    """MSK12C02: the slider joins terminal 2 to 3 or to 1; terminal 4 is the four mounting tabs (DS-997)."""
    return sch.make_symbol(
        "MSK12C02", row["footprint"], row["datasheet"],
        "SHOU HAN MSK12C02 SPDT slide switch, 12 V 50 mA; 2 common, 1 and 3 throws, 4 the mounting tabs",
        ((-5.08, -3.81), (5.08, 3.81)),
        [("2", "~", "passive", -7.62, 0, 0), ("1", "~", "passive", 7.62, 2.54, 180),
         ("3", "~", "passive", 7.62, -2.54, 180), ("4", "~", "passive", 0, -6.35, 90)], reference="SW")


def tact_symbol(sch, row):
    """TS-1187A-B-A-B: A-B joined and C-D joined inside; a press closes A-B to C-D (DS-1022)."""
    return sch.make_symbol(
        "TS-1187A-B-A-B", row["footprint"], row["datasheet"],
        "XKB TS-1187A tact switch, 12 V 50 mA; A-B to C-D when pressed", ((-3.81, -2.54), (3.81, 2.54)),
        [("A", "A", "passive", -1.27, 5.08, 270), ("B", "B", "passive", 1.27, 5.08, 270),
         ("C", "C", "passive", -1.27, -5.08, 90), ("D", "D", "passive", 1.27, -5.08, 90)], reference="SW")


def led_symbol(sch, row):
    """SK6805MICRO-J: 1 GND, 2 DIN, 3 VDD, 4 DOUT (DS-602 to DS-605, design/pins.csv); DIN in on the left, DOUT out
    on the right, VDD at the top, GND at the bottom."""
    return sch.make_symbol(
        "SK6805MICRO-J", row["footprint"], row["datasheet"],
        "OPSCO SK6805MICRO-J addressable RGB LED, 5 mA per colour, 2.7 x 2.4 mm; 1 GND, 2 DIN, 3 VDD, 4 DOUT",
        ((-5.08, -5.08), (5.08, 5.08)),     # tall enough that the VDD and GND names clear DIN and DOUT
        [("2", "DIN", "input", -7.62, 0, 0), ("4", "DOUT", "output", 7.62, 0, 180),
         ("3", "VDD", "power_in", 0, 7.62, 270), ("1", "GND", "power_in", 0, -7.62, 90)], reference="D")


# STM32C011F6P6 TSSOP20 (DS-1100, DS-1297; design/pins.csv names): (number, name, side, row from the top)
MCU_PINS = [("6", "PF2-NRST", "L", 0), ("7", "PA0", "L", 1), ("1", "PB7", "L", 3), ("2", "PC14-OSCX_IN", "L", 4),
            ("3", "PC15-OSCX_OUT", "L", 5), ("8", "PA1", "L", 6), ("9", "PA2", "L", 7), ("10", "PA3", "L", 8),
            ("14", "PA7", "R", 0), ("18", "PA13", "R", 1), ("19", "PA14-BOOT0", "R", 2), ("17", "PA12 [PA10]", "R", 3),
            ("16", "PA11 [PA9]", "R", 4), ("11", "PA4", "R", 5), ("12", "PA5", "R", 6), ("13", "PA6", "R", 7),
            ("15", "PA8", "R", 8), ("20", "PB6", "R", 9)]


def mcu_symbol(sch, row):
    """STM32C011F6P6 TSSOP20: VDD/VDDA pin 4 at the top, VSS/VSSA pin 5 at the bottom, the used pins first."""
    pins = [("4", "VDD/VDDA", "power_in", 0, 17.78, 270), ("5", "VSS/VSSA", "power_in", 0, -17.78, 90)]
    for num, name, side, k in MCU_PINS:
        pins.append((num, name, "bidirectional", -17.78 if side == "L" else 17.78, 10.16 - 2.54 * k,
                     0 if side == "L" else 180))
    return sch.make_symbol(
        "STM32C011F6P6", row["footprint"], row["datasheet"],
        "ST STM32C011F6P6 Arm Cortex-M0+ 48 MHz, 32 KB flash, TSSOP20; pin names as DS13866 Table 12",
        ((-15.24, -15.24), (15.24, 15.24)), pins, reference="U")


def run(s, pts, junctions=()):
    """Wires through the points, split at each, with junction dots where three or more ends meet."""
    s.wire(*pts)
    for j in junctions:
        s.junction(*j)


def draw_power_input(d, ox, oy):
    s = d.s
    d.module("Power input")
    jack = jack_symbol(d.sch, d.sch.parts["J101"])
    y = oy + 16
    j = s.place(jack, "J", None, ox + 6, y, designator="J101", ref=(ox + 1, y - 4.5, "left"),
                val=(ox + 1, y - 3.5, "left"))
    vy = y - 1                                      # the supply line
    # contact 4 (centre pin) to the input filter position, the fuse, the diode and +VIN (protection order:
    # DC-123). The filter position sits on the lead side, ahead of the fuse, so the fuse and the diode stay
    # the only links of design/separate-nets.csv; C101 is on its converter side to damp it (DC-166, DC-168).
    s.wire(j["4"], (ox + 13, vy))
    s.label("VIN_LEAD", ox + 8.5, vy)
    fb = s.midway("Device:FerriteBead", "FB", None, (ox + 13, vy), (ox + 17, vy), designator="FB101", above=1.5)
    s.wire((ox + 17, vy), (ox + 22, vy))
    s.label("VIN_JACK", ox + 17.5, vy)
    f = s.midway("Device:Polyfuse", "F", None, (ox + 22, vy), (ox + 26, vy), designator="F101", above=1.5)
    s.wire((ox + 26, vy), (ox + 31, vy))
    s.label("VIN_FUSED", ox + 26.5, vy)
    dio = s.midway("Diode:SS34", "D", None, (ox + 35, vy), (ox + 31, vy), designator="D101", above=1.5)
    # taps on +VIN: the TVS (down), TP101 (up), C101 (down), the +VIN symbol (up), the power flag at the end
    taps = [ox + 37, ox + 39, ox + 43, ox + 46]
    run(s, [(ox + 35, vy)] + [(t, vy) for t in taps] + [(ox + 52, vy)], [(t, vy) for t in taps])
    gy = oy + 24
    tvs = s.midway("Device:D_Zener", "D", None, (taps[0], vy), (taps[0], gy), designator="D102")
    s.power("GND", taps[0], gy)
    s.wire((taps[1], vy), (taps[1], vy - 2))
    tp1 = d.test_pad(taps[1], vy - 2, "TP101")
    cb = s.midway("Device:C_Polarized", "C", None, (taps[2], vy), (taps[2], gy), designator="C101")
    s.power("GND", taps[2], gy)
    s.wire((taps[3], vy), (taps[3], vy - 2))
    s.power("+VIN", taps[3], vy - 2)
    s.power("PWR_FLAG", ox + 52, vy)
    # the return: contacts 3 and 2 both to GND (DC-122), and the cover's contact 5 with them (DC-193), with its
    # test pad and power flag
    s.wire(j["3"], (ox + 10, y))
    s.wire(j["2"], (ox + 10, y + 1))
    s.wire(j["5"], (ox + 10, y + 2))
    run(s, [(ox + 10, y), (ox + 10, y + 1), (ox + 10, y + 2), (ox + 10, gy)], [(ox + 10, y + 1), (ox + 10, y + 2)])
    run(s, [(ox + 10, gy), (ox + 14, gy), (ox + 20, gy)], [(ox + 10, gy), (ox + 14, gy)])
    s.power("GND", ox + 10, gy)
    s.wire((ox + 14, gy), (ox + 14, gy - 2))
    tp2 = d.test_pad(ox + 14, gy - 2, "TP102")
    s.power("PWR_FLAG", ox + 20, gy)
    return {"J": j.ref, "F": f.ref, "D": dio.ref, "TVS": tvs.ref, "CB": cb.ref, "TP1": tp1.ref, "TP2": tp2.ref,
            "FB": fb.ref}


def draw_buck(d, ox, oy):
    s = d.s
    d.module("Buck 5V")
    sym = ap64200_symbol(d.sch, d.sch.parts["U201"])
    ux, uy = ox + 42, oy + 22
    u = s.place(sym, "U", None, ux, uy, designator="U201", ref=(ux - 3, uy - 4, "left"),
                val=(ux + 1.5, uy + 6.5, "left"))
    # +VIN and the input capacitors (Figure 1 C1, DS-002): six 10 uF, so DS-176's 20 uF is met by the effective
    # capacitance under DC bias at 12.6 V (DC-166, DC-169); the four added ones sit nearest the VIN pin, past
    # the EN divider's top resistor
    rail = oy + 12
    s.power("+VIN", ox + 3, rail)
    # BR-04-32: C214 at ox + 34, the same 4 steps from C213 as the others, and the feed straight down into the VIN
    # pin at ox + 38 (was 36), so C213's and C214's texts clear the next symbol and the wire
    xs = [ox + 3, ox + 6, ox + 10, ox + 14, ox + 18, ox + 22, ox + 26, ox + 30, ox + 34, ox + 38]
    run(s, [(x, rail) for x in xs], [(x, rail) for x in xs[1:9]])
    gy = oy + 18
    cin = []
    for x, ref in zip(xs[1:4] + xs[5:8], ("C201", "C202", "C210", "C211", "C212", "C213")):
        cin.append(s.midway("Device:C", "C", None, (x, rail), (x, gy), designator=ref))
        s.power("GND", x, gy)
    # the high-frequency input capacitor at the VIN pin, 100 nF, as the evaluation board fits one (DC-272 (1),
    # DC-274 (2), FD-639); drawn nearest the pin and kept out of the bulk count above
    c_hf = s.midway("Device:C", "C", None, (xs[8], rail), (xs[8], gy), designator="C214")
    s.power("GND", xs[8], gy)
    s.wire((xs[9], rail), u["VIN"])                 # the VIN pin's end lies at (ox + 38, uy - 2)
    # enable divider: R205 to +VIN, TH201 alone as the low leg (DC-138), R206 not fitted, C209 filter (DC-125)
    eny, gy2 = uy, oy + 30
    xr, xt, xc = ox + 18, ox + 21, ox + 30
    r_top = s.midway("Device:R", "R", None, (xr, rail), (xr, eny), designator="R205")
    run(s, [(xr, eny), (xt, eny), (xc, eny), (ox + 38, eny)], [(xt, eny), (xc, eny)])
    r_bot = s.midway("Device:R", "R", None, (xr, eny), (xr, gy2), designator="R206",
                     ref=(xr - 1, (eny + gy2) / 2.0 - 0.5, "right"), val=(xr - 1, (eny + gy2) / 2.0 + 0.5, "right"))
    s.power("GND", xr, gy2)
    th = s.midway("Device:Thermistor_NTC", "TH", None, (xt, eny), (xt, gy2), designator="TH201")
    s.power("GND", xt, gy2)
    c_en = s.midway("Device:C", "C", None, (xc, eny), (xc, gy2), designator="C209")
    s.power("GND", xc, gy2)
    s.label("BUCK_EN", ox + 31, eny)
    # RT to GND (Figure 1 RT 200 kOhm, DS-083)
    xrt = ox + 35
    s.wire(u["RT/CLK"], (xrt, uy + 2))
    rt = s.midway("Device:R", "R", None, (xrt, uy + 2), (xrt, gy2), designator="R201")
    s.power("GND", xrt, gy2)
    # ground pin and exposed pad (DS-016)
    gb = uy + 7
    s.wire(u["GND"], (u["GND"][0], gb), (u["EP"][0], gb))
    s.wire(u["EP"], (u["EP"][0], gb))
    s.junction(u["EP"][0], gb)
    s.power("GND", u["EP"][0], gb)
    # bootstrap (C3 100 nF BST to SW, DS-006), the switch node to the inductor
    bx, swy = ox + 49, uy - 1
    s.wire(u["BST"], (ox + 47, uy - 2), (ox + 47, oy + 15), (bx, oy + 15))
    c_bst = s.midway("Device:C", "C", None, (bx, oy + 15), (bx, swy), designator="C205")
    run(s, [u["SW"], (bx, swy), (ox + 55, swy)], [(bx, swy)])
    l1 = s.midway("Device:L", "L", None, (ox + 55, swy), (ox + 61, swy), designator="L201", above=1.5)
    # +5V: output capacitors (C2), feedback divider (R1, R2) sensed at the output, C4 position, test pad
    o = [ox + 61, ox + 64, ox + 68, ox + 72, ox + 77, ox + 81, ox + 87, ox + 90]
    run(s, [(x, swy) for x in o], [(x, swy) for x in o[1:7]])
    gy3 = swy + 6
    c3 = s.midway("Device:C", "C", None, (o[1], swy), (o[1], gy3), designator="C203")
    s.power("GND", o[1], gy3)
    c4 = s.midway("Device:C", "C", None, (o[2], swy), (o[2], gy3), designator="C204")
    s.power("GND", o[2], gy3)
    fby = swy + 10
    r1 = s.midway("Device:R", "R", None, (o[3], swy), (o[3], fby), designator="R202")
    r2 = s.midway("Device:R", "R", None, (o[3], fby), (o[3], fby + 6), designator="R203")
    s.power("GND", o[3], fby + 6)
    cff = s.midway("Device:C", "C", None, (o[4], swy), (o[4], fby), designator="C207")
    xfb = ox + 62
    run(s, [(xfb, fby), (o[3], fby), (o[4], fby)], [(o[3], fby)])
    s.wire(u["FB"], (xfb, uy + 1), (xfb, fby))
    # compensation R5 + C5 from COMP to GND, C6 position (DS-014, DS-084)
    xc5, xc6 = ox + 49, ox + 54
    run(s, [u["COMP"], (xc5, uy + 2), (xc6, uy + 2)], [(xc5, uy + 2)])
    r5 = s.midway("Device:R", "R", None, (xc5, uy + 2), (xc5, uy + 8), designator="R204")
    c5 = s.midway("Device:C", "C", None, (xc5, uy + 8), (xc5, uy + 14), designator="C206")
    s.power("GND", xc5, uy + 14)
    c6 = s.midway("Device:C", "C", None, (xc6, uy + 2), (xc6, uy + 8), designator="C208")
    s.power("GND", xc6, uy + 8)
    s.wire((o[5], swy), (o[5], swy - 2))
    tp = d.test_pad(o[5], swy - 2, "TP201")
    s.wire((o[6], swy), (o[6], swy - 2))
    s.power("+5V", o[6], swy - 2)
    s.power("PWR_FLAG", o[7], swy)
    cin_calc = calc("buck_cin")
    cin_worst = cin_calc.effective(len(cin))[1]
    refs = {"U": u.ref, "L": l1.ref, "CIN": tuple(c.ref for c in cin), "COUT": (c3.ref, c4.ref),
            "BST": c_bst.ref, "CHF": c_hf.ref,
            "RT": rt.ref, "R1": r1.ref, "R2": r2.ref, "R5": r5.ref, "C5": c5.ref, "C4": cff.ref, "C6": c6.ref,
            "RTOP": r_top.ref, "RBOT": r_bot.ref, "TH": th.ref, "CEN": c_en.ref, "TP": tp.ref}
    # notes beside the circuits that are not obvious (designators from the parts placed)
    notes = [
        "EN is never tied to VIN (DC-085); the power switch pulls BUCK_EN to GND for off (DC-071, DC-079).",
        "Heat guard: %s alone is the low leg of the EN divider (DC-138); %s is a not-fitted position."
        % (th.ref, r_bot.ref),
        "Input %s: six 10 uF 50 V, %.1f uF left under DC bias at %.1f V and -10 %%; DS-176 asks 20 uF (DC-169)."
        % (", ".join(c.ref for c in cin), cin_worst * 1e6, cin_calc.JUDGE_AT),
        "%s 100 nF at the VIN pin for the switching edges, as the evaluation board fits (DC-272, DC-274)." % c_hf.ref,
        "Not fitted: %s (feed-forward) and %s (second compensation), optional in the datasheet (DS-004, DS-005)."
        % (cff.ref, c6.ref),
        "Feedback %s, %s sensed at the output capacitors and placed at FB (DS-212, DS-221)." % (r1.ref, r2.ref),
    ]
    for i, t in enumerate(notes):
        s.text(t, ox + 2, oy + 40 + 1.8 * i)        # 1.8 (was 2): six notes since C214 (BR-04-32) in the frame
    return refs


def frame_notes(s, lines, ox, y):
    for i, t in enumerate(lines):
        s.text(t, ox + 2, y + 1.6 * i)


def draw_3v3(d, ox, oy, ldo):
    """U401 HT7333-A on +5V with C401 at VIN and C402 at VOUT (Application Circuits, DS-525 to DS-527)."""
    s = d.s
    d.module("3V3 supply")
    ux, rail, gy = ox + 26, oy + 14, oy + 22
    u = s.place(ht7333_symbol(d.sch, d.sch.parts["U401"]), "U", None, ux, rail, designator="U401",
                ref=(ux - 3, rail - 3.5, "left"), val=(ux - 3, rail - 2.5, "left"))
    vin, vout = u["VIN"], u["VOUT"]
    xc1, xc2, xtp, xr = ox + 14, ox + 34, ox + 39, ox + 47
    s.power("+5V", ox + 6, rail - 2)
    run(s, [(ox + 6, rail - 2), (ox + 6, rail), (xc1, rail), vin], [(xc1, rail)])
    c1 = s.midway("Device:C", "C", None, (xc1, rail), (xc1, gy), designator="C401")
    run(s, [vout, (xc2, rail), (xtp, rail), (xr, rail)], [(xc2, rail), (xtp, rail)])
    c2 = s.midway("Device:C", "C", None, (xc2, rail), (xc2, gy), designator="C402")
    s.wire((xtp, rail), (xtp, rail - 2))
    tp = d.test_pad(xtp, rail - 2, "TP401")
    s.wire((xr, rail), (xr, rail - 2))
    s.power("+3V3", xr, rail - 2)
    # the single ground point (DS-527, DS-565, DC-115): C401, pin 1 and C402 meet at one node, one GND symbol
    g = u["GND"]
    run(s, [(xc1, gy), (g[0], gy), (xc2, gy)], [(g[0], gy)])
    s.wire(g, (g[0], gy))
    s.power("GND", g[0], gy)
    s.nc(u["tab"])
    lo, nom, hi = worstcase.extremes(ldo.result, ldo.INPUTS)[:3]
    p, i = ldo.dissipation()
    frame_notes(s, [
        "%s fed from +5V only (DC-090); +3V3 %.2f to %.2f V worst case, %.1f mA most (calculation ldo_3v3)."
        % (u.ref, lo, hi, i * 1e3),
        "%s, %s and %s GND join at one point, the datasheet's 'Single point GND' (DS-565, DC-115)."
        % (c1.ref, c2.ref, u.ref),
        "%s tab on no net, its own land (DC-090, DC-109): the datasheet does not say which pin it is." % u.ref,
        "%s, %s ceramic 10 uF; least %.1f and %.1f uF under DC bias, maker's curve (no minimum given, DC-166)."
        % (c1.ref, c2.ref, ldo.effective_c(ldo.VIN[2]) * 1e6, ldo.effective_c(hi) * 1e6),
    ], ox, oy + 34)
    return {"U": u.ref, "CIN": c1.ref, "COUT": c2.ref, "TP": tp.ref, "lo": lo, "hi": hi, "i": i, "p": p}


def draw_swd(d, ox, oy):
    """J501 10-pin 1.27 mm SWD header (FR-09): AN5673 Figure 11 (staged logical-50), DC-128, DC-149."""
    s = d.s
    d.module("SWD header")
    jx, jy = ox + 20, oy + 20
    j = s.place(swd_header_symbol(d.sch, d.sch.parts["J501"]), "J", None, jx, jy, designator="J501",
                ref=(jx - 2, jy - 4, "left"), val=(jx - 2, jy + 4.5, "left"))
    # left: pin 1 VTref to +3V3 with C501; pins 3, 5, 9 to GND; pin 7 open
    xv, xg = jx - 12, jx - 6
    s.power("+3V3", xv, jy - 5)
    run(s, [j["1"], (xv + 4, jy - 2), (xv, jy - 2), (xv, jy - 5)], [(xv + 4, jy - 2)])
    c = s.midway("Device:C", "C", None, (xv + 4, jy - 2), (xv + 4, jy + 6), designator="C501",
                 ref=(xv + 1, jy + 1.5, "right"), val=(xv + 1, jy + 2.5, "right"))
    for p in ("3", "5", "9"):
        s.wire(j[p], (xg, j[p][1]))
    run(s, [(xg, jy - 1), (xg, jy), (xg, jy + 2), (xg, jy + 6)], [(xg, jy), (xg, jy + 2)])
    run(s, [(xv + 4, jy + 6), (xg, jy + 6)])
    s.junction(xg, jy + 6)
    s.power("GND", xg, jy + 6)
    s.nc(j["7"])
    # right: pin 2 SWDIO with R501 to +3V3, pin 4 SWCLK, pin 10 NRST; pins 6 and 8 open
    xr, xl = jx + 8, jx + 13
    run(s, [j["2"], (xr, jy - 2), (xl, jy - 2)], [(xr, jy - 2)])
    r = s.midway("Device:R", "R", None, (xr, jy - 9), (xr, jy - 2), designator="R501")
    s.power("+3V3", xr, jy - 9)
    s.label("SWDIO", xl, jy - 2)
    s.wire(j["4"], (xl, jy - 1))
    s.label("SWCLK", xl, jy - 1)
    s.wire(j["10"], (xl, jy + 2))
    s.label("NRST", xl, jy + 2)
    s.nc(j["6"])
    s.nc(j["8"])
    s.text("1 VTref  2 SWDIO  3 GND  4 SWCLK  5 GND  6 SWO  7 key  8 n/c  9 GND  10 nRESET", ox + 2, oy + 31, 1.0)
    frame_notes(s, [
        "Board powered by its own adaptor while programming; pin 1 only senses +3V3 (DC-090).",
        "%s is the SWDIO pull-up, 100 kOhm as RM0490 30.5.1 recommends, kept on the cautious" % r.ref,
        "  reading although the part pulls SWDIO up inside (DC-099, DC-142).",
        "Pin 9 to GND as AN5673 Figure 11 draws (DC-149); pins 7 and 8 open (DC-128); pin 6 open (no SWO).",
        "No ESD part on the header (DC-136), kept on the tree-topper as proposed, to confirm (DC-182).",
        "NRST capacitor sits at the microcontroller (DC-142).",
    ], ox, oy + 34)
    return {"J": j.ref, "C": c.ref, "R": r.ref}


def draw_controls(d, ox, oy, btn):
    """SW601 on BUCK_EN (DC-071, DC-079); SW602 with R601, R602, C601 and D601 (FR-06, DC-136)."""
    s = d.s
    d.module("User controls")
    # power switch: common 2 to BUCK_EN, 3 to GND (off), 1 open (on), tabs 4 to GND (DS-997, DS-1012)
    sx, sy = ox + 16, oy + 12
    sw = s.place(slide_switch_symbol(d.sch, d.sch.parts["SW601"]), "SW", None, sx, sy, designator="SW601",
                 ref=(sx - 5, sy - 4, "left"), val=(sx - 5, sy - 3, "left"))
    s.wire(sw["2"], (ox + 4, sy))
    s.label("BUCK_EN", ox + 4, sy - 0.0)
    s.nc(sw["1"])
    gx = sx + 6
    run(s, [sw["3"], (gx, sy + 1), (gx, sy + 5)])
    run(s, [sw["4"], (sx, sy + 5), (gx, sy + 5)], [])
    s.power("GND", gx, sy + 5)
    s.text("2 common; slider to 3 = OFF, BUCK_EN to GND;", sx + 4, sy - 4.5, 1.0)
    s.text("slider to 1 = ON, BUCK_EN left to its divider", sx + 4, sy - 3.5, 1.0)
    # pattern button
    ny, gy = oy + 29, oy + 37
    xs, xp, xd, xr0, xr1, xc, xl = ox + 9, ox + 14, ox + 19, ox + 22, ox + 29, ox + 32, ox + 38
    s.power("+3V3", xp, ny - 8)
    rp = s.midway("Device:R", "R", None, (xp, ny - 8), (xp, ny), designator="R601")
    b = s.place(tact_symbol(d.sch, d.sch.parts["SW602"]), "SW", None, xs + 0.5, ny + 4, designator="SW602",
                ref=(xs - 1.5, ny + 3.5, "right"), val=(xs - 1.5, ny + 4.5, "right"))
    s.wire(b["A"], (b["A"][0], ny))
    s.wire(b["B"], (b["B"][0], ny))
    run(s, [(b["A"][0], ny), (b["B"][0], ny), (xp, ny), (xd, ny), (xr0, ny)], [(b["B"][0], ny), (xp, ny), (xd, ny)])
    s.label("BTN_SW", xp + 0.5, ny)
    dd = s.midway("Device:D_Zener", "D", None, (xd, ny), (xd, gy), designator="D601",
                  ref=(xd + 1, (ny + gy) / 2.0 - 0.5, "left"), val=(xd + 1, (ny + gy) / 2.0 + 0.5, "left"))
    s.power("GND", xd, gy)
    s.wire(b["C"], (b["C"][0], gy - 1))
    s.wire(b["D"], (b["D"][0], gy - 1))
    run(s, [(b["C"][0], gy - 1), (b["D"][0], gy - 1), (b["D"][0], gy)], [(b["D"][0], gy - 1)])
    s.power("GND", b["D"][0], gy)
    rs = s.midway("Device:R", "R", None, (xr0, ny), (xr1, ny), designator="R602", above=1.5)
    run(s, [(xr1, ny), (xc, ny), (xl, ny)], [(xc, ny)])
    c = s.midway("Device:C", "C", None, (xc, ny), (xc, gy), designator="C601")
    s.power("GND", xc, gy)
    s.label("BTN", xl, ny)
    f = btn.figures()
    frame_notes(s, [
        "%s pulls the button node up (DC-057); %s and %s filter it: a press shows in %.1f to %.1f ms,"
        % (rp.ref, rs.ref, c.ref, f["press_min"] * 1e3, f["press_max"] * 1e3),
        "  a release in %.1f to %.1f ms; closures under %.1f ms never reach BTN (calculation button)."
        % (f["release_min"] * 1e3, f["release_max"] * 1e3, f["glitch_reject"] * 1e3),
        "%s ESD diode at the button (DC-136, AN5612 3.1.2): stand-off 5 V, above +3V3 max %.2f V." % (dd.ref, btn.VDD[2]),
        "%s off pulls the buck enable to GND (DC-071, DC-079); one soldering pass only (DS-1015)." % sw.ref,
    ], ox, oy + 41)
    return {"SW": sw.ref, "BTN": b.ref, "RP": rp.ref, "RS": rs.ref, "C": c.ref, "D": dd.ref}


def draw_buffer(d, ox, oy, led):
    """U701 74AHCT1G125GV on +5V: A from LED_DATA with R701 to GND (DC-094), OE to GND (Table 4), Y through
    R702 (R1, DS-639, DC-107) to LED_DIN; C701 at VCC; TP701 on Y, the U701 side of R702 (DC-181)."""
    s = d.s
    d.module("LED data buffer")
    ux, uy = ox + 20, oy + 22
    u = s.place(buffer_symbol(d.sch, d.sch.parts["U701"]), "U", None, ux, uy, designator="U701",
                ref=(ux + 2.5, uy + 3.5, "left"), val=(ux + 2.5, uy + 4.5, "left"))
    a, oe, y_, vcc, gnd = u["A"], u["~{OE}"], u["Y"], u["VCC"], u["GND"]
    xa, xpd = ox + 4, ux - 8
    run(s, [(xa, uy), (xpd, uy), a], [(xpd, uy)])
    s.label("LED_DATA", xa, uy)
    rpd = s.midway("Device:R", "R", None, (xpd, uy), (xpd, uy + 8), designator="R701")
    s.power("GND", xpd, uy + 8)
    # OE tied low next to the GND pin
    run(s, [oe, (ux - 4, oe[1]), (ux - 4, uy + 5), (gnd[0], uy + 5)])
    run(s, [gnd, (gnd[0], uy + 5), (gnd[0], uy + 7)], [(gnd[0], uy + 5)])
    s.power("GND", gnd[0], uy + 7)
    # supply and its capacitor
    vy = uy - 8
    s.power("+5V", ux, vy)
    run(s, [vcc, (ux, vy), (ux + 5, vy)], [(ux, vy)])
    cd = s.midway("Device:C", "C", None, (ux + 5, vy), (ux + 5, vy + 5), designator="C701")
    s.power("GND", ux + 5, vy + 5)
    # output with its test pad on the U701 side of R702 (DC-181: a probe or finger meets the 510 ohm before
    # the first LED's DIN, as DS-637 intends), then through R702 to LED_DIN
    xtp, xr0, xr1, xl = ux + 9, ux + 11, ux + 17, ux + 20
    run(s, [y_, (xtp, uy), (xr0, uy)], [(xtp, uy)])
    s.wire((xtp, uy), (xtp, uy - 2))
    tp = d.test_pad(xtp, uy - 2, "TP701")
    rs = s.midway("Device:R", "R", None, (xr0, uy), (xr1, uy), designator="R702", above=1.5)
    s.wire((xr1, uy), (xl, uy))
    s.label("LED_DIN", xl, uy)
    frame_notes(s, [
        "%s lifts the 3.3 V data to +5V levels (DC-106): A sees %.2f V high against VIH 2.0 V (DS-778)."
        % (u.ref, ldo_hi_voh(led)),
        "%s holds A low while the microcontroller is in reset (DC-094): A at most %.2f V against 0.8 V."
        % (rpd.ref, led.tol(led.R_PULLDOWN, 1)[2] * (led.MCU_LEAK + led.BUF_II)),
        "~OE tied to GND: Y always follows A (Table 4, DS-759). %s decouples VCC (no figure given, DS-806)." % cd.ref,
        "%s is the LED datasheet's input series resistor, about 500 ohm (DS-639, DC-107); edge about %.0f ns."
        % (rs.ref, 2.2 * led.R_SERIES * led.C_DIN * 1e9),
    ], ox, oy + 34)
    return {"U": u.ref, "RPD": rpd.ref, "C": cd.ref, "RS": rs.ref, "TP": tp.ref}

def refs_span(refs):
    return "%s to %s" % (refs[0], refs[-1]) if len(refs) > 1 else refs[0]


def draw_leds(d, ox, oy, chain):
    """D801 to D850 SK6805MICRO-J in one chain, five rows of two star edges of five LEDs (DC-072), each LED with
    its 100 nF at VDD (DS-638, DS-652, DC-134); R801 (R2, DS-639, DC-107) after the last DOUT into TP801 (DC-124).
    Rows join by labels named after the LED they leave (LED_D10, ...); the first DIN is LED_DIN."""
    s = d.s
    d.module("LED chain")
    led_sym = led_symbol(d.sch, d.sch.parts["D801"])
    n, per_row, per_edge, pitch, gap = 50, 10, 5, 17, 4
    leds, caps = [], []
    into = "LED_DIN"
    for r in range(n // per_row):
        y = oy + 14 + 15 * r
        rail = y - 8
        xs = [ox + 10 + i * pitch + (i // per_edge) * gap for i in range(per_row)]
        taps, grounds = [], []
        for i, xc in enumerate(xs):
            k = r * per_row + i + 1
            if i % per_edge == 0:
                g = (k - 1) // per_edge
                s.text("%s point %d" % ("front" if g < 5 else "back", g % 5 + 1), xc - 3, y - 10, 1.27)
            p = s.place(led_sym, "D", None, xc, y, designator="D%d" % (800 + k),
                        ref=(xc + 3, y + 3, "left"), val=(xc + 3, y + 2, "left"))
            leds.append(p.ref)
            s.wire(p["VDD"], (xc, rail))
            s.wire(p["GND"], (xc, y + 4))
            grounds.append(xc)
            c = s.midway("Device:C", "C", None, (xc + 6, rail), (xc + 6, y - 3.5), designator="C%d" % (800 + k))
            s.power("GND", xc + 6, y - 3.5)
            caps.append(c.ref)
            taps += [xc, xc + 6]
            if i == 0:
                s.wire((ox + 2, y), p["DIN"])
                s.label(into, ox + 2, y)
            else:
                s.wire(prev_out, p["DIN"])
            prev_out = p["DOUT"]
        s.power("+5V", ox + 5, rail)
        run(s, [(ox + 5, rail)] + [(t, rail) for t in taps], [(t, rail) for t in taps[:-1]])
        # the row's LED grounds on one wire below the row, with one ground symbol at its start, left of the
        # next row's +5V symbol so their texts stay apart
        s.power("GND", ox + 2, y + 4)
        run(s, [(ox + 2, y + 4)] + [(g, y + 4) for g in grounds], [(g, y + 4) for g in grounds[:-1]])
        if r < n // per_row - 1:
            into = "LED_D%02d" % (k)
            s.wire(prev_out, (ox + 176, y))
            s.label(into, ox + 176, y)
        else:
            x0 = prev_out[0]
            # R801 sits well right of the last LED, so its texts clear D850's value and C850's ground symbol
            rs = s.midway("Device:R", "R", None, prev_out, (x0 + 14, y), designator="R801", above=1.5)
            run(s, [(x0 + 14, y), (x0 + 17, y), (x0 + 19, y)], [(x0 + 17, y)])
            s.wire((x0 + 17, y), (x0 + 17, y - 2))
            tp = d.test_pad(x0 + 17, y - 2, "TP801")
            s.label("LED_DOUT_END", x0 + 19, y)
    f = chain.figures()
    frame_notes(s, [
        "%s in one chain, five to each star point; %s round the front outline, %s round the back (DC-175)."
        % (refs_span(leds), refs_span(leds[:25]), refs_span(leds[25:])),
        "  Each has its 100 nF, %s, at VDD on its own face, 0805 (DS-638, DS-652, DC-134, DC-174). Rows continue"
        " by the labels LED_D10 to LED_D40 (the LED they leave)." % refs_span(caps),
        "Series resistors at both chain ends, 510 ohm (DS-639, DC-107): one in the LED data buffer frame, %s after"
        % rs.ref,
        "  the last DOUT; %s shows the code has passed all %d LEDs. Code %.2f to %.2f us per bit;"
        % (tp.ref, n, f["period_min"] * 1e6, f["period_max"] * 1e6),
        "  a frame of %d LEDs in %.2f ms with its reset (calculation led_chain). +5V %.2f to %.2f V at the LEDs"
        % (n, f["frame"] * 1e3, f["v5"][0], f["v5"][2]),
        "  against VDD 3.7 to 5.5 V (DS-621).",
        "Package exception for these %d positions only: reflow oven, hot-air rework (DC-131); MSL 5a (DS-647)." % n,
    ], ox, oy + 81)
    return {"LEDS": leds, "CAPS": caps, "R2": rs.ref, "TP": tp.ref, "f": f}


def draw_mcu(d, ox, oy, mcu):
    """U901 STM32C011F6P6 (DC-130): C901 100 nF and C903 4.7 uF at VDD (DS-1185, DC-142); C902 on NRST, no
    external pull-up (DC-142); pins of DC-139; R901 10 kOhm pull-up on PA12, the bootloader's USART1_RX, to its
    idle high level (DC-159, DS-1173, DS-1545); every other pin open with a no-connect flag (DC-143, accepted by
    the user in DC-160)."""
    s = d.s
    d.module("Microcontroller")
    cx, cy = ox + 26, oy + 24
    u = s.place(mcu_symbol(d.sch, d.sch.parts["U901"]), "U", None, cx, cy, designator="U901",
                ref=(cx + 2, cy - 8, "left"), val=(cx + 2, cy + 8, "left"))
    vdd, vss = u["VDD/VDDA"], u["VSS/VSSA"]
    rail = oy + 9
    s.power("+3V3", cx, rail - 1)
    xc1, xc3, xr = ox + 34, ox + 39, ox + 47
    run(s, [(cx, rail - 1), (cx, rail), vdd], [(cx, rail)])
    run(s, [(cx, rail), (xc1, rail), (xc3, rail), (xr, rail)], [(xc1, rail), (xc3, rail)])
    c1 = s.midway("Device:C", "C", None, (xc1, rail), (xc1, rail + 5), designator="C901")
    s.power("GND", xc1, rail + 5)
    c3 = s.midway("Device:C", "C", None, (xc3, rail), (xc3, rail + 5), designator="C903")
    s.power("GND", xc3, rail + 5)
    s.power("GND", vss[0], vss[1])
    # right side: LED data, SWD, and the PA12 pull-up
    xl = ox + 40
    for pin, net in (("PA7", "LED_DATA"), ("PA13", "SWDIO"), ("PA14-BOOT0", "SWCLK")):
        s.wire(u[pin], (xl, u[pin][1]))
        s.label(net, xl, u[pin][1])
    pa12 = u["PA12 [PA10]"]
    s.wire(pa12, (xr, pa12[1]))
    r = s.midway("Device:R", "R", None, (xr, rail), (xr, pa12[1]), designator="R901")
    # PA11, unused, with the erratum's weak pull-down (ES0569 2.2.2, DS-1165, DS-1294; DC-162)
    pa11, xpd = u["PA11 [PA9]"], ox + 44
    s.wire(pa11, (xpd, pa11[1]))
    r11 = s.midway("Device:R", "R", None, (xpd, pa11[1]), (xpd, pa11[1] + 6), designator="R902")
    s.power("GND", xpd, pa11[1] + 6)
    # left side: NRST with its capacitor, BTN
    nrst = u["PF2-NRST"]
    xn = ox + 10
    run(s, [nrst, (xn, nrst[1]), (ox + 4, nrst[1])], [(xn, nrst[1])])
    s.label("NRST", ox + 4, nrst[1])
    c2 = s.midway("Device:C", "C", None, (xn, nrst[1]), (xn, nrst[1] + 6), designator="C902",
                  ref=(xn - 1, nrst[1] + 2.5, "right"), val=(xn - 1, nrst[1] + 3.5, "right"))
    s.power("GND", xn, nrst[1] + 6)
    s.wire(u["PA0"], (ox + 13, u["PA0"][1]))
    s.label("BTN", ox + 13, u["PA0"][1])
    unused = [num for num, name, side, k in MCU_PINS if name not in
              ("PF2-NRST", "PA0", "PA7", "PA13", "PA14-BOOT0", "PA12 [PA10]", "PA11 [PA9]")]
    for num in unused:
        s.nc(u[num])
    m = mcu
    frame_notes(s, [
        "%s on +3V3 %.2f to %.2f V (2.0 to 3.6 V, DS-1199); %s 100 nF and %s 4.7 uF at VDD (DS-1185, DC-142)."
        % (u.ref, m.VDD[0], m.VDD[2], c1.ref, c3.ref),
        "%s on NRST, no external pull-up (DC-142); the J-Link resets through NRST (DC-140). No BOOT0 part:"
        % c2.ref,
        "  BOOT0 shares SWCLK and is ignored as delivered (DC-140). No crystal (DC-139).",
        "%s holds PA12, the bootloader's USART1_RX, at its idle high level on a blank part (DC-159)." % r.ref,
        "%s pulls PA11 down, the erratum's weak pull for an unused PA11 (ES0569 2.2.2, DC-162)." % r11.ref,
        "Decided (DC-143, accepted DC-160): the %d open pins are set to analog by firmware; nothing on the board."
        % len(unused),
        "Pins (DC-139): PA0 BTN, PA7 LED_DATA (SPI1_MOSI; TIM3_CH2 or TIM17_CH1 fallback), PA13 SWDIO, PA14 SWCLK.",
    ], ox, oy + 34)
    return {"U": u.ref, "C1": c1.ref, "C2": c2.ref, "C3": c3.ref, "R": r.ref, "R11": r11.ref,
            "unused": len(unused)}


def ldo_hi_voh(led):
    return led.V33[0] - led.MCU_VOH_DROP


def notes(d, ox, oy, pi, bk, en, fb, ip, bp, more):
    """The sheet comments: theory of operation, a paragraph per block, thresholds for testing. Every figure
    is computed here from the calc scripts; designators come from the parts placed."""
    v3, sw, uc, bf, ldo, btn, led, lc, mc = more
    f = btn.figures()
    budget = ip.budget
    vout = worstcase.extremes(fb.result, fb.INPUTS)
    full = budget.led_current(1.0, 2) + budget.I_BUF + budget.three_v3()
    i_in = budget.V5[2] * full / budget.eff("12V", full) / budget.VIN_LOW
    rt = worstcase.tol(en.R_TOP, en.TOL_TOP)
    t_lo, t_nom, t_hi = en.trip_band(en.R_TOP)
    r_lo, r_hi = en.restart_band(en.R_TOP)
    off_lo, off_hi = en.VIN[0] / rt[0] * 1e6, en.VIN[2] / rt[0] * 1e6
    cap_i = budget.led_current(budget.CAP, 2) + budget.I_BUF + budget.three_v3()
    lines = [
        ("Drawn: all %d frames; the firmware duties are on the closing firmware page" % len(DRAWN), 2),
        ("", 1),
        ("Theory of operation", 1.8),
        ("The user's 12 V plug pack enters at the barrel jack %s. Its centre pin feeds the input filter position %s"
         % (pi["J"], pi["FB"]), 1.27),
        ("(a 0 ohm link as built), the resettable fuse %s and the reverse diode %s, to +VIN. The TVS %s clamps +VIN."
         % (pi["F"], pi["D"], pi["TVS"]), 1.27),
        ("The buck %s makes +5V from +VIN. The power switch turns the" % bk["U"], 1.27),
        ("buck off through its enable pin, so +VIN stays live while the adaptor is plugged in (DC-071).", 1.27),
        ("The LDO %s makes +3V3 from +5V for the microcontroller. The buffer %s lifts its 3.3 V LED data to"
         % (v3["U"], bf["U"]), 1.27),
        ("+5V levels for the LEDs. The microcontroller %s runs the patterns, reads the button and sends the LED"
         % mc["U"], 1.27),
        ("data down the chain of %d LEDs. The user loads firmware through the SWD header %s with a J-Link."
         % (len(lc["LEDS"]), sw["J"]), 1.27),
        ("The board is a tree-topper (DC-174, DC-175, DC-181): a 125 mm star with %d LEDs on each face, each LED's"
         % (len(lc["LEDS"]) // 2), 1.27),
        ("  100 nF on its own face, and the thermistor %s on the star's front so the heat guard sees the LEDs."
         % bk["TH"], 1.27),
        ("  Every other part sits on the front of the stem below the star, which is zip-tied to the tree's top branch.", 1.27),
        ("", 1),
        ("Power input (order jack, fuse, diode, TVS: DC-123)", 1.8),
        ("Reversed adaptor: %s blocks it; a reversed 24 V adaptor at +5 %% puts %.1f V across it, rated %.0f V (DS-871)."
         % (pi["D"], ip.ADAPTOR_24[2], ip.VRRM), 1.27),
        ("Short on +VIN: %s trips above %.2f A at 20 C (DS-828) and holds %.2f A at 40 C (DS-836), against a worst load"
         % (pi["F"], ip.I_TRIP_20, ip.I_HOLD[40]), 1.27),
        ("  of %.0f mA at full white (%.0f %% of the hold current). A 1 A adaptor may limit first (TC-027)."
         % (i_in * 1e3, 100 * i_in / ip.I_HOLD[40]), 1.27),
        ("Surge on +VIN: %s clamps at %.1f V at %.1f A, below the buck's %.1f V VIN rating (DS-092). If the TVS fails short"
         % (pi["TVS"], ip.VC, ip.IPP, ip.VIN_ABS_DC), 1.27),
        ("  (DS-895), the fuse opens. Every surge current into the TVS passes the fuse and the diode first.", 1.27),
        ("Jack contacts 2 and 3 both join GND, so either reading of the jack drawing is safe (DC-122); the cover's", 1.27),
        ("  contact 5 joins them. The jack is through hole, so the lead's pull is held by plated holes (DC-193).", 1.27),
        ("Input filter (DC-166, DC-169): %s is fitted as a 1206 0 ohm link, 10 A overload, for the hot-plug inrush; a"
         % pi["FB"], 1.27),
        ("  1206 ferrite bead may go in its place to keep the buck's switching noise off the 12 V lead (AM band,", 1.27),
        ("  FD-369); a fitted bead needs its datasheet read and the damping simulation run again.", 1.27),
        ("%s, on the converter side of %s, is a bulk position that would damp it; not fitted, footprint kept: the input"
         % (pi["CB"], pi["FB"]), 1.27),
        ("  simulation finds +VIN well damped and its hot-plug peak inside the buck's rating without it (DC-168).", 1.27),
        ("", 1),
        ("Buck 5V (AP64200, the datasheet's Figure 1 and Table 1 5.0 V row, DS-002, DS-049)", 1.8),
        ("+5V is %.2f to %.2f V, %.2f V nominal (%s, %s at 1 %%, VFB 0.792 to 0.808 V, DS-124)."
         % (vout[0], vout[2], vout[1], bk["R1"], bk["R2"]), 1.27),
        ("Switching at %.0f to %.0f kHz, set by %s (DS-121). %s saturates at %.0f A, above the %.1f A current limit, so"
         % (bp.F_SW[0] / 1e3, bp.F_SW[2] / 1e3, bk["RT"], bk["L"], bp.I_SAT, bp.I_PEAK_LIMIT_MAX), 1.27),
        ("  a short on +5V makes the buck hiccup and restart (DS-047), not saturate the inductor (DC-086).", 1.27),
        ("Enable: %s from +VIN and the thermistor %s to GND set EN; %s filters the long line to the switch (DC-125)."
         % (bk["RTOP"], bk["TH"], bk["CEN"]), 1.27),
        ("  Off with the switch closed: %.0f to %.0f uA from +VIN through %s on a 12 V adaptor (calculation buck_en)."
         % (off_lo, off_hi, bk["RTOP"]), 1.27),
        ("Heat guard (DC-132, DC-138, DC-181): as the star warms, %s falls and pulls EN below its threshold, and +5V"
         % bk["TH"], 1.27),
        ("  turns off.", 1.27),
        ("  Trip at %.1f C nominal; worst case %.1f to %.1f C at the thermistor (+VIN %.2f to %.2f V); back on at %.1f to %.1f C."
         % (t_nom, t_lo, t_hi, en.VIN[0], en.VIN[2], r_lo, r_hi), 1.27),
        ("  The firmware's 25 % brightness cap is the first guard; this one turns the LEDs off on a hot board.", 1.27),
        ("", 1),
        ("3V3 supply (HT7333-A Application Circuits, DS-525 to DS-527)", 1.8),
        ("+3V3 is %.2f to %.2f V over the +5V range, load and 0 to 40 C, inside the microcontroller's 2.0 to 3.6 V."
         % (v3["lo"], v3["hi"]), 1.27),
        ("  It carries %.1f mA at most; %s dissipates %.0f mW of the 250 mW DC-057 allows. No current limit is"
         % (v3["i"] * 1e3, v3["U"], v3["p"] * 1e3), 1.27),
        ("  published, so a short on +3V3 is a bench check (DC-109). +3V3 rises and falls with +5V.", 1.27),
        ("", 1),
        ("SWD header (FR-09; AN5673 Figure 11)", 1.8),
        ("The J-Link connects to %s pin 1 (VTref sense), SWDIO, SWCLK, nRESET and GND. Recovery: connect under"
         % sw["J"], 1.27),
        ("  reset through NRST, whatever the firmware does with the SWD pins (DC-140).", 1.27),
        ("", 1),
        ("User controls (FR-05, FR-06)", 1.8),
        ("Power: %s pulls the buck enable to GND for off. Button: %s to GND; an ESD strike on the button is"
         % (uc["SW"], uc["BTN"]), 1.27),
        ("  clamped by %s at about 11 V; behind %s the strike's charge raises BTN by at most %.2f V (calculation button)."
         % (uc["D"], uc["RS"], f["esd_rise"]), 1.27),
        ("  Debounce is in hardware only (DC-158): %s and %s hold a time constant of at least %.1f ms against the"
         % (uc["RS"], uc["C"], f["tau_press_min"] * 1e3), 1.27),
        ("  10 ms bounce (none published); the firmware reads BTN as it is. %s at nominal value: DC-bias loss unknown."
         % uc["C"], 1.27),
        ("", 1),
        ("LED data buffer (DC-094, DC-106, DC-107)", 1.8),
        ("%s holds the data line low through reset, so the LEDs see no stray bits at power-up. The first LED"
         % bf["RPD"], 1.27),
        ("  sees %.1f V high (buffer VOH) against its %.2f V threshold at +5V max (DS-622)."
         % (led.BUF_VOH_LIGHT, led.LED_VIH_K * led.V5[2]), 1.27),
        ("", 1),
        ("LED chain (FR-01, DC-072)", 1.8),
        ("The code passes from LED to LED: each LED takes its 24 bits and sends the rest on. %s and %s at the"
         % (lc["R2"], lc["TP"]), 1.27),
        ("  end let a probe see the code after all %d LEDs. +5V carries %.0f mA at the 25 %% cap, %.0f mA at full white"
         % (len(lc["LEDS"]), cap_i * 1e3, (budget.led_current(1.0, 2) + budget.I_BUF + budget.three_v3()) * 1e3), 1.27),
        ("  (calculation power_budget); the cap is the first heat guard, the thermistor the second (DC-132).", 1.27),
        ("", 1),
        ("Microcontroller (FR-04, FR-06, FR-09; DC-139, DC-142)", 1.8),
        ("%s starts from flash at power-on; NRST rises through the internal pull-up and %s, so the J-Link can always"
         % (mc["U"], mc["C2"]), 1.27),
        ("  connect under reset. %s keeps PA12 high so a blank part's bootloader is not woken by noise (DC-159);"
         % mc["R"], 1.27),
        ("  %s holds the unused PA11 low, the weak pull the silicon erratum asks for (ES0569 2.2.2, DC-162)."
         % mc["R11"], 1.27),
        ("", 1),
        ("Marked defaults on this sheet (WR-06)", 1.8),
        ("DC-118: capacitors at nominal value where no maker DC-bias curve is saved (the button filter %s; the"
         % uc["C"], 1.27),
        ("  microcontroller's %s and %s). The buck's and the 3V3 supply's capacitors use the saved curves (DC-166)."
         % (mc["C1"], mc["C3"]), 1.27),
        ("DC-182 (proposed, to confirm): no ESD part on the SWD header %s on the tree-topper; the other option is"
         % sw["J"], 1.27),
        ("  three ESD diodes on SWDIO, SWCLK and NRST.", 1.27),
        ("", 1),
        ("Decided with the user (DC-160)", 1.8),
        ("DC-143: unused microcontroller pins are set to analog by firmware; nothing on the board.", 1.27),
        ("DC-146: the wrong 24 V adaptor rows (EN at the open switch, TVS stand-off, jack rating) accepted for that"
         " case only.", 1.27),
        ("", 1),
        ("Thresholds for testing", 1.8),
        ("%s (+VIN): %.2f to %.2f V with a 12 V adaptor at +/-5 %% (own figure, TC-027); 0 V with the adaptor reversed."
         % (pi["TP1"], ip.ADAPTOR_12[0] - ip.VF_MAX, ip.ADAPTOR_12[2]), 1.27),
        ("%s (+5V): %.2f to %.2f V with the switch on; under 0.5 V a few ms after the switch goes off."
         % (bk["TP"], vout[0], vout[2]), 1.27),
        ("Buck EN pin: above %.2f V with the switch on (DS-019); below %.2f V with it off (DS-020)."
         % (en.VEN_H[2], en.VEN_L[0]), 1.27),
        ("%s (+3V3): %.2f to %.2f V with the switch on; 0 V with it off." % (v3["TP"], v3["lo"], v3["hi"]), 1.27),
        ("%s (buffer output, before %s and LED_DIN): 0 V at power-up until firmware sends; 0.25 to 1.00 us high bits"
         % (bf["TP"], bf["RS"]), 1.27),
        ("  at 0 V / 5 V.", 1.27),
        ("BTN at the microcontroller pin: above %.2f V released, below %.2f V %.0f to %.0f ms after a press; no"
         % (f["high_min"], f["vil_min"], f["press_min"] * 1e3, f["press_max"] * 1e3), 1.27),
        ("  step on the scope during contact bounce (DC-158)." , 1.27),
        ("%s (LED chain end): the code delayed by the chain; 0 V with every LED dark after power-up." % lc["TP"], 1.27),
        ("NRST at the microcontroller pin: above %.2f V running; low while the J-Link holds reset."
         % (0.7 * v3["hi"]), 1.27),
        ("%s (GND): the return for every probe." % pi["TP2"], 1.27),
    ]
    y = oy + 5
    for text, size in lines:
        y += 1.0 if size <= 1.27 else 1.6
        if text:
            d.s.text(text, ox + 2, y, size)


def main():
    hw = os.path.join(ROOT, "hardware")
    footprints.write_all(hw, declare)
    sch = schlib.Schematic(os.path.join(hw, "blinky.kicad_sch"), title="Blinky star", revision="1",
                           date="2026-12-04",
                           comment="One sheet in labelled frames; %d of %d frames drawn; firmware page last"
                           % (len(DRAWN), len([f for f in FRAMES if f[0] != "Notes"])),
                           paper="A1", project_footprints={footprints.LIB: os.path.join(hw, footprints.LIB + ".pretty")})
    sch.make_power_symbol("+VIN")
    d = Drawing(sch)
    en, fb, ip, bp = calc("buck_en"), calc("buck_fb"), calc("input_protection"), calc("buck_parts")
    d.no_module()
    for title, x0, y0, x1, y1 in FRAMES:
        d.s.frame(title, x0, y0, x1, y1)
        if title not in DRAWN and title != "Notes":
            d.s.text("drawn later, in the order of the module list", x0 + 1.5, y0 + 4)
    ldo, btn, led = calc("ldo_3v3"), calc("button"), calc("led_data")
    chain, mcu = calc("led_chain"), calc("mcu_supply")
    pi = draw_power_input(d, 0, 0)
    bk = draw_buck(d, 56, 0)
    v3 = draw_3v3(d, 152, 0, ldo)
    sw = draw_swd(d, 0, 54)
    uc = draw_controls(d, 50, 54, btn)
    bf = draw_buffer(d, 102, 54, led)
    lc = draw_leds(d, 0, 104, chain)
    mc = draw_mcu(d, 152, 54, mcu)
    d.no_module()
    notes(d, 208, 0, pi, bk, en, fb, ip, bp, (v3, sw, uc, bf, ldo, btn, led, lc, mc))
    # the closing text sheet, written from firmware/instructions.md (firmware-instructions.md, The firmware page)
    sch.firmware_page(at=(286, 188), size=(18, 5))
    sch.root.centre()
    return sch.finish()


if __name__ == "__main__":
    sys.exit(main())
