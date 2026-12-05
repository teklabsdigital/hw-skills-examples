#!/usr/bin/env python3
"""Input filter and hot-plug simulation of the 12 V input and the AP64200 5 V buck (brief BR-03-13).

Written here for BR-03-13. It drives the ngspice library that ships with KiCad through the project's
copy of hwskills/spice.py (imported, not changed): spice.Engine, measure, judge, read_scenarios,
setup_lines, fmt. Python 3 standard library only. Nothing is installed or fetched.

Why not `spice.py netlist` and `spice.py run`: those write only under sim/ and read models only from
sim/models/ and design/sim-models.csv, which this brief may not write. This script does the same steps
into design/calcs/sim_buck/ and keeps the same rules: the circuit file is generated from the exported
netlist (never typed), scenarios and limits are data (scenarios.csv), stand-in models are named as
stand-ins with what they leave out, and a second run is compared with the first.

The maker's AP64200 model (AP64x0x_HIER.7z on the Diodes SPICE-models page) could not be fetched (HTTP
403). U201 is therefore a STAND-IN: an averaged, constant-power input load with the datasheet's POR,
UVLO, EN thresholds and 2 ms soft-start, and optionally a 500 kHz pulsed switch current. It has no
control loop: loop gain, phase margin, the 5 V rail's response to load steps and the output ripple are
NOT simulated by it (the 5 V node it shows is an assumed ideal ramp).

    python3 design/calcs/sim_buck/sim_input.py netlist        write input.cir from hardware/blinky.net
    python3 design/calcs/sim_buck/sim_input.py model-check    run model_points.csv (stand-ins alone)
    python3 design/calcs/sim_buck/sim_input.py model-check --plant NAME   the same with one planted fault
    python3 design/calcs/sim_buck/sim_input.py selftest       every planted fault must fail its row
    python3 design/calcs/sim_buck/sim_input.py run [--again]  run scenarios.csv into results/
    python3 design/calcs/sim_buck/sim_input.py cout           Eq. 17, 18, 10 with COUT under DC bias (a calculation)
    python3 design/calcs/sim_buck/sim_input.py plot           SVG plots of saved waveforms into plots/
    python3 design/calcs/sim_buck/sim_input.py option [--again]  run scenarios_option.csv (the LC option of
                                                              DC-210, not fitted) into results_option/ (BR-04-13)
    python3 design/calcs/sim_buck/sim_input.py filter [--plant NAME]  the input path's output impedance, its
                                                              resonance and Q, and the lead's ripple current with
                                                              and without the option, into filter.txt (BR-04-13)

The option (BR-04-13): the scenario rows of scenarios_option.csv take the 0 ohm link out (rfb101 = 1 MOhm, left
in parallel) and add the option inductor in the setup lines (LOPT and ROPT_DCR between vin_lead and vin_jack),
so the circuit generated from the netlist is unchanged; C101 takes the option's values by its scenario parameters.

Exit code: 0 all pass, 1 a check or a limit failed, 2 the command could not run.
"""
import argparse
import csv
import hashlib
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "hwskills"))
import hwcommon  # noqa: E402  (project copy, read only)
import spice     # noqa: E402  (project copy, read only)

NETLIST = os.path.join(ROOT, "hardware", "blinky.net")
CIRCUIT = os.path.join(HERE, "input.cir")
SCENARIOS = os.path.join(HERE, "scenarios.csv")
POINTS = os.path.join(HERE, "model_points.csv")
RESULTS = os.path.join(HERE, "results")

# The module: the 12 V input path and the buck's input side. Designators are checked against the
# netlist; a part not in it stops the build.
PARTS = ["J101", "FB101", "F101", "D101", "D102", "C101", "C201", "C202", "C210", "C211", "C212", "C213", "R205",
         "TH201", "C209", "SW601", "U201"]
# The input capacitors: the fitted capacitors on +VIN whose MPN has a saved DC-bias table (four since DC-166,
# BR-03-14; six since DC-169, BR-03-15); each takes the scenario's cin_scale.
CIN = ["C201", "C202", "C210", "C211", "C212", "C213"]
# +5V capacitance seen by the stand-in's soft-start charging current: every capacitor on +5V.
GROUND = "GND"

DCBIAS = {  # MPN -> saved maker DC-bias table (Samsung, 25 C)
    "CL31B106KBHNNNE": os.path.join(ROOT, "datasheets", "CL31B106KBHNNNE_dc-bias.txt"),
    "CL21A226MAQNNNE": os.path.join(ROOT, "datasheets", "CL21A226MAQNNNE_dc-bias.txt"),
}

# ------------------------------------------------------------------ stand-in models (data, cited)
# Each figure cites its datasheet place. "graph" = read by eye from a typical-characteristic graph.
STANDINS = {
    "SS34": [
        "* STAND-IN SS34 (D101), from datasheets/SS34.pdf Rev 2024A5:",
        "*   forward fit to Fig.3 p2 SS32~SS35 typical (read from graph): 0.1 A at 0.34 V, 1 A at 0.44 V,",
        "*   10 A at 0.78 V; VF max 0.55 V at 3 A (p1 table); CJ 250 pF typical (p1 table, Note 1);",
        "*   BV 40 V = the SS34 rated reverse voltage (p1 table). Leaves out: reverse leakage vs temperature",
        "*   (Fig.2), reverse recovery (Schottky, none published), temperature, CJ against voltage (Fig.4).",
        ".model SS34_SI D(IS=1.65e-5 N=1.51 RS=0.024 CJO=250p VJ=0.5 M=0.4 BV=40 IBV=0.5m)",
    ],
    "SMAJ24A": [
        "* STAND-IN SMAJ24A (D102), from datasheets/SMAJ28A.pdf p2 table row SMAJ24A:",
        "*   VR 24.0 V, VBR 26.70 min 29.50 max at IT 1 mA, VC 38.9 V at IPP 10.3 A. The knee is put at",
        "*   VBR max (BV 29.45 gives 29.50 V at IT 1 mA with the series RS) and RS sets VC at IPP: the highest clamp, the cautious reading for the VIN peak.",
        "*   Leaves out: junction capacitance (Fig.5, hundreds of pF against 9 uF or more here), temperature,",
        "*   pulse energy and power derating (Fig.2), VBR min (a lower clamp).",
        ".model SMAJ24A_SI D(IS=1e-12 N=1 RS=0.89 BV=29.45 IBV=1m)",
    ],
    "MSK12C02": [
        "* STAND-IN MSK12C02 (SW601) as a controlled switch, from datasheets/MSK12C02.pdf p5:",
        "*   contact resistance <= 200 mOhm, insulation resistance >= 10 MOhm. Control node high = the",
        "*   contact closed (EN held to ground, the buck off). Leaves out: contact bounce.",
        ".model MSK12C02_SI SW(VT=0.5 VH=0.1 RON=0.2 ROFF=10meg)",
    ],
    "PLUG": [
        "* STAND-IN for the act of plugging the adaptor in (not a part): a switch between the cable and",
        "*   J101. Control node high = plugged in. Contact resistance is in the scenario's cable figure.",
        "*   Leaves out: contact bounce on insertion.",
        ".model PLUG_SI SW(VT=0.5 VH=0.1 RON=1m ROFF=1g)",
    ],
    "AP64200SP-13": [
        "* STAND-IN AP64200SP-13 (U201): NOT the maker's model (that could not be fetched, HTTP 403).",
        "*   Pins: vin en gnd io vo. io: the 5 V load current set by the scenario as a voltage (1 V = 1 A at",
        "*   the full output voltage; during the soft-start ramp the load scales with the output voltage).",
        "*   vo: the ASSUMED 5 V rail, an ideal ramp, not a regulated output.",
        "*   Figures, datasheets/AP64200SP-13.pdf DS43573 Rev. 2-2: POR rising 3.5 V typ (p6, DS-022);",
        "*   UVLO falling 3.1 V (p6, DS-023); EN rising 1.18 V typ, falling 1.09 V typ (p6); EN input current",
        "*   1.5 uA below and 5.5 uA above the threshold (p6, at VEN 1 V and 1.5 V); soft-start 2 ms (p6,",
        "*   DS-024); fSW 500 kHz at RT 200 kOhm (p6); IQ 25 uA (p6); efficiency eta from Fig.4 p7 (read",
        "*   from graph) set per scenario; vset 4.984 V from design/calcs/buck_fb.py (nominal).",
        "*   Input current: averaged, P_out / (eta * VIN) + IQ (sw=0), or pulsed at fSW with the ideal duty",
        "*   VOUT / (eta * VIN) and the same average (sw=1, no inductor ripple in the pulse).",
        "*   Leaves out: the control loop and compensation (no loop gain, phase margin or load-step response",
        "*   of the 5 V rail), the converter's real input impedance against frequency (the constant-power",
        "*   load is the cautious low-frequency limit), PFM at light load, current limit, inductor ripple,",
        "*   output ripple, thermal shutdown, pre-biased start-up and the output's discharge when disabled",
        "*   (vo goes to 0 V at once), FSS jitter, EN clamp.",
        ".subckt AP64200_SI vin en gnd io vo params: vset=4.984 tss=2m eta=0.94 cout=59u fsw=500k sw=0 iq=25u",
        "B_ok okd gnd V=((v(vin,gnd) > 3.5) || ((v(ok,gnd) > 0.5) && (v(vin,gnd) > 3.1))) ? 1 : 0",
        "R_ok okd ok 1k",
        "C_ok ok gnd 1n",
        "B_enok enokd gnd V=((v(en,gnd) > 1.18) || ((v(enok,gnd) > 0.5) && (v(en,gnd) > 1.09))) ? 1 : 0",
        "R_enok enokd enok 1k",
        "C_enok enok gnd 1n",
        "B_ien en gnd I=(v(enok,gnd) > 0.5) ? 5.5u : (v(en,gnd) > 0 ? 1.5u * min(v(en,gnd), 1) : 0)",
        "B_run run gnd V=((v(ok,gnd) > 0.5) && (v(enok,gnd) > 0.5)) ? 1 : 0",
        "B_ss gnd ss I=(v(run,gnd) > 0.5) ? ((v(ss,gnd) < 1) ? 1n / tss : 0) : -v(ss,gnd) / 1k",
        "C_ss ss gnd 1n",
        "R_ssleak ss gnd 1g",
        "B_vo vo gnd V=vset * min(max(v(ss,gnd), 0), 1)",
        "B_pout pout gnd V=v(vo,gnd) * (v(io,gnd) * v(vo,gnd) / vset + cout * ddt(v(vo,gnd)))",
        "R_pout pout gnd 1meg",
        "B_duty duty gnd V=min(max(v(vo,gnd) / (eta * max(v(vin,gnd), 1)), 0.02), 0.98)",
        "R_duty duty gnd 1meg",
        "B_saw saw gnd V=time * fsw - floor(time * fsw)",
        "R_saw saw gnd 1meg",
        "B_on on gnd V=0.25 * (1 + tanh((v(duty,gnd) - v(saw,gnd)) * 400)) * (1 + tanh(v(saw,gnd) * 400))",
        "R_on on gnd 1meg",
        "B_in vin gnd I=iq * v(ok,gnd) + max(v(pout,gnd), 0) / (eta * max(v(vin,gnd), 1))"
        " * (sw > 0.5 ? v(on,gnd) / v(duty,gnd) : 1)",
        "R_io io gnd 1meg",
        ".ends AP64200_SI",
    ],
}


def dcbias_table(mpn):
    """[(V, deltaC percent)] from the saved maker table, sorted by V."""
    rows = []
    with open(DCBIAS[mpn], encoding="utf-8") as fh:
        for line in fh:
            p = line.strip().split(",")
            if len(p) == 2:
                try:
                    rows.append((float(p[0]), float(p[1])))
                except ValueError:
                    pass
    rows.sort()
    if not rows or rows[0][0] != 0.0:
        raise SystemExit("DC-bias table for %s not read" % mpn)
    return rows


def dcbias_scale(mpn, v):
    t = dcbias_table(mpn)
    xs, ys = [a for a, _ in t], [b for _, b in t]
    return 1.0 + spice.interp(xs, ys, v) / 100.0


def charge_pwl(mpn, c0, vmax=50.0):
    """pwl points of Q(V) = c0 * integral of (1 + dC/100) dV, odd in V, from the maker table."""
    t = [p for p in dcbias_table(mpn) if p[0] <= vmax]
    pts, q = [(0.0, 0.0)], 0.0
    for k in range(1, len(t)):
        (v0, d0), (v1, d1) = t[k - 1], t[k]
        q += c0 * (v1 - v0) * (1 + (d0 + d1) / 200.0)
        pts.append((v1, q))
    full = [(-v, -qq) for v, qq in reversed(pts[1:])] + pts
    return ", ".join("%s, %s" % (spice.fmt(v), spice.fmt(qq)) for v, qq in full)


def node(net):
    if net == GROUND:
        return "0"
    return net.lstrip("/").lower().replace("+", "p").replace("{slash}", "_").replace("-", "_").replace(
        "(", "_").replace(")", "_")


# ------------------------------------------------------------------ circuit from the netlist

def build():
    comps, nets = hwcommon.read_netlist(NETLIST)
    missing = [r for r in PARTS if r not in comps]
    if missing:
        raise SystemExit("not in %s: %s" % (os.path.relpath(NETLIST, ROOT), ", ".join(missing)))
    pin_net = {}
    for net, nodes in nets.items():
        for ref, pin, _fn, _ty in nodes:
            pin_net[(ref, pin)] = net

    def n(ref, pin):
        if (ref, pin) not in pin_net:
            raise SystemExit("%s pin %s has no net in the netlist" % (ref, pin))
        return node(pin_net[(ref, pin)])

    def mpn(ref):
        return comps[ref].get("fields", {}).get("MPN", "") or ""

    def dnp(ref):
        return "dnp" in comps[ref].get("properties", {})

    def value(ref):
        return spice.part_value(comps[ref]["value"])

    # +5V capacitance for the soft-start charging current (nominal and at the 5 V DC bias)
    c5_nom, c5_eff, c5_parts = 0.0, 0.0, []
    for ref, pin, _fn, _ty in nets.get("+5V", []):
        if ref.startswith("C") and not dnp(ref):
            c = value(ref)
            s = dcbias_scale(mpn(ref), 4.984) if mpn(ref) in DCBIAS else 1.0
            c5_nom += c
            c5_eff += c * s
            c5_parts.append(ref)

    out = ["* input.cir: 12 V input path and AP64200 input side, GENERATED by design/calcs/sim_buck/sim_input.py",
           "* from %s (sha256 %s). Do not edit by hand: run the netlist command again."
           % (os.path.relpath(NETLIST, ROOT), spice.sha256_text_file(NETLIST)),
           "* parts: " + ";".join(PARTS),
           "* left out, not fitted: R206 (EN low leg, DNP; TH201 is the low leg, DC-138); C207, C208 (buck",
           "*   output side). Not in this module: L201, C203 to C206, R201 to R204 (the converter's output side,",
           "*   replaced by the U201 stand-in). C101 is not fitted on the drawing: drawn here as a position",
           "*   whose value is a scenario parameter (default: absent), for the brief's with-and-without check.",
           "* +5V capacitors (%d parts, %s to %s): nominal %s F, at 4.984 V DC bias %s F (maker DC-bias"
           " tables where saved, else nominal)" % (len(c5_parts), c5_parts[0], c5_parts[-1], spice.fmt(c5_nom),
                                                    spice.fmt(c5_eff)),
           "*",
           "* scenario parameters (a scenario's .param lines replace these defaults; the last one wins):",
           ".param rf101=0.110 rfb101=1m cin_scale=1 cin_nl=0 c101=1e-15 c101_esr=1e6 eta=0.94"
           " cout_u201=%s fsw=500k sw=0 rth201=%s" % (spice.fmt(c5_nom), spice.fmt(value("TH201"))),
           ""]
    for key in ("SS34", "SMAJ24A", "MSK12C02", "PLUG", "AP64200SP-13"):
        out += STANDINS[key] + [""]

    # J101: the jack's centre pin is pin 4 on this symbol (net /VIN_LEAD since BR-03-14); pins 2 and 3 the return.
    for p in ("2", "3"):
        if n("J101", p) != "0":
            raise SystemExit("J101 pin %s is not on GND" % p)
    out.append("* J101 %s (%s): connector, holds nothing; the cable arrives at node %s"
               % (mpn("J101"), comps["J101"]["value"], n("J101", "4")))
    out.append("* F101 %s: polyfuse as its resistance, R min 0.110 / R1max 0.400 Ohm (datasheets/1812L075-33DR.pdf"
               " p2, 1812L075/33 row); trip left out (hold 0.75 A, above the load)" % mpn("F101"))
    out.append("* FB101 %s (%s): the input filter position (DC-166), fitted as a 0 ohm link: a resistor of parameter"
               " rfb101, default 1 mOhm (the jumper is under 50 mOhm, UNI-ROYAL data sheet V.3 p5; the low end is"
               " the cautious one for the hot-plug peak). A bead in its place is not modelled (BR-03-13-F7)"
               % (mpn("FB101"), comps["FB101"]["value"]))
    out.append("RFB101 %s %s {rfb101}" % (n("FB101", "1"), n("FB101", "2")))
    out.append("RF101 %s %s {rf101}" % (n("F101", "1"), n("F101", "2")))
    out.append("* D101 %s: pin 2 anode, pin 1 cathode (netlist pin functions A_2, K_1)" % mpn("D101"))
    out.append("DD101 %s %s SS34_SI" % (n("D101", "2"), n("D101", "1")))
    out.append("* D102 %s: unidirectional TVS, pin 1 cathode on +VIN, pin 2 anode on GND" % mpn("D102"))
    out.append("DD102 %s %s SMAJ24A_SI" % (n("D102", "2"), n("D102", "1")))
    for ref in CIN:
        if dnp(ref) or mpn(ref) not in DCBIAS or n(ref, "1") != node("+VIN"):
            raise SystemExit("%s is not a fitted input capacitor on +VIN with a saved DC-bias table" % ref)
        a, b = n(ref, "1"), n(ref, "2")
        c0 = value(ref)
        out.append("* %s %s %s: linear part cin_scale x nominal, plus cin_nl x the maker's DC-bias curve as a"
                   " charge Q(V)" % (ref, mpn(ref), comps[ref]["value"]))
        out.append("C%s %s %s {max(cin_scale * %s, 1e-15)}" % (ref, a, b, spice.fmt(c0)))
        out.append("B%s %s %s I=cin_nl * ddt(pwl(v(%s,%s), %s))" % (ref, a, b, a, b, charge_pwl(mpn(ref), c0)))
    a, b = n("C101", "1"), n("C101", "2")
    out.append("* C101 not fitted on the drawing (%s); scenario parameters c101 and c101_esr" % comps["C101"]["value"])
    out.append("CC101 %s c101_mid {c101}" % a)
    out.append("RC101_ESR c101_mid %s {c101_esr}" % b)
    out.append("RR205 %s %s %s" % (n("R205", "1"), n("R205", "2"), spice.fmt(value("R205"))))
    out.append("* TH201 %s: NTC as a resistor of parameter rth201 (default R25 from its value)" % mpn("TH201"))
    out.append("RTH201 %s %s {rth201}" % (n("TH201", "1"), n("TH201", "2")))
    out.append("CC209 %s %s %s" % (n("C209", "1"), n("C209", "2"), spice.fmt(value("C209"))))
    out.append("* SW601 %s: pin 2 to pins 3 and 4 (GND) when off; control node sw601_ctl (1 = off)" % mpn("SW601"))
    out.append("SSW601 %s %s sw601_ctl 0 MSK12C02_SI" % (n("SW601", "2"), n("SW601", "3")))
    out.append("RSW601_CTL sw601_ctl 0 1meg")
    out.append("* U201 %s: pin 2 VIN, pin 3 EN, pins 7 and 9 GND; io and vo are the stand-in's scenario nodes"
               % mpn("U201"))
    for p in ("7", "9"):
        if n("U201", p) != "0":
            raise SystemExit("U201 pin %s is not on GND" % p)
    out.append("XU201 %s %s 0 u201_io u201_vo AP64200_SI eta={eta} cout={cout_u201} fsw={fsw} sw={sw}"
               % (n("U201", "2"), n("U201", "3")))
    out.append("RU201_IO u201_io 0 1meg")
    out.append(".end")
    return out


def write(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


def cmd_netlist(_a):
    lines = build()
    write(CIRCUIT, lines)
    print("wrote %s (%d lines) from %s" % (os.path.relpath(CIRCUIT, ROOT), len(lines), os.path.relpath(NETLIST, ROOT)))
    for x in lines[:12]:
        if x.startswith("* +5V") or x.startswith("* parts") or x.startswith("* from"):
            print(x)
    return 0


# ------------------------------------------------------------------ running rows

MAX_POINTS = 5000
KEEP = ("time", "pvin", "vin_lead", "vin_jack", "vin_fused", "buck_en", "u201_vo", "u201_io", "vmeas#branch", "x")


def run_file(path, base, label, out_dir, again, keep_all=False):
    rows = spice.read_scenarios(path, label)
    eng = spice.Engine()
    spice.print_engine(eng)
    cache, done = {}, []
    for r in rows:
        key = r["setup"]
        if key not in cache:
            deck = list(base) + spice.setup_lines(r, label, ROOT) + [".end"]
            try:
                eng.load(deck)
                eng.run()
                vecs = eng.vectors()
                cache[key] = (vecs, "")
            except spice.SpiceError as e:
                cache[key] = (None, str(e))
        vecs, msg = cache[key]
        value, result = None, "error"
        if vecs is not None:
            try:
                value = spice.measure(vecs, r["measure"])
                result = spice.judge(value, r["limit_low"], r["limit_high"], r["source"])
                msg = ""
            except ValueError as e:
                msg = str(e)
        done.append((r, value, result, msg, vecs))
    files = {}
    files["results.csv"] = "\n".join(spice.result_table(done)) + "\n"
    seen = {}
    for r, _v, _res, _m, vecs in done:
        if vecs is None:
            continue
        h = hashlib.sha256(r["setup"].encode()).hexdigest()[:10]
        if h in seen:
            continue
        seen[h] = r["id"]
        names = sorted(vecs, key=lambda k: (k != "time", k)) if keep_all else [k for k in KEEP if k in vecs]
        lines = [",".join(names)]
        npts = len(vecs["time"]) if "time" in vecs else len(vecs[names[0]])
        step = max(1, -(-npts // MAX_POINTS))          # saved waveforms are thinned to MAX_POINTS rows;
        idx = list(range(0, npts, step))                 # measures use every point of the run
        if idx[-1] != npts - 1:
            idx.append(npts - 1)
        for k in idx:
            lines.append(",".join("%.7g" % vecs[x][k] for x in names))
        files["wave_%s_%s.csv" % (spice.safe_name(r["id"]), h)] = "\n".join(lines) + "\n"
    bad = spice.print_rows(done)
    if again:
        diff = []
        for name, text in sorted(files.items()):
            p = os.path.join(out_dir, name)
            if not os.path.isfile(p):
                diff.append("missing on disk: " + name)
            elif open(p, encoding="utf-8").read() != text:
                diff.append("differs: " + name)
        print("second run against the files on disk: %d files compared, %s"
              % (len(files), "identical" if not diff else "; ".join(diff)))
        return 1 if (diff or bad) else 0
    os.makedirs(out_dir, exist_ok=True)
    for name, text in files.items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    print("wrote %d files to %s" % (len(files), os.path.relpath(out_dir, ROOT)))
    return 1 if bad else 0


def standin_deck(plant=None):
    """The stand-in model text for the model check, with one planted fault when asked."""
    text = []
    for key in ("SS34", "SMAJ24A", "MSK12C02", "PLUG", "AP64200SP-13"):
        text += STANDINS[key]
    joined = "\n".join(text)
    plants = {
        "ss34_vf": ("IS=1.65e-5", "IS=1.65e-3"),           # forward voltage far too low
        "tvs_bv": ("BV=29.45", "BV=25"),                     # breakdown below VBR min
        "tvs_clamp": ("RS=0.89", "RS=2.5"),                 # clamp above VC
        "tss": ("tss=2m", "tss=4m"),                        # soft-start twice as long
        "por": ("> 3.5)", "> 5.0)"),                        # POR at the wrong level
        "eta": ("eta * max(v(vin,gnd), 1)) * (sw", "eta * eta * max(v(vin,gnd), 1)) * (sw"),
    }
    if plant and plant != "cap":
        a, b = plants[plant]
        if a not in joined:
            raise SystemExit("plant %s: text not found" % plant)
        joined = joined.replace(a, b, 1)
    return joined.split("\n"), sorted(list(plants) + ["cap"])


def points_base(plant=None):
    lines, _ = standin_deck(None if plant == "cap" else plant)
    c0 = 12e-6 if plant == "cap" else 10e-6     # planted: the wrong nominal value
    return (["* model check: stand-ins alone (design/calcs/sim_buck/sim_input.py)"] + lines +
            ["* CL31B106KBHNNNE as a charge Q(V) from the maker's DC-bias table (datasheets/CL31B106KBHNNNE_dc-bias.txt)",
             "BCNL c 0 I=ddt(pwl(v(c), %s))" % charge_pwl("CL31B106KBHNNNE", c0),
             "RCNL c 0 1e9"])


def cmd_model_check(a):
    out_dir = (os.path.join(HERE, "model_check") if not a.plant
               else os.path.join(ROOT, ".hwtmp", "BR-03-13", "plant_" + a.plant))
    return run_file(POINTS, points_base(a.plant), os.path.relpath(POINTS, ROOT), out_dir, a.again, keep_all=True)


def cmd_selftest(_a):
    """Each planted fault must make at least one row of the model check fail."""
    _, names = standin_deck()
    rc, py = 0, sys.executable
    import subprocess
    for name in names:
        p = subprocess.run([py, os.path.abspath(__file__), "model-check", "--plant", name], capture_output=True,
                           text=True)
        fails = [x for x in p.stdout.splitlines() if x.startswith("fail") or x.startswith("error")]
        ok = p.returncode == 1 and fails
        print("plant %-10s %s  (%s)" % (name, "caught" if ok else "NOT CAUGHT",
                                        "; ".join(f.split(":")[0].strip() for f in fails) or "no failing row"))
        rc |= 0 if ok else 1
    print("selftest: %s" % ("pass" if rc == 0 else "FAIL"))
    return rc


def cmd_run(a):
    if not os.path.isfile(CIRCUIT):
        raise SystemExit("input.cir not there: run the netlist command first")
    fresh = build()
    on_disk = open(CIRCUIT, encoding="utf-8").read().rstrip("\n").split("\n")
    if fresh != on_disk:
        print("input.cir differs from a fresh build from the netlist: stale or edited; run netlist again")
        return 2
    base = spice.base_lines(on_disk)
    return run_file(SCENARIOS, base, os.path.relpath(SCENARIOS, ROOT), RESULTS, a.again)


def cmd_cout(_a):
    """A calculation, not a simulation: Eq. 17, Eq. 18 and Eq. 10 of the AP64200 datasheet (as
    design/calcs/buck_parts.py uses them, constants imported from it) with the output capacitance under
    the 5 V DC bias from the maker's tables, against the nominal figure buck_parts.py uses."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("buck_parts", os.path.join(ROOT, "design", "calcs", "buck_parts.py"))
    bp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bp)
    comps, nets = hwcommon.read_netlist(NETLIST)
    k22 = dcbias_scale("CL21A226MAQNNNE", bp.VOUT)
    k10 = dcbias_scale("CL31B106KBHNNNE", bp.VOUT)
    near = 2 * 22e-6 * k22                      # C203, C204 beside the converter
    rail = 0.0
    for ref, _p, _f, _t in nets.get("+5V", []):
        if ref.startswith("C") and "dnp" not in comps[ref].get("properties", {}):
            mpn = comps[ref]["fields"].get("MPN", "")
            rail += spice.part_value(comps[ref]["value"]) * (dcbias_scale(mpn, bp.VOUT) if mpn in DCBIAS else 1.0)
    full = 0.977
    out = ["COUT under DC bias at VOUT %.2f V (calculation, not simulation)" % bp.VOUT,
           "  CL21A226MAQNNNE x%.3f, CL31B106KBHNNNE x%.3f (datasheets/*_dc-bias.txt, 25 C)" % (k22, k10),
           "  C203 + C204 effective: %.1f uF (nominal %.0f uF); every +5V capacitor effective: %.1f uF"
           % (near * 1e6, bp.C_OUT_NOM * 1e6, rail * 1e6)]
    for label, c in (("nominal 44 uF", bp.C_OUT_NOM), ("C203+C204 derated", near), ("whole rail derated", rail)):
        fc = bp.R5 / (bp.GAIN_K * bp.VOUT * c)
        c5_2 = bp.VOUT * c / (2.0 * bp.R5)
        c5_f = bp.VOUT * c / (full * bp.R5)
        rip = max(bp.ripple(v, bp.L[0], bp.F_SW[0]) for v in bp.VIN) * (bp.ESR_OUT + 1 / (8 * bp.F_SW[0] * c))
        out.append("  %-20s Eq.17 fC %5.1f kHz (limit %.1f kHz, DS-188)  Eq.18 C5 %4.1f nF at 2 A, %4.1f nF at %.3f A"
                   " (fitted %.1f nF)  Eq.10 ripple %4.1f mV" % (label, fc / 1e3, bp.F_SW[0] / 10e3, c5_2 * 1e9,
                                                               c5_f * 1e9, full, bp.C5 * 1e9, rip * 1e3))
    out.append("  left out: COUT tolerance and temperature; capacitors along the LED chain counted fully in the"
               " 'whole rail' line although they sit away from the converter")
    write(os.path.join(HERE, "cout.txt"), out)
    print("\n".join(out))
    return 0


def wave(prefix):
    import glob
    hits = sorted(glob.glob(os.path.join(RESULTS, "wave_%s_*.csv" % prefix)))
    if len(hits) != 1:
        raise SystemExit("waveform for %s: %d files" % (prefix, len(hits)))
    with open(hits[0], encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    head = rows[0]
    return {h: [float(r[i]) for r in rows[1:]] for i, h in enumerate(head)}


PALETTE = ("#1f5fa8", "#c2410c", "#15803d", "#7e22ce")


def svg_plot(path, title, series, t0, t1, ylabel, tscale=1e3, tunit="ms"):
    """series: [(label, xs, ys)]. Plain SVG, written here; an aid for the engineer, not a check."""
    W, H, L, R, T, B = 760, 360, 70, 20, 40, 50
    pts = [(lab, [(x, y) for x, y in zip(xs, ys) if t0 <= x <= t1]) for lab, xs, ys in series]
    ally = [y for _l, p in pts for _x, y in p]
    lo, hi = min(ally), max(ally)
    pad = (hi - lo) * 0.08 or 0.5
    lo, hi = lo - pad, hi + pad

    def X(x):
        return L + (x - t0) / (t1 - t0) * (W - L - R)

    def Y(y):
        return T + (hi - y) / (hi - lo) * (H - T - B)

    o = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="sans-serif"'
         ' font-size="12">' % (W, H, W, H), '<rect width="100%" height="100%" fill="white"/>',
         '<text x="%d" y="22" font-size="14">%s</text>' % (L, title)]
    for k in range(6):
        y = lo + (hi - lo) * k / 5
        o.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#ddd"/>' % (L, W - R, Y(y), Y(y)))
        o.append('<text x="%d" y="%.1f" text-anchor="end">%.3g</text>' % (L - 6, Y(y) + 4, y))
        x = t0 + (t1 - t0) * k / 5
        o.append('<text x="%.1f" y="%d" text-anchor="middle">%.4g</text>' % (X(x), H - B + 18, x * tscale))
    o.append('<text x="%d" y="%d" text-anchor="middle">time (%s)</text>' % ((W + L) // 2, H - 10, tunit))
    o.append('<text x="16" y="%d" transform="rotate(-90 16 %d)" text-anchor="middle">%s</text>'
             % ((H + T) // 2, (H + T) // 2, ylabel))
    o.append('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#444"/>' % (L, T, W - L - R, H - T - B))
    for i, (lab, p) in enumerate(pts):
        c = PALETTE[i % len(PALETTE)]
        o.append('<polyline fill="none" stroke="%s" stroke-width="1.4" points="%s"/>'
                 % (c, " ".join("%.1f,%.1f" % (X(x), Y(y)) for x, y in p)))
        o.append('<text x="%d" y="%d" fill="%s">%s</text>' % (L + 10, T + 16 + 15 * i, c, lab))
    o.append("</svg>")
    write(path, o)


def cmd_plot(_a):
    d = os.path.join(HERE, "plots")
    hp = [("HP-01 Cin nominal, no C101", "HP-01a"), ("HP-03 Cin derated 12.6 V, no C101", "HP-03a"),
          ("HP-05 Cin derated 15 V, no C101", "HP-05a"), ("HP-06 Cin derated 15 V, C101 fitted", "HP-06a")]
    svg_plot(os.path.join(d, "hotplug_12v6_cableA.svg"), "Hot-plug at 12.6 V, cable A: +VIN (V)",
             [(lab, wave(p)["time"], wave(p)["pvin"]) for lab, p in hp], 0, 120e-6, "+VIN (V)", 1e6, "us")
    hw = [("HP-19 no C101", "HP-19a"), ("HP-20 C101 fitted", "HP-20a")]
    svg_plot(os.path.join(d, "hotplug_24v_cableA.svg"), "Wrong 24 V adaptor hot-plug, cable A: +VIN (V)",
             [(lab, wave(p)["time"], wave(p)["pvin"]) for lab, p in hw], 0, 120e-6, "+VIN (V)", 1e6, "us")
    dm = [("DMP-01 Cin nominal, no C101", "DMP-01a"), ("DMP-03 Cin derated, no C101", "DMP-03a"),
          ("DMP-04 Cin derated, C101 fitted", "DMP-04a")]
    svg_plot(os.path.join(d, "loadstep_fullwhite_cableA.svg"), "Step to full white at 8 ms, 11.4 V, cable A: +VIN (V)",
             [(lab, wave(p)["time"], wave(p)["pvin"]) for lab, p in dm], 7.98e-3, 8.15e-3, "+VIN (V)")
    w = wave("ST-01a")
    svg_plot(os.path.join(d, "first_run_11v4.svg"), "First run at 11.4 V: +VIN, EN, assumed 5 V (stand-in)",
             [("+VIN", w["time"], w["pvin"]), ("BUCK_EN", w["time"], w["buck_en"]),
              ("U201 vo (stand-in ramp)", w["time"], w["u201_vo"])], 0, 12e-3, "V")
    pu = [("PUL-01 Cin nominal", "PUL-01a"), ("PUL-03 Cin derated", "PUL-03a")]
    svg_plot(os.path.join(d, "input_ripple_fullwhite.svg"), "Input ripple at full white, 11.4 V, cable B: +VIN (V)",
             [(lab, wave(p)["time"], wave(p)["pvin"]) for lab, p in pu], 290e-6, 300e-6, "+VIN (V)", 1e6, "us")
    print("wrote 5 plots to %s" % os.path.relpath(d, ROOT))
    return 0


# ------------------------------------------------------------------ the LC option (BR-04-13, DC-210)

SCEN_OPTION = os.path.join(HERE, "scenarios_option.csv")
RESULTS_OPTION = os.path.join(HERE, "results_option")

# The option's parts, each figure with its place. Nothing here is fitted (DC-210: the link stays in FB101).
OPTION = {
    # MGFL3216F2R2MT-LF, microgate, datasheets/MGFL3216F2R2MT-LF.pdf (LCSC copy, no revision printed), p4 table
    # "MGFL 3216 (1206) Series": L 2.2 uH +/-20 % at 1 MHz; RDC 0.15 ohm +/-30 %; Ir 1300 mA max (p5 note: the
    # current at a +40 C surface rise); SRF 58 MHz min. p7 "INDUCTANCE vs. DC SUPERPOSITION" (read from graph):
    # about 1.9 uH at 0.5 A, about 1.5 uH at 1 A.
    "l_nom": 2.2e-6, "l_max": 2.64e-6, "l_min": 1.76e-6, "l_bias_05a": 1.9e-6,
    "dcr_nom": 0.15, "dcr_min": 0.105, "dcr_max": 0.195, "ir": 1.3,
    # VZT101M1HTR-0607, Lelon, datasheets/VZT101M1HTR-0607.pdf (maker catalogue Cat. 2026E1 pp126-127): 100 uF
    # +/-20 % at 120 Hz; 50 V; impedance 0.34 ohm max at 100 kHz, 20 C; ripple 350 mA at 100 kHz, 105 C.
    # No minimum ESR is published: 0.1 ohm is an OWN low figure for the least damping (not from the datasheet).
    "c_nom": 100e-6, "c_min": 80e-6, "esr_max": 0.34, "esr_low_own": 0.10, "esl_own": 5e-9,
}


def cmd_option(a):
    """The option rows: the same generated circuit, the link taken out and the option added by each row's setup."""
    if not os.path.isfile(CIRCUIT):
        raise SystemExit("input.cir not there: run the netlist command first")
    fresh = build()
    on_disk = open(CIRCUIT, encoding="utf-8").read().rstrip("\n").split("\n")
    if fresh != on_disk:
        print("input.cir differs from a fresh build from the netlist: stale or edited; run netlist again")
        return 2
    base = spice.base_lines(on_disk)
    return run_file(SCEN_OPTION, base, os.path.relpath(SCEN_OPTION, ROOT), RESULTS_OPTION, a.again)


# Small-signal figures for the filter calculation (a calculation, not a simulation). Each from its place.
FIL = {
    "cin": 60e-6,            # six CL31B106KBHNNNE 10 uF (DC-169), nominal; derated by the maker table below
    "cin_esr": 5e-3 / 6,     # own 5 mOhm each, ESR not published (design/calcs/buck_parts.txt), six in parallel
    "cin_esl": 0.9e-9 / 6,   # own 0.9 nH each (design/calcs/emissions.py cin_esl typ, from memory)
    "rf101": 0.110,          # F101 R min (datasheets/1812L075-33DR.pdf p2): the least damping
    "d_n": 1.51, "d_rs": 0.024, "vt": 0.02585,   # D101 stand-in fit (STANDINS["SS34"]), 27 C
    "radp": 0.05,            # adaptor source resistance as the scenario rows use it (own)
    "cables": {"A": (0.10, 0.8e-6), "B": (0.25, 1.2e-6), "C": (0.50, 1.8e-6)},   # the scenario rows' cables
    "eta": 0.94, "p5_max": 4.984 * 0.977,        # full white +5V max 0.977 A (design/calcs/power_budget.txt before
                                                  # BR-05-06; 0.980 A since, 0.3 % more, not carried into the saved runs)
    "vin_low": 10.85,        # +VIN low end (design/calcs/input_protection.txt)
    "z_pack": 0.2, "l_lead": 0.5e-6 * 2.0,       # emissions.py INPUTS z_pack typ, L_LEAD_PER_M x lead_len typ (assumed)
}


LOSSLESS = [False]


def z_input_path(f, option, cable, cin, c101, esr, lfb, dcr, i_dc, src=None, c101_node="A"):
    """(Z seen by the converter at +VIN, ratio of lead current to converter ripple current) at f.
    option False: the link (1 mOhm) and no C101. src None: the scenario cable and adaptor; else a complex impedance."""
    w = 2 * math.pi * f
    zc = complex(FIL["cin_esr"], w * FIL["cin_esl"] - 1 / (w * cin))
    rd = FIL["d_n"] * FIL["vt"] / max(i_dc, 1e-3) + FIL["d_rs"]
    zfd = complex(FIL["rf101"] + rd, 0)
    if src is None:
        rc, lc = FIL["cables"][cable]
        zsrc = complex(FIL["radp"] + rc, w * lc)
    else:
        zsrc = src
    if LOSSLESS[0]:                      # planted fault: every resistance in the path and in C101 taken out
        zfd, zsrc, dcr, esr = complex(1e-3, 0), complex(1e-3, zsrc.imag), 1e-3, 1e-3
    zfb = complex(dcr, w * lfb) if option else complex(1e-3, 0)
    z101 = complex(esr, w * OPTION["esl_own"] - 1 / (w * c101)) if option else None
    if option and c101_node == "B":      # what-if: C101 between FB101 and F101 (not where the netlist has it)
        zb = par(z101, zfb + zsrc)
        za_shunt = zc
        zpath = zfd + zb
        z = par(za_shunt, zpath)
        i_path = za_shunt / (za_shunt + zpath)
        i_lead = i_path * z101 / (z101 + zfb + zsrc)
        return z, abs(i_lead)
    shunt = par(zc, z101) if option else zc
    zpath = zfd + zfb + zsrc
    return par(shunt, zpath), abs(shunt / (shunt + zpath))


def par(a, b):
    return a * b / (a + b)


def resonance(zfun, f_lo=1e3, f_hi=1e6, n=3000):
    """Peak of |Z| on a log grid, and Q from the half-power width of |Z|^2 around it."""
    fs = [f_lo * (f_hi / f_lo) ** (k / (n - 1)) for k in range(n)]
    zs = [abs(zfun(f)) for f in fs]
    k = max(range(n), key=lambda i: zs[i])
    if k in (0, n - 1):                      # |Z| largest at an end of the grid: no resonant peak inside it
        return float("nan"), zs[k], float("nan")
    half = zs[k] / math.sqrt(2)
    lo = next((fs[i] for i in range(k, -1, -1) if zs[i] < half), None)
    hi = next((fs[i] for i in range(k, n) if zs[i] < half), None)
    q = fs[k] / (hi - lo) if lo and hi else float("nan")
    return fs[k], zs[k], q


def cmd_filter(a):
    rows = []
    k_cin = dcbias_scale("CL31B106KBHNNNE", FIL["vin_low"])
    cin = FIL["cin"] * k_cin
    p_in = FIL["p5_max"] / FIL["eta"]
    i_dc = p_in / FIL["vin_low"]
    z_neg = FIL["vin_low"] ** 2 / p_in
    plant = a.plant
    out = ["Input filter option of DC-210: output impedance at +VIN, resonance and Q, and the lead's ripple current"
           " (BR-04-13; a calculation, not a simulation)",
           "  Cin six CL31B106KBHNNNE at %.2f V: x%.3f of 60 uF = %.1f uF (maker DC-bias table); converter at full white"
           " %.2f W in from %.2f V: %.3f A, negative input resistance -%.1f ohm (constant power, V^2/P)"
           % (FIL["vin_low"], k_cin, cin * 1e6, p_in, FIL["vin_low"], i_dc, z_neg),
           "  option: L %.2f uH nominal (%.2f to %.2f), %.2f uH at 0.5 A read from graph; DCR %.3f ohm (%.3f to %.3f);"
           " C101 %.0f uF (min %.0f), ESR %.2f ohm max at 100 kHz, %.2f ohm own low figure"
           % (OPTION["l_nom"] * 1e6, OPTION["l_min"] * 1e6, OPTION["l_max"] * 1e6, OPTION["l_bias_05a"] * 1e6,
              OPTION["dcr_nom"], OPTION["dcr_min"], OPTION["dcr_max"], OPTION["c_nom"] * 1e6, OPTION["c_min"] * 1e6,
              OPTION["esr_max"], OPTION["esr_low_own"]),
           "  f0 and Q of the series loop: f0 = 1/(2 pi sqrt(L C)), Q = sqrt(L/C)/R, L = FB101 + cable, C = Cin + C101,"
           " R = adaptor + cable + F101 R min + D101 dynamic at %.3f A + FB101 DCR + C101 ESR share (taken as 0, the"
           " least damping); |Z| peak and its Q from the half-power width where |Z| has a peak in 1 kHz to 1 MHz"
           % i_dc,
           "  case                                        cable  f0 kHz  Q loop  |Z| peak ohm  f peak kHz  Q |Z|"
           "  margin to -%.1f ohm (dB)" % z_neg]
    cases = [("link, no C101 (fitted build)", False, None, None, 1e-3, 1e-3)]
    cases += [("option, L max, DCR min, C min, ESR low", True, OPTION["c_min"], OPTION["esr_low_own"], OPTION["l_max"],
               OPTION["dcr_min"]),
              ("option, L at 0.5 A, DCR nom, C nom, ESR max", True, OPTION["c_nom"], OPTION["esr_max"],
               OPTION["l_bias_05a"], OPTION["dcr_nom"]),
              ("option, L nom, DCR nom, C nom, ESR low", True, OPTION["c_nom"], OPTION["esr_low_own"], OPTION["l_nom"],
               OPTION["dcr_nom"])]
    LOSSLESS[0] = plant == "lossless"
    worst = None
    for name, opt, c101, esr, lfb, dcr in cases:
        for cab in ("A", "C"):
            fz = lambda f: z_input_path(f, opt, cab, cin, c101 or 1e-12, esr or 1e6, lfb, dcr, i_dc)[0]  # noqa: E731
            fp, zp, q = resonance(fz)
            rc, lc = FIL["cables"][cab]
            rd = FIL["d_n"] * FIL["vt"] / i_dc + FIL["d_rs"]
            l_loop = lc + (lfb if opt else 0.0)
            c_loop = cin + (c101 if opt else 0.0)
            r_loop = FIL["radp"] + rc + FIL["rf101"] + rd + (dcr if opt else 1e-3)
            f0 = 1 / (2 * math.pi * math.sqrt(l_loop * c_loop))
            q_loop = math.sqrt(l_loop / c_loop) / r_loop
            m = 20 * math.log10(z_neg / zp)
            out.append("  %-43s %-6s %7.1f %7.2f %12.3f %11s %6s %8.1f"
                       % (name, cab, f0 / 1e3, q_loop, zp, "none" if fp != fp else "%.1f" % (fp / 1e3),
                          "-" if q != q else "%.2f" % q, m))
            rows.append((name, cab, f0, zp, q_loop, m, opt, q))
            if opt and (worst is None or m < worst[0]):
                worst = (m, name, cab, q_loop)
    # the lead's ripple current at 500 kHz per unit of converter ripple current
    out.append("  lead current per unit converter ripple current at 500 kHz (into the scenario cable B, and into the plug"
               " pack and 2 m lead of emissions.py typ):")
    src_pack = complex(FIL["z_pack"], 2 * math.pi * 500e3 * FIL["l_lead"])
    node = "B" if a.c101_at_b else "A"
    if a.c101_at_b:
        out.append("  WHAT-IF (--c101-at-b): C101 drawn between FB101 and F101, as design/calcs/emissions.py models it;"
                   " the netlist has C101 on +VIN")
    res = {}
    for name, opt, c101, esr, lfb, dcr in cases:
        hb = z_input_path(500e3, opt, "B", cin, c101 or 1e-12, esr or 1e6, lfb, dcr, i_dc, c101_node=node)[1]
        hp = z_input_path(500e3, opt, "B", cin, c101 or 1e-12, esr or 1e6, lfb, dcr, i_dc, src=src_pack,
                          c101_node=node)[1]
        res[name] = (hb, hp)
        out.append("  %-40s cable B %.4f (%6.1f dB)   plug pack %.4f (%6.1f dB)"
                   % (name, hb, 20 * math.log10(hb), hp, 20 * math.log10(hp)))
    link = res[cases[0][0]]
    for name, _o, _c, _e, _l, _d in cases[1:]:
        out.append("  %-40s cuts the lead's 500 kHz current by %.1f dB (cable B), %.1f dB (plug pack)"
                   % (name, 20 * math.log10(link[0] / res[name][0]), 20 * math.log10(link[1] / res[name][1])))
    # checks that can fail
    fails = []
    # 1 the calculation against a closed form: L and C alone, no resistance: f0 = 1 / (2 pi sqrt(L C))
    lt = OPTION["l_nom"] + FIL["cables"]["A"][1]
    ct = cin + OPTION["c_nom"]
    f_cf = 1 / (2 * math.pi * math.sqrt(lt * ct))

    def zlc(f):
        w = 2 * math.pi * f
        zl = complex(1e-6, w * lt)
        zc_ = complex(1e-6, -1 / (w * ct))
        return par(zl, zc_)
    f_num = resonance(zlc, n=20000)[0]
    if plant == "closed_form":
        f_num *= 1.05
    ok1 = abs(f_num / f_cf - 1) < 0.01
    out.append("  check 1, closed form: lossless L %.2f uH with C %.1f uF peaks at %.2f kHz, 1/(2 pi sqrt(LC)) = %.2f kHz:"
               " %s" % (lt * 1e6, ct * 1e6, f_num / 1e3, f_cf / 1e3, "pass" if ok1 else "FAIL"))
    if not ok1:
        fails.append("closed form")
    # 2 Middlebrook: the option's output impedance peak at least 6 dB under the converter's |Zin| in every case
    ok2 = worst[0] >= 6.0
    out.append("  check 2, every option case: |Z| peak at least 6 dB under %.1f ohm (worst %.1f dB, %s, cable %s, Q %.2f):"
               " %s" % (z_neg, worst[0], worst[1], worst[2], worst[3], "pass" if ok2 else "FAIL"))
    if not ok2:
        fails.append("damping margin")
    # 2b no resonant peak of |Z| with Q above 1 in any option case (a lightly damped LC would ring at each load step)
    peaked = [(r[0], r[1], r[7]) for r in rows if r[6] and r[7] == r[7] and r[7] > 1.0]
    ok2b = not peaked
    out.append("  check 2b, no option case has a |Z| peak with Q above 1: %s%s"
               % ("pass" if ok2b else "FAIL", "" if ok2b else " (%s)" % "; ".join("%s cable %s Q %.1f" % p
                                                                             for p in peaked)))
    if not ok2b:
        fails.append("Q of the peak")
    # 3 the option must cut the lead's 500 kHz current in every case
    ok3 = all(res[n][0] < link[0] and res[n][1] < link[1] for n, *_r in cases[1:])
    out.append("  check 3, the option lowers the lead's 500 kHz current in every case: %s" % ("pass" if ok3 else "FAIL"))
    if not ok3:
        fails.append("lead current")
    out.append("  left out: the converter's input impedance above its loop bandwidth (taken as -V^2/P at all"
               " frequencies, the cautious low-frequency limit); C101's ESR against frequency and temperature (Z(-25 C)"
               " / Z(20 C) up to 2 at 120 Hz, more damping when cold); the inductor's saturation in a hot-plug"
               " (simulated as corners in scenarios_option.csv); the plug pack's real output impedance")
    out.append("result: %s" % ("all checks pass" if not fails else "FAIL: " + ", ".join(fails)))
    if not plant and not a.c101_at_b:
        write(os.path.join(HERE, "filter.txt"), out)
    print("\n".join(out))
    return 1 if fails else 0


def wave_in(folder, prefix):
    import glob
    hits = sorted(glob.glob(os.path.join(folder, "wave_%s_*.csv" % prefix)))
    if len(hits) != 1:
        raise SystemExit("waveform for %s: %d files" % (prefix, len(hits)))
    with open(hits[0], encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    return {h: [float(r[i]) for r in rows[1:]] for i, h in enumerate(rows[0])}


def cmd_plot_option(_a):
    d = os.path.join(HERE, "plots")
    hp = [("HP-03 link, no C101 (fitted)", RESULTS, "HP-03a"), ("OPT-HP-01 option, L max, C min, ESR low",
                                                              RESULTS_OPTION, "OPT-HP-01a"),
          ("OPT-HP-02 option, L nom, C nom, ESR max", RESULTS_OPTION, "OPT-HP-02a")]
    svg_plot(os.path.join(d, "option_hotplug_12v6_cableA.svg"), "Hot-plug at 12.6 V, cable A, Cin derated: +VIN (V)",
             [(lab, wave_in(fo, p)["time"], wave_in(fo, p)["pvin"]) for lab, fo, p in hp], 0, 400e-6, "+VIN (V)",
             1e6, "us")
    hw = [("HP-19 link, no C101 (fitted)", RESULTS, "HP-19a"), ("OPT-HP-09 option, L max, C min, ESR low",
                                                              RESULTS_OPTION, "OPT-HP-09a"),
          ("OPT-HP-11 option, L 1.1 uH (part saturated)", RESULTS_OPTION, "OPT-HP-11a")]
    svg_plot(os.path.join(d, "option_hotplug_24v_cableA.svg"), "Wrong 24 V adaptor hot-plug, cable A: +VIN (V)",
             [(lab, wave_in(fo, p)["time"], wave_in(fo, p)["pvin"]) for lab, fo, p in hw], 0, 400e-6, "+VIN (V)",
             1e6, "us")
    dm = [("DMP-03 link, no C101 (fitted)", RESULTS, "DMP-03a"), ("OPT-DMP-01 option, L max, C min, ESR low",
                                                                RESULTS_OPTION, "OPT-DMP-01a")]
    svg_plot(os.path.join(d, "option_loadstep_fullwhite_cableA.svg"),
             "Step to full white at 8 ms, 11.4 V, cable A: +VIN (V)",
             [(lab, wave_in(fo, p)["time"], wave_in(fo, p)["pvin"]) for lab, fo, p in dm], 7.98e-3, 8.3e-3, "+VIN (V)")
    print("wrote 3 plots to %s" % os.path.relpath(d, ROOT))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("netlist")
    p = sub.add_parser("model-check")
    p.add_argument("--plant", help="plant one fault in the stand-ins (selftest uses it)")
    p.add_argument("--again", action="store_true")
    sub.add_parser("selftest")
    sub.add_parser("cout")
    sub.add_parser("plot")
    p = sub.add_parser("option")
    p.add_argument("--again", action="store_true", help="write nothing; compare with the files on disk")
    p = sub.add_parser("filter")
    p.add_argument("--plant", choices=["lossless", "closed_form"], help="plant one fault; the run must fail")
    p.add_argument("--c101-at-b", action="store_true", help="what-if: C101 between FB101 and F101 (writes nothing)")
    sub.add_parser("plot-option")
    p = sub.add_parser("run")
    p.add_argument("--again", action="store_true", help="write nothing; compare with the files on disk")
    a = ap.parse_args()
    try:
        return {"netlist": cmd_netlist, "model-check": cmd_model_check, "selftest": cmd_selftest,
                "run": cmd_run, "cout": cmd_cout,
                "plot": cmd_plot, "option": cmd_option, "filter": cmd_filter,
                "plot-option": cmd_plot_option}[a.cmd](a)
    except spice.SpiceError as e:
        print("error: %s" % e)
        return 2


if __name__ == "__main__":
    sys.exit(main())
