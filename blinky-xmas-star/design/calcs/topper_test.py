"""Planted faults for the tree-topper calcs (BR-04-04, WR-02): each check must fail on the fault it should catch,
and pass on the design as it is (thermal_topper.py fails on the design as it is: TH201 on the stem, finding F1).
Written here (BR-04-04), standard library only. Run: python3 design/calcs/topper_test.py (exit 1 if a test fails)
"""
import contextlib
import io
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import topper_5v  # noqa: E402
import topper_data  # noqa: E402
import thermal_topper  # noqa: E402


def run(mod):
    with contextlib.redirect_stdout(io.StringIO()):
        return mod.main()


def main():
    results = []

    def expect(name, got, want):
        results.append(got == want)
        print("%-64s exit %d, expected %d: %s" % (name, got, want, "ok" if got == want else "TEST FAILED"))

    expect("topper_5v as designed", run(topper_5v), 0)
    keep = dict(topper_5v.W_PROPOSED)
    # BR-04-12: the rings of DC-181 became DC-201's two planes; the faults are now on the planes
    topper_5v.W_PROPOSED["star +5V plane"] = 0.05e-3          # fault: the +5V plane necked to a hair
    expect("topper_5v, planted: +5V plane necked to 0.05 mm (drop over)", run(topper_5v), 1)
    topper_5v.W_PROPOSED.update(keep)
    topper_5v.W_PROPOSED["star GND plane"] = 0.05e-3          # fault: the GND return necked to a hair
    expect("topper_5v, planted: GND plane necked to 0.05 mm (drop over)", run(topper_5v), 1)
    topper_5v.W_PROPOSED.update(keep)
    topper_5v.FEED = "open"                                   # both planes cut once beside the feed: still inside
    expect("topper_5v, planted pass: planes cut once at full width", run(topper_5v), 0)
    topper_5v.W_PROPOSED["star +5V plane"] = 0.3e-3           # fault: cut and thinned to a 0.3 mm strip
    topper_5v.W_PROPOSED["star GND plane"] = 0.3e-3
    expect("topper_5v, planted: planes cut once and 0.3 mm wide", run(topper_5v), 1)
    topper_5v.W_PROPOSED.update(keep)
    topper_5v.FEED = "closed"
    keep_c = topper_5v.C_LED_EACH
    topper_5v.C_LED_EACH = 1e-9                               # fault: the LED capacitors left out
    expect("topper_5v, planted: no LED decoupling (dip over the target)", run(topper_5v), 1)
    topper_5v.C_LED_EACH = keep_c

    expect("topper_data as designed", run(topper_data), 0)
    keep_r = topper_data.R702
    topper_data.R702 = (60.0, 60.0, 60.0)                     # fault: series resistor below the line's Z0
    expect("topper_data, planted: 60 ohm series resistor (below Z0)", run(topper_data), 1)
    topper_data.R702 = (5.1e3, 5.1e3, 5.1e3)                  # fault: 5.1 kOhm, edges too slow
    expect("topper_data, planted: 5.1 kOhm series resistor (T0H moved)", run(topper_data), 1)
    topper_data.R702 = keep_r

    expect("thermal_topper as designed (TH201 on the stem: F1)", run(thermal_topper), 1)
    keep_h = thermal_topper.H
    thermal_topper.H = (40.0, 40.0, 40.0)                     # a fan-cooled board: the star stays cool
    expect("thermal_topper, planted pass: forced air h 40 W/m2K", run(thermal_topper), 0)
    thermal_topper.H = keep_h

    # BR-04-07: the hollow star's frame (board_area.py frame check) and its effect on the heat figures
    import board_area
    expect("board_area as designed (10 mm frame holds the stack)", run(board_area), 0)
    keep_f = board_area.FRAME_WIDTH
    board_area.FRAME_WIDTH = 9.0                              # fault: under DC-189's 10 mm floor
    expect("board_area, planted: 9 mm frame (under the floor)", run(board_area), 1)
    board_area.FRAME_WIDTH = 11.0                             # fault: wider than the narrowest that holds
    expect("board_area, planted: 11 mm frame (not the narrowest)", run(board_area), 1)
    board_area.FRAME_WIDTH = keep_f
    board_area.STACK_INNER.append(("planted 5 mm lane", 5.0, "test"))   # fault: the stack no longer fits 10 mm
    expect("board_area, planted: stack of 11.1 mm in a 10 mm frame", run(board_area), 1)
    board_area.STACK_INNER.pop()
    keep_s = thermal_topper.STAR_FACE
    thermal_topper.STAR_FACE = 4848e-6                        # the solid star: the cap check passes again
    thermal_topper.H = (40.0, 40.0, 40.0)
    expect("thermal_topper, planted pass: solid star, forced air", run(thermal_topper), 0)
    thermal_topper.H = keep_h
    thermal_topper.STAR_FACE = keep_s
    failed = results.count(False)
    print("tests: %d, failed: %d" % (len(results), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
