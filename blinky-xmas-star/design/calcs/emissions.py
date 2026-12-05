"""Emissions estimate of the tree-topper (DC-202): radiated and conducted emissions from the buck converter, the LED
data line, the LEDs' PWM current and the controller's data pin, with the board and the 12 V lead as antennas, against
a published residential limit used as a yardstick only. No requirement sets an emissions limit (DC-202), so nothing
here passes or fails: the script exits 0 and prints margins.
Serves: QC-02 and QC-08 (context only). Rows: none (an analysis, no datasheet row is closed by it).
Written here (BR-04-11). Standard library only. Deterministic: no randomness, no network, no clock; every corner is an
extreme-value set, not a sample.
Run: python3 design/calcs/emissions.py > design/calcs/emissions.txt

Models (textbook forms, from memory, not verified; Ott, "Electromagnetic Compatibility Engineering", and Paul,
"Introduction to Electromagnetic Compatibility"):
  differential-mode loop     E = 2.63e-14 f^2 A I / r            V/m; f Hz, A m2, I A, r m; ground reflection included
  common-mode wire           E = 1.257e-6 f L I / r, capped at 120 I / r (a resonant half-wave dipole over ground)
  trapezoid line amplitude   c_n = 2 A d |sinc(pi n d)| |sinc(pi n f0 tr)|; the envelope takes each sinc as min(1, 1/x)
  triangle line amplitude    c_n = dI |sin(pi n D)| / (pi^2 n^2 D (1 - D))
  damped ring, one edge      |V(f)| = A w_r / |(1/tau + j w)^2 + w_r^2|, tau = Q / (pi f_r)
  square loop inductance     L = (2 mu0 s / pi) (ln(s / a) - 0.774), s the side, a the conductor radius
Every margin is limit minus estimate, in dB: positive is under the yardstick. An estimate is a peak reading compared
with a quasi-peak (radiated) or quasi-peak and average (conducted) limit, which is the cautious way round.
"""
import hashlib
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
BOARD = os.path.join(ROOT, "hardware", "blinky.kicad_pcb")

# ---------------------------------------------------------------------------------------------------------------
# 1 CALIBRATION: bench values measured at bring-up. Leave None (or empty) until measured. A value here replaces
#   the assumed corners of the same quantity in all three corners, and the run says so.
# ---------------------------------------------------------------------------------------------------------------
CAL = {
    "sw_rise_ns": None,     # switch-node 10-90 % rise time, scope on L201's SW pad with a ground spring (no long lead)
    "ring_freq_mhz": None,  # switch-node ringing frequency after the rising edge, same probe
    "ring_amp_v": None,     # first ring peak above +VIN, volts, same probe
    "lead_cm_dbua": {},     # {MHz: dBuA}: common-mode current on the 12 V lead, a clamp-on current probe round both
                            # wires 5 to 20 cm below J101, peak detector, 120 kHz RBW; e.g. {37.5: 12.0, 75.0: 18.0}
}

# ---------------------------------------------------------------------------------------------------------------
# 2 INPUTS: name: (best, typical, worst, source). Best is the end that makes the least emission, worst the most.
#   A hard datasheet figure has its own min, typ and max or one value three times.
# ---------------------------------------------------------------------------------------------------------------
INPUTS = {
    # buck converter U201 AP64200 (datasheets/AP64200SP-13.pdf, DS43573 Rev. 2-2, December 2024)
    "vin": (11.4, 12.0, 12.6, "V; the 12 V plug pack +/-5 % (buck_cin.txt); adaptor label to confirm (TC-027)"),
    "fsw": (450e3, 500e3, 550e3, "Hz; RT 200 kOhm, Electrical Characteristics fSW 450/500/550 kHz (DS-121; buck_parts.txt)"),
    "fss_credit": (1.0, 0.5, 0.0, "fraction of the spreading credit 10 log(2 x 6 % x f / RBW); FSS +/-6 % is p12 "
                                  "section 4, the modulation rate is not published: assumed"),
    "i_load": (0.271, 0.785, 0.980, "A on +5V; 25 % cap max, full white typ, full white max (power_budget.txt; "
                                    "0.268, 0.782, 0.977 before BR-05-06)"),
    "sw_tr": (8e-9, 4e-9, 2e-9, "s; switch-node 10-90 % edge; not published (p12 says only that the slew rates are "
                                "kept): assumed, own range for an integrated 40 V 2 A buck, from memory; CAL replaces it"),
    "coss": (50e-12, 100e-12, 200e-12, "F; switch-node capacitance (both FETs); not published: assumed, from memory"),
    "ring_frac": (0.02, 0.05, 0.15, "first ring peak as a fraction of VIN; p12 'ringing-free switching node': assumed"),
    "ring_q": (1.5, 3.0, 6.0, "Q of the switch-node ring; not published: assumed"),
    "pkg_l": (0.5e-9, 1.0e-9, 1.5e-9, "H; SO-8EP VIN and GND path inside the package; not published: assumed, from memory"),
    "cin_esl": (0.6e-9, 0.9e-9, 1.2e-9, "H; one 1206 10 uF CL31B106KBHNNNE; not in the saved maker pages: assumed, from memory"),
    "cin_par": (3.0, 2.0, 1.0, "input capacitors in parallel inside the hot loop: assumed until placed"),
    "cin_c": (27.5e-6, 25.1e-6, 23.9e-6, "F; six 10 uF effective under DC bias (buck_cin.txt, 12 V nominal and -10 %)"),
    "cin_esr": (0.5e-3, 0.83e-3, 2.0e-3, "ohm; six in parallel; ESR not published, own 5 mOhm each (buck_parts.txt)"),
    "r_f101": (0.40, 0.20, 0.11, "ohm; F101 1812L075/33DR R1max 0.400, Rmin 0.110 (p2); typ own mid figure"),
    "r_d101": (0.2, 0.1, 0.05, "ohm; D101 SS34 dynamic resistance near 0.5 A: assumed (VF curve p2 not read for it)"),
    "z_pack": (0.5, 0.2, 0.05, "ohm; the plug pack's output impedance at fSW, as the lead's far end: assumed"),
    "c_sw_ext": (0.02e-12, 0.1e-12, 0.3e-12, "F; switch-node copper to the far world, for 60 mm2 of SW copper over "
                                             "the back GND: assumed (a 9 mm plate's self capacitance is about 0.3 pF)"),
    "l_gnd": (0.05e-9, 0.2e-9, 0.5e-9, "H; ground-plane partial inductance the hot-loop current shares with the "
                                       "lead's return: assumed"),
    # the 12 V lead and the board as antennas
    "lead_len": (1.5, 2.0, 2.5, "m; plug pack lead down the trunk, 'about 2 m': assumed (brief)"),
    "z_above_res": (4.0, 2.0, 1.0, "x 73 ohm: antenna impedance above its first resonance: assumed"),
    "cm_conv": (0.01, 0.03, 0.1, "fraction of the lead's differential current that becomes common mode: assumed"),
    # LED data line (/LED_DIN from U701 through R702, then LED to LED)
    "buf_tr": (8e-9, 4e-9, 2e-9, "s; 74AHCT1G125 output edge, not in the saved datasheet text: assumed"),
    "dout_tr": (40e-9, 15e-9, 5e-9, "s; SK6805MICRO-J DOUT edge, not published (DS-644): assumed; CAL by scope"),
    "dout_r": (100.0, 50.0, 25.0, "ohm; SK6805MICRO-J DOUT source resistance, not published: assumed"),
    "c_track": (43e-12, 60e-12, 80e-12, "F/m; data track: 43 pF/m over a plane, own 80 without (topper_data.txt)"),
    "c_din": (10e-12, 15e-12, 15e-12, "F; LED DIN input; WS2812B-B-W CI max 15 pF (sister part; SK6805 gives none)"),
    "hop_route": (1.1, 1.25, 1.5, "routed length over centre-to-centre, until the hops are routed: assumed"),
    "hop_coherence": (0.5, 0.5, 1.0, "exponent: 50 hops add as N^x; 0.5 unrelated bit streams, 1.0 all in step"),
    "mcu_tr": (75e-9, 15e-9, 2.5e-9, "s; STM32C011 PA7 Tr/Tf max at 10 pF for speed 00, 01, 11 (DS13866 Rev 5 "
                                     "Table 51 p62-63); the speed is set by firmware"),
    "mcu_trace": (10e-3, 15e-3, 25e-3, "m; PA7 to U701 input, MCU and LEDDRV zones touch (floorplan.csv): assumed"),
    "buf_ci": (1.5e-12, 1.5e-12, 10e-12, "F; 74AHCT1G125 CI typ 1.5, max 10 pF (Rev. 15 p4)"),
    # LED PWM current
    "led_i": (14.1e-3, 15.0e-3, 18.9e-3, "A per LED; 3 x IDOUT 4.7/5/6.3 mA (SK6805MICRO-J p6)"),
    "pwm_tr": (500e-9, 100e-9, 20e-9, "s; LED channel current edge, not published: assumed"),
    "pwm_duty": (0.25, 0.25, 0.5, "PWM duty; 0.25 the brightness cap (DC-192), 0.5 the worst for odd harmonics"),
    "pwm_coherence": (0.5, 0.5, 1.0, "exponent: 50 LEDs' PWM edges add as N^x; 1.0 all in step"),
    "rbw_coherence": (0.5, 0.5, 1.0, "exponent: 1 kHz lines inside one RBW add as (RBW/1 kHz)^x"),
    "f_lc": (237e3, 300e3, 349e3, "Hz; the star's 50 x 100 nF behind the +5V feed inductance (topper_5v.txt)"),
    "local_loop": (3e-6, 5e-6, 8e-6, "m2; each LED with its own 100 nF and via: assumed until placed"),
    # geometry used only while the board file does not hold the parts or copper (section 4 replaces them)
    "hot_area": (5e-6, 8e-6, 20e-6, "m2; hot loop C_in-VIN-GND, read from AP64200 Figure 34 p23 (about 3 x 2.5 mm "
                                    "at the 1.27 mm pin pitch, read from figure); worst a two-layer detour: assumed"),
    "out_area": (60e-6, 100e-6, 160e-6, "m2; SW-L201-C_out-GND loop; L201 SRP1038A 11.5 x 10.3 mm body: assumed"),
    "sw_area": (40e-6, 60e-6, 100e-6, "m2; SW copper (U201 SW pins, L201 pad, trace): assumed"),
    "din_len": (0.025, 0.030, 0.040, "m; /LED_DIN R702 to D801, 'about 30 mm' (floorplan.csv channel /LED_DIN)"),
    "trunk_len": (0.055, 0.060, 0.070, "m; +5V trunk L201 to the neck, 'about 60 mm' (floorplan.csv +5V feed)"),
}

# Hard figures (one value)
VOUT = 5.0            # V, +5V (buck_fb.txt)
FSS_SPREAD = 0.06     # +/-6 % (AP64200 p12 section 4)
L201 = 10e-6          # H, SRP1038A-100M (p1)
L201_SRF = 10e6       # Hz, SRP1038A-100M SRF typ 10 MHz (p1)
R702 = 510.0          # ohm (parts.csv; topper_data.txt)
V_LED = 5.0           # V, data and LED supply
V_MCU = 3.3           # V, +3V3
F_DATA = 800e3        # bit/s (SK6805MICRO-J p6 FDIN 800 kbps)
D_T0H = 0.30 / 1.25   # T0H 250 to 400 ns (DS-629), T1H 630 to 1000 ns (DS-631) over a 1.25 us bit
D_T1H = 0.80 / 1.25
N_LED = 50
F_PWM = 1.0e3         # Hz (SK6805MICRO-J p6 FPWM typ 1.0 kHz)
H_PLANE = 1.53e-3     # m, F.Cu to B.Cu: 1.46 mm core + one 0.07 mm copper (stackup.csv)
LEAD_RADIUS = 1.5e-3  # m, plug pack lead conductor pair: assumed
ANT_C_PER_M = 10e-12  # F/m, a wire antenna's capacitance: own, from memory
Z_RAD = 73.0          # ohm, half-wave dipole radiation resistance (from memory)
Z_LISN = 50.0         # ohm, 47 CFR 15.107(a) 50 uH/50 ohm LISN
Z_LINE = 100.0        # ohm, the lead pair's differential impedance once it is a transmission line: own
L_LEAD_PER_M = 0.5e-6  # H/m, the lead pair's loop inductance: own, from memory
BEAD_Z100 = 120.0     # ohm at 100 MHz, BLM31PG121SN1L (parts.csv, LCSC data; datasheet curve not read); taken as a
                      # pure inductance of 120 ohm at 100 MHz (191 nH), own model, from memory
FILT_L = 2.2e-6       # H, an option only, not fitted (DC-210): MGFL3216F2R2MT-LF in FB101's place, 2.2 uH +/-20 %
                      # at 1 MHz (datasheets/MGFL3216F2R2MT-LF.pdf p4; about 1.9 uH at 0.5 A, p7, read from graph)
C101_C = 100e-6       # F, the same option: VZT101M1HTR-0607 in C101, 100 uF +/-20 % (datasheets/VZT101M1HTR-0607.pdf p1)
C101_ESR = 0.34       # ohm, the same option: impedance 0.34 ohm max at 100 kHz, 20 C (datasheets/VZT101M1HTR-0607.pdf p2)
C101_ESL = 5e-9       # H, the same option's ESL: own figure (not published)
HARD = {"vin", "fsw", "i_load", "cin_c", "led_i", "buf_ci", "mcu_tr", "f_lc", "pwm_duty", "c_din"}  # not ranked
                      # in the sensitivity list: datasheet figures or set by the design, not what a bench pins down
RBW_RAD = 120e3       # Hz, CISPR band C/D (TI SSZT671 p3)
RBW_CON = 9e3         # Hz, CISPR band B (from memory, not verified)
DISTANCES = (3.0, 10.0)
MU0 = 4e-7 * math.pi
C0 = 299792458.0

# Yardsticks (datasheets/emission-limits_2026-12-03.txt)
RAD_LIMIT_3M = ((30e6, 230e6, 40.0), (230e6, 1000e6, 47.0))     # CISPR 32 Class B QP 3 m, TI SSZT671 Fig. 4a (read from graph)
RAD_LIMIT_10M = ((30e6, 230e6, 30.0), (230e6, 1000e6, 37.0))    # Class B 10 m, TI SSZT671 Fig. 3
CON_LIMIT = ((0.15e6, 0.5e6, (66.0, 56.0), (56.0, 46.0)),       # 47 CFR 15.107(a) QP, AV; log-falling 0.15-0.5 MHz
             (0.5e6, 5e6, (56.0, 56.0), (46.0, 46.0)),
             (5e6, 30e6, (60.0, 60.0), (50.0, 50.0)))
LEFT_OUT = [
    "the quasi-peak and average detectors' credit for bursty signals (the data line sends in frames; peak is used)",
    "sources adding at the same frequency (each source and path is compared alone; they share few lines)",
    "near-field coupling into a radio within 1 m (the AM check at bring-up covers it)",
    "the controller's internal 48 MHz clock (no pin carries it: MCO is unused, pins.csv; its own emission is not published)",
    "the plug pack's own emissions (its output impedance is the assumed z_pack; the yardstick uses a 50 ohm LISN)",
    "above 1 GHz (the highest internal frequency is 48 MHz, under 108 MHz, so the yardstick stops at 1 GHz; from memory)",
    "cable position, the tree's branches and the room; a field solver (out of scope)",
]

CORNERS = ("best", "typ", "worst")


def corner(i, cal_note=None):
    """The input set of corner i (0 best, 1 typ, 2 worst), with calibration values put in."""
    v = {k: t[i] for k, t in INPUTS.items()}
    return v


# ---------------------------------------------------------------------------------------------------------------
# 3 Spectra and coupling
# ---------------------------------------------------------------------------------------------------------------
def sinc(x):
    return 1.0 if x == 0 else math.sin(x) / x


def trap_line(a, d, f0, tr, n):
    """Exact line amplitude of harmonic n of a trapezoid, peak a, duty d (at 50 %), equal rise and fall tr."""
    return 2 * a * d * abs(sinc(math.pi * n * d)) * abs(sinc(math.pi * n * f0 * tr))


def trap_env(a, d, f0, tr, f):
    """Upper envelope of the trapezoid's lines at frequency f (two corners: 1/(pi d T) and 1/(pi tr))."""
    n = f / f0
    k1 = min(1.0, 1.0 / (math.pi * n * d)) if n * d > 0 else 1.0
    k2 = min(1.0, 1.0 / (math.pi * f * tr)) if tr > 0 else 1.0
    return 2 * a * d * k1 * k2


def corner_freqs(d, f0, tr):
    """The two corner frequencies of the trapezoid envelope."""
    return 1.0 / (math.pi * d / f0), 1.0 / (math.pi * tr)


def tri_line(di, dd, n):
    """Line amplitude of harmonic n of a triangle wave, peak to peak di, rising for a fraction dd of the period."""
    return di * abs(math.sin(math.pi * n * dd)) / (math.pi ** 2 * n ** 2 * dd * (1 - dd))


def ring_spec(a, fr, q, f):
    """Spectral density magnitude (V/Hz) of one damped ring a e^(-t/tau) sin(w_r t)."""
    tau = q / (math.pi * fr)
    wr, w = 2 * math.pi * fr, 2 * math.pi * f
    return a * wr / abs(complex(1.0 / tau, w) ** 2 + wr ** 2)


def loop_l(area):
    """Inductance of a square loop of the given area, conductor radius 0.25 mm (a 0.5 mm wide 2 oz track)."""
    s = math.sqrt(area)
    a = 0.25e-3
    return max(0.1, math.log(s / a) - 0.774) * 2 * MU0 * s / math.pi


def e_dm(f, area, i, r):
    return 2.63e-14 * f * f * area * i / r


def e_cm(f, length, i, r):
    return min(1.257e-6 * f * length * i, 120.0 * i) / r


def z_ant(f, length, v):
    """Magnitude of the lead-and-board antenna's input impedance."""
    f1 = C0 / (2 * length)
    if f < f1:
        x = (1.0 / (2 * math.pi * f * ANT_C_PER_M * length)) * (1 - (f / f1) ** 2)
        return math.hypot(Z_RAD, x)
    return Z_RAD * v["z_above_res"]


def fss_db(v, f, rbw):
    return v["fss_credit"] * 10 * math.log10(max(1.0, 2 * FSS_SPREAD * f / rbw))


def db_uv(x):
    return 20 * math.log10(max(x, 1e-30) * 1e6)


def limit_at(table, f):
    """The radiated limit at f; the tighter limit at a band edge (47 CFR 15.109(c))."""
    vals = [lim for lo, hi, lim in table if lo <= f <= hi]
    return min(vals) if vals else None


def con_limit_at(f, which):
    for lo, hi, qp, av in CON_LIMIT:
        if lo <= f <= hi:
            a, b = qp if which == 0 else av
            if a == b:
                return a
            return a + (b - a) * math.log10(f / lo) / math.log10(hi / lo)
    return None


# ---------------------------------------------------------------------------------------------------------------
# 4 Geometry from the board file (hardware/blinky.kicad_pcb, read only)
# ---------------------------------------------------------------------------------------------------------------
def parse_sexp(text):
    tokens = re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()"]+', text)
    stack = [[]]
    for t in tokens:
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t[1:-1].replace('\\"', '"') if t.startswith('"') else t)
    return stack[0][0] if stack[0] else []


def kids(node, key):
    return [c for c in node if isinstance(c, list) and c and c[0] == key]


def first(node, key):
    k = kids(node, key)
    return k[0] if k else None


def net_of(node, nets):
    n = first(node, "net")
    if not n:
        return None
    if len(n) >= 3:
        return n[2]
    return nets.get(n[1], n[1])


def read_board(path):
    """Footprints (ref, layer, x, y, pads), tracks by net, the Edge.Cuts box and the NECK area's centre."""
    with open(path, "rb") as fh:
        return read_board_bytes(fh.read())


def read_board_bytes(raw):
    tree = parse_sexp(raw.decode("utf-8"))
    nets = {n[1]: n[2] for n in kids(tree, "net") if len(n) >= 3}
    fps = {}
    for fp in kids(tree, "footprint"):
        ref = None
        for p in kids(fp, "property"):
            if len(p) > 2 and p[1] == "Reference":
                ref = p[2]
        at = first(fp, "at")
        x, y = float(at[1]), float(at[2])
        rot = float(at[3]) if len(at) > 3 else 0.0
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        pads = []
        for pd in kids(fp, "pad"):
            pat = first(pd, "at")
            px, py = float(pat[1]), float(pat[2])
            # KiCad: pad offsets turn with the footprint, angle counter-clockwise with y down (own reading)
            pads.append((pd[1], x + px * c + py * s, y - px * s + py * c, net_of(pd, nets)))
        layer = first(fp, "layer")
        if ref:
            fps[ref] = {"layer": layer[1] if layer else "", "x": x, "y": y, "pads": pads}
    tracks = {}
    for sg in kids(tree, "segment"):
        a, b = first(sg, "start"), first(sg, "end")
        ln = math.hypot(float(a[1]) - float(b[1]), float(a[2]) - float(b[2])) * 1e-3
        n = net_of(sg, nets)
        tracks[n] = tracks.get(n, 0.0) + ln
    pts = []
    for key in ("gr_line", "gr_arc"):
        for g in kids(tree, key):
            lay = first(g, "layer")
            if lay and lay[1] == "Edge.Cuts":
                for k in ("start", "mid", "end"):
                    p = first(g, k)
                    if p:
                        pts.append((float(p[1]), float(p[2])))
    neck = None
    for z in kids(tree, "zone"):
        nm = first(z, "name")
        if nm and nm[1] == "NECK":
            poly = first(first(z, "polygon"), "pts")
            xy = [(float(q[1]), float(q[2])) for q in kids(poly, "xy")]
            if xy:
                neck = (sum(p[0] for p in xy) / len(xy), sum(p[1] for p in xy) / len(xy))
    return {"sha256": hashlib.sha256(raw).hexdigest(), "fps": fps, "tracks": tracks, "edge": pts, "neck": neck}


def shoelace(poly):
    return abs(sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly)))) / 2


def pad_near(fp, net, to):
    cands = [p for p in fp["pads"] if p[3] == net]
    return min(cands, key=lambda p: math.hypot(p[1] - to[0], p[2] - to[1])) if cands else None


def geometry(board):
    """Figures the board gives, each (value in SI, where from); None where the board does not hold them yet."""
    g = {}
    fps = board["fps"]
    if board["edge"]:
        xs = [p[0] for p in board["edge"]]
        ys = [p[1] for p in board["edge"]]
        g["board_len"] = ((max(ys) - min(ys)) * 1e-3, "Edge.Cuts height")
        g["board_wid"] = ((max(xs) - min(xs)) * 1e-3, "Edge.Cuts width")
    leds = ["D%d" % (801 + i) for i in range(N_LED)]
    if all(r in fps for r in leds):
        hops = []
        for i in range(N_LED - 1):
            a, b = fps[leds[i]], fps[leds[i + 1]]
            net = "Net-(%s-DOUT)" % leds[i]
            routed = board["tracks"].get(net)
            cc = math.hypot(a["x"] - b["x"], a["y"] - b["y"]) * 1e-3
            hops.append((routed, cc))
        g["hops"] = (hops, "LED centres D801 to D850; routed length where the hop's net has tracks")
        neck = board["neck"] or (100.0, 136.0)
        for face, sl in (("front", leds[:25]), ("back", leds[25:])):
            cum = [math.hypot(fps[sl[0]]["x"] - neck[0], fps[sl[0]]["y"] - neck[1])]
            for i in range(1, len(sl)):
                cum.append(cum[-1] + math.hypot(fps[sl[i]]["x"] - fps[sl[i - 1]]["x"],
                                                fps[sl[i]]["y"] - fps[sl[i - 1]]["y"]))
            end = cum[-1] + math.hypot(fps[sl[-1]]["x"] - neck[0], fps[sl[-1]]["y"] - neck[1])
            g.setdefault("paths", []).extend(min(c, end - c) * 1e-3 for c in cum)
        g["star_path"] = (sum(g["paths"]) / len(g["paths"]),
                          "mean plane path neck to LED, both ways round each face (LED centres; NECK area %s)"
                          % ("centre" if board["neck"] else "assumed at 100, 136"))
    if "J101" in fps:
        g["j101"] = ((fps["J101"]["x"], fps["J101"]["y"]), "J101 position")
    if "U201" in fps and "L201" in fps:
        u = fps["U201"]
        vin = pad_near(u, "+VIN", (u["x"], u["y"]))
        caps = [r for r, fp in fps.items() if r.startswith("C") and any(p[3] == "+VIN" for p in fp["pads"])
                and any(p[3] == "GND" for p in fp["pads"])]
        if vin and caps:
            cbest = min(caps, key=lambda r: math.hypot(fps[r]["x"] - vin[1], fps[r]["y"] - vin[2]))
            cv = pad_near(fps[cbest], "+VIN", (vin[1], vin[2]))
            cg = pad_near(fps[cbest], "GND", (vin[1], vin[2]))
            ug = pad_near(u, "GND", (vin[1], vin[2]))
            poly = [(cv[1], cv[2]), (vin[1], vin[2]), (ug[1], ug[2]), (cg[1], cg[2])]
            g["hot_area"] = (max(shoelace(poly), 1.0) * 1e-6, "pads %s, U201 VIN, U201 GND (placed)" % cbest)
        lfp = fps["L201"]
        sw = pad_near(u, "/SW", (lfp["x"], lfp["y"])) or pad_near(u, "Net-(U201-SW)", (lfp["x"], lfp["y"]))
        lo = pad_near(lfp, "+5V", (u["x"], u["y"]))
        if sw and lo:
            li = [p for p in lfp["pads"] if p is not lo][0]
            ocaps = [r for r, fp in fps.items() if r.startswith("C") and any(p[3] == "+5V" for p in fp["pads"])
                     and any(p[3] == "GND" for p in fp["pads"]) and r[1] == "2"]
            if ocaps:
                cb = min(ocaps, key=lambda r: math.hypot(fps[r]["x"] - lo[1], fps[r]["y"] - lo[2]))
                cv = pad_near(fps[cb], "+5V", (lo[1], lo[2]))
                cg = pad_near(fps[cb], "GND", (lo[1], lo[2]))
                ug = pad_near(u, "GND", (cg[1], cg[2]))
                poly = [(sw[1], sw[2]), (li[1], li[2]), (lo[1], lo[2]), (cv[1], cv[2]), (cg[1], cg[2]), (ug[1], ug[2])]
                g["out_area"] = (max(shoelace(poly), 1.0) * 1e-6, "U201 SW, L201, %s, U201 GND (placed)" % cb)
    if board["tracks"].get("/LED_DIN"):
        g["din_len"] = (board["tracks"]["/LED_DIN"], "/LED_DIN track length (routed)")
    return g


def apply_geometry(v, g):
    """Board figures replace the assumed corners (one value in all three corners)."""
    for k in ("hot_area", "out_area", "din_len"):
        if k in g:
            v[k] = g[k][0]
    return v


# ---------------------------------------------------------------------------------------------------------------
# 5 Sources and paths: each returns E (V/m) at frequency f, distance r, for the input set v and geometry g
# ---------------------------------------------------------------------------------------------------------------
def buck_parts(v):
    d = VOUT / v["vin"]
    tr = CAL["sw_rise_ns"] * 1e-9 if CAL["sw_rise_ns"] else v["sw_tr"]
    l_hot = v["pkg_l"] + v["cin_esl"] / v["cin_par"] + loop_l(v["hot_area"])
    fr = CAL["ring_freq_mhz"] * 1e6 if CAL["ring_freq_mhz"] else 1.0 / (2 * math.pi * math.sqrt(l_hot * v["coss"]))
    ring_v = CAL["ring_amp_v"] if CAL["ring_amp_v"] else v["ring_frac"] * v["vin"]
    z0 = math.sqrt(l_hot / v["coss"])
    return d, tr, l_hot, fr, ring_v, z0


def v_sw(v, f):
    d, tr, _, fr, ring_v, _ = buck_parts(v)
    return trap_env(v["vin"], d, v["fsw"], tr, f) + 4 * v["fsw"] * ring_spec(ring_v, fr, v["ring_q"], f)


def i_hot(v, f):
    d, tr, _, fr, ring_v, z0 = buck_parts(v)
    return trap_env(v["i_load"], d, v["fsw"], tr, f) + 4 * v["fsw"] * ring_spec(ring_v / z0, fr, v["ring_q"], f)


def i_out(v, f):
    w = 2 * math.pi * f
    c_par = 1.0 / ((2 * math.pi * L201_SRF) ** 2 * L201)
    z_l = w * L201 / abs(1 - w * w * L201 * c_par)
    return v_sw(v, f) / z_l


def z_cin(v, f):
    w = 2 * math.pi * f
    esl = v["cin_esl"] / 6
    return complex(v["cin_esr"], w * esl - 1.0 / (w * v["cin_c"]))


def par(a, b):
    return a * b / (a + b)


def input_path(v, f, filt="link", src=None):
    """The buck's input current line at f, through the input path to the lead (schematic order, DC-123, DC-166):
    U201 and C_in (node A) - D101 and F101 - node B (C101, if fitted) - FB101 - J101 and the lead into src.
    filt: 'link' the fitted 0 ohm link in FB101; 'bead' the 120 ohm bead option; 'lc' FILT_L in FB101 with C101.
    src: the impedance the lead sees, Z_LISN by default (the yardstick); z_lead(v, f) for the plug pack.
    Returns (voltage across src, current in the lead), peak per line."""
    d, tr = VOUT / v["vin"], buck_parts(v)[1]
    w = 2 * math.pi * f
    zsrc = complex(Z_LISN, 0) if src is None else complex(src)
    zfb = {"link": 0j, "bead": complex(0, BEAD_Z100 * f / 100e6), "lc": complex(0, w * FILT_L)}[filt]
    zb = zfb + zsrc
    if filt == "lc":
        zb = par(complex(C101_ESR, w * C101_ESL - 1.0 / (w * C101_C)), zb)
    zpath = complex(v["r_f101"] + v["r_d101"], 0)
    za = par(z_cin(v, f), zpath + zb)
    va = trap_env(v["i_load"], d, v["fsw"], tr, f) * abs(za)
    vb = va * abs(zb / (zpath + zb))
    vc = vb * abs(zsrc / (zfb + zsrc))
    return vc, vc / abs(zsrc)


def z_lead(v, f):
    """What J101 sees down the lead with the plug pack at its far end: the pack's output impedance plus the
    lead's inductance, and no more than the pair's line impedance once the lead is electrically long."""
    z = complex(v["z_pack"], 2 * math.pi * f * L_LEAD_PER_M * v["lead_len"])
    return z if abs(z) < Z_LINE else complex(Z_LINE, 0)


def v_j101(v, f, filt="link"):
    """Noise voltage across the 50 ohm LISN at J101 (the yardstick)."""
    return input_path(v, f, filt)[0]


def ant_len(v, g):
    return v["lead_len"] + g["board_len"][0]


def data_line_i(v, f, length, edge, cap, rser=0.0):
    """Peak line current at f of a 0-5 V data waveform (worst of the 0 and 1 bit duty) into a capacitive line."""
    w = 2 * math.pi * f
    vv = max(trap_env(V_LED, D_T0H, F_DATA, edge, f), trap_env(V_LED, D_T1H, F_DATA, edge, f))
    return vv * w * cap / abs(complex(1.0, w * rser * cap))


def hop_lengths(v, g):
    return [r if r else cc * v["hop_route"] for r, cc in g["hops"][0]]


def pwm_i(v, f, rbw):
    gain = (rbw / F_PWM) ** v["rbw_coherence"]
    return trap_env(v["led_i"], v["pwm_duty"], F_PWM, v["pwm_tr"], f) * gain * N_LED ** v["pwm_coherence"]


SOURCES = [
    # (key, source, path)
    ("hot_dm", "buck input current (hot loop)", "loop, differential"),
    ("out_dm", "buck output current (L201 loop)", "loop, differential"),
    ("sw_cm", "buck switch node", "SW copper to lead, common"),
    ("gnd_cm", "buck input current (hot loop)", "ground bounce to lead, common"),
    ("ripple_cm", "buck input ripple at J101", "lead pair, common"),
    ("din_dm", "LED data /LED_DIN", "loop, differential"),
    ("hops_dm", "LED data hops (49)", "loops, differential"),
    ("din_cm", "LED data /LED_DIN", "ground bounce to lead, common"),
    ("mcu_dm", "controller PA7 to U701", "loop, differential"),
    ("pwm_local", "LED PWM current", "LED-capacitor loops, differential"),
    ("pwm_dist", "LED PWM current", "+5V trunk and star planes, differential"),
]


def field(key, v, g, f, r):
    """E in V/m at frequency f and distance r for source key."""
    rbw = RBW_RAD
    if key == "hot_dm":
        return e_dm(f, v["hot_area"], i_hot(v, f), r) * 10 ** (-fss_db(v, f, rbw) / 20)
    if key == "out_dm":
        return e_dm(f, v["out_area"], i_out(v, f), r) * 10 ** (-fss_db(v, f, rbw) / 20)
    if key == "sw_cm":
        c = v["c_sw_ext"] * math.sqrt(v["sw_area"] / 60e-6)
        i = v_sw(v, f) * 2 * math.pi * f * c
        return e_cm(f, ant_len(v, g), i, r) * 10 ** (-fss_db(v, f, rbw) / 20)
    if key == "gnd_cm":
        vg = 2 * math.pi * f * v["l_gnd"] * i_hot(v, f)
        return e_cm(f, ant_len(v, g), vg / z_ant(f, ant_len(v, g), v), r) * 10 ** (-fss_db(v, f, rbw) / 20)
    if key == "ripple_cm":
        i = input_path(v, f, "link", z_lead(v, f))[1] * v["cm_conv"]
        return e_cm(f, ant_len(v, g), i, r) * 10 ** (-fss_db(v, f, rbw) / 20)
    if key == "din_dm":
        cap = v["c_track"] * v["din_len"] + v["c_din"]
        i = data_line_i(v, f, v["din_len"], v["buf_tr"], cap, R702)
        return e_dm(f, v["din_len"] * H_PLANE, i, r)
    if key == "hops_dm":
        es = []
        for ln in hop_lengths(v, g):
            cap = v["c_track"] * ln + v["c_din"]
            es.append(e_dm(f, ln * H_PLANE, data_line_i(v, f, ln, v["dout_tr"], cap, v["dout_r"]), r))
        if v["hop_coherence"] >= 1.0:
            return sum(es)
        return math.sqrt(sum(e * e for e in es))
    if key == "din_cm":
        cap = v["c_track"] * v["din_len"] + v["c_din"]
        i = data_line_i(v, f, v["din_len"], v["buf_tr"], cap, R702)
        vg = 2 * math.pi * f * v["l_gnd"] * i
        return e_cm(f, ant_len(v, g), vg / z_ant(f, ant_len(v, g), v), r)
    if key == "mcu_dm":
        cap = v["c_track"] * v["mcu_trace"] + v["buf_ci"]
        w = 2 * math.pi * f
        i = max(trap_env(V_MCU, D_T0H, F_DATA, v["mcu_tr"], f), trap_env(V_MCU, D_T1H, F_DATA, v["mcu_tr"], f)) * w * cap
        return e_dm(f, v["mcu_trace"] * H_PLANE, i, r)
    if key == "pwm_local":
        return e_dm(f, v["local_loop"], pwm_i(v, f, rbw), r)
    if key == "pwm_dist":
        filt = 1.0 / abs(1 - (f / v["f_lc"]) ** 2)
        area = (v["trunk_len"] + g["star_path"][0]) * H_PLANE
        return e_dm(f, area, pwm_i(v, f, rbw) * filt, r)
    raise KeyError(key)


def grid(lo=30e6, hi=1000e6, n=400):
    return [round(lo * (hi / lo) ** (k / (n - 1))) for k in range(n)]


def sweep(sets, g):
    """For each source: per grid frequency, the margin at 3 m and 10 m in each corner."""
    out = {}
    for key, _, _ in SOURCES:
        rows = []
        for f in grid():
            m3 = [limit_at(RAD_LIMIT_3M, f) - db_uv(field(key, v, g, f, 3.0)) for v in sets]
            m10 = [limit_at(RAD_LIMIT_10M, f) - db_uv(field(key, v, g, f, 10.0)) for v in sets]
            rows.append((f, m3, m10))
        out[key] = rows
    return out


def sensitivity(key, v, g, f, top=3):
    """dB per doubling of each input at the typical set, largest first."""
    base = db_uv(field(key, v, g, f, 3.0))
    res = []
    for name in INPUTS:
        if name in HARD:
            continue
        w = dict(v)
        w[name] = v[name] * 2
        if name in ("fss_credit", "hop_coherence", "pwm_coherence", "rbw_coherence") and v[name] == 0:
            continue
        try:
            d = db_uv(field(key, w, g, f, 3.0)) - base
        except (ValueError, ZeroDivisionError):
            continue
        if abs(d) >= 0.05:
            res.append((abs(d), name, d))
    res.sort(key=lambda t: (-t[0], t[1]))
    return [(n, d) for _, n, d in res[:top]]


def calibrated(g):
    """Field predicted from a measured common-mode lead current (the pre-compliance method)."""
    rows = []
    length = INPUTS["lead_len"][1] + g["board_len"][0]
    for mhz in sorted(CAL["lead_cm_dbua"]):
        i = 10 ** (CAL["lead_cm_dbua"][mhz] / 20) * 1e-6
        f = mhz * 1e6
        e3 = db_uv(e_cm(f, length, i, 3.0))
        lim = limit_at(RAD_LIMIT_3M, f)
        rows.append((mhz, CAL["lead_cm_dbua"][mhz], e3, lim, None if lim is None else lim - e3))
    return rows


# ---------------------------------------------------------------------------------------------------------------
# 6 Report
# ---------------------------------------------------------------------------------------------------------------
def fmt_mhz(f):
    return "%.1f MHz" % (f / 1e6) if f < 100e6 else "%.0f MHz" % (f / 1e6)


def main(board_path=BOARD, out=None, board=None):
    out = out or sys.stdout
    p = lambda *a: print(*a, file=out)  # noqa: E731
    board = board or read_board(board_path)
    g = geometry(board)
    if "board_len" not in g:
        g["board_len"] = (0.1934, "assumed (board_area.txt: 193.4 mm tall as cut)")
    if "hops" not in g:
        g["hops"] = ([(None, 0.025)] * (N_LED - 1), "assumed 25 mm each (CN-049 limit)")
    if "star_path" not in g:
        g["star_path"] = (0.10, "assumed 100 mm")
    sets = [apply_geometry(corner(i), g) for i in range(3)]
    typ = sets[1]

    p("Emissions estimate, tree-topper (DC-202). A yardstick, not a pass or fail.")
    p("Board read: hardware/blinky.kicad_pcb sha256 %s" % board["sha256"][:16])
    p("Calibration: %s" % ", ".join("%s=%s" % (k, CAL[k]) for k in ("sw_rise_ns", "ring_freq_mhz", "ring_amp_v"))
      + ", lead_cm_dbua=%d points" % len(CAL["lead_cm_dbua"]))
    p("")
    p("Geometry (board where it holds the parts or copper; else assumed corners best/typ/worst):")
    p("  board as an antenna      %.1f mm tall, %.1f mm wide (%s)" % (g["board_len"][0] * 1e3,
      g.get("board_wid", (0.1186, ""))[0] * 1e3, g["board_len"][1]))
    hl = hop_lengths(typ, g)
    routed = sum(1 for r, _ in g["hops"][0] if r)
    p("  LED data hops            %d, %.1f to %.1f mm, total %.0f mm at typ (%d routed; else centre-to-centre x %s)"
      % (len(hl), min(hl) * 1e3, max(hl) * 1e3, sum(hl) * 1e3, routed, "/".join("%.2f" % x for x in INPUTS["hop_route"][:3])))
    p("  star plane path          mean %.1f mm neck to LED (%s)" % (g["star_path"][0] * 1e3, g["star_path"][1]))
    for k, lab in (("hot_area", "buck hot loop"), ("out_area", "buck output loop"), ("din_len", "/LED_DIN length")):
        if k in g:
            p("  %-24s %.1f %s (%s)" % (lab, g[k][0] * (1e6 if "area" in k else 1e3), "mm2" if "area" in k else "mm", g[k][1]))
        else:
            vals = INPUTS[k][:3]
            sc, un = (1e6, "mm2") if "area" in k else (1e3, "mm")
            p("  %-24s %s %s ASSUMED (%s)" % (lab, "/".join("%g" % (x * sc) for x in vals), un, INPUTS[k][3]))
    for k, lab in (("sw_area", "SW copper"), ("trunk_len", "+5V trunk"), ("local_loop", "LED-capacitor loop"),
                   ("mcu_trace", "PA7 to U701")):
        sc, un = (1e6, "mm2") if k in ("sw_area", "local_loop") else (1e3, "mm")
        p("  %-24s %s %s ASSUMED" % (lab, "/".join("%g" % (x * sc) for x in INPUTS[k][:3]), un))
    if "j101" in g:
        p("  J101 (lead entry)        at %.1f, %.1f mm" % g["j101"][0])
    p("")
    p("Antennas and first resonances (typ lead %.1f m):" % INPUTS["lead_len"][1])
    for name, ln in (("lead alone, quarter wave", typ["lead_len"]), ("lead + board, half wave", ant_len(typ, g)),
                     ("board alone, half wave", g["board_len"][0]), ("star alone, half wave", 0.125)):
        f = C0 / (4 * ln) if "quarter" in name else C0 / (2 * ln)
        p("  %-26s %7.1f mm  %8.1f MHz" % (name, ln * 1e3, f / 1e6))
    p("")
    p("Buck switch node at each corner (best/typ/worst):")
    for i, v in enumerate(sets):
        d, tr, l_hot, fr, ring_v, z0 = buck_parts(v)
        c1, c2 = corner_freqs(d, v["fsw"], tr)
        p("  %-5s VIN %.1f V D %.3f fSW %.0f kHz edge %.1f ns; corners %.2f MHz and %.0f MHz; L_hot %.2f nH, "
          "C_sw %.0f pF, ring %.0f MHz %.2f V, Z0 %.1f ohm"
          % (CORNERS[i], v["vin"], d, v["fsw"] / 1e3, tr * 1e9, c1 / 1e6, c2 / 1e6, l_hot * 1e9, v["coss"] * 1e12,
             fr / 1e6, ring_v, z0))
    c_par = 1.0 / ((2 * math.pi * L201_SRF) ** 2 * L201)
    p("  L201 parallel capacitance from SRF 10 MHz (SRP1038A-100M p1): %.1f pF; above 10 MHz the SW edge passes "
      "through it" % (c_par * 1e12))
    p("  data line /LED_DIN edge behind R702: 10-90 %% %.1f ns at typ" % (2.2 * R702 * (typ["c_track"] * typ["din_len"]
      + typ["c_din"]) * 1e9))
    p("")

    res = sweep(sets, g)
    p("Radiated, 30 MHz to 1 GHz: lowest margin per source and path (dB under the CISPR 32 Class B line; "
      "negative is over). 3 m best/typ/worst, then 10 m worst:")
    p("  %-34s %-42s %10s %20s %8s" % ("source", "path", "at", "3 m b/t/w", "10 m w"))
    summary = []
    for key, src, path in SOURCES:
        rows = res[key]
        f, m3, m10 = min(rows, key=lambda t: (t[1][2], t[0]))
        summary.append((m3[2], f, key, src, path, m3, m10))
        p("  %-34s %-42s %10s %6.1f/%5.1f/%6.1f %8.1f" % (src, path, fmt_mhz(f), m3[0], m3[1], m3[2], m10[2]))
    lt = min((min(r[1][1] for r in res[k]), k) for k, _, _ in SOURCES)
    p("  lowest typical margin anywhere: %.1f dB (%s); worst corner: every assumed input at its bad end at once"
      % (lt[0], dict((k, s + ", " + pa) for k, s, pa in SOURCES)[lt[1]]))
    p("")
    p("Margin at the lead's resonances and band points (worst corner, 3 m, lowest over all sources):")
    for f in (30e6, C0 / (4 * typ["lead_len"]), C0 / (2 * ant_len(typ, g)), 100e6, 150e6, 230e6, 300e6, 500e6,
              C0 / (2 * g["board_len"][0]), 1000e6):
        f = round(f)
        best = min(((limit_at(RAD_LIMIT_3M, f) - db_uv(field(k, sets[2], g, f, 3.0)), k) for k, _, _ in SOURCES))
        p("  %10s  %6.1f dB  (%s)" % (fmt_mhz(f), best[0], dict((k, s + ", " + pa) for k, s, pa in SOURCES)[best[1]]))
    p("")
    summary.sort(key=lambda t: (t[0], t[1]))
    p("Worst five (worst-corner margin at 3 m), with the inputs that move each most at the typical set (dB per doubling):")
    for rank, (_, f, key, src, path, m3, m10) in enumerate(summary[:5], 1):
        sens = sensitivity(key, typ, g, f)
        p("  %d  %10s  %-34s %-40s 3 m %6.1f/%5.1f/%6.1f dB, 10 m worst %6.1f dB"
          % (rank, fmt_mhz(f), src, path, m3[0], m3[1], m3[2], m10[2]))
        p("     moves most: %s" % "; ".join("%s %+.1f" % (n, d) for n, d in sens))
    p("")
    p("Conducted at J101 into a 50 ohm LISN, buck input current, typ fSW harmonics 0.5 to 30 MHz (dBuV, peak with "
      "the FSS credit at 9 kHz RBW), against the AC-port Class B lines as a yardstick (47 CFR 15.107(a)):")
    p("  link: the fitted 0 ohm link in FB101; bead: the 120 ohm bead option; LC: an option of %.1f uH in FB101 with "
      "%.0f uF (ESR %.1f ohm) in C101 on its converter side; no part chosen for either option. The last two columns "
      "are the ripple current in the lead at typ when its far end is the plug pack (z_pack plus the lead inductance, z_lead), in dBuA: what an AM "
      "radio near the lead hears" % (FILT_L * 1e6, C101_C * 1e6, C101_ESR))
    p("  %7s %6s %6s %6s %5s %5s %6s %6s %6s %6s %7s %7s" % ("MHz", "best", "typ", "worst", "QP", "AV", "AVm t",
                                                             "AVm w", "bead w", "LC w", "lead t", "lead LC"))
    worst_con = None
    for n in (1, 2, 3, 4, 6, 10, 20, 40, 60):
        f = n * INPUTS["fsw"][1]
        vals = [db_uv(v_j101(v, f)) - fss_db(v, f, RBW_CON) for v in sets]
        bead = db_uv(v_j101(sets[2], f, "bead")) - fss_db(sets[2], f, RBW_CON)
        lc = db_uv(v_j101(sets[2], f, "lc")) - fss_db(sets[2], f, RBW_CON)
        il = db_uv(input_path(typ, f, "link", z_lead(typ, f))[1]) - fss_db(typ, f, RBW_CON)
        il_lc = db_uv(input_path(typ, f, "lc", z_lead(typ, f))[1]) - fss_db(typ, f, RBW_CON)
        qp, av = con_limit_at(f, 0), con_limit_at(f, 1)
        p("  %7.2f %6.1f %6.1f %6.1f %5.1f %5.1f %6.1f %6.1f %6.1f %6.1f %7.1f %7.1f"
          % (f / 1e6, vals[0], vals[1], vals[2], qp, av, av - vals[1], av - vals[2], bead, lc, il, il_lc))
        if worst_con is None or av - vals[2] < worst_con[0]:
            worst_con = (av - vals[2], f, vals[2] - bead, vals[2] - lc, av - vals[1], il - il_lc)
    p("  lowest worst-corner AV margin %.1f dB at %.2f MHz (typ %.1f dB); into the 50 ohm LISN the bead option gains "
      "%.1f dB there and the LC option %.1f dB (a series part does little against 50 ohm, and C101 sits on the "
      "converter side); into the plug pack the LC option cuts the lead's ripple current by %.1f dB"
      % (worst_con[0], worst_con[1] / 1e6, worst_con[4], worst_con[2], worst_con[3], worst_con[5]))
    p("")
    p("Constraint candidates (figures from this run, worst corner, for 6 dB margin at 3 m):")
    hot = [s for s in summary if s[2] == "hot_dm"][0]
    out_ = [s for s in summary if s[2] == "out_dm"][0]
    sw = [s for s in summary if s[2] == "sw_cm"][0]
    a_hot = sets[2]["hot_area"] * 10 ** ((hot[0] - 6) / 20)
    a_out = sets[2]["out_area"] * 10 ** ((out_[0] - 6) / 20)
    a_sw = sets[2]["sw_area"] * 10 ** ((sw[0] - 6) / 10)
    p("  CC-1 buck hot loop (C_in pads, U201 VIN, U201 GND) area: margin scales 20 log A; 6 dB at %.0f mm2 "
      "(worst corner now %.0f mm2, margin %.1f dB)" % (a_hot * 1e6, sets[2]["hot_area"] * 1e6, hot[0]))
    p("  CC-2 buck output loop (U201 SW, L201, C_out, GND) area: 6 dB at %.0f mm2 (worst corner %.0f mm2, margin %.1f dB)"
      % (a_out * 1e6, sets[2]["out_area"] * 1e6, out_[0]))
    p("  CC-3 SW copper area: margin scales 10 log A; 6 dB at %.1f mm2 (worst corner %.0f mm2, margin %.1f dB, typ "
      "%.1f dB)%s" % (a_sw * 1e6, sets[2]["sw_area"] * 1e6, sw[0], sw[5][1],
                      "; area alone cannot reach it: the lead's common-mode current decides" if a_sw < 20e-6 else ""))
    gnd = [s for s in summary if s[2] == "gnd_cm"][0]
    rip = [s for s in summary if s[2] == "ripple_cm"][0]
    l6 = sets[2]["l_gnd"] * 10 ** ((gnd[0] - 6) / 20)
    p("  CC-4 lead entry: ground-bounce path margin %.1f dB worst, %.1f dB typ, at %s with l_gnd %.2f nH; 6 dB at "
      "%.3f nH of ground shared by the hot loop and the lead's return; input-ripple path margin %.1f dB worst"
      % (gnd[0], gnd[5][1], fmt_mhz(gnd[1]), sets[2]["l_gnd"] * 1e9, l6 * 1e9, rip[0]))
    ferr = 10.0
    p("  CC-4 a clip-on common-mode ferrite on the lead at J101 (no board change) gains about %.0f dB on every lead "
      "path at 30 to 300 MHz (own figure, from memory: a few hundred ohm against the lead's 73 to 300 ohm)" % ferr)
    hops = [s for s in summary if s[2] == "hops_dm"][0]
    p("  CC-5 data hops: longest hop %.1f mm at typ, loop %.0f mm2 over the other plane (h %.2f mm); hop margin %.1f dB "
      "worst; each hop over an unbroken plane on the other layer" % (max(hl) * 1e3, max(hl) * H_PLANE * 1e6,
                                                                   H_PLANE * 1e3, hops[0]))
    p("")
    cal = calibrated(g)
    p("Calibrated from the measured lead current (CAL['lead_cm_dbua']): %s" % ("none measured yet" if not cal else ""))
    for mhz, dbua, e3, lim, m in cal:
        p("  %8.2f MHz  %6.1f dBuA -> %6.1f dBuV/m at 3 m, limit %s, margin %s"
          % (mhz, dbua, e3, "-" if lim is None else "%.1f" % lim, "-" if m is None else "%.1f dB" % m))
    p("")
    p("AM band (526.5 to 1606.5 kHz): buck lines at %s kHz (FSS +/-6 %%); data line at 800 and 1600 kHz; LED PWM "
      "lines every 1 kHz (a buzz)" % ", ".join("%d" % (n * INPUTS["fsw"][1] / 1e3) for n in (1, 2, 3)))
    p("Left out: " + "; ".join(LEFT_OUT))
    p("Inputs (best/typ/worst, source):")
    for k, t in INPUTS.items():
        p("  %-14s %s | %s" % (k, "/".join("%.4g" % x for x in t[:3]), t[3]))
    p("(exit 0: a yardstick, not a check)")
    return 0, summary, worst_con


if __name__ == "__main__":
    sys.exit(main()[0])
