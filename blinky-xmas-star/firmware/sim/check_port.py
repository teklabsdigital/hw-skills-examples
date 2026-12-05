#!/usr/bin/env python3
"""check_port.py - check the previewer's JavaScript port of the button and
app logic (sim/preview_port.js) against the real C code, tick by tick
(Python 3 standard library; runs the JavaScript with macOS's own
`osascript -l JavaScript`, nothing installed).

    python3 sim/check_port.py FRAMES.json sim/preview_port.js

FRAMES.json comes from sim/dump_frames.c: it holds the C traces of every
button scenario (taps, holds of 1-5 s, 1 ms either side of every 1 s mark
up to 20 s, 25 s, holds from sleep, random sequences).
"""
import json
import os
import shutil
import subprocess
import sys


def main():
    frames_path, port_path = sys.argv[1:3]
    data = json.load(open(frames_path, encoding="utf-8"))
    if shutil.which("osascript") is None:
        print("check_port: osascript not found (not macOS?); JavaScript port NOT checked")
        return 0
    payload = {"consts": data["consts"],
               "scenarios": [{k: s[k] for k in ("name", "start", "t0", "edges", "ticks")}
                             for s in data["scenarios"]]}
    script = (open(port_path, encoding="utf-8").read() +
              "\nvar DATA = " + json.dumps(payload) + ";\n" +
              "function run() {\n"
              "  var P = StarPort.make(DATA.consts);\n"
              "  return JSON.stringify(DATA.scenarios.map(function (s) { return P.runScenario(s); }));\n"
              "}\n")
    js = os.path.join(os.path.dirname(os.path.abspath(frames_path)), "check_port.js")
    with open(js, "w", encoding="utf-8") as f:
        f.write(script)
    r = subprocess.run(["osascript", "-l", "JavaScript", js], capture_output=True, text=True)
    if r.returncode != 0:
        print("check_port: osascript failed:\n" + r.stderr)
        return 1
    got = json.loads(r.stdout)
    bad = 0
    for s, g in zip(data["scenarios"], got):
        if s["trace"] != g:
            bad += 1
            if bad <= 5:
                first = next((i for i, (x, y) in enumerate(zip(s["trace"], g)) if x != y),
                             min(len(s["trace"]), len(g)))
                print(f"  differs: {s['name']}: C {s['trace'][first:first + 2]} "
                      f"JS {g[first:first + 2]}")
    n = len(data["scenarios"])
    ticks = sum(s["ticks"] for s in data["scenarios"])
    if bad or len(got) != n:
        print(f"check_port: {bad} of {n} scenarios differ: the JavaScript port is NOT faithful")
        return 1
    print(f"check_port: JavaScript port matches the C app/button code in all {n} scenarios "
          f"({ticks} ticks of 20 ms)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
