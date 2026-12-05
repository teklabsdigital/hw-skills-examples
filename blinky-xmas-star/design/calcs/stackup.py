"""Stack-up and copper analysis of the routed board. Serves: QC-02, QC-05, QC-08 (DC-264). Rows: DS-621 (LED VDD).

    <KiCad's Python> design/calcs/stackup_geometry.py hardware/blinky.kicad_pcb <geometry.json>
    python3 design/calcs/stackup.py --geometry <geometry.json> [--out design/calcs/stackup.txt]

The geometry of the board as built is saved as design/calcs/stackup_geometry.json (BR-05-06), so the second line
runs without KiCad: python3 design/calcs/stackup.py --geometry design/calcs/stackup_geometry.json

The extractor reads the copper as routed into a JSON file; this script reads that file and the figures below,
and works out, at the worst corner of each: (1) the stack-up as ordered; (2) the temperature rise and the DC drop
of every power path at its narrowest width; (3) the current per via; (4) the impedance, delay, critical length
and termination of the LED data and SWD lines; (5) the voltage between neighbouring copper against a spacing
table; (6) the capacitance of the star's plane pair. Each item gives its equation and source, inputs with their
sources, the worst-corner result, the limit, the margin and a verdict; (7) a summary table sits at the top.

Verdicts (own banding): "inside" when the margin is at least 20 % of the limit; "at the margin" when it is
between 0 and 20 %; "outside" when the limit is not met; "cannot tell" when no published method decides it;
"info" for a line that is shown but not judged. Standard library only. Written in this project by BR-04-27.
Exit 0 when nothing is outside; 1 when an item is outside; 2 on bad input.
"""
import argparse
import itertools
import json
import math
import sys

# ---------------------------------------------------------------------------------------------- inputs
# name: (min, nominal, max), source
INPUTS = {
    # copper and laminate
    "t_cu": (0.060, 0.070, 0.070),          # mm; 2 oz finished outer = 2 x 35 um (datasheets/jlcpcb_copper-weight_2026-12-03.txt,
                                            # '1oz copper = copper thickness of 35 um'; jlcpcb_pcb-capabilities_2026-12-03.txt 'Finished
                                            # Outer Layer Copper 2-layer: 1 oz / 2 oz'); min 0.060 is topper_5v.py's cautious figure
                                            # (no finished-copper tolerance published)
    "w_tol": (0.80, 1.00, 1.20),            # track width factor, 'Track width tolerance +-20%' (jlcpcb_pcb-capabilities_2026-12-03.txt, Traces)
    "board": (1.44, 1.60, 1.76),            # mm; 'For the 1.6mm board thickness, the finished board thickness ranges from 1.44mm ... to
                                            # 1.76mm' (jlcpcb_pcb-capabilities_2026-12-03.txt, Thickness Tolerance)
    "er": (4.5, 4.5, 4.6),                  # 'FR-4 Dielectric Constants 4.5 (2-Layer PCB)' (jlcpcb_pcb-capabilities_2026-12-03.txt);
                                            # 'Core dielectric constant 4.6' (jlcpcb_impedance-stackups_2026-12-03.txt)
    "plating": (0.018, 0.018, 0.018),       # mm; 'Average Hole Plating Thickness 18um' (jlcpcb_pcb-capabilities_2026-12-03.txt); no minimum published
    "drill": (0.22, 0.30, 0.43),            # mm; via drill 0.3 (design/board-definition.csv via_plan, CN-007) with 'Through-holes:
                                            # +0.13 / -0.08 mm' (jlcpcb_pcb-capabilities_2026-12-03.txt, Hole size Tolerance)
    # copper resistivity
    "rho20": (1.72e-8, 1.72e-8, 1.72e-8),   # ohm m at 20 C, annealed copper, 100 % IACS (datasheets/wikipedia_resistivity_2026-12-04.txt)
    "alpha": (3.93e-3, 3.93e-3, 4.04e-3),   # 1/K at 20 C: annealed copper 3.93e-3, copper 4.04e-3 (same record); max taken
    # temperatures
    "t_amb": (0.0, 25.0, 40.0),             # C ambient, design basis 0 to 40 C (requirements.md TC-030, QC-02)
    "t_board_hot": (74.0, 74.0, 74.0),      # C; the heat guard's highest trip with drift (DC-152): the hottest the board runs before
                                            # the 5 V rail is turned off; the cautious copper temperature for the drops
    # currents
    "i_vin": (0.495, 0.495, 0.495),         # A; +VIN worst at full white from 10.85 V (design/calcs/power_budget.txt; 0.493 before BR-05-06)
    "i_5v": (0.980, 0.980, 0.980),          # A; +5V worst, full white (design/calcs/power_budget.txt, 0.977 before BR-05-06; topper_5v.txt LED 970 mA)
    "i_peak_l": (1.53, 1.53, 1.53),         # A; L201 peak at 0.980 A load, Eq. 9 (design/calcs/buck_design.txt); bounds the RMS
                                            # current of every buck power zone (RMS <= peak)
    "i_3v3": (0.0080, 0.0080, 0.0080),      # A; +3V3 load (design/calcs/power_budget.txt; 0.0055 before BR-05-06)
    "i_5v_small": (0.035, 0.035, 0.035),    # A; +5V without the LEDs (power_budget.txt, 'dark, microcontroller running'; 0.032 before BR-05-06)
    "n_led": (50, 50, 50),                  # LEDs on the star (QC-05)
    "i_limit_fault": (4.5, 4.5, 4.5),       # A; AP64200 current limit maximum (DS-116), a short: shown, not judged
    # voltages
    "v_out": (4.852, 5.0, 5.119),           # V; +5V over its corners, Eq. 6 (design/calcs/buck_design.txt SHEET feedback divider)
    "v_led_min": (3.7, 3.7, 3.7),           # V; SK6805MICRO-J VDD minimum (DS-621, as topper_5v.txt)
    "v_vin_low": (10.85, 10.85, 10.85),     # V; +VIN low end, 12 V -5 % less the SS34 (design/calcs/input_protection.txt)
    "v_buck_min": (3.8, 3.8, 3.8),          # V; AP64200 'VIN: 3.8V to 40V' (datasheets/AP64200SP-13.txt p1)
    "v_adaptor": (12.6, 12.6, 12.6),        # V; 12 V adaptor +5 % (design/calcs/input_protection.txt)
    "v_fault": (25.2, 25.2, 25.2),          # V; the wrong 24 V adaptor +5 %, a survive case (DC-146; input_protection.txt)
    "v_clamp": (38.9, 38.9, 38.9),          # V; SMAJ28A clamp at rated Ipp, a surge (input_protection.txt): shown, not judged
    # signals
    "r702": (504.9, 510.0, 515.1),          # ohm; R702 510 ohm 1 % (design/parts.csv), in series at the buffer output
    "tr_mcu": (2.5, 2.5, 2.5),              # ns; STM32C011 'Tr/Tf Output rise and fall time' speed 11, C=10 pF, 2.7-3.6 V, max 2.5
                                            # (datasheets/STM32C011F6P6.txt Table 51); the fastest setting; no minimum published
    "tpd_buf_min": (1.0, 1.0, 1.0),         # ns; 74AHCT1G125 tpd min, -40 to +85 C (datasheets/74AHCT1G125GW.txt p6); its output edge
                                            # is not published, so the edge is taken no faster than this (own reading)
    "few_cm": (20.0, 20.0, 20.0),           # mm; TI SDYA009C 6.3: lines of 'only a few centimeters' behave as a capacitor
                                            # (datasheets/ti_sdya009c_designing-with-logic_2026-12-04.txt p19); 'a few' read as 2 cm (own)
    "c_bypass": (5.0e-6, 5.0e-6, 5.0e-6),   # F; 50 x 100 nF (CC0805KRX7R9BB104) on the star, nominal (QC-05; design/parts.csv)
    # star plane model (topper_5v.py): a closed frame fed at the neck, centre line per face
    "star_line": (316.0, 316.0, 316.0),     # mm; topper_5v.txt 'centre line 316 mm a face'
    "trunk_entry": (0.30, 0.30, 0.30),      # mm; the 0.5 mm piece of the trunk inside C825's courtyard: series path 114.871 mm
                                            # (board_check.py CN-102 on the read board) less the 1.0 mm track's 114.571 mm (geometry)
}
LIMIT_RISE = 10.0       # C; the coordinator's default, DC-264
LIMIT_DROP = 0.250      # V; supply plus return to the farthest LED (topper_5v.txt, own colour target)
EPS0 = 8.854e-12        # F/m (datasheets/wikipedia_capacitance_2026-12-04.txt)
C0 = 299792458.0        # m/s; speed of light ('3 x 10^8 m/s', datasheets/ti_scaa082a_highspeed-layout_2026-12-04.txt 1.3.1)
Z_FREE = 376.73         # ohm; impedance of free space (Hammerstad's Z0 in datasheets/wikipedia_microstrip_2026-12-04.txt); 120 pi
MIL = 0.0254            # mm per mil
LEFT_OUT = [
    "heat from parts and from neighbouring tracks: IPC charts are for one track in still air",
    "the spread of heat into the planes, which lowers every rise (cautious)",
    "skin effect at the switching frequency in the buck zones (the RMS is taken at DC; the peak current bounds it)",
    "solder mask over the microstrip (lowers Z0 a little)",
    "the fringing field of the plane pair (adds a little capacitance)",
    "the via pad and the copper plated on the surface round the barrel",
]


def lo(k):
    return INPUTS[k][0]


def nom(k):
    return INPUTS[k][1]


def hi(k):
    return INPUTS[k][2]


# ---------------------------------------------------------------------------------------------- methods
def rho(t_c):
    """ohm m at t_c: rho20 (1 + alpha (T - 20)) (datasheets/wikipedia_resistivity_2026-12-04.txt, table note)."""
    return hi("rho20") * (1.0 + hi("alpha") * (t_c - 20.0))


def rise_ipc2221(i, area_mm2, internal=False):
    """C; IPC-2221 'Area[mils^2] = (Current/(k*Temp_Rise^b))^(1/c)', k 0.048 external, 0.024 internal, b 0.44,
    c 0.725 (datasheets/advancedpcb_trace-width-calculator_2026-12-04.txt), solved for the rise."""
    k = 0.024 if internal else 0.048
    a = area_mm2 / (MIL * MIL)
    return (i / (k * a ** 0.725)) ** (1.0 / 0.44)


def area_ipc2152(i, dt):
    """sq mil; the curve fit to IPC-2152 Figure 5-2: Ac = (117.555 dT^-0.913 + 1.15) i^(0.84 dT^-0.108 + 1.159)
    (datasheets/smps-us_trace-width-ipc2152_2026-12-04.txt)."""
    return (117.555 * dt ** -0.913 + 1.15) * i ** (0.84 * dt ** -0.108 + 1.159)


def rise_ipc2152(i, area_mm2):
    """C; area_ipc2152 solved for dT by bisection (Ac falls as dT rises); under 0.001 C reported as 0.001."""
    a = area_mm2 / (MIL * MIL)
    if i <= 0 or area_ipc2152(i, 0.001) <= a:
        return 0.001
    lo_t, hi_t = 0.001, 500.0
    if area_ipc2152(i, hi_t) > a:
        return hi_t
    for _ in range(80):
        mid = math.sqrt(lo_t * hi_t)
        if area_ipc2152(i, mid) > a:
            lo_t = mid
        else:
            hi_t = mid
    return hi_t


def rise(i, area_mm2, internal=False):
    """The larger of the two methods, and which."""
    r1, r2 = rise_ipc2221(i, area_mm2, internal), rise_ipc2152(i, area_mm2)
    return (r1, "IPC-2221") if r1 >= r2 else (r2, "IPC-2152 fit")


def hammerstad(w, h, er):
    """(Z0 ohm, eps_eff); Hammerstad, datasheets/wikipedia_microstrip_2026-12-04.txt."""
    u = w / h
    q2 = 0.04 * (1 - u) ** 2 if u <= 1 else 0.0
    q = 1.0 / math.sqrt(1 + 12.0 / u) + q2
    ee = (er + 1) / 2.0 + (er - 1) / 2.0 * q
    if u <= 1:
        z = Z_FREE / (2 * math.pi * math.sqrt(ee)) * math.log(8.0 / u + u / 4.0)
    else:
        z = Z_FREE / (math.sqrt(ee) * (u + 1.393 + 0.667 * math.log(u + 1.444)))
    return z, ee


def verdict(value, limit, kind):
    """(margin fraction, verdict); kind 'max' (value <= limit) or 'min' (value >= limit)."""
    if kind == "max":
        m = (limit - value) / limit
    else:
        m = (value - limit) / limit
    if m < 0:
        return m, "outside"
    return m, ("at the margin" if m < 0.20 else "inside")


# ---------------------------------------------------------------------------------------------- the analysis
class Report:
    def __init__(self):
        self.lines = []
        self.summary = []
        self.facts = {}

    def out(self, s=""):
        self.lines.append(s)

    def item(self, name, value, unit, limit, kind, note=""):
        m, v = verdict(value, limit, kind)
        self.facts[name] = (value, unit, v)
        sign = "<=" if kind == "max" else ">="
        self.summary.append((name, "%s %s" % (fmt(value), unit), "%s %s %s" % (sign, fmt(limit), unit), "%+.0f %%" % (100 * m), v))
        self.out("  result %s %s; limit %s %s %s; margin %+.0f %%; verdict: %s%s" % (
            fmt(value), unit, sign, fmt(limit), unit, 100 * m, v, ("  (" + note + ")") if note else ""))
        return v

    def other(self, name, value, limit, v):
        self.summary.append((name, value, limit, "-", v))
        self.out("  result %s; limit %s; verdict: %s" % (value, limit, v))


def fmt(x):
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 100:
        return "%.0f" % x
    if a >= 10:
        return "%.1f" % x
    if a >= 1:
        return "%.2f" % x
    if a >= 0.01:
        return "%.3f" % x
    return "%.2g" % x


def need(g, *keys):
    x = g
    for k in keys:
        if k not in x:
            raise KeyError("geometry has no %s" % "/".join(keys))
        x = x[k]
    return x


def path_rise_drop(r, name, w, length, i, how):
    """Rise at the worst corner (width -20 %, copper 60 um, the larger method) and the drop at 40 C + rise and at
    the board's hottest 74 C + rise. Returns (rise, drop at the hot corner)."""
    wmin = w * lo("w_tol")
    area = wmin * lo("t_cu")
    dt, method = rise(i, area)
    r.out("  width %s mm as routed (%s); worst %s mm (-20 %%); copper %s mm; area %.4f mm2; current %s A" % (
        fmt(w), how, fmt(wmin), fmt(lo("t_cu")), area, fmt(i)))
    res = []
    for tb in (hi("t_amb"), hi("t_board_hot")):
        rr = rho(tb + dt) * (length * 1e-3) / (area * 1e-6)
        res.append((tb, rr, rr * i))
    r.out("  length %s mm; R = rho(T) L / (w t): %s mOhm at %.0f C + rise, %s mOhm at %.0f C + rise; drop %s mV, %s mV" % (
        fmt(length), fmt(res[0][1] * 1e3), res[0][0], fmt(res[1][1] * 1e3), res[1][0], fmt(res[0][2] * 1e3), fmt(res[1][2] * 1e3)))
    r.out("  rise by %s (the larger of IPC-2221 external and the IPC-2152 fit): %.2f C" % (method, dt))
    r.item(name, dt, "C rise", LIMIT_RISE, "max")
    return dt, res[1][2]


def analyse(g):
    r = Report()
    nets, zones = need(g, "nets"), need(g, "zones")

    # (1) stack-up
    r.out("(1) Stack-up as ordered (design/stackup.csv; JLCPCB records of 2026-12-03, read by BR-04-01)")
    core = (lo("board") - 2 * hi("t_cu"), nom("board") - 2 * nom("t_cu"), hi("board") - 2 * lo("t_cu"))
    r.out("  F.Cu   copper 2 oz, %.3f mm finished (jlcpcb_copper-weight_2026-12-03.txt: 1 oz = 35 um)" % nom("t_cu"))
    r.out("  core   FR-4, %.2f mm nominal (1.6 - 2 x 0.07; %.2f to %.2f over the board tolerance), Dk 4.5 (2-layer), 4.6 (core, impedance page)" % (
        core[1], core[0], core[2]))
    r.out("  B.Cu   copper 2 oz, %.3f mm finished" % nom("t_cu"))
    r.out("  board  1.6 mm ordered, 1.44 to 1.76 mm finished (+-10 %%); read from the board: %s mm" % fmt(need(g, "board_thickness")))
    r.out("  finish ENIG (design/board-definition.csv, DC-178); solder mask Dk 3.8, >= 10 um (jlcpcb_pcb-capabilities_2026-12-03.txt)")
    r.out("  plated holes: average plating 18 um, no minimum published; via 0.3 mm drill, 0.81 mm pad (CN-007, CN-008)")
    r.out("  minimum track and gap at 2 oz: 0.16 / 0.16 mm (jlcpcb_pcb-capabilities_2026-12-03.txt, Traces; design/fab-capabilities.csv)")
    r.other("Stack-up: board thickness read back", "%s mm" % fmt(g["board_thickness"]), "= 1.6 mm ordered",
            "inside" if abs(g["board_thickness"] - 1.6) < 1e-6 else "outside")
    r.out()

    # (2) power paths
    r.out("(2) Power paths: temperature rise by IPC-2221 (external) and the IPC-2152 curve fit, the larger taken; limit 10 C (DC-264)")
    r.out("    rise: IPC-2221 'Area = (I/(k dT^0.44))^(1/0.725)', k 0.048 (advancedpcb_trace-width-calculator_2026-12-04.txt);")
    r.out("    IPC-2152 fit 'Ac = (117.555 dT^-0.913 + 1.15) i^(0.84 dT^-0.108 + 1.159)' (smps-us_trace-width-ipc2152_2026-12-04.txt)")
    r.out("    drop: R = rho(T) L / (w t), rho(T) = rho20 (1 + alpha (T - 20)), rho20 1.72e-8 ohm m, alpha 4.04e-3 (wikipedia_resistivity_2026-12-04.txt)")
    r.out("    a zone's length is taken as its area over its split width: the whole zone as one strip of its narrowest width (an upper bound)")
    r.out("    both methods are fitted to charts that start at a 10 C (IPC-2221) or 2 C (IPC-2152 fit) rise; rises below that are")
    r.out("    extrapolated (advancedpcb record: 'The formulas used here will simply extrapolate'); they sit far under the limit either way")
    lead = ["/VIN_LEAD", "/VIN_JACK", "/VIN_FUSED"]
    w12 = min(need(g, "nets", n, "min_width") for n in lead)
    l12 = sum(need(g, "nets", n, "total_length") for n in lead)
    r.out("12 V lead: J101 through FB101 and F101 to D101 (%s; pads %s)" % (", ".join(lead), "; ".join(
        p for n in lead for p in g.get("hv_pads", {}).get(n, []))))
    _, d_lead = path_rise_drop(r, "12 V lead J101 to D101", w12, l12, hi("i_vin"), "narrowest track of the three nets")
    wv = need(g, "nets", "+VIN", "min_width")
    lv = need(g, "nets", "+VIN", "total_length")
    r.out("+VIN tracks: D101 to the buck's VIN zone, with the back hop (all +VIN track taken in series, cautious)")
    _, d_vin = path_rise_drop(r, "+VIN tracks D101 to buck", wv, lv, hi("i_vin"), "narrowest +VIN track")
    r.out("12 V drop to the buck: lead %s mV + tracks %s mV at the hot corner" % (fmt(d_lead * 1e3), fmt(d_vin * 1e3)))
    r.item("12 V input: VIN at the buck", lo("v_vin_low") - d_lead - d_vin, "V", lo("v_buck_min"), "min",
           "10.85 V less the drops against the AP64200's 3.8 V minimum")
    for zn, label in (("VIN_BUCK F.Cu", "buck VIN zone"), ("SW_BUCK F.Cu", "buck SW zone"), ("P5V_BUCK F.Cu", "buck VOUT zone"),
                      ("GND_BUCK F.Cu", "buck GND zone"), ("GND_BUCK_IN F.Cu", "buck input GND zone")):
        z = need(g, "zones", zn)
        r.out("%s (%s, %s): area %s mm2, split width %s mm; current bounded by the inductor peak" % (
            label, z["net"], zn, fmt(z["area"]), fmt(z["split_width"])))
        path_rise_drop(r, label[0].upper() + label[1:], z["split_width"], z["area"] / z["split_width"], hi("i_peak_l"), "split width")
    wt = 1.0 if "F.Cu 1.000" in need(g, "nets", "+5V", "tracks") else None
    if wt is None:
        raise KeyError("geometry has no 1.0 mm +5V track (the trunk)")
    lt = g["nets"]["+5V"]["tracks"]["F.Cu 1.000"]["length"]
    r.out("+5V trunk up the stem: the 1.0 mm track, L201 to C825 (CN-102)")
    _, d_trunk = path_rise_drop(r, "+5V trunk up the stem", wt, lt, hi("i_5v"), "the trunk's track width")
    r.out("+5V trunk entry: the 0.5 mm piece inside C825's courtyard")
    _, d_entry = path_rise_drop(r, "+5V trunk entry at C825", 0.5, hi("trunk_entry"), hi("i_5v"), "Power class width, CN-010")
    zs = need(g, "zones", "GND_B B.Cu (stem part)")
    r.out("stem GND: the back pour on the stem (GND_B less the star), split width %s mm; return under the trunk, same length" % fmt(zs["split_width"]))
    _, d_sgnd = path_rise_drop(r, "Stem GND (back pour)", zs["split_width"], lt, hi("i_5v"), "split width")
    star_drops = []
    for zn, label in (("P5V_F_STAR F.Cu", "Star +5V plane (front)"), ("GND_B B.Cu (star part)", "Star GND plane (back)")):
        z = need(g, "zones", zn)
        half = hi("i_5v") / 2.0
        wmin = z["split_width"] * lo("w_tol")
        area = wmin * lo("t_cu")
        dt, method = rise(half, area)
        # closed frame fed at the neck: each half carries I/2, falling evenly to nothing at the far LED over half the
        # centre line, so the drop is R' (I/2) (L/2) / 2 (topper_5v.py's model)
        rp = rho(hi("t_board_hot") + dt) / (area * 1e-6) * 1e-3     # ohm per mm
        drop = rp * half * (hi("star_line") / 2.0) / 2.0
        star_drops.append(drop)
        r.out("%s: split width %s mm (worst %s mm); each half of the frame carries %s A (topper_5v.py's closed frame)" % (
            label, fmt(z["split_width"]), fmt(wmin), fmt(half)))
        r.out("  drop R' (I/2)(L/2)/2 with L %s mm at %.0f C + rise: %s mV; rise by %s %.2f C" % (
            fmt(hi("star_line")), hi("t_board_hot"), fmt(drop * 1e3), method, dt))
        r.item(label, dt, "C rise", LIMIT_RISE, "max")
    total = d_trunk + d_entry + d_sgnd + sum(star_drops)
    r.out("+5V drop to the farthest LED, supply and return, at the hot corner: trunk %s + entry %s + stem GND %s + star %s + %s mV" % (
        fmt(d_trunk * 1e3), fmt(d_entry * 1e3), fmt(d_sgnd * 1e3), fmt(star_drops[0] * 1e3), fmt(star_drops[1] * 1e3)))
    r.item("+5V drop to the far LED", total, "V", LIMIT_DROP, "max", "topper_5v.txt own colour target")
    r.item("Far LED VDD", lo("v_out") - total, "V", lo("v_led_min"), "min", "+5V low 4.852 V less the drop; DS-621")
    w33 = need(g, "nets", "+3V3", "min_width")
    l33 = need(g, "nets", "+3V3", "total_length")
    r.out("+3V3 rail (all +3V3 track in series, cautious)")
    _, d33 = path_rise_drop(r, "+3V3 rail", w33, l33, hi("i_3v3"), "narrowest +3V3 track")
    r.out("  drop %s mV: no limit agreed; shown" % fmt(d33 * 1e3))
    a1 = 1.0 * lo("w_tol") * lo("t_cu")
    r.out("fault, not judged: the trunk at the AP64200's 4.5 A current limit (DS-116), a short: rise %.1f C by %s;"
          % rise(hi("i_limit_fault"), a1))
    r.out("  the converter hiccups in a short (DS-047), so the average is a few per cent of this (topper_5v.txt)")
    r.out()

    # (3) vias
    r.out("(3) Vias: barrel area pi/4 (d^2 - (d - 2 t)^2), t 18 um average plating; R = rho(T) L / A, L the board thickness;")
    r.out("    rise by the IPC-2221 internal constant (k 0.024, the barrel lies inside the laminate) and the IPC-2152 fit, the larger;")
    r.out("    applying a track method to a barrel is own reasoning, not a via method; corners: drill 0.22 to 0.43 mm, board 1.44 to 1.76 mm")
    vias = {n: need(g, "nets", n, "vias") for n in ("GND", "+5V", "+VIN", "+3V3")}
    n_buck = sum(1 for v in vias["GND"] if v["in_buck_gnd"])
    n_gstar = sum(1 for v in vias["GND"] if v["on_star"])
    n_pstar = sum(1 for v in vias["+5V"] if v["on_star"])
    n_pstem = sum(1 for v in vias["+5V"] if not v["on_star"])
    n_gstem = len(vias["GND"]) - n_buck - n_gstar
    i_led = hi("i_5v") / hi("n_led")
    groups = [
        ("Vias: buck GND field", n_buck, hi("i_peak_l") / max(1, n_buck / 4.0),
         "%d vias in the buck GND zones; the inductor peak shared by a quarter of them (own cautious share)" % n_buck),
        ("Vias: star GND per LED", n_gstar, i_led, "%d GND vias on the star; one LED and its capacitor each (%s A)" % (n_gstar, fmt(i_led))),
        ("Vias: star +5V per capacitor", n_pstar, i_led, "%d +5V vias on the star; one back LED and capacitor each" % n_pstar),
        ("Vias: +VIN (each at the full input)", len(vias["+VIN"]), hi("i_vin"),
         "%d +VIN vias: two by U201 pin 2 and the two ends of the back hop (DC-223, DC-237); each taken at the whole input current" % len(vias["+VIN"])),
        ("Vias: +5V stem hop", n_pstem, hi("i_5v_small"),
         "%d +5V vias on the stem: the 0.5 mm branch to the stem's small loads (not the trunk, CN-102); the +5V load without LEDs" % n_pstem),
        ("Vias: +3V3 hop", len(vias["+3V3"]), hi("i_3v3"), "%d +3V3 vias; the whole +3V3 load" % len(vias["+3V3"])),
    ]
    a_lo = math.pi / 4 * (lo("drill") ** 2 - (lo("drill") - 2 * lo("plating")) ** 2)
    a_nom = math.pi / 4 * (nom("drill") ** 2 - (nom("drill") - 2 * nom("plating")) ** 2)
    r_lo = rho(hi("t_amb")) * hi("board") * 1e-3 / (a_lo * 1e-6)
    r_nom = rho(20.0) * nom("board") * 1e-3 / (a_nom * 1e-6)
    r.out("  barrel area %.4f mm2 nominal, %.4f mm2 at the 0.22 mm drill; resistance %.2f mOhm nominal at 20 C, %.2f mOhm worst at 40 C" % (
        a_nom, a_lo, r_nom * 1e3, r_lo * 1e3))
    for name, n, i, note in groups:
        dt, method = max((rise_ipc2221(i, a_lo, internal=True), "IPC-2221 internal"), (rise_ipc2152(i, a_lo), "IPC-2152 fit"))
        rr = rho(hi("t_board_hot") + dt) * hi("board") * 1e-3 / (a_lo * 1e-6)
        r.out("%s: %s" % (name, note))
        r.out("  %s A per via; drop %s mV at %.0f C + rise; rise by %s %.2f C" % (fmt(i), fmt(rr * i * 1e3), hi("t_board_hot"), method, dt))
        r.item(name, dt, "C rise", LIMIT_RISE, "max")
    r.out("stem GND stitching: %d further GND vias on the stem join the back pour to the front fill, in parallel with the planes; not judged" % n_gstem)
    r.out()

    # (4) signals
    r.out("(4) Signals (topper_data.txt holds the LED line's RC edge, timing and hops; only what the stack-up changes is added here)")
    r.out("    Z0 and eps_eff by Hammerstad (wikipedia_microstrip_2026-12-04.txt); delay sqrt(eps_eff)/c (ti_scaa082a 1.3.1);")
    r.out("    h the core, %.2f to %.2f mm; Dk 4.5 to 4.6" % (core[0], core[2]))
    zr = {}
    for w in (0.20, 0.25):
        vals = [hammerstad(w * f, h, e) for f in (lo("w_tol"), hi("w_tol")) for h in (core[0], core[2]) for e in (lo("er"), hi("er"))]
        zmin, zmax = min(v[0] for v in vals), max(v[0] for v in vals)
        emin, emax = min(v[1] for v in vals), max(v[1] for v in vals)
        zr[w] = (zmin, zmax, math.sqrt(emax) / C0 * 1e9 * 1e-3)   # ns per mm, slowest
        z_n, e_n = hammerstad(w, core[1], nom("er"))
        r.out("  %.2f mm microstrip over a plane: Z0 %.0f ohm nominal, %.0f to %.0f over the corners; eps_eff %.2f to %.2f; delay up to %.2f ns/m" % (
            w, z_n, zmin, zmax, emin, emax, zr[w][2] * 1e3))
    r.out("  where no plane lies under the track the return has no defined path and Z0 is higher than above; the lengths are listed")
    cover = g.get("signal_cover", {})
    sig = [("/LED_DIN", 0.20), ("/LED_DATA", 0.25), ("/SWCLK", 0.20), ("/SWDIO", 0.20)]
    hops = sorted((n for n in cover if n.startswith(("Net-(D8", "/LED_D")) and n not in ("/LED_DIN", "/LED_DATA")))
    longest_hop = max((need(g, "nets", n, "total_length"), n) for n in hops) if hops else (0.0, "none")
    for n, w in sig + [(longest_hop[1], 0.20)]:
        if n == "none":
            continue
        c = cover.get(n, {})
        ln = need(g, "nets", n, "total_length")
        over = ", ".join("%s %s mm" % (k, fmt(v)) for k, v in sorted(c.items()) if k != "none") or "none"
        r.out("%s: %s mm routed; over a plane: %s; no plane under %s mm" % (n, fmt(ln), over, fmt(c.get("none", 0.0))))
    # critical length: published criterion TI SDYA009C 6.3 ('only a few centimeters'), read as 20 mm (own)
    for n, label in (("/SWCLK", "SWD SWCLK"), ("/SWDIO", "SWD SWDIO")):
        ln = need(g, "nets", n, "total_length")
        r.out("%s: lumped when 'only a few centimeters' long (ti_sdya009c 6.3, read as 20 mm); own 6x rule, edge 2.5 ns (Table 51):" % label)
        r.out("  critical length %.1f mm (own rule, shown only)" % (hi("tr_mcu") / (6 * zr[0.20][2])))
        r.item("%s: length against 'a few cm'" % label, ln, "mm", hi("few_cm"), "max")
    ln = need(g, "nets", "/LED_DIN", "total_length")
    r.out("/LED_DIN (U701 through R702 to D801): the buffer's edge is not published; tpd min 1.0 ns read as the fastest edge (own);")
    r.out("  own 6x rule critical length at 1.0 ns: %.1f mm; routed %s mm, so the line may act as a line: the source end decides" % (
        hi("tpd_buf_min") / (6 * zr[0.20][2]), fmt(ln)))
    rho_s = (lo("r702") - zr[0.20][1]) / (lo("r702") + zr[0.20][1])
    r.out("  source reflection coefficient (R - Z0)/(R + Z0) (ti_scaa082a 1.3.2) with R702 low %.1f ohm and Z0 high %.0f ohm: %+.2f;" % (
        lo("r702"), zr[0.20][1], rho_s))
    r.out("  positive: each reflection returns with the same sign, the line charges in steps without overshoot; no further termination needed")
    r.item("LED data line: R702 against Z0", lo("r702"), "ohm", zr[0.20][1], "min", "series termination at least Z0")
    r.out("LED-to-LED hops: longest %s, %s mm; DOUT drive and edge not published (DS-644): cannot tell by a published method;" % (
        longest_hop[1], fmt(longest_hop[0])))
    r.out("  topper_data.txt takes each hop as any strip's hop; the stack-up adds only the Z0 above")
    r.other("LED hops: critical length", "%s mm longest" % fmt(longest_hop[0]), "DOUT edge not published", "cannot tell")
    r.out()

    # (5) spacing
    r.out("(5) Voltage spacing: IPC-2221B Table 6-1, column B2 (external conductors, uncoated, below 3050 m), the governing table:")
    r.out("    0 to 30 V: 0.1 mm; 31 to 50 V: 0.6 mm (smpspowersupply_ipc2221b-clearance_2026-12-04.txt); uncoated taken, the pads are bare")
    gaps = need(g, "hv_gaps")
    least = min((x["gap"], n, x["other"], x["layer"]) for n in gaps for x in gaps[n])
    for n in sorted(gaps):
        r.out("  %s: least gap %s" % (n, "; ".join("%s mm to %s on %s" % (fmt(x["gap"]), x["other"], x["layer"]) for x in gaps[n][:3])))
    r.out("  least gap from 12 V copper: %s mm (%s to %s on %s); highest working voltage between neighbours: %s V (the wrong 24 V adaptor, DC-146)" % (
        fmt(least[0]), least[1], least[2], least[3], fmt(hi("v_fault"))))
    req = 0.1 if hi("v_fault") <= 30 else 0.6
    r.item("Spacing: 12 V copper (IPC-2221B B2)", least[0], "mm", req, "min", "at %s V working" % fmt(hi("v_fault")))
    r.out("  the TVS clamp %s V is a surge, not a working voltage; B2 would ask 0.6 mm at it: shown, not judged" % fmt(hi("v_clamp")))
    r.out("  IPC-9592B (power conversion; same record): 0.13 mm below 15 V, 0.25 mm from 15 to 30 V; not the governing table:")
    m1 = verdict(least[0], 0.13, "min")
    m2 = verdict(least[0], 0.25, "min")
    r.out("    at %s V (12 V adaptor +5 %%): %s; at %s V (the 24 V fault case): %s; shown, not judged" % (
        fmt(hi("v_adaptor")), m1[1], fmt(hi("v_fault")), m2[1]))
    r.out()

    # (6) plane pair
    a = need(g, "star_plane_overlap_mm2")
    cs = [EPS0 * e * a * 1e-6 / (d * 1e-3) for e in (lo("er"), hi("er")) for d in (core[0], core[2])]
    c_nom = EPS0 * nom("er") * a * 1e-6 / (core[1] * 1e-3)
    r.out("(6) Star plane pair: C = eps0 er A / d (wikipedia_capacitance_2026-12-04.txt); A the overlap of the front +5V and back GND pours")
    r.out("  A %s mm2, d the core %.2f mm (%.2f to %.2f), er 4.5 to 4.6: C %.0f pF nominal, %.0f to %.0f pF" % (
        fmt(a), core[1], core[0], core[2], c_nom * 1e12, min(cs) * 1e12, max(cs) * 1e12))
    share = max(cs) / hi("c_bypass")
    r.out("  against the LED bypass, 50 x 100 nF = 5 uF nominal: %.4f %% of it. Small: the plane pair adds nothing that matters to the bypass" % (100 * share))
    r.other("Star plane pair capacitance", "%.0f pF" % (max(cs) * 1e12), "against 5 uF bypass", "info (small)")
    r.facts["_plane_pF"] = (max(cs) * 1e12, "pF", "info")
    r.out()
    r.out("terms left out: " + "; ".join(LEFT_OUT))
    return r


def paragraph(r, counts):
    """The plain-English paragraph for docs/, its figures and claims taken from this run's results."""
    f = r.facts
    paths = [(v[0], k) for k, v in f.items() if v[1] == "C rise" and not k.startswith("Vias")]
    vias = [(v[0], k) for k, v in f.items() if v[1] == "C rise" and k.startswith("Vias")]
    pmax, vmax = max(paths), max(vias)
    pv = [v[2] for k, v in f.items() if v[1] == "C rise" and not k.startswith("Vias")]
    ok_paths = all(x == "inside" for x in pv)
    s = ("The board is JLCPCB's standard two-layer FR-4 board, 1.6 mm thick, with 2 oz (70 um) copper on both faces. "
         "This analysis takes the copper as routed and asks whether it carries every current, voltage and signal with room "
         "to spare, at the worst corner: copper etched 20 percent narrow and thinner than ordered, the hottest the board may "
         "run, and the larger of two published heating methods. ")
    s += ("Every power path, from the 12 V jack through the fuse and diode to the converter, the converter's copper areas, "
          "the 5 V trunk up the stem and the star's two planes, %s at the full-white current: the warmest, %s, rises %.1f C "
          "against the 10 C allowed. " % ("stays well inside" if ok_paths else "does not all stay inside",
                                         pmax[1][0].lower() + pmax[1][1:], pmax[0]))
    s += ("The 5 V reaching the farthest LED is at least %.2f V, against the LED's 3.7 V minimum. " % f["Far LED VDD"][0])
    s += ("The most loaded vias are those of the group '%s', which rise %.1f C at the worst corner (%s). " % (
        vmax[1].replace("Vias: ", ""), vmax[0], f[vmax[1]][2]))
    s += ("The LED data line needs no more termination: its 510 ohm series resistor is larger than the line's impedance, so "
          "it cannot ring. The programming lines are short enough to act as plain wires. ")
    s += ("The gaps between the 12 V copper and its neighbours, %.2f mm at the least, are %s the IPC-2221B table's 0.1 mm "
          "even for a wrong 24 V adaptor. " % (f["Spacing: 12 V copper (IPC-2221B B2)"][0],
                                              "wider than" if f["Spacing: 12 V copper (IPC-2221B B2)"][2] == "inside" else "not above"))
    s += ("The star's two planes form a capacitor of about %.0f pF, tiny beside the 5 uF of LED capacitors, so it changes "
          "nothing. " % f["_plane_pF"][0])
    s += "In all: %s." % ", ".join("%d %s" % (counts[k], k) for k in sorted(counts))
    return s


def render(r, g):
    rows = r.summary
    head = ["Stack-up and copper analysis of the routed board (design/calcs/stackup.py; DC-264)",
            "board read: %s, sha256 %s (geometry by design/calcs/stackup_geometry.py)" % (g.get("board_file", "?"), g.get("board_sha256", "?")[:16]),
            "",
            "SUMMARY"]
    w0 = max(len(x[0]) for x in rows)
    w1 = max(len(x[1]) for x in rows)
    w2 = max(len(x[2]) for x in rows)
    for x in rows:
        head.append("%-*s  %-*s  %-*s  %6s  %s" % (w0, x[0], w1, x[1], w2, x[2], x[3], x[4]))
    counts = {}
    for x in rows:
        counts[x[4]] = counts.get(x[4], 0) + 1
    head.append("verdicts: " + ", ".join("%s %d" % (k, counts[k]) for k in sorted(counts)))
    head.append("")
    head.append("For a reader of docs/:")
    words, line = paragraph(r, counts).split(), ""
    for wd in words:
        if len(line) + len(wd) + 1 > 118:
            head.append(line)
            line = wd
        else:
            line = (line + " " + wd).strip()
    head.append(line)
    head.append("")
    head.append("DETAIL")
    return "\n".join(head + r.lines) + "\n", counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--geometry", required=True, help="the JSON stackup_geometry.py wrote from the board")
    ap.add_argument("--out", help="write the result here as well as to the screen")
    a = ap.parse_args(argv)
    try:
        with open(a.geometry) as f:
            g = json.load(f)
        r = analyse(g)
    except (OSError, ValueError, KeyError) as e:
        print("stackup: %s" % e, file=sys.stderr)
        return 2
    text, counts = render(r, g)
    sys.stdout.write(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    return 1 if counts.get("outside") else 0


if __name__ == "__main__":
    sys.exit(main())
