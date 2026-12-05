# Edge cases: 12 V input and the 5 V buck (BR-03-13)

Module: the 12 V input path (J101, the input filter position FB101 fitted as a 0 ohm link, F101, D101, D102, C101 position, C201, C202, C210, C211, C212, C213) and the AP64200 buck (U201) with its enable divider (R205, TH201, C209, SW601). Each case is a scenario row in `scenarios.csv` or a line under "Not validated" in reports BR-03-13 and BR-03-14 (rerun on the four input capacitors of DC-166, and in BR-03-15 on the six of DC-169 with the 1206 link; the what-if rows are dropped, since the drawn circuit is now that case; a bead fitted at FB101 is not covered, BR-03-13-F7). Nothing here adds a requirement.

## 1 What people do by mistake

| Case | Scenario rows | Note |
|---|---|---|
| Plugging the adaptor in with the switch on (TC-032) | HP-01 to HP-18 | 12.6 V, three cable figures, Cin nominal and derated, C101 absent and fitted |
| Plugging in with the switch off, then switching on | ST-01, ST-02 | first run, 11.4 V and 12.6 V |
| The wrong 24 V adaptor plugged in (TC-028 survive case, DC-111) | HP-19, HP-20 | 25.2 V, cable A, Cin derated at 25.2 V |
| Unplugging while running | ST-01, ST-02 (unplug at 10 ms after switch-off) | unplug at full white not run: not validated |
| A quick off and on of the switch (pre-biased 5 V rail, DS-067, DS-207) | none | the stand-in has no output stage: not validated |
| A reversed adaptor (QC-08) | none | D101 blocks; a DC case for design/calcs/input_protection.py, not a transient: not simulated |
| A short on the 5 V rail | none | needs the converter's current limit (maker model): not validated |

## 2 Heat and cold

| Case | Scenario rows | Note |
|---|---|---|
| 0 C and 40 C ambient (requirements, design basis) | none | the stand-ins carry no temperature; TH201 at 25 C only (rth201 = 100 kOhm). EN timing at other temperatures is in design/calcs/buck_en.py. Not validated |

## 3 Vibration and loose contacts

| Case | Scenario rows | Note |
|---|---|---|
| A plug that breaks and makes again (a loose barrel plug) | HP rows are the make; the break is ST unplug | repeated make and break with the input capacitors still charged: each make is a smaller hot-plug than from 0 V (the diode holds +VIN); not run as a train: not validated |

## 4 Harmonics or ringing

| Case | Scenario rows | Note |
|---|---|---|
| The adaptor lead's inductance against the ceramic input capacitors (DS-206) | HP rows, DMP rows | constant-power load at 11.4 V: the destabilising case for an input filter |
| LED load steps (dark, 25 percent cap, full white) | DMP-01 to DMP-08 | input side only; the 5 V rail's response needs the maker model |
| The 500 kHz switching current in the input capacitors | PUL-01 to PUL-04 | input ripple; no inductor ripple in the stand-in pulse |
| Loop gain and phase (DS-185 to DS-187) | none | needs the maker model and a frequency sweep: not validated |
