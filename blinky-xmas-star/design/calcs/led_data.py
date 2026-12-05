"""Worst case: the LED data path of the LED data buffer frame: the microcontroller's 3.3 V output into
U701 74AHCT1G125GV input A, held low in reset by R701; U701 output Y on +5V through R702 (series R1 of the
SK6805MICRO-J application, about 500 ohm) into DIN of the first LED. Serves FR-01; DC-094, DC-106, DC-107.
Rows: 74AHCT1G125: DS-773 (VCC 4.5 to 5.5 V), DS-774 (VI 0 to 5.5 V), DS-777 (20 ns/V), DS-778 (VIH 2.0 V),
DS-779 (VIL 0.8 V), DS-780 (VOH 4.4 V at 50 uA, VCC 4.5 V), DS-781 (VOH 3.8 V at 8 mA, -40 to 85 C), DS-782
(VOL 0.1 V at 50 uA), DS-785 (II 1.0 uA), DS-766 (IO 25 mA), DS-790 (tpd 8.5 ns at 50 pF), DS-770 (Ptot 250 mW),
DS-787 (dICC 1.5 mA), DS-795 and DS-796 (CPD 11 pF typical, PD equation);
SK6805MICRO-J: DS-622 (VIH 0.65 VDD), DS-623 (VIL 0.3 VDD), DS-629 (T0H 0.25 us min), DS-639 (R1 about 500 ohm),
DS-644 (no input capacitance published); STM32C011F6P6 staged rows electrical-75 (VOH VDD - 0.45 V and VOL
0.45 V at 4 mA), electrical-66 (pad leakage 10.6 uA).

Written here (BR-03-08), standard library only. The generator reads R_PULLDOWN and R_SERIES from here.
Run: python3 design/calcs/led_data.py   (exit 1 when a check is outside its limit)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, "hwskills"))
sys.path.insert(0, HERE)
from worstcase import tol, extremes  # noqa: E402
import ldo_3v3  # noqa: E402
import buck_fb  # noqa: E402

R_PULLDOWN = 10e3      # R701, 10 kOhm (the user's default pull, DC-057), 1 %
R_SERIES = 510.0       # R702, 510 ohm 1 % (E24 value nearest DS-639's 'about 500 ohms')
V33 = extremes(ldo_3v3.result, ldo_3v3.INPUTS)[:3]
V5 = extremes(buck_fb.result, buck_fb.INPUTS)[:3]
MCU_VOH_DROP = 0.45    # staged electrical-75: VOH >= VDD - 0.45 V at 4 mA
MCU_VOL = 0.45         # same row
MCU_LEAK = 10.6e-6     # staged electrical-66 (typical taken as maximum)
BUF_VIH, BUF_VIL = 2.0, 0.8          # DS-778, DS-779
BUF_II = 1.0e-6                      # DS-785, -40 to 85 C
BUF_VOH_LIGHT = 4.4                  # DS-780 at VCC 4.5 V, IO -50 uA (the LED input draws far less)
BUF_VOL_LIGHT = 0.1                  # DS-782
LED_VIH_K, LED_VIL_K = 0.65, 0.30    # DS-622, DS-623
C_DIN = 15e-12         # own figure: LED DIN input plus a short track (DS-644: none published)
T0H_MIN = 0.25e-6      # DS-629
TPD_MAX = 8.5e-9       # DS-790, CL 50 pF, -40 to 85 C
CPD = 11e-12           # DS-795, typical only (no maximum published)
F_DATA = 1.0e6         # own bound: the LED data toggles at most once per bit of about 1.2 us; 1 MHz is cautious
BUF_DROP_MAX = 1.5     # VCC 5.12 V less VOH: DS-781 gives VOH 3.70 V at 8 mA (VCC 4.5 V, to 125 C): 0.8 V; 1.5 V own bound
DICC = 1.5e-3          # DS-787, A at 3.4 V
PTOT = 0.250           # DS-770
LEFT_OUT = ["LED DIN input capacitance (own 15 pF, DS-644)", "track length to the first LED (board stage)",
            "VOH at VCC above 4.5 V (the datasheet gives 4.5 V only; the 4.5 V figure is used)",
            "microcontroller output edge time (fast against 20 ns/V; not in a table read here)",
            "CPD maximum (typical only, DS-795)"]


def main():
    fails = []

    def line(name, value, limit, ok):
        print("%-60s %s  limit %s  %s" % (name, value, limit, "inside" if ok else "OUTSIDE"))
        if not ok:
            fails.append(name)

    voh = V33[0] - MCU_VOH_DROP
    line("buffer input high: microcontroller VOH at +3V3 min", "%.3f V" % voh, ">= VIH %.1f V (DS-778)" % BUF_VIH,
         voh >= BUF_VIH)
    print("  margin %.3f V; R701 draws %.2f mA from the pin when high" % (voh - BUF_VIH, V33[2] / R_PULLDOWN * 1e3))
    line("buffer input low: microcontroller VOL", "%.3f V" % MCU_VOL, "<= VIL %.1f V (DS-779)" % BUF_VIL,
         MCU_VOL <= BUF_VIL)
    hold = tol(R_PULLDOWN, 1)[2] * (MCU_LEAK + BUF_II)
    line("A held by R701 while the pin floats in reset (leakage x R)", "%.3f V" % hold,
         "<= VIL %.1f V (DS-779)" % BUF_VIL, hold <= BUF_VIL)
    print("  margin %.3f V" % (BUF_VIL - hold))
    line("A at most +3V3 max", "%.3f V" % V33[2], "<= VI max 5.5 V (DS-774)", V33[2] <= 5.5)
    led_vih = LED_VIH_K * V5[2]
    line("first LED DIN high: buffer VOH (VCC 4.5 V figure)", "%.2f V" % BUF_VOH_LIGHT,
         ">= 0.65 VDD = %.2f V at +5V max (DS-622)" % led_vih, BUF_VOH_LIGHT >= led_vih)
    print("  margin %.2f V" % (BUF_VOH_LIGHT - led_vih))
    led_vil = LED_VIL_K * V5[0]
    line("first LED DIN low: buffer VOL", "%.2f V" % BUF_VOL_LIGHT, "<= 0.3 VDD = %.2f V at +5V min (DS-623)" % led_vil,
         BUF_VOL_LIGHT <= led_vil)
    r = tol(R_SERIES, 1)[2]
    t_edge = 2.2 * r * C_DIN
    line("DIN edge 10 to 90 % through R702 (2.2 R C)", "%.1f ns" % (t_edge * 1e9),
         "<= 10 %% of T0H min = %.0f ns (own, DS-629)" % (0.1 * T0H_MIN * 1e9), t_edge <= 0.1 * T0H_MIN)
    i_short = V5[2] / tol(R_SERIES, 1)[0]
    line("Y current into a shorted DIN through R702", "%.1f mA" % (i_short * 1e3), "<= IO 25 mA (DS-766)",
         i_short <= 25e-3)
    # DS-796: PD = CPD x VCC^2 x fi + CL x VCC^2 x fo, plus the static share of a shorted DIN and the dICC of A
    pd_dyn = (CPD + C_DIN) * V5[2] ** 2 * F_DATA
    pd = pd_dyn + i_short * BUF_DROP_MAX + DICC * V5[2]
    line("U701 dissipation, dynamic (DS-796) + shorted DIN + dICC", "%.1f mW" % (pd * 1e3),
         "<= 50 %% of Ptot %.0f mW = %.0f mW (DS-770, DC-057)" % (PTOT * 1e3, PTOT * 0.5e3), pd <= 0.5 * PTOT)
    print("  dynamic part %.2f mW at %.1f MHz, CPD %.0f pF typical, CL %.0f pF (own)"
          % (pd_dyn * 1e3, F_DATA / 1e6, CPD * 1e12, C_DIN * 1e12))
    print("buffer delay %.1f ns max (DS-790) against T0H min %.0f ns: %.1f %%"
          % (TPD_MAX * 1e9, T0H_MIN * 1e9, 100 * TPD_MAX / T0H_MIN))
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("check: %s" % ("FAIL " + ", ".join(fails) if fails else "all inside"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
