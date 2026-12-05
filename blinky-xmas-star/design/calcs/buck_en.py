"""Worst case: the AP64200 enable divider on BUCK_EN with the heat-guard thermistor as its whole low leg
(DC-138): R205 from +VIN to EN, TH201 (HNTC0805-104F4250FB) from EN to GND, R206 a not-fitted position
beside TH201, C209 the filter. Serves: FR-05, QC-08 (heat guard, DC-132, DC-138). Rows: DS-009, DS-010,
DS-018, DS-019, DS-020, DS-021, DS-033, DS-035, DS-037, DS-038, DS-042, DS-044, DS-045, DS-125, DS-151 to
DS-154, DS-1002 (MSK12C02); the HNTC0805-104F4250FB R-T chart (pages 5 to 8) and page 2.

Written here (BR-03-02), standard library only, with hwskills/worstcase.py. The thermistor's resistance
is read at run time from the R-T chart in datasheets/HNTC0805-104F4250FB.txt (minimum, typical and maximum
resistance at each whole degree), so no figure of it is typed here. The generator and the sheet comments
read R_TOP and C_EN from this file, so a value is set in one place only.
Decisions: DC-071, DC-079 (the switch pulls EN to GND for off), DC-085 (EN never tied to VIN), DC-125
(divider and filter), DC-132 and DC-138 (thermistor as the low leg, trip window 62 to 70 C), DC-057
(80 % voltage derating).

Run: python3 design/calcs/buck_en.py   (exit 1 when any check is outside its limit; each check is printed)
"""
import itertools
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, "hwskills"))
from worstcase import tol  # noqa: E402

NTC_FILE = os.path.join(HERE, os.pardir, os.pardir, "datasheets", "HNTC0805-104F4250FB.txt")

R_TOP = 178e3      # R205, RC0805FR-07178KL 1 % (design/parts.csv): the E96 value that centres the trip band
C_EN = 100e-9      # C209, CC0805KRX7R9BB104 (design/parts.csv): noise filter on the long line to the switch
TOL_TOP = 1.0      # percent

ADAPTOR = (11.4, 12.0, 12.6)   # 12 V adaptor +/-5 % (own figure, TC-027; the coordinator's 11.4 to 12.6 V)
VF = (0.0, 0.40, 0.55)         # D101 SS34 forward drop: max 0.55 V at 3 A (DS-876); no minimum published, so 0;
                               # 0.40 V is an own nominal, not from the datasheet
VIN = (ADAPTOR[0] - VF[2], ADAPTOR[1] - VF[1], ADAPTOR[2] - VF[0])   # +VIN at the divider, the cautious range
VIN_24 = 24.0 * 1.05           # a regulated 24 V adaptor at +5 %, the survive case (DC-067, DC-111)

VEN_H = (1.03, 1.18, 1.25)     # DS-019: typ 1.18, max 1.25; no minimum published, bounded below by VEN_L min (reading)
VEN_L = (1.03, 1.09, 1.25)     # DS-020: min 1.03, typ 1.09; no maximum published, bounded above by VEN_H max (reading)
I_OFF = (1.0e-6, 1.5e-6, 2.0e-6)   # EN pull-up below the threshold, I1: DS-021 (IEN at VEN = 1 V)
I_ON = (3.0e-6, 5.5e-6, 8.0e-6)    # EN pull-up above the threshold, I1 + I2: DS-125 gives 5.5 uA typical only;
                                   # the range is an own bound (I1 range of DS-021 plus I2 4 uA typ, DS-017, +/-50 %)
TRIP_WINDOW = (62.0, 70.0)     # DC-138: 62 C (FD-223, board at 40 C ambient at the night cap) to 70 C (DS-818, DS-1000)
TRIP_TARGET = 66.0             # DC-138 nominal
START_AT = (0.0, 40.0)         # the rail must turn on at these board temperatures (0 to 40 C ambient, DC-067)
SWITCH_V = 12.0                # MSK12C02 "Ratings: 12V DC, 50mA" (DS-1002)
SWITCH_I = 0.050
DERATE = 0.8                   # DC-057
NTC_I_MAX = 0.14e-3            # permissible operating current, HNTC p2
NTC_DISS = 2.0e-3              # thermal dissipation constant, W/C, HNTC p2
E96 = [100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143, 147, 150, 154, 158, 162,
       165, 169, 174, 178, 182, 187, 191, 196, 200, 205, 210, 215, 221, 226, 232, 237, 243, 249, 255, 261, 267,
       274, 280, 287, 294, 301, 309, 316, 324, 332, 340, 348, 357, 365, 374, 383, 392, 402, 412, 422, 432, 442,
       453, 464, 475, 487, 499, 511, 523, 536, 549, 562, 576, 590, 604, 619, 634, 649, 665, 681, 698, 715, 732,
       750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976]

LEFT_OUT = ["EN internal clamp voltage and current above 1.5 V (not published, DS-204, FD-070)",
            "VEN_H minimum and VEN_L maximum (not published; bounded by each other)",
            "I_ON minimum and maximum (typical only, DS-125; own +/-50 % bound on I2)",
            "D101 forward drop minimum (not published; 0 V taken)",
            "thermistor drift: dR25 up to 5 % after the 1000 h tests (HNTC p3), not in the band",
            "the board temperature at the thermistor against ambient (layout, ST6)",
            "resistor temperature coefficient"]


def ntc_table(path=NTC_FILE):
    """{temperature C: (R min, R typ, R max) in ohm} from the R-T chart of the datasheet text."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^(-?\d+) ([\d.]+) ([\d.]+) ([\d.]+) [\d.]+% [\d.]+$", line.strip())
            if m:
                out[int(m.group(1))] = tuple(float(m.group(i)) * 1e3 for i in (2, 3, 4))
    if len(out) != 166 or min(out) != -40 or max(out) != 125:
        raise SystemExit("buck_en: the R-T chart read from %s has %d rows (%s to %s); expected -40 to 125 C"
                         % (path, len(out), min(out or [0]), max(out or [0])))
    return out


NTC = ntc_table()
COL = {"min": 0, "typ": 1, "max": 2}


def r_ntc(t, col):
    """NTC resistance at t C on one curve of the chart, log-linear between whole degrees."""
    a = int(math.floor(t))
    if a == t:
        return NTC[a][COL[col]]
    ra, rb = NTC[a][COL[col]], NTC[a + 1][COL[col]]
    return math.exp(math.log(ra) + (t - a) * (math.log(rb) - math.log(ra)))


def t_ntc(r, col):
    """Temperature in C at which one curve of the chart passes the resistance r (-999 or 999 off the chart)."""
    ts = sorted(NTC)
    for a, b in zip(ts, ts[1:]):
        ra, rb = NTC[a][COL[col]], NTC[b][COL[col]]
        if ra >= r >= rb:
            return a + (math.log(ra) - math.log(r)) / (math.log(ra) - math.log(rb))
    return -999.0 if r > NTC[ts[0]][COL[col]] else 999.0      # off the chart: below -40 C or above 125 C


def rb_trip(vin, ven_l, i_on, rt):
    """Low-leg resistance at which EN falls to VEN_L (comparator on, I1 + I2 flow): the hot trip.
    From (VIN - VEN)/Rt + I = VEN/Rb."""
    return ven_l * rt / (vin - ven_l + i_on * rt)


def rb_start(vin, ven_h, i_off, rt):
    """Low-leg resistance above which EN rises past VEN_H (comparator off, I1 only): the start and the restart."""
    return ven_h * rt / (vin - ven_h + i_off * rt)


def v_en(vin, rt, rb, i):
    """EN voltage with the switch open: (VIN / Rt + I) * (Rt || Rb)."""
    return (vin / rt + i) * (rt * rb / (rt + rb))


def trip_band(r_top, vin=None):
    """(coolest, nominal, hottest) trip temperature over every corner: +VIN, VEN_L, I_ON, R205, NTC curve."""
    vin = VIN if vin is None else vin
    rt = tol(r_top, TOL_TOP)
    temps = []
    for v, vl, i, r, col in itertools.product((vin[0], vin[2]), (VEN_L[0], VEN_L[2]), (I_ON[0], I_ON[2]),
                                              (rt[0], rt[2]), ("min", "max")):
        temps.append(t_ntc(rb_trip(v, vl, i, r), col))
    nominal = t_ntc(rb_trip(vin[1], VEN_L[1], I_ON[1], rt[1]), "typ")
    return min(temps), nominal, max(temps)


def restart_band(r_top, vin=None):
    """(coolest, hottest) board temperature at which a tripped rail turns on again (EN back above VEN_H)."""
    vin = VIN if vin is None else vin
    rt = tol(r_top, TOL_TOP)
    temps = [t_ntc(rb_start(v, vh, i, r), col)
             for v, vh, i, r, col in itertools.product((vin[0], vin[2]), (VEN_H[0], VEN_H[2]), (I_OFF[0], I_OFF[2]),
                                                       (rt[0], rt[2]), ("min", "max"))]
    return min(temps), max(temps)


def centring_value(vin=None):
    """The E96 value of R205 whose worst-case trip band is centred nearest TRIP_TARGET."""
    best = None
    for d in (1e3, 1e4, 1e5):
        for e in E96:
            lo, _, hi = trip_band(e * d, vin)
            err = abs((lo + hi) / 2 - TRIP_TARGET)
            if best is None or err < best[0]:
                best = (err, e * d, lo, hi)
    return best[1:]


def checks(r_top=None, out=print):
    """Every check, printed; returns {name: ok}."""
    r_top = R_TOP if r_top is None else r_top
    rt = tol(r_top, TOL_TOP)
    res = {}

    def line(name, value, limit, ok):
        out("%-66s %-26s limit %-18s %s" % (name, value, limit, "inside" if ok else "OUTSIDE"))
        res[name] = ok

    out("R205 %.0f kOhm +/-%.0f %%; TH201 HNTC0805-104F4250FB, R-T chart min/typ/max (p5 to p8); R206 not fitted"
        % (r_top / 1e3, TOL_TOP))
    out("+VIN at the divider %.2f to %.2f V (adaptor %.1f to %.1f V less D101 0 to %.2f V)"
        % (VIN[0], VIN[2], ADAPTOR[0], ADAPTOR[2], VF[2]))
    lo, nom, hi = trip_band(r_top)
    line("trip band, board temperature at TH201 (C), +VIN %.2f to %.2f V" % (VIN[0], VIN[2]),
         "%.1f / %.1f / %.1f" % (lo, nom, hi), "%.0f to %.0f" % TRIP_WINDOW,
         TRIP_WINDOW[0] <= lo and hi <= TRIP_WINDOW[1])
    out("    band width %.1f K against the window's %.0f K; centre %.1f C" % (hi - lo, TRIP_WINDOW[1] - TRIP_WINDOW[0],
                                                                         (lo + hi) / 2))
    lo2, _, hi2 = trip_band(r_top, ADAPTOR)
    out("    with +VIN taken as the adaptor's %.1f to %.1f V (no diode drop): %.1f to %.1f C"
        % (ADAPTOR[0], ADAPTOR[2], lo2, hi2))
    c_val, c_lo, c_hi = centring_value()
    line("R205 is the E96 value that centres the band on %.0f C" % TRIP_TARGET,
         "%.0f kOhm (band %.1f to %.1f)" % (c_val / 1e3, c_lo, c_hi), "%.0f kOhm" % (r_top / 1e3),
         abs(c_val - r_top) < 1.0)
    for what, vl, i in (("VEN_L", VEN_L, I_ON),):
        parts = []
        for name, a, b in (("+VIN", (VIN[0], VIN[2]), None), ("VEN_L", (vl[0], vl[2]), None),
                           ("I_ON", (i[0], i[2]), None), ("R205", (rt[0], rt[2]), None)):
            args = {"+VIN": ADAPTOR[1], "VEN_L": vl[1], "I_ON": i[1], "R205": rt[1]}
            ts = []
            for x in a:
                args[name] = x
                ts.append(t_ntc(rb_trip(args["+VIN"], args["VEN_L"], args["I_ON"], args["R205"]), "typ"))
            parts.append("%s %.1f K" % (name, abs(ts[1] - ts[0])))
        parts.append("NTC curve %.1f K" % (2 * 0.74))
        out("    spread by input alone (others nominal): " + ", ".join(parts) + " (NTC: +/-0.74 C at 66 C, HNTC p7)")
    r_lo, r_hi = restart_band(r_top)
    out("    after a trip the rail turns on again when the board cools to %.1f to %.1f C (EN above VEN_H, I1 only)"
        % (r_lo, r_hi))
    for t in START_AT:
        en = v_en(VIN[0], rt[2], r_ntc(t, "min"), I_OFF[0])
        line("EN at a %.0f C board, +VIN %.2f V, switch open: start (V)" % (t, VIN[0]), "%.2f" % en,
             "> VEN_H max %.2f" % VEN_H[2], en > VEN_H[2])
    for t in (0.0, 25.0):
        en = v_en(VIN[2], rt[0], r_ntc(t, "max"), I_ON[2])
        line("EN at a %.0f C board, +VIN %.2f V: the open switch's voltage (V)" % (t, VIN[2]), "%.2f" % en,
             "<= %.1f (DC-057)" % (SWITCH_V * DERATE), en <= SWITCH_V * DERATE)
    en24 = v_en(VIN_24, rt[0], r_ntc(0.0, "max"), I_ON[2])
    line("EN at a 0 C board, +VIN %.1f V (24 V adaptor, DC-111): open switch (V)" % VIN_24, "%.2f" % en24,
         "<= %.1f (DC-057)" % (SWITCH_V * DERATE), en24 <= SWITCH_V * DERATE)
    out("    and at 25 C: %.2f V; the 24 V trip moves to %.1f to %.1f C"
        % (v_en(VIN_24, rt[0], r_ntc(25.0, "max"), I_ON[2]), *trip_band(r_top, (VIN_24 * 0.95 / 1.05 - VF[2], 24.0 - VF[1],
                                                                                 VIN_24))[::2]))
    i_sw = VIN[2] / rt[0]
    line("switch contact current when closed, +VIN %.2f V (mA)" % VIN[2], "%.3f" % (i_sw * 1e3),
         "< %.0f (DS-1002, DC-057)" % (SWITCH_I * DERATE * 1e3), i_sw < SWITCH_I * DERATE)
    out("    off-state current with the switch closed (EN at GND, TH201 shorted): %.0f uA at %.2f V, %.0f uA at "
        "%.1f V (R205 only; plus ISHDN 1 uA typical, DS-025)"
        % (VIN[0] / rt[0] * 1e6, VIN[0], VIN_24 / rt[0] * 1e6, VIN_24))
    i_ntc = max(VIN[2] / (rt[0] + r_ntc(t, "min")) for t in range(0, 71))
    line("TH201 current, 0 to 70 C, switch open (mA)", "%.3f" % (i_ntc * 1e3),
         "< %.2f (HNTC p2)" % (NTC_I_MAX * 1e3), i_ntc < NTC_I_MAX)
    r_trip = r_ntc(TRIP_TARGET, "typ")
    p = (VIN[2] / (rt[0] + r_trip)) ** 2 * r_trip
    out("    self-heating at the trip: %.0f uW, %.3f K at 2.0 mW/C (HNTC p2)" % (p * 1e6, p / NTC_DISS))
    for t in (0.0, 25.0, 40.0):
        von = VEN_H[2] * (1 + rt[2] / r_ntc(t, "min")) - I_OFF[0] * rt[2]
        out("    VON on +VIN at a %2.0f C board (worst): %.2f V; the AP64200 also needs VIN above its UVLO (DS-153)"
            % (t, von))
    tau = C_EN * rt[1] * r_ntc(25.0, "typ") / (rt[1] + r_ntc(25.0, "typ"))
    out("    EN filter time constant (R205 || TH201 at 25 C) * C209: %.2f ms" % (tau * 1e3))
    return res


def main():
    res = checks()
    out = print
    out("")
    out("Trip equation (the chart's R_NTC(T) curve min/typ/max gives T):")
    out("  R_NTC_trip = VEN_L * R205 / (+VIN - VEN_L + I_ON * R205)          EN falls to VEN_L")
    out("  R_NTC_restart = VEN_H * R205 / (+VIN - VEN_H + I_OFF * R205)      EN rises past VEN_H")
    out("  coolest trip: +VIN low, VEN_L max, I_ON min, R205 min, NTC R min; hottest: the opposite corners")
    out("left out: " + "; ".join(LEFT_OUT))
    bad = [k for k, ok in res.items() if not ok]
    out("")
    out("result: %s" % ("all inside their limits" if not bad else "OUTSIDE: " + "; ".join(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
