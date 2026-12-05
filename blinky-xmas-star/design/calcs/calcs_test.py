"""Planted faults for board_area.py and power_budget.py (WR-02): each check must fail on its fault and
pass without it. Written here (BR-02-20), standard library only. Run: python3 design/calcs/calcs_test.py"""
import contextlib
import importlib.util
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


results = []

area = load("board_area")
# BR-03-14: board_area reads the parts from the netlist; since BR-04-06 (DC-174) it sweeps the stem's length,
# the star being fixed at 125 mm (BR-04-07 brought this block to that sweep: FD-445)
# 1. as drawn: a length up to MAX_STEM meets the allowance, exit 0
results.append(("area: as drawn, a stem length meets the allowance", quiet(area.main) == 0))
# 2. planted fault: the sweep stops below the length that meets it, exit 1
keep_max = area.MAX_STEM
area.MAX_STEM = 80.0
results.append(("area: planted sweep end 80 mm is over", quiet(area.main) == 1))
area.MAX_STEM = keep_max
# 3. planted fault: a doubled set of stem parts needs a longer stem than the drawn one
drawn = area.parts()
stem = [p for p in drawn if p[1] == "stem"]
first = lambda plist: next(L for L in [40 + 5 * k for k in range(60)]
                           if 1 - area.used(plist, area.GAP) / area.stem_free(L)[0] >= area.ROUTING_ALLOWANCE)
results.append(("area: planted double parts need a longer stem", first(stem + stem) > first(stem)))
# 4. the gap is counted, and a courtyard is read from a footprint file
results.append(("area: gap counted", area.used(drawn, 1.0) > area.used(drawn, 0.0)))
cw = [c for r, m, fp, c in drawn if fp == "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm"]
results.append(("area: TSSOP-20 courtyard read as 7.70 x 7.00 mm", cw and abs(cw[0][0] - 7.70) < 0.01
                and abs(cw[0][1] - 7.00) < 0.01))
# 5. planted fault: a missing netlist stops with exit 2
keep = area.NETLIST
area.NETLIST = keep + ".missing"
results.append(("area: planted missing netlist exits 2", quiet(area.main) == 2))
area.NETLIST = keep
# 6. the floor plan (BR-04-10): design/floorplan.csv must match board_area.py's plan; planted faults: a table that
# differs, a designator with no zone, a zone line moved so a stem part has no stem zone
keep = area.FLOORPLAN
tmp = os.path.join(os.path.dirname(HERE), "..", ".hwtmp", "BR-04-10", "floorplan_planted.csv")
os.makedirs(os.path.dirname(tmp), exist_ok=True)
with open(keep) as f:
    text = f.read()
with open(tmp, "w") as f:
    f.write(text.replace("STAR_LEDS", "STAR_LED", 1))
area.FLOORPLAN = tmp
results.append(("area: planted floor-plan table that differs exits 1", quiet(area.main) == 1))
area.FLOORPLAN = keep
keep_zone = area.zone_of
area.zone_of = lambda ref: None if ref == "U901" else keep_zone(ref)
results.append(("area: planted part with no zone exits 1", quiet(area.main) == 1))
area.zone_of = keep_zone
results.append(("area: every part has a zone, the table matches", quiet(area.main) == 0))
zb = quiet(area.zone_budget, 95.0, drawn)
results.append(("area: every stem zone leaves room for routing",
                all(z[3] < 1.0 for z in zb) and len(zb) == 5))
keep_y = area.Y_MCU_BUCK
area.Y_MCU_BUCK = area.Y_LEDDRV_BUTTON + 2.0
zb2 = quiet(area.zone_budget, 95.0, drawn)
results.append(("area: planted 2 mm controller zone is over full", any(z[0] == "MCU" and z[3] > 1.0 for z in zb2)))
area.Y_MCU_BUCK = keep_y
# 7. bypass capacitors (DC-204): each named capacitor on its pin's net and in its IC's zone; planted faults: C901
# named on U901.5 (VSS, not +3V3), C701 put in the MCU zone, a planted bad row makes main exit 1
results.append(("area: bypass table holds as drawn", quiet(area.bypass_check) == []))
results.append(("area: planted C901 on U901.5 is found",
                any("U901.5" in b for b in quiet(area.bypass_check,
                                                 [("MCU", "C901", "U901.5", "+3V3", "planted", 1)]))))
results.append(("area: planted C701 in the MCU zone is found",
                any("C701" in b for b in quiet(area.bypass_check,
                                               [("MCU", "C701", "U701.5", "+5V", "planted", 1)]))))
keep_bp = area.bypass_check
area.bypass_check = lambda table=None: ["planted"]      # the table and its notes unchanged, so only this fails
results.append(("area: planted bypass problem exits 1", quiet(area.main) == 1))
area.bypass_check = keep_bp

budget = load("power_budget")
# 4. the +3V3 load is inside the LDO's 250 mA; planted fault: a 300 mA allowance passes it
results.append(("budget: +3V3 inside its limit", budget.three_v3() < budget.LIMITS["+3V3"]))
budget.I_MCU_ALLOW = 0.300
results.append(("budget: planted 300 mA on +3V3 is over", budget.three_v3() > budget.LIMITS["+3V3"]))
budget.I_MCU_ALLOW = 3.0e-3
# 5. planted fault: 150 LEDs at full white pass the polyfuse hold current
budget.LED_N = 150
full = budget.led_current(1.0, 2)
i_in = budget.V5[2] * full / budget.eff("12V", full) / budget.VIN_LOW
results.append(("budget: planted 150 LEDs over the fuse hold", i_in > budget.LIMITS["+VIN"]))

# BR-03-02: planted faults for buck_en.py, buck_fb.py, input_protection.py and buck_parts.py
en = load("buck_en")


def en_failing(**kw):
    """The names of the buck_en checks outside their limits, with planted values (restored after)."""
    saved = dict((k, getattr(en, k)) for k in kw)
    for k, v in kw.items():
        setattr(en, k, v)
    try:
        res = quiet(en.checks, None)
    finally:
        for k, v in saved.items():
            setattr(en, k, v)
    return [k for k, ok in res.items() if not ok]


bad_en = en_failing()
# as designed: the two items the report lists for a decision, and only those
results.append(("buck_en: as designed, only band and 24 V switch out",
                len(bad_en) == 2 and any("trip band" in k for k in bad_en) and any("25.2" in k for k in bad_en)))
results.append(("buck_en: main exits 1 while items are out", quiet(en.main) == 1))
# the band check can pass: planted narrow thresholds, pull-up and +VIN
results.append(("buck_en: planted narrow spread passes the band",
                not any("trip band" in k for k in en_failing(VEN_L=(1.09, 1.09, 1.09), I_ON=(5.5e-6,) * 3,
                                                             VIN=(11.6, 11.6, 11.6), TOL_TOP=0.0))))
results.append(("buck_en: planted 133 kOhm is not centred",
                any("centres" in k for k in en_failing(R_TOP=133e3))))
results.append(("buck_en: planted 1 MOhm top stops the 40 C start",
                any("40 C board" in k and "start" in k for k in en_failing(R_TOP=1e6))))
results.append(("buck_en: planted 100 kOhm top over the switch at 0 C",
                any("0 C board, +VIN 12.60" in k for k in en_failing(R_TOP=100e3))))
results.append(("buck_en: planted 50 kOhm top over the NTC current",
                any("TH201 current" in k for k in en_failing(R_TOP=50e3))))
fb = load("buck_fb")
results.append(("buck_fb: as designed passes", quiet(fb.main) == 0))
fb.INPUTS["r1"] = fb.tol(60.4e3, 1)          # planted: a top resistor that puts +5V above 5.5 V
results.append(("buck_fb: planted 60.4 kOhm fails", quiet(fb.main) == 1))
ip = load("input_protection")
results.append(("input_protection: as designed passes", quiet(ip.main) == 0))
ip.VC = 45.4                                 # planted: the SMAJ28A clamp of DC-088
results.append(("input_protection: planted 45.4 V clamp fails", quiet(ip.main) == 1))
ip.VC = 38.9
ip.I_HOLD = {0: 0.40, 20: 0.35, 40: 0.30}    # planted: a 0.35 A fuse below the load
results.append(("input_protection: planted 0.30 A hold fails", quiet(ip.main) == 1))
bp = load("buck_parts")
results.append(("buck_parts: as designed passes", quiet(bp.main) == 0))
bp.I_SAT = 3.2                               # planted: the FNR6045S100MT saturation of DC-086
results.append(("buck_parts: planted 3.2 A saturation fails", quiet(bp.main) == 1))

# BR-03-08: planted faults for ldo_3v3.py, button.py and led_data.py
sys.path.insert(0, HERE)
ldo = load("ldo_3v3")
results.append(("ldo_3v3: as designed passes", quiet(ldo.main) == 0))
ldo.I_MCU = (1.9e-3, 4.5e-3, 0.25)           # planted: a 250 mA load is over 80 % of IOUT(MAX)
results.append(("ldo_3v3: planted 250 mA load fails", quiet(ldo.main) == 1))
ldo.I_MCU = (1.9e-3, 4.5e-3, 6.3e-3)
ldo.INPUTS["vspec"] = (3.201, 3.3, 3.6)      # planted: a rail that reaches past the microcontroller's 3.6 V
results.append(("ldo_3v3: planted 3.6 V output fails", quiet(ldo.main) == 1))
btn = load("button")
results.append(("button: as designed passes", quiet(btn.main) == 0))
btn.R_SERIES = 100.0                         # planted: 100 ohm, so glitches under 1 ms pass the filter
results.append(("button: planted 100 ohm series fails", quiet(btn.main) == 1))
btn.R_SERIES = 10e3
btn.R_PULL = 1e6                             # planted: a 1 MOhm pull-up, too weak against the leakage
results.append(("button: planted 1 MOhm pull-up fails", quiet(btn.main) == 1))
btn.R_PULL = 10e3
btn.VRWM_ESD = 3.3                           # planted: a 3.3 V stand-off diode below the rail's maximum
results.append(("button: planted 3.3 V stand-off fails", quiet(btn.main) == 1))
led = load("led_data")
results.append(("led_data: as designed passes", quiet(led.main) == 0))
led.R_PULLDOWN = 100e3                       # planted: 100 kOhm cannot hold A low against the leakage
results.append(("led_data: planted 100 kOhm pull-down fails", quiet(led.main) == 1))
led.R_PULLDOWN = 10e3
led.R_SERIES = 2.2e3                         # planted: 2.2 kOhm slows the DIN edge past 10 % of T0H
results.append(("led_data: planted 2.2 kOhm series fails", quiet(led.main) == 1))
led.R_SERIES = 510.0
led.DICC = 30e-3                             # planted: 30 mA extra supply current puts U701 over 125 mW
results.append(("led_data: planted 30 mA dICC over the power", quiet(led.main) == 1))
led.DICC = 1.5e-3

# BR-03-10: planted faults for the resized button filter (DC-158), led_chain.py and mcu_supply.py
btn.C_FILTER = 100e-9                        # planted: the old 100 nF, a time constant under the 10 ms bounce
results.append(("button: planted 100 nF misses the 10 ms bounce", quiet(btn.main) == 1))
btn.C_FILTER = 10e-6                         # planted: 10 uF, the release seen too late for a second press
results.append(("button: planted 10 uF release too slow", quiet(btn.main) == 1))
btn.C_FILTER = 2.2e-6
chain = load("led_chain")
results.append(("led_chain: as designed passes", quiet(chain.main) == 0))
chain.SPI_DIV = 6                            # planted: 8 MHz SPI, a 1.0 us code period under 1.20 us
results.append(("led_chain: planted 8 MHz code fails", quiet(chain.main) == 1))
chain.SPI_DIV = 8
chain.ZERO_BITS = 3                          # planted: a 0 code of 3 bits high, T0H 0.5 us over 0.40 us
results.append(("led_chain: planted 3-bit zero fails", quiet(chain.main) == 1))
chain.ZERO_BITS = 2
chain.R_END = 2.2e3                          # planted: 2.2 kOhm R2, the chain-end edge too slow to read
results.append(("led_chain: planted 2.2 kOhm R2 fails", quiet(chain.main) == 1))
chain.R_END = 510.0
mcu = load("mcu_supply")
results.append(("mcu_supply: as designed passes", quiet(mcu.main) == 0))
mcu.R_PA12 = 100e3                           # planted: 100 kOhm cannot hold PA12 high against the leakage
results.append(("mcu_supply: planted 100 kOhm PA12 pull fails", quiet(mcu.main) == 1))
mcu.R_PA12 = 10e3
mcu.BOR[4] = ((2.80, 3.15), (2.70, 2.90))    # planted: a BOR level rising above +3V3 min
results.append(("mcu_supply: planted BOR above VDD min fails", quiet(mcu.main) == 1))
mcu.BOR[4] = ((2.80, 3.00), (2.70, 2.90))
mcu.T_BOARD = 104.0                          # planted: a 104 C board puts TJ over 105 C
results.append(("mcu_supply: planted 104 C board fails", quiet(mcu.main) == 1))
mcu.T_BOARD = 55.0

# BR-03-14: planted faults for thermal.py and buck_cin.py
th = load("thermal")
results.append(("thermal: as designed passes", quiet(th.main) == 0))
th.THETA_AP64200 = 300.0                     # planted: a 300 C/W package puts the AP64200 over 160 C
results.append(("thermal: planted 300 C/W fails", quiet(th.main) == 1))
th.THETA_AP64200 = 45.0
cin = load("buck_cin")
# BR-03-15: six capacitors (DC-169) meet 20 uF effective at 12.6 V; the planted faults must fail
results.append(("buck_cin: six 10 uF as designed pass", quiet(cin.main) == 0))
cin.NEED = 30e-6                             # planted: a 30 uF need is not met by the six (23.9 uF)
results.append(("buck_cin: planted 30 uF need fails", quiet(cin.main) == 1))
cin.NEED = 20e-6
cin.TOL = 0.30                               # planted: a -30 % tolerance leaves 18.6 uF
results.append(("buck_cin: planted -30 % tolerance fails", quiet(cin.main) == 1))
cin.TOL = 0.10
results.append(("buck_cin: effective() four under, six over 20 uF",
                cin.effective(4)[1] < 20e-6 <= cin.effective(6)[1]))
# BR-05-06 (FD-723): C214, the 100 nF HF capacitor at U201 VIN (DC-272, DC-274), is listed apart, not counted as
# bulk, and every capacitor on +VIN is named in the output; an unknown capacitor on +VIN stops the check
kinds = dict((r, k) for r, _m, _v, _w, k in cin.classify(cin.all_caps()))
results.append(("buck_cin: C214 listed apart as HF, six bulk counted",
                kinds.get("C214") == "hf" and sorted(r for r, k in kinds.items() if k == "bulk") ==
                ["C201", "C202", "C210", "C211", "C212", "C213"] and kinds.get("C101") == "not fitted"))
out = io.StringIO()
with contextlib.redirect_stdout(out):
    code = cin.main()
named = [r for r, _m, _v, _f, _g in cin.all_caps() if ("  %s " % r) not in out.getvalue()]
results.append(("buck_cin: every +VIN capacitor named, exit 0", code == 0 and not named))
keep_all = cin.all_caps
cin.all_caps = lambda: keep_all() + [("C299", "GRM188R61H105KA", "1uF", True, True)]   # planted: an unknown cap
results.append(("buck_cin: planted unknown +VIN capacitor exits 2", quiet(cin.main) == 2))
cin.all_caps = lambda: [c for c in keep_all() if c[0] != "C201"] + [("C201", "CC0805KRX7R9BB104", "100nF",
                                                                     True, True)]   # planted: bulk part swapped
results.append(("buck_cin: planted 100 nF in a bulk place not counted, fails",   # five bulk: 19.9 uF
                len(cin.input_caps()) == 5 and quiet(cin.main) == 1))
cin.all_caps = lambda: [c for c in keep_all() if c[0] not in ("C210", "C211", "C212", "C213")]  # planted: two left
results.append(("buck_cin: planted two bulk capacitors fails", quiet(cin.main) == 1))
cin.all_caps = keep_all

bad =[n for n, ok in results if not ok]
for n, ok in results:
    print("%-48s %s" % (n, "pass" if ok else "FAIL"))
sys.exit(1 if bad else 0)
