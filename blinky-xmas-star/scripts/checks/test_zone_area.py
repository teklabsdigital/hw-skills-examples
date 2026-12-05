"""Tests of scripts/checks/zone_area.py: planted faults, one for each thing it should catch, and every option.

    python3 scripts/checks/test_zone_area.py

The planted board is the text PLANT below: a 20 x 20 mm board, one net SW, a pad P1.1 on SW, a zone SWZ on F.Cu
drawn 5 x 4 mm from (1, 1) to (6, 5), with the fill KiCad 10.0.8's pcbnew saved for it (19.99 mm2: the 0.2 mm
minimum width rounds the corners), and a 0.5 mm F.Cu track of SW, 4 mm long, from (6, 3) to (10, 3). Each variant
is written into a scratch folder in .hwtmp/ and removed afterwards. Exit 0 when every case gives its expected
result.

Planted faults: the zone's outline grown to 6 x 4 mm with the old 20 mm2 fill still saved (only a pour finds the
24 mm2); the track lengthened to 7 mm; the fill removed. Written in this project (BR-04-25); the board text was
made with KiCad 10.0.8's pcbnew (a scratch script) and cut down to what KiCad and board_check read.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "hwskills"))
import hwcommon  # noqa: E402

CHECK = os.path.join(HERE, "zone_area.py")

PLANT = """(kicad_pcb
	(version 20260206)
	(generator "pcbnew")
	(generator_version "10.0")
	(general
		(thickness 1.6)
		(legacy_teardrops no)
	)
	(paper "A4")
	(layers
		(0 "F.Cu" signal)
		(2 "B.Cu" signal)
		(1 "F.Mask" user)
		(3 "B.Mask" user)
		(5 "F.SilkS" user "F.Silkscreen")
		(25 "Edge.Cuts" user)
		(31 "F.CrtYd" user "F.Courtyard")
		(35 "F.Fab" user)
	)
	(setup
		(pad_to_mask_clearance 0)
	)
	(footprint ""
		(layer "F.Cu")
		(uuid "c019c486-f1b5-4247-afe8-116a7a769f6f")
		(at 3 3)
		(property "Reference" "P1"
			(at 0 0 0)
			(layer "F.SilkS")
			(uuid "da8a1ab4-7070-4aeb-8a7f-a8a081d94eb3")
			(effects (font (size 1.27 1.27)))
		)
		(pad "1" smd rect
			(at 0 0)
			(size 1 1)
			(layers "F.Cu")
			(net "SW")
			(uuid "8c0f56e2-5cab-4777-8d11-ee601488293a")
		)
	)
	(gr_line (start 0 0) (end 20 0) (stroke (width 0.1) (type default)) (layer "Edge.Cuts")
		(uuid "b84f00e3-10b2-43da-a55c-9e07cc4cf354"))
	(gr_line (start 20 0) (end 20 20) (stroke (width 0.1) (type default)) (layer "Edge.Cuts")
		(uuid "92c843ff-e628-46d6-8ec8-3fb45f587868"))
	(gr_line (start 20 20) (end 0 20) (stroke (width 0.1) (type default)) (layer "Edge.Cuts")
		(uuid "c8f4b097-8d15-4a84-a9f5-01bd594952b1"))
	(gr_line (start 0 20) (end 0 0) (stroke (width 0.1) (type default)) (layer "Edge.Cuts")
		(uuid "d12b7334-f000-4b9a-be2d-0aa8cbf7d1ac"))
	(segment
		(start 6 3)
		(end 10 3)
		(width 0.5)
		(layer "F.Cu")
		(net "SW")
		(uuid "00218b23-400a-4b1d-b751-1658c39e7d4d")
	)
	(zone
		(net "SW")
		(layer "F.Cu")
		(uuid "0ded790a-208b-4edf-bc9e-30c6430cf823")
		(name "SWZ")
		(hatch edge 0.5)
		(connect_pads yes
			(clearance 0.2)
		)
		(min_thickness 0.2)
		(fill yes
			(thermal_gap 0.5)
			(thermal_bridge_width 0.5)
			(island_removal_mode 1)
		)
		(polygon
			(pts
				(xy 1 1) (xy 6 1) (xy 6 5) (xy 1 5)
			)
		)
		(filled_polygon
			(layer "F.Cu")
			(pts
				(xy 5.959191 1.018907) (xy 5.995155 1.068407) (xy 6 1.099) (xy 6 4.901) (xy 5.981093 4.959191) (xy 5.931593 4.995155)
				(xy 5.901 5) (xy 1.099 5) (xy 1.040809 4.981093) (xy 1.004845 4.931593) (xy 1 4.901) (xy 1 1.099)
				(xy 1.018907 1.040809) (xy 1.068407 1.004845) (xy 1.099 1) (xy 5.901 1)
			)
		)
	)
	(embedded_fonts no)
)
"""

OUTLINE = "(xy 1 1) (xy 6 1) (xy 6 5) (xy 1 5)"
TRACK_END = "(end 10 3)"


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


def variants():
    assert OUTLINE in PLANT and TRACK_END in PLANT and "(filled_polygon" in PLANT
    return {
        "base": PLANT,
        "grown": PLANT.replace(OUTLINE, "(xy 1 1) (xy 7 1) (xy 7 5) (xy 1 5)"),
        "longtrack": PLANT.replace(TRACK_END, "(end 13 3)"),
        "nofill": strip_block(PLANT, "(filled_polygon"),
    }


def run(args):
    res = subprocess.run([sys.executable, CHECK] + args, capture_output=True, text=True, cwd=ROOT)
    return res.returncode, res.stdout + res.stderr


def main():
    tmp = hwcommon.scratch_dir(CHECK, "zone_area_test-")
    try:
        boards = {}
        for name, text in variants().items():
            boards[name] = os.path.join(tmp, name + ".kicad_pcb")
            with open(boards[name], "w", encoding="utf-8") as f:
                f.write(text)
        proj = os.path.join(tmp, "proj")
        os.makedirs(os.path.join(proj, "design"))
        os.makedirs(os.path.join(proj, "hardware"))
        shutil.copy(boards["base"], os.path.join(proj, "hardware", "plant.kicad_pcb"))
        with open(os.path.join(proj, "design", "constraints.csv"), "w", encoding="utf-8") as f:
            f.write("id,from,kind,objects,limit,enforced_by,sufficiency,standard_or_own,note\n"
                    "CN-900,user,zone_area,zone:SWZ; layer:F.Cu; track:5,21,review:SC-02,whole,own figure,test row\n"
                    "CN-901,user,zone_area,zone:SWZ; layer:F.Cu,19,review:SC-02,whole,own figure,test row\n"
                    "CN-902,user,zone_area,layer:F.Cu,21,review:SC-02,whole,own figure,test row: no zone\n"
                    "CN-903,user,zone_area,zone:SWZ,-,review:SC-02,whole,own figure,test row: no limit\n")
        Z = ["--zone", "SWZ"]
        cases = [
            # (what, args, exit code, text that must be in the output, text that must not)
            ("the base zone under its limit (default: poured again)", ["--board", boards["base"]] + Z + ["--limit", "21"], 0,
             "19.99 mm2 poured", "TOO LARGE"),
            ("the base zone over a lower limit", ["--board", boards["base"]] + Z + ["--limit", "19"], 1, "TOO LARGE", None),
            ("planted: outline grown, old fill saved; the pour finds it", ["--board", boards["grown"]] + Z + ["--limit", "21"],
             1, "23.99 mm2 poured", None),
            ("--no-repour reads the stale fill saved in the file", ["--board", boards["grown"], "--no-repour"] + Z
             + ["--limit", "21"], 0, "fills as saved in the file", "TOO LARGE"),
            ("planted: fill removed, --no-repour has nothing to measure", ["--board", boards["nofill"], "--no-repour"] + Z
             + ["--limit", "21"], 2, "no fill on F.Cu", None),
            ("the same board poured again is measured", ["--board", boards["nofill"]] + Z + ["--limit", "21"], 0,
             "poured again on a copy", None),
            ("--max-track over the base track", ["--board", boards["base"]] + Z + ["--limit", "21", "--max-track", "5"], 0,
             "4.00 mm", "TOO LONG"),
            ("planted: track lengthened past --max-track", ["--board", boards["longtrack"]] + Z
             + ["--limit", "21", "--max-track", "5"], 1, "TOO LONG", "TOO LARGE"),
            ("--layer names the zone's layer", ["--board", boards["base"]] + Z + ["--layer", "F.Cu", "--limit", "21"], 0,
             "on F.Cu", None),
            ("--layer names a layer the zone is not on", ["--board", boards["base"]] + Z + ["--layer", "B.Cu", "--limit", "21"],
             2, "not on B.Cu", None),
            ("no zone of that name", ["--board", boards["base"], "--zone", "NOPE", "--limit", "21"], 2, "no copper zone", None),
            ("no zone named", ["--board", boards["base"], "--limit", "21"], 2, "name the zone", None),
            ("no limit given", ["--board", boards["base"]] + Z, 2, "give the limit", None),
            ("--project finds the board; --constraint reads zone, layer, track and limit",
             ["--project", proj, "--constraint", "CN-900"], 0, "board: plant.kicad_pcb", None),
            ("--constraint with the row's track cap on the long track",
             ["--project", proj, "--board", boards["longtrack"], "--constraint", "CN-900"], 1, "TOO LONG", None),
            ("--constraint whose limit the zone exceeds", ["--project", proj, "--constraint", "CN-901"], 1, "TOO LARGE", None),
            ("--limit on the command line wins over the row's", ["--project", proj, "--constraint", "CN-901", "--limit", "30"],
             0, "limit at most 30", None),
            ("--zone on the command line wins over the row's", ["--project", proj, "--constraint", "CN-900", "--zone", "NOPE"],
             2, "'NOPE'", None),
            ("--constraint with no such row", ["--project", proj, "--constraint", "CN-999"], 2,
             "not in design/constraints.csv", None),
            ("--constraint whose row names no zone", ["--project", proj, "--constraint", "CN-902"], 2, "names no zone", None),
            ("--constraint whose row has no limit", ["--project", proj, "--constraint", "CN-903"], 2, "give the limit", None),
            ("no board", ["--board", os.path.join(tmp, "none.kicad_pcb")] + Z + ["--limit", "21"], 2, "no board file", None),
        ]
        bad = 0
        for what, args, code, must, mustnot in cases:
            got, out = run(args)
            ok = got == code and must in out and (mustnot is None or mustnot not in out)
            bad += not ok
            print("%s  %s (exit %d, expected %d)" % ("pass" if ok else "FAIL", what, got, code))
            if not ok:
                print("    " + out.strip().replace("\n", "\n    "))
        print("test_zone_area: %d of %d cases as expected" % (len(cases) - bad, len(cases)))
        return 1 if bad else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
