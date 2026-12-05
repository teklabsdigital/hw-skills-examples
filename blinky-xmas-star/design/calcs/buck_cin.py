"""Effective input capacitance of the 5 V buck under DC bias. Serves QC-08. Rows: DS-176 ('Using a ceramic capacitor
of 20uF or greater is sufficient for most applications'), DS-190 and DS-191 ('Refer to its datasheet and use its
worst case capacitance value for calculations'); DC-166 (four 10 uF at the input), DC-169 (six, so DS-176 is met at
12.6 V outright), FD-356, FD-362, FD-387.

Written here (BR-03-14; effective() added by BR-03-15 for the sheet note; every capacitor on +VIN named since
BR-05-06), standard library and the project's hwskills/hwcommon.py (read only). The capacitors are read from the
exported netlist: every capacitor with a pin on +VIN is listed with what this check does with it. The bulk check
counts the fitted 10 uF CL31B106KBHNNNE between +VIN and GND (DC-169); their curve is
datasheets/<MPN>_dc-bias.txt (Samsung, 25 C, 1 kHz), read by design/calcs/ldo_3v3.py's dc_bias_change (same MPN,
CL31B106KBHNNNE). Tolerance -10 % (parts.csv). Temperature and ageing loss not counted.
Listed apart, not counted: the 100 nF CC0805KRX7R9BB104 at U201 VIN pin 2 (C214, DC-272 (1), DC-274 (2)), a
high-frequency capacitor for the switching edges, not one of the bulk capacitors DS-176's 20 uF is judged on;
a not-fitted position (C101, DC-168). Any other capacitor on +VIN stops the check (exit 2).

DS-176 read two ways (BR-03-13-F2): nominal (the datasheet's words) and effective (the cautious reading DS-191
asks for). Exit 1 when the effective value at the 12.6 V adaptor maximum is under 20 uF (a check that can fail);
DC-169 builds six so that it is met at 12.6 V.
Run: python3 design/calcs/buck_cin.py
"""
import contextlib
import importlib.util
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "hwskills"))
import hwcommon  # noqa: E402  (project copy, read only)

NETLIST = os.path.join(ROOT, "hardware", "blinky.net")
NEED = 20e-6                 # DS-176
TOL = 0.10                   # CL31B106KBHNNNE +/-10 % (parts.csv)
VIN_POINTS = (("+VIN lowest, 12 V -5 % less SS34", 10.85), ("12 V", 12.0), ("12 V +5 %", 12.6),
              ("hot-plug peak, 12.6 V adaptor (BR-03-13)", 14.8), ("wrong 24 V adaptor +5 %", 25.2))
JUDGE_AT = 12.6


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(mod)
    return mod


BULK = ("CL31B106KBHNNNE", "10uF")             # the bulk input capacitors (DC-166, DC-169)
HF = {("CC0805KRX7R9BB104", "100nF"):           # the high-frequency capacitor at U201 VIN pin 2
      "100 nF high-frequency capacitor at U201 VIN pin 2 (DC-272 (1), DC-274 (2)), not bulk: listed, not counted"}


def all_caps():
    """Every capacitor with a pin on +VIN: (ref, MPN, value, fitted, other pin on GND), in designator order."""
    comps, nets = hwcommon.read_netlist(NETLIST)
    gnd = set((r, p) for r, p, _f, _t in nets.get("GND", []))
    out = []
    for r, p, _f, _t in nets.get("+VIN", []):
        if not r.startswith("C"):
            continue
        other = "2" if p == "1" else "1"
        out.append((r, comps[r].get("fields", {}).get("MPN", ""), comps[r]["value"],
                    "dnp" not in comps[r].get("properties", {}), (r, other) in gnd))
    return sorted(out, key=lambda x: hwcommon.ref_key(x[0]))


def classify(caps):
    """[(ref, MPN, value, what this check does with it, kind)], kind 'bulk', 'hf', 'not fitted' or 'unexpected'."""
    out = []
    for r, mpn, val, fitted, to_gnd in caps:
        if not fitted:
            out.append((r, mpn, val, "not fitted (%s): not counted" % ("DC-168" if r == "C101" else "dnp"),
                        "not fitted"))
        elif not to_gnd:
            out.append((r, mpn, val, "fitted but not between +VIN and GND: not as this check expects", "unexpected"))
        elif (mpn, val) == BULK:
            out.append((r, mpn, val, "10 uF bulk input capacitor (DC-169): counted", "bulk"))
        elif (mpn, val) in HF:
            out.append((r, mpn, val, HF[(mpn, val)], "hf"))
        else:
            out.append((r, mpn, val, "not a bulk or high-frequency input capacitor this check knows", "unexpected"))
    return out


def input_caps():
    """The bulk input capacitors the DS-176 check counts: (ref, MPN, value)."""
    return [(r, m, v) for r, m, v, _w, k in classify(all_caps()) if k == "bulk"]


def effective(n, v=JUDGE_AT):
    """(nominal-tolerance, -10 %) effective capacitance in F of n CL31B106KBHNNNE at v volts."""
    d = load("ldo_3v3").dc_bias_change(v)
    each = 10e-6 * (1 + d / 100.0)
    return n * each, n * each * (1 - TOL)


def main():
    ldo = load("ldo_3v3")
    every = classify(all_caps())
    print("Every capacitor on +VIN (from %s), and what this check does with it:" % os.path.relpath(NETLIST, ROOT))
    for r, mpn, val, what, _k in every:
        print("  %-5s %-6s %-18s %s" % (r, val, mpn or "-", what))
    caps = [(r, m, v) for r, m, v, _w, k in every if k == "bulk"]
    bad = [(r, m, v) for r, m, v, _w, k in every if k == "unexpected"]
    if not caps or bad:
        print("input capacitors not as this calculation expects: %s" % (bad or "no bulk capacitor found"))
        return 2
    n = len(caps)
    print("Bulk input capacitors counted (fitted, +VIN to GND): %s, %d x 10 uF CL31B106KBHNNNE"
          % (", ".join(c[0] for c in caps), n))
    print("Nominal: %.1f uF against DS-176's 20 uF" % (n * 10.0))
    print("%-44s %8s %10s %12s" % ("+VIN", "change", "each, nom", "all, -10 %"))
    judged = None
    for label, v in VIN_POINTS:
        d = ldo.dc_bias_change(v)
        each = 10e-6 * (1 + d / 100.0)
        worst = n * each * (1 - TOL)
        print("%-38s %5.2f V %6.1f %% %7.2f uF %9.2f uF" % (label, v, d, each * 1e6, worst * 1e6))
        if v == JUDGE_AT:
            judged = (n * each, worst)
    print("At %.1f V: %.1f uF at nominal tolerance, %.1f uF at -10 %%, against 20 uF (DS-176 read as effective)"
          % (JUDGE_AT, judged[0] * 1e6, judged[1] * 1e6))
    print("Left out: the temperature change of capacitance (no curve saved for this part), ageing")
    if judged[1] < NEED:
        print("UNDER: effective input capacitance %.1f uF < 20 uF at %.1f V (DS-176 effective reading; DC-169 asks "
              "for six, so that it is met)" % (judged[1] * 1e6, JUDGE_AT))
        return 1
    print("inside: effective input capacitance at least 20 uF")
    return 0


if __name__ == "__main__":
    sys.exit(main())
