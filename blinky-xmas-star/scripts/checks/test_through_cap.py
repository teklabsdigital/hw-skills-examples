"""Tests of scripts/checks/through_cap.py: planted faults, one for each thing it should catch, and every option.

    python3 scripts/checks/test_through_cap.py

The planted boards are made from scripts/checks/through_cap_plant.kicad_pcb: D1 (pad 3, +5V, no zone
connection) joined by a 0.5 mm track to C1's +5V pad inside a +5V zone on F.Cu, saved with KiCad's fill
(KiCad 10.0.8), which runs along the track to the pad. Each variant is written into a scratch folder in .hwtmp/
and removed afterwards. Exit 0 when every case gives its expected result.

Written in this project (BR-04-17; the planted board and the rule area and via texts are BR-04-15's).
"""
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "hwskills"))
import hwcommon  # noqa: E402

CHECK = os.path.join(HERE, "through_cap.py")
PLANT = os.path.join(HERE, "through_cap_plant.kicad_pcb")


def rule_area(y2=10.7):
    return ('\n\t(zone (net 0) (net_name "") (layer "F.Cu") (uuid "66666666-6666-6666-6666-666666666661") '
            '(name "NOFILL_D1")\n\t\t(hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.25)\n'
            '\t\t(keepout (tracks allowed) (vias allowed) (pads allowed) (copperpour not_allowed) '
            '(footprints allowed))\n\t\t(fill (thermal_gap 0.5) (thermal_bridge_width 0.5))\n'
            '\t\t(polygon (pts (xy 9.3 9.3) (xy 12.8 9.3) (xy 12.8 %s) (xy 9.3 %s))))\n' % (y2, y2))


def via(x, n):
    return ('\n\t(via (at %s 10) (size 0.6) (drill 0.3) (layers "F.Cu" "B.Cu") (net "+5V") '
            '(uuid "77777777-7777-7777-7777-77777777777%d"))\n' % (x, n))


OTHER_PAD = """
	(footprint "test:R" (layer "F.Cu") (uuid "88888888-8888-8888-8888-888888888881") (at 11.5 12.5)
		(property "Reference" "R1" (at 0 -2 0) (layer "F.SilkS") (uuid "88888888-8888-8888-8888-888888888882")
			(effects (font (size 1 1) (thickness 0.15))))
		(pad "1" smd rect (at 0 0) (size 0.6 0.6) (layers "F.Cu" "F.Mask") (net "+5V")
			(uuid "88888888-8888-8888-8888-888888888883")))
	(segment (start 11.5 10) (end 11.5 12.5) (width 0.25) (layer "F.Cu") (net "+5V")
		(uuid "88888888-8888-8888-8888-888888888884"))
"""


def strip_block(text, head):
    """The text without every s-expression that starts with head."""
    out, i = [], 0
    while True:
        k = text.find(head, i)
        if k < 0:
            return "".join(out) + text[i:]
        out.append(text[i:k])
        depth, j = 0, k
        while True:
            if text[j] == "(":
                depth += 1
            elif text[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        i = j + 1


def variants(base):
    body = base.rstrip()
    assert body.endswith(")")
    body = body[:-1]
    nofill = strip_block(base, "(filled_polygon").rstrip()[:-1]
    notrack = re.sub(r"\t\(segment\s*\(start 10 10\).*?\n\t\)\n", "", base, flags=re.S).rstrip()[:-1]
    assert "(segment" not in notrack
    return {
        "base": body + ")\n",
        "nofill": nofill + ")\n",
        "ruled": body + rule_area() + ")\n",
        "via_mid": body + rule_area() + via(11.5, 1) + ")\n",
        "via_pin": body + rule_area() + via(10.6, 2) + ")\n",
        "other_pad": body + rule_area(13.3) + OTHER_PAD + ")\n",
        "notrack": notrack + rule_area() + ")\n",
    }


def run(args):
    res = subprocess.run([sys.executable, CHECK] + args, capture_output=True, text=True, cwd=ROOT)
    return res.returncode, res.stdout + res.stderr


def main():
    tmp = hwcommon.scratch_dir(PLANT, "through_cap_test-")
    try:
        with open(PLANT, encoding="utf-8") as f:
            base = f.read()
        boards = {}
        for name, text in variants(base).items():
            boards[name] = os.path.join(tmp, name + ".kicad_pcb")
            with open(boards[name], "w", encoding="utf-8") as f:
                f.write(text)
        proj = os.path.join(tmp, "proj")
        os.makedirs(os.path.join(proj, "design"))
        os.makedirs(os.path.join(proj, "hardware"))
        shutil.copy(boards["base"], os.path.join(proj, "hardware", "plant.kicad_pcb"))
        with open(os.path.join(proj, "design", "constraints.csv"), "w", encoding="utf-8") as f:
            f.write("id,from,kind,objects,limit,enforced_by,sufficiency,standard_or_own,note\n"
                    "CN-900,user,decouple_per_pin,D1.3=C1; direct:yes,2.0,check:decouple_per_pin CN-900,whole,own figure,"
                    "test row\n")
        P = "D1.3=C1"
        cases = [
            # (what, args, exit code, text that must be in the output, text that must not)
            ("fill joins the track to the pin (default: poured again)", ["--board", boards["base"], P], 1,
             "fill of zone 'P5V' on F.Cu", None),
            ("no-fill rule area over pad and track: passes", ["--board", boards["ruled"], P], 0,
             "only through C1", None),
            ("via on the track between pin and capacitor", ["--board", boards["via_mid"], P], 1, "via on F.Cu", "fill"),
            ("via beside the pin", ["--board", boards["via_pin"], P], 1, "via on F.Cu", "fill"),
            ("another pad joined to the pin's track", ["--board", boards["other_pad"], P], 1, "pad R1.1 on F.Cu", "fill"),
            ("--no-repour reads the fill saved in the file", ["--board", boards["base"], "--no-repour", P], 1,
             "fills as saved in the file", None),
            ("--no-repour with no fill saved passes", ["--board", boards["nofill"], "--no-repour", P], 0, "PASS", None),
            ("the same board poured again fails", ["--board", boards["nofill"], P], 1, "poured again on a copy", None),
            ("pin with no track yet", ["--board", boards["notrack"], P], 0, "no track yet", None),
            ("--project finds the board; --constraint reads the row's pairs", ["--project", proj, "--constraint", "CN-900"],
             1, "board: plant.kicad_pcb", None),
            ("--constraint on the passing board", ["--project", proj, "--board", boards["ruled"], "--constraint", "CN-900"],
             0, "1 passed, 0 failed", None),
            ("--constraint with no such row", ["--project", proj, "--board", boards["ruled"], "--constraint", "CN-999"],
             2, "not in design/constraints.csv", None),
            ("a pin not written REF.PIN=CAP", ["--board", boards["ruled"], "D1.3"], 2, "REF.PIN=CAP", None),
            ("no such pad", ["--board", boards["ruled"], "D9.3=C1"], 2, "no pad D9.3", None),
            ("no such capacitor", ["--board", boards["ruled"], "D1.3=C9"], 2, "no part C9", None),
            ("no pins named", ["--board", boards["ruled"]], 2, "name the pins", None),
            ("no board", ["--board", os.path.join(tmp, "none.kicad_pcb"), P], 2, "no board file", None),
        ]
        bad = 0
        for what, args, code, must, mustnot in cases:
            got, out = run(args)
            ok = got == code and must in out and (mustnot is None or mustnot not in out)
            bad += not ok
            print("%s  %s (exit %d, expected %d)" % ("pass" if ok else "FAIL", what, got, code))
            if not ok:
                print("    " + out.strip().replace("\n", "\n    "))
        print("test_through_cap: %d of %d cases as expected" % (len(cases) - bad, len(cases)))
        return 1 if bad else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
