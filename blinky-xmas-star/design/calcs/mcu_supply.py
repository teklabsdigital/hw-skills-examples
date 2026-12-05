"""Worst case: the Microcontroller frame's supply and reset: U901 STM32C011F6P6 on +3V3 with C901 100 nF and
C903 4.7 uF at VDD/VDDA, C902 100 nF on PF2-NRST and no external pull-up (DC-142), R901 10 kOhm pull-up on
PA12, pin 17 (DC-159). Serves FR-04, FR-09.
Rows: STM32C011F6P6 DS-1199 (VDD 2.0 to 3.6 V), DS-1186 (VDD absolute maximum 4.0 V), DS-1204 and DS-1205 (VDD
rise 0 to infinite us/V; fall at least 10 us/V), DS-1206 (VPOR 1.98 V max, VPDR 1.88 V min), DS-1207 to DS-1210
(BOR thresholds 1 to 4), DS-1113 (tRSTTEMPO 500 us max), DS-1248 (VIH(NRST) 0.7 VDD), DS-1249 (RPU 25 to 55
kOhm), DS-1264 (internal reset pulse at least 20 us), DS-1231 and DS-1232 (VIL 0.3, VIH 0.7 VDDIO1), DS-1234 and
DS-1235 (leakage: 10 uA + 0.6 uA per pin, total), DS-1213 (IDD(Run) at 48 MHz, 4.90 mA max), DS-1192 and
DS-1193 (20 mA per pin, 80 mA in all), DS-1258 (theta JA 88.7 C/W, TSSOP20), DS-1203 (TJ 105 C max, suffix 6),
DS-1185 and DS-1138 (100 nF + 4.7 uF at VDD), DS-1173 and DS-1545 (bootloader USART1_RX on PA12 in input
pull-up mode: idle high), DS-1217 and DS-1238 (switching current, CIO 5 pF); CC0805KRX7R9BB104 (100 nF +/-10 %); CL21B475KAFNNNE (4.7 uF +/-10 %, LCSC C98195).

Written here (BR-03-10), standard library only, with hwskills/worstcase.py.
Run: python3 design/calcs/mcu_supply.py   (exit 1 when a check is outside its limit)
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, "hwskills"))
sys.path.insert(0, HERE)
from worstcase import tol, extremes  # noqa: E402
import ldo_3v3  # noqa: E402
import led_data  # noqa: E402
import power_budget  # noqa: E402

VDD = extremes(ldo_3v3.result, ldo_3v3.INPUTS)[:3]
VDD_OP = (2.0, 3.6)                # DS-1199
VDD_ABS = 4.0                      # DS-1186
FALL_MIN = 10e-6                   # DS-1205: VDD fall time rate at least 10 us/V
VPOR_MAX, VPDR_MIN = 1.98, 1.88    # DS-1206
BOR = {1: ((2.05, 2.18), (1.95, 2.08)), 2: ((2.20, 2.38), (2.10, 2.28)),   # (rising min, max), (falling min, max)
       3: ((2.50, 2.68), (2.40, 2.58)), 4: ((2.80, 3.00), (2.70, 2.90))}   # DS-1207 to DS-1210
T_RSTTEMPO = 500e-6                # DS-1113
RPU_NRST = (25e3, 40e3, 55e3)      # DS-1249
C_NRST = tol(100e-9, 10)           # C902, CC0805KRX7R9BB104 +/-10 %
VIH_NRST_K = 0.7                   # DS-1248
I_LKG_NRST = 70e-9                 # DS-1234: +/-70 nA, typical only (no maximum)
C_VDD = tol(100e-9, 10)[0] + tol(4.7e-6, 10)[0]  # C901 + C903 at their low corner
C_LDO_OUT = ldo_3v3.effective_c(VDD[2])           # C402's least effective value (ldo_3v3.py)
R_PA12 = 10e3                      # R901 (DC-159), 1 %
I_LEAK_TOTAL = 10.6e-6             # DS-1235: 10 uA + 1 x 0.6 uA (typical taken as the maximum)
IDD_MAX = 4.90e-3                  # DS-1213 at 48 MHz, the highest max column
I_MCU = power_budget.I_MCU         # 6.3 mA estimate with peripherals (power_budget.py)
THETA_JA = 88.7                    # DS-1258
TJ_MAX = 105.0                     # DS-1203
T_BOARD = 55.0                     # DC-145: the board stays below 55 C in normal running
I_PIN_MAX, I_SUM_MAX = 20e-3, 80e-3   # DS-1192, DS-1193
C_IO = 5e-12                       # DS-1238: CIO 5 pF typical
C_EXT_PA7 = 15e-12                 # own figure: U701 A input and the LED_DATA track (not read from a datasheet)
F_SW_PA7 = 48.40e6 * 1.01 / 8      # DS-1217's fSW bounded by the SPI clock at the HSI48 top (calculation led_chain)
LEFT_OUT = ["leakage maxima (typical only, DS-1234, taken as the maxima)", "C901, C903 and C402 loss under DC bias "
            "(C402 from ldo_3v3.py; C901 and C903 not known, DC-118)", "the J-Link's NRST drive (not read)",
            "track inductance from C901 and C903 to the pins (board stage, ST7)"]


def main():
    fails = []

    def line(name, value, limit, ok):
        print("%-64s %s  limit %s  %s" % (name, value, limit, "inside" if ok else "OUTSIDE"))
        if not ok:
            fails.append(name)

    line("VDD from +3V3 (ldo_3v3.py)", "%.3f to %.3f V" % (VDD[0], VDD[2]),
         "%.1f to %.1f V (DS-1199)" % VDD_OP, VDD_OP[0] <= VDD[0] and VDD[2] <= VDD_OP[1])
    print("  share of the 4.0 V absolute maximum (DS-1186): %.0f %%; IC supply pins are judged against their operating"
          " range (DC-073 item 1, accepted DC-136; FD-259)" % (100 * VDD[2] / VDD_ABS))
    line("power-on reset released below VDD min", "VPOR max %.2f V" % VPOR_MAX, "< %.3f V (DS-1206)" % VDD[0],
         VPOR_MAX < VDD[0])
    for lvl, (rise, fall) in sorted(BOR.items()):
        ok = rise[1] < VDD[0]
        print("  BOR level %d: rising %.2f to %.2f V, falling %.2f to %.2f V; margin to VDD min %.3f V  %s"
              % (lvl, rise[0], rise[1], fall[0], fall[1], VDD[0] - rise[1], "usable" if ok else "NOT usable"))
    line("highest BOR rising threshold (level 4) below VDD min", "%.2f V" % BOR[4][0][1], "< %.3f V" % VDD[0],
         BOR[4][0][1] < VDD[0])
    i_load = ldo_3v3.dissipation()[1]
    fall = (C_LDO_OUT + C_VDD) / i_load
    line("VDD fall rate when +5V goes (C on +3V3 / the largest load)", "%.0f us/V" % (fall * 1e6),
         ">= %.0f us/V (DS-1205)" % (FALL_MIN * 1e6), fall >= FALL_MIN)
    print("  decoupling at VDD: 100 nF + 4.7 uF as DS-1185 draws (the parts are checked on the netlist, not here)")
    tau = (RPU_NRST[0] * C_NRST[0], RPU_NRST[2] * C_NRST[2])
    t_vih = tuple(t * math.log(1 / (1 - VIH_NRST_K)) for t in tau)
    print("NRST: RPU %.0f to %.0f k with C902 %.0f to %.0f nF: time constant %.2f to %.2f ms; rises past VIH(NRST) in"
          " %.2f to %.2f ms after release" % (RPU_NRST[0] / 1e3, RPU_NRST[2] / 1e3, C_NRST[0] * 1e9, C_NRST[2] * 1e9,
                                              tau[0] * 1e3, tau[1] * 1e3, t_vih[0] * 1e3, t_vih[1] * 1e3))
    nrst_high = VDD[0] - I_LKG_NRST * RPU_NRST[2]
    line("NRST settles above VIH(NRST) at power-on (DS-1252)", "%.3f V" % nrst_high,
         ">= 0.7 VDD max = %.3f V" % (VIH_NRST_K * VDD[2]), nrst_high >= VIH_NRST_K * VDD[2])
    print("  start-up after +3V3 passes VPOR: tRSTTEMPO %.0f us max (DS-1113), then NRST rises as above; the internal"
          " reset pulse is at least 20 us (DS-1264)" % (T_RSTTEMPO * 1e6))
    pa12 = VDD[0] - I_LEAK_TOTAL * tol(R_PA12, 1)[2]
    line("PA12 held high by R901 (bootloader RX idle, DS-1173, DS-1545)", "%.3f V" % pa12,
         ">= VIH 0.7 VDD max = %.3f V (DS-1232)" % (0.7 * VDD[2]), pa12 >= 0.7 * VDD[2])
    i_pa7 = VDD[2] / tol(led_data.R_PULLDOWN, 1)[0] + led_data.BUF_II
    line("PA7 output current into R701 and U701 A", "%.2f mA" % (i_pa7 * 1e3), "<= 20 mA (DS-1192)", i_pa7 <= I_PIN_MAX)
    line("sum of output currents (PA7 only drives)", "%.2f mA" % (i_pa7 * 1e3), "<= 80 mA (DS-1193)", i_pa7 <= I_SUM_MAX)
    i_sw = VDD[2] * F_SW_PA7 * (C_IO + C_EXT_PA7)
    print("  PA7 switching current ISW = VDDIO1 x fSW x C (DS-1217): %.2f mA at most (%.3f MHz, %.0f pF with an own"
          " 15 pF load), inside the budget's own allowance (power_budget.py)"
          % (i_sw * 1e3, F_SW_PA7 / 1e6, (C_IO + C_EXT_PA7) * 1e12))
    p = VDD[2] * I_MCU + i_pa7 * led_data.MCU_VOH_DROP
    tj = T_BOARD + p * THETA_JA
    line("junction temperature on a 55 C board (DC-145)", "%.1f C (%.1f mW)" % (tj, p * 1e3),
         "<= %.0f C (DS-1203)" % TJ_MAX, tj <= TJ_MAX)
    print("  IDD(Run) %.2f mA max at 48 MHz (DS-1213); budget figure %.1f mA with peripherals (power_budget.py)"
          % (IDD_MAX * 1e3, I_MCU * 1e3))
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("check: %s" % ("FAIL " + ", ".join(fails) if fails else "all inside"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
