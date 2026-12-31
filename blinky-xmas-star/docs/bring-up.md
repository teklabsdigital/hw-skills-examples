# Ordering, building and bring-up

This page is for whoever orders, solders and first powers a tree-topper star. It covers the order to the board maker, the order in which to solder the two faces, the soldering cautions from the parts' datasheets, and the checks to make on the first board. It stands on its own: every figure is written out here, with the decision (DC-), datasheet row (DS-) or finding (FD-) it comes from. Those IDs are explained in [the documents' README](README.md#id-prefixes).

**State:** the fabrication files are made and checked, and JLCPCB's own file check took them without error (DC-291); the first star is built and working (2026-12-20). Its smoke test passed, the firmware runs on all 50 LEDs, and the heat cut-out worked when tested. The other checks below are not yet recorded.

## 1 What to order

The order files are in [hardware/jlcpcb/](../hardware/jlcpcb/), made by the build from the board as checked (board checkpoint DC-285).

| File | What it is | Upload? |
|---|---|---|
| `blinky_gerbers.zip` | The Gerber and drill files: copper, solder mask, silkscreen, paste and outline layers, plated and non-plated drills | **Yes: this is the only file to upload to the board maker** |
| `ORDER_NOTES.md` | The board's size, layers, thickness, smallest hole, and the parts not fitted | No, read it |
| `blinky_assembly.pdf` | The assembly drawing: front and back, every part's designator once | No, print it for the bench |
| `bom.csv` | The parts to buy, with quantities for five boards | No, use it to buy the parts |
| `hand_assembly.csv` | Every fitted part, with its face (`Top` or `Bottom`) | No, use it at the bench |
| `placement.csv` | The position and rotation of every fitted part | No (bare boards are ordered) |
| `not_fitted.csv` | C101, C207, C208 and R206, left off on purpose | No |

The zip's sha256 is `81edd2461a45c1f4d25e12cb506c97ee60d1330a3326274892597b71c8e00832`. The engineer ran it through JLCPCB's own file check, which loaded it without error (DC-291). If you order your own boards, run the zip through that check yourself and look at JLCPCB's preview before paying.

### JLCPCB options

Bare boards from JLCPCB, with two solder-paste stencils (DC-172, DC-178, DC-179, DC-289, DC-291):

| Option | Choice |
|---|---|
| Layers | 2 |
| Material | FR-4 |
| Thickness | 1.6 mm |
| Outer copper | 2 oz |
| Surface finish | ENIG (gold) |
| Solder mask | black (DC-291) |
| Silkscreen | white |
| Stencils | two, one for each face (top and bottom); the paste layers are in the zip (DC-289) |
| Quantity | 5 |
| Delivery format | single board, no panel (the outline is irregular) |
| Size | 118.62 x 193.36 mm (from `ORDER_NOTES.md`) |
| Impedance control | none (no controlled line is specified) |
| Via covering | **leave U201's 12 exposed-pad vias open on the back**: no plugging and no via filling (DC-272) |
| "Remove order number" | the buyer's choice |

The 12 vias under the buck converter U201 are left open on the back so solder can be fed to the chip's exposed pad from below with an iron (FD-644, DC-272). The openings are drawn in the back solder-mask layer of the zip. How JLCPCB's via-covering option treats openings drawn in the mask has not been checked: after choosing it, look at the back mask in JLCPCB's preview and confirm the 12 openings under U201 are still there.

### Buying the parts

`bom.csv` lists 29 lines, 148 fitted parts per board, with LCSC part numbers; the second supplier is DigiKey (DC-286). The last known parts cost is 12.54 to 13.15 USD per board (about 19 to 20 AUD), from prices recorded on 2026-12-02 to 2026-12-04, without price breaks or shipping; the bare board is extra. Read prices and stock again in your own cart when you order (DC-286).

**One sourcing note (FD-713, DC-286).** The 10 uF 50 V capacitor CL31B106KBHNNNE (LCSC C89632; C201, C202, C210 to C213, C401 and C402; 8 per board, 40 for five boards) showed 0 stock at LCSC on 2026-12-04. If LCSC has not restocked, buy the same part number from DigiKey. This is a change of shop only, not of part.

## 2 Soldering

The board is soldered by hand, with a reflow oven or hot plate for the paste and an iron for the rest (DC-010, DC-131). It has parts on both faces of the star: 25 LEDs and their 25 capacitors on the back, everything else on the front. Put the paste on each face with that face's stencil (DC-289): the bottom stencil for the back face, the top stencil for the front.

### Face order

- **Note 1. Back face first.** Solder the 50 parts with `Side = Bottom` in `hand_assembly.csv` (C826 to C850 and D826 to D850) and reflow them. Then the front: the 98 parts with `Side = Top`. The barrel socket J101, the one through-hole part, goes last, by iron. The decision is DC-174: "the back-side LEDs soldered first, the passes allowed by the LED's reflow limits checked".
- The back LEDs then see two reflow passes. That is the LED's limit: "Tsld = 260°C, 10sec. 2 times" (DS-655). Rework any back LED before the front pass; after it, a third heat is outside that figure.

### Cautions from the datasheets

- **Note 2. LEDs are moisture sensitive, level 5a** (DS-647). Keep them sealed and dry, or bake them before soldering. A hand build leaves 50 LEDs open to the air for a long time.
- **Note 3. Peak temperature.** The surge clamp D102 (SMAJ24A): "Do not exceed 260°C" (DS-937). The thermistor TH201 (HNTC0805-104F4250FB): "Reflow Soldering Recommendation: Do not exceed +260℃" (DS-1494).
- **Note 4. TH201 by iron.** "Iron Soldering Recommendation: Note: Take care not to apply the tip of the soldering iron to the terminal electrodes." (DS-1498). The same table on page 1 of its datasheet: iron tip 280 °C max, soldering time 3 s max, "Times for iron soldering 1 time Max". Solder TH201 once, by oven or by iron, not both; rework is outside its rating.
- **Note 5. The power switch SW601** (MSK12C02): "Following the soldering process,do not try to clean the switch with a solvent or the like." (DS-1018) and "Safeguard the switch assembly against flux penetration from its topside." (DS-1019). Its specification's hand-soldering conditions (section 7): "Soldering temperature: 350℃ Max." and "Continuous soldering time: 3 s Max."
- **Note 6. Storing loose parts.** SW601: "Preservation under high temperature and high high humidity or corrosive gas should be avoided Especially . When you need to preserve for a long period ,do not open the carton." (DS-1020). TH201: "Environmental Specification: Storage Conditions: Light-proof, Hermetically Sealed, Moisture-proof;" (DS-1503). (The quotes keep the makers' own wording and spelling.)
- **Note 7. The inductor L201** (SRP1038A-100M): "Please consult Bourns® Model SRP-A Series Visual Inspection Guide for detailed construction, processing and testing information." (DS-1067). The guide is [in datasheets/](../datasheets/README.md).
- **Note 8. Regulated 12 V wall adapters (plug packs) only** (DC-136). The socket is marked "10-12V DC"; the board survives a reversed or a 24 V adapter but does not run on one.
- **Note 9. Before soldering J101, meter one socket**: with a plug in, the plug's centre pin must connect to pad 4 (DC-276). The socket's drawing does not say clearly which pad is the centre pin. Four sources point to pad 4, which the board uses, but none is certain; the meter makes it certain. Also check that your adapter's 5.5 x 2.1 mm plug fits the socket's 2.0 mm pin (FD-167).

## 3 Bring-up checks

Work through these on the first board, in order. The voltages at the test pads come from the schematic's own "Thresholds for testing" notes ([blinky-schematic.pdf](blinky-schematic.pdf)).

| Pad | Net | Expected |
|---|---|---|
| TP101 | +VIN, after the input protection | 10.85 to 12.60 V with a 12 V adapter at +/-5 %; 0 V with the adapter reversed |
| TP102 | ground | the reference for the others |
| TP201 | +5V, the buck's output | 4.85 to 5.12 V with the switch on; under 0.5 V a few ms after the switch goes off |
| TP401 | +3V3, the microcontroller's supply | 3.10 to 3.51 V with the switch on; 0 V with it off |
| TP701 | LED data at the buffer's output | 0 V at power-up until the firmware sends |
| TP801 | the end of the LED chain | 0 V with every LED dark after power-up; then the data, delayed by the chain |

- **Check 1. J101 metered before soldering** (note 9, DC-276).
- **Check 2. The buck's exposed pad.** After soldering, check continuity from U201's pad 9 to ground (DC-272). The 12 vias under it are open on the back, so solder can be fed to the pad from below with an iron.
- **Check 3. LEDs kept dry or baked** (note 2).
- **Check 4. Heat at full white.** Run the LEDs at full white and read the case temperatures of the fuse F101 and the reverse diode D101. If F101 is above 60 °C, it moves on a later revision (FD-641, DC-272). Read the star's hottest corner at the normal 25 % brightness cap too (DC-192): the estimate is about 58 °C in a 40 °C room, over the 55 °C running ceiling and at the heat guard's lowest trip point (DC-152), accepted with this check. Check that the guard does not trip at the 25 % cap: if it does, the star switches itself off at normal brightness on a very hot day.
- **Check 5. The heat guard.** Warm TH201 with hot air: the 5 V rail must turn off (DC-152). The trip band is about 58 to 74 °C.
- **Check 6. Radio noise.** Hold an AM radio near the power lead and the stem. If it hisses, fit the input filter: FB101 becomes the inductor MGFL3216F2R2MT-LF (LCSC C486337) and C101, the capacitor VZT101M1HTR-0607 (LCSC C311622), is fitted (DC-208, DC-210, DC-212). A clip-on ferrite on the lead is the fallback with no board change. The estimate behind this is [calculations/emissions.md](calculations/emissions.md).
- **Check 7. Hand-soldering limits** of SW601 and TH201 kept (note 4, note 5).
- **Check 8. The programmer.** Fit your J-Link cable to the SWD socket J501. The socket has all ten pins, pin 7 included; if your cable is keyed at pin 7 it will not fit (FD-202).

Also worth doing on the bench, from the calculation pages: a sudden load change on the 5 V rail, to see that the converter is stable ([calculations/buck-design.md](calculations/buck-design.md)).

## 4 What is not checked yet

- The via covering in JLCPCB's preview (their file check itself took the zip without error, DC-291).
- Parts prices and stock at order time (DC-286).
- Every bench item above, except the heat guard (check 5), which worked when tested: no measurements are recorded yet.
