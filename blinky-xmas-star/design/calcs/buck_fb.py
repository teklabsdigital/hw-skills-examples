"""Worst case: the +5V rail set by the AP64200 feedback divider (R202 = R1 52.3 kOhm, R203 = R2 10 kOhm).
Serves: FR-01, QC-08. Rows: DS-013, DS-049, DS-072, DS-081, DS-082, DS-124, DS-158, DS-046, DS-090, DS-203;
limits DS-621 (SK6805MICRO-J VDD max 5.5 V) and DS-773 (74AHCT1G125 VCC 4.5 to 5.5 V).

Written here (BR-03-02), standard library only, with hwskills/worstcase.py. The generator and the sheet
comments read R_UPPER and R_LOWER from here.
Run: python3 design/calcs/buck_fb.py   (exit 1 when outside the limit)
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, os.pardir, "hwskills"))
from worstcase import tol, report  # noqa: E402

R_UPPER = 52.3e3   # R202 (Figure 1 R1, Table 1 5.0 V row, DS-049), RC0805FR-0752K3L 1 % (design/parts.csv)
R_LOWER = 10e3     # R203 (Figure 1 R2), 0805W8F1002T5E 1 % (design/parts.csv)

INPUTS = {
    "vfb": (0.792, 0.800, 0.808),      # VFB in CCM, DS-124 (p6)
    "r1": tol(R_UPPER, 1),
    "r2": tol(R_LOWER, 1),
}
LIMIT = (4.5, 5.5)                     # DS-773 (buffer VCC min 4.5 V) and DS-621 (LED VDD max 5.5 V)
LEFT_OUT = ["FB input bias current (not published, DS-203)", "VFB in PFM at light load (DS-031, no figure)",
            "load and line regulation (graphs DS-130, DS-131, typical only)", "output ripple (buck_parts.py)",
            "resistor temperature coefficient"]
OVP_FB = 0.88                          # OVP comparator reference on FB, Figure 3 (DS-090); +10 % (DS-046)


def result(v):
    """Eq. 6 (DS-158) solved for VOUT: VOUT = VFB * (1 + R1 / R2)."""
    return v["vfb"] * (1 + v["r1"] / v["r2"])


def main():
    ok = report("+5V output voltage (V)", result, INPUTS, LIMIT, left_out=LEFT_OUT)
    ovp = OVP_FB * (1 + R_UPPER / R_LOWER)
    print("output over-voltage protection at FB %.2f V: +5V about %.2f V nominal (typical only, DS-046, DS-090); "
          "above the LEDs' 5.5 V (DS-621): the risk DC-133 accepts" % (OVP_FB, ovp))
    print("divider current at 5 V: %.0f uA" % (5.0 / (R_UPPER + R_LOWER) * 1e6))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
