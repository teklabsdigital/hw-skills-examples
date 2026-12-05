"""Worst case: the LED data timing down the 50 SK6805MICRO-J of the LED chain frame, from the buffer's R702
(series R1) at the first DIN to R801 (series R2) after the last DOUT and the chain-end test pad, and the LED
supply at each LED. Serves FR-01; DC-072 (50 LEDs, one chain), DC-107 (R1 and R2 fitted), FD-231 (the SPI
route), FD-155 (the code window).
Rows: SK6805MICRO-J DS-599 (one-line code, 'can be infinite cascade'), DS-600 (800 kbps; at 30 frames per
second fewer than 1024 points), DS-621 (VDD 3.7 to 5.5 V), DS-628 (symbol period 1.20 us min), DS-629 (T0H 0.25
to 0.40 us), DS-630 (T0L 0.80 us min), DS-631 (T1H 0.63 to 1.00 us), DS-632 (T1L 0.20 us min), DS-633 (reset
low > 200 us), DS-636 (low level of a code under 20 us), DS-639 (R1, R2 about 500 ohm), DS-644 (no DOUT drive,
input capacitance or pin rating published); STM32C011F6P6 DS-1219 (HSI48 47.92 to 48.40 MHz at 30 C; -1 to +1 %
over 0 to 85 C), DS-1098 (SPI up to 24 Mbit/s), DS-1201 (PCLK up to 48 MHz).
The bit code is the firmware route of FD-231 (SPI1 at PCLK/8 = 6 MHz, one SPI byte per LED bit, 0 = 2 bits
high, 1 = 5 bits high); the firmware instructions carry it. A code at another rate is checked by changing
SPI_HZ, ONE_BITS, ZERO_BITS and BITS_PER_CODE below.

Written here (BR-03-10), standard library only, with hwskills/worstcase.py.
Run: python3 design/calcs/led_chain.py   (exit 1 when a check is outside its limit)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, os.pardir, os.pardir, "hwskills"))
sys.path.insert(0, HERE)
from worstcase import tol, extremes  # noqa: E402
import buck_fb  # noqa: E402
import led_data  # noqa: E402

LED_N = 50                     # DC-072
BITS_PER_LED = 24              # DS-609: GRB, 8 bits each
R_END = 510.0                  # R801, series R2 after the last DOUT, the same 510 ohm 1 % as R702 (DS-639, DC-107)
C_END = 15e-12 + 15e-12        # own figure: TP801 pad and track 15 pF plus a 10x scope probe 15 pF (from memory)
HSI = (47.92e6 * 0.99, 48.0e6, 48.40e6 * 1.01)   # DS-1219: 30 C band widened by the 0 to 85 C +/-1 %
SPI_DIV = 8                    # PCLK / 8 = 6 MHz (FD-231)
BITS_PER_CODE = 8              # one SPI byte per LED bit
ZERO_BITS, ONE_BITS = 2, 5     # high bits for a 0 and a 1 code
RESET_LOW = 280e-6             # FD-155: reset low held above 280 us, over DS-633's 200 us
T0H = (0.25e-6, 0.40e-6)       # DS-629
T1H = (0.63e-6, 1.00e-6)       # DS-631
T0L_MIN, T1L_MIN = 0.80e-6, 0.20e-6   # DS-630, DS-632
PERIOD_MIN = 1.20e-6           # DS-628, DS-634
LOW_MAX = 20e-6                # DS-636
FPS_MIN = 30.0                 # DS-600 reference rate (frames per second)
MAX_POINTS_AT_30 = 1024        # DS-600
VDD_LED = (3.7, 5.0, 5.5)      # DS-621
V5 = extremes(buck_fb.result, buck_fb.INPUTS)[:3]
LEFT_OUT = ["DOUT drive strength, rise time and output levels of each LED (DS-644: none published); the chain is "
            "taken to regenerate the code at each LED, as DS-599 and the Figure of section 11 show (a reading)",
            "the delay through each LED (not published)", "the +5V copper drop to the far LEDs (board stage, ST7)",
            "the track capacitance between LEDs (board stage)"]


def figures():
    """The figures the generator puts on the sheet: code period range, frame time, +5V range."""
    period = [BITS_PER_CODE * SPI_DIV / h for h in (HSI[2], HSI[0])]
    frame = LED_N * BITS_PER_LED * period[1] + RESET_LOW
    return {"period_min": period[0], "period_max": period[1], "frame": frame, "v5": V5}


def main():
    fails = []

    def line(name, value, limit, ok):
        print("%-62s %s  limit %s  %s" % (name, value, limit, "inside" if ok else "OUTSIDE"))
        if not ok:
            fails.append(name)

    spi = [h / SPI_DIV for h in HSI]
    for label, f in (("HSI low", spi[0]), ("HSI high", spi[2])):
        tb = 1.0 / f
        t0h, t1h = ZERO_BITS * tb, ONE_BITS * tb
        period = BITS_PER_CODE * tb
        t0l, t1l = period - t0h, period - t1h
        print("%s: SPI %.3f MHz, code period %.3f us" % (label, f / 1e6, period * 1e6))
        line("  T0H (0 code high)", "%.3f us" % (t0h * 1e6), "%.2f to %.2f us (DS-629)" % (T0H[0] * 1e6, T0H[1] * 1e6),
             T0H[0] <= t0h <= T0H[1])
        line("  T1H (1 code high)", "%.3f us" % (t1h * 1e6), "%.2f to %.2f us (DS-631)" % (T1H[0] * 1e6, T1H[1] * 1e6),
             T1H[0] <= t1h <= T1H[1])
        line("  T0L (0 code low)", "%.3f us" % (t0l * 1e6), ">= %.2f us (DS-630)" % (T0L_MIN * 1e6), t0l >= T0L_MIN)
        line("  T1L (1 code low)", "%.3f us" % (t1l * 1e6), ">= %.2f us (DS-632)" % (T1L_MIN * 1e6), t1l >= T1L_MIN)
        line("  code period", "%.3f us" % (period * 1e6), ">= %.2f us (DS-628)" % (PERIOD_MIN * 1e6), period >= PERIOD_MIN)
        line("  longest low inside a frame", "%.3f us" % (max(t0l, t1l) * 1e6), "< %.0f us (DS-636)" % (LOW_MAX * 1e6),
             max(t0l, t1l) < LOW_MAX)
    period_max = BITS_PER_CODE * SPI_DIV / HSI[0]
    frame = LED_N * BITS_PER_LED * period_max + RESET_LOW
    print("frame for %d LEDs: %.2f ms at the slowest clock (data %.2f ms + reset %.0f us)"
          % (LED_N, frame * 1e3, (frame - RESET_LOW) * 1e3, RESET_LOW * 1e6))
    line("frames per second the chain can take", "%.0f" % (1 / frame), ">= %.0f (DS-600)" % FPS_MIN, 1 / frame >= FPS_MIN)
    line("LEDs in the chain", "%d" % LED_N, "< %d at 30 frames per second (DS-600)" % MAX_POINTS_AT_30,
         LED_N < MAX_POINTS_AT_30)
    # first DIN: R702 (led_data.py); chain end: R801 into TP801 and a probe
    r1 = tol(led_data.R_SERIES, 1)[2]
    t_first = 2.2 * r1 * led_data.C_DIN
    line("first DIN edge through R702 (led_data.py)", "%.1f ns" % (t_first * 1e9),
         "<= 10 %% of T0H min = %.0f ns (own)" % (0.1 * T0H[0] * 1e9), t_first <= 0.1 * T0H[0])
    r2 = tol(R_END, 1)
    t_end = 2.2 * r2[2] * C_END
    line("chain-end edge at TP801 through R801 with a probe", "%.1f ns" % (t_end * 1e9),
         "<= 25 %% of T0H min = %.1f ns (own: a 0 code still reads at the pad)" % (0.25 * T0H[0] * 1e9),
         t_end <= 0.25 * T0H[0])
    i_short = V5[2] / r2[0]
    print("last DOUT into a shorted TP801 through R801: %.1f mA (no DOUT rating published, DS-644; R801 is the"
          " datasheet's protective R2, DS-637, DS-639)" % (i_short * 1e3))
    line("+5V at every LED (copper drop left out)", "%.2f to %.2f V" % (V5[0], V5[2]),
         "%.1f to %.1f V (DS-621)" % (VDD_LED[0], VDD_LED[2]), VDD_LED[0] <= V5[0] and V5[2] <= VDD_LED[2])
    print("  margin to 5.5 V: %.2f V; IC supply pins are judged against their operating range (DC-073 item 1, accepted DC-136)"
          % (VDD_LED[2] - V5[2]))
    print("terms left out: " + "; ".join(LEFT_OUT))
    print("check: %s" % ("FAIL " + ", ".join(fails) if fails else "all inside"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
