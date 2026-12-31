# Reviews

The design was reviewed at each stage by a separate work unit, which read the design against the requirements, the datasheets and the method's checklists, and filed what it found as findings (FD-). Each finding was then fixed, decided by the engineer, or left open with a reason. The findings these pages cite are listed in full in [findings.md](findings.md); the decisions in [decisions.md](decisions.md).

**State: fabrication files made and checked, and JLCPCB's own file check passed (DC-291); first star built and working (2026-12-20).** The board review is finished and the engineer accepted the board at its checkpoint. What is left is on the bench: the remaining checks in [bring-up.md](bring-up.md).

## 1 Logical design review

Before the schematic. The logical design (blocks, pins, rails, behaviour) held as a basis for the schematic, with no finding that would stop the board working. Pin assignment checked out: the LED data on PA7 (SPI1 MOSI), the button on PA0, and SWD, reset, boot and supply on their confirmed pins.

What it found:
- Full white would overheat the star at any room temperature, with only the firmware's brightness cap as a guard (FD-220). Decided: a thermistor heat guard on the buck's enable pin, as well as the 25 % cap (DC-132).
- A proposed 5 V over-voltage guard relied on the fuse tripping, which a current-limited wall adapter would never do (FD-221). Decided: no 5 V guard; the risk is accepted (DC-133).
- At the night cap the heat estimate holds inside the 0 to 40 °C design basis; at 50 °C the jack and switch would pass their 70 °C rating (FD-223). Decided: 0 to 40 °C is the basis (DC-067).

## 2 Schematic review

The whole schematic, before its checkpoint. Every used pin of the microcontroller, the LED buffer, the 3.3 V regulator and the buck converter matched its datasheet and the netlist, and no fault that would damage parts was found. Open at the time: the input capacitance under DC bias (fixed with six 10 uF capacitors, DC-169), 30 datasheet rows with no result (FD-358, closed by the engineer's decisions at the checkpoint, DC-171), and a gap in a copied check script that reads superseded rows (FD-363, a remark for the method's maintainer, DC-165).

## 3 Electrical review of the tree-topper shape

When the board changed from a flat star to the tree-topper (DC-174, DC-175), the electrical design was checked again. It still held, with one exception: the heat guard. With the thermistor beside the buck on the stem, it no longer felt the LEDs' heat, so with the brightness cap lost in a 40 °C room the star could pass the LEDs' 80 °C rating before the guard tripped. Fix at no cost: the thermistor moved onto the star (DC-181). See [calculations/thermal_topper.md](calculations/thermal_topper.md).

## 4 Constraint-sufficiency reviews

Every carried datasheet layout row becomes one or more constraints (CN-), each enforced by a design rule, a script check or a reviewer's verdict. Two reviews read whether each constraint enforces the whole quoted text:
- The first gave every constraint a verdict (132 rows: 125 whole, 7 partial, none "no"). It found that the star's +5V rings would enclose the ground and the heat-guard track (FD-454); this was overtaken by solid planes on the star (DC-201).
- An independent second read of the new and rewritten rows found 26 whole and 8 partial, none enforcing the opposite of its decision, and one place where a rule as drawn did not match the decision on the star's front; this was settled by the decisions on the LED supply through each capacitor (DC-210).

The constraints with their sufficiency verdicts are in [board-rules.md](board-rules.md).

## 5 Checks during placement and routing

Placement and routing ran the project's board checks after every build. Findings from them include the 5 V trunk on the stem being longer than its calculation assumed (FD-560, fixed by rerunning the calculation with the routed length) and the emissions estimate not yet reading the routed switch-node copper (FD-572: the board review redid the figures with the board's own copper; the estimate script itself still uses its earlier assumed areas). The silkscreen was redone in Arial Bold at 1.2 mm on the front and 1.7 mm on the back after its stroke was measured on the glyphs (FD-631, DC-265), with its own check (FD-634).

## 6 The board review

The routed board was reviewed three ways before its checkpoint: a full review against the checklists, a blind review by a worker that saw none of the designer's reasoning, and focused re-reviews of everything the fixes changed.

### Full review

The full review read the routed board against every datasheet layout row of each part, every constraint a reviewer must judge, and the method's board checklists, and reran KiCad's design-rule check (DRC) and every board check. DRC was clean (0 violations, 0 unconnected items, 0 differences from the schematic). It found no finding of severity 1 or 2. Of the 38 constraints judged by a reviewer, 31 were met or covered by a decision, 3 were not met and 4 could not be told. It also redid the emissions estimate with the board's real switch-node copper: the switch-node noise came out 3 to 4 dB lower than assumed and the LED data hops 0.5 to 2.5 dB higher.

What it found:
- Four 10 uF capacitors and the input link FB101 lay with their long side along the stem, against the rule that keeps large parts across the line where the stem might bend (FD-638, constraint CN-114).
- The maker's evaluation board has a small 100 nF capacitor right at the converter's input pin; this board had only the 10 uF parts (FD-639).
- The reverse diode D101 and the surge clamp D102 are rated on 5 x 5 mm copper pads; the board had less copper round them (FD-640).
- The fuse F101 sits next to the warm diode D101 and runs near its hold current, so its temperature should be read at the bench (FD-641).
- How to treat the vias under the converter's exposed pad (covered, plugged or open) was not settled (FD-644).
- Some small pieces of the stem's front ground copper had no join that could be found by eye (FD-642), and one parallel run by the button line was not measured (FD-645).
- The enable line's filter capacitor C209 sat 8.7 mm from the converter's enable pin (FD-650).
- Two board checks fail on known tool limits, which would stop the fabrication script (FD-643; waived with their reasons by DC-273 and DC-281).

### Blind review

A separate worker reviewed the board from the design files and the datasheets, without the design's reasoning or its decisions. It checked 65 instructions from the documents of seventeen part types and found no unmet "must" or "should". Every footprint matched its package drawing. What it found:
- **Which pin of the power socket is the plug's centre pin?** The socket's drawing numbers it pad 4, as the board does, but one view of the drawing could be read otherwise (FD-653, severity 1 as a question). Settled by four independent sources (the maker's drawing, the supplier's footprint and symbol, another maker's drawing of the same socket, and photos) at about 90 % confidence; a meter check of one socket, and a test fit of the adapter's plug, are on the bring-up list (DC-276, FD-167).
- The converter's exposed pad cannot be reached by a soldering iron on a hand-built board, and covered vias would block feeding solder from the back (FD-654, as FD-644).
- The output capacitors sit at the chip's end of the 5 V copper, not at the inductor's output as the maker's layout example draws them (FD-655).
- The same missing 100 nF input capacitor as the full review (FD-656, as FD-639).
- The converter's enable line runs 302 mm round the star to the thermistor, a long high-impedance line with its filter away from the pin (FD-657, as FD-650).
- Remarks for the assembly notes: the LEDs are moisture sensitive (FD-667), and the switch and thermistor have hand-soldering limits (FD-668, FD-669). These are now in [bring-up.md](bring-up.md). And whether the thermistor sits at the hottest point of the star is shown only by a measurement (FD-671).

### What changed

Two rebuilds fixed what the reviews found (DC-272, DC-274):
- C214, a 100 nF capacitor, added right at the converter's input pin (FD-639, FD-656); about 0.01 USD.
- C209 moved to the enable pin, now 2.7 mm away (FD-650, FD-657).
- C210 to C213 and FB101 turned across the stem (FD-638).
- 5 x 5 mm copper round D101 (FD-640). D102 conducts only in a surge, so its copper row was recorded as not applying, a decision the engineer took at the checkpoint (DC-279).
- A second via on the 12 V supply, which the stack-up calculation had found at its limit (DC-266).
- The 12 vias under the converter left open on the back, so solder can be fed from below, with a continuity check at assembly (FD-644, FD-654).
- The output capacitors stayed where they were: moved to the inductor, they made the output loop larger, not smaller (FD-655).
- The ground join between the input capacitors and the converter's pad was widened from 0.27 to 0.52 mm (FD-677).

### Focused re-reviews

The first re-review checked everything the rebuilds changed. Nothing that was met before had become unmet, and every difference came from the decisions above. The converter's input loop went from 6.30 to 3.72 mm2 measured through the pad centres; the copper path is longer than that straight line, about 8 to 16 mm2 by hand, still well under the 57 mm2 ceiling of constraint CN-139 (FD-689). It found one new point: the 12 V copper had come within 0.161 mm of the 3.3 V track (FD-691). The second re-review widened that gap to at least 0.3 mm with a new rule, CN-168, and closed the last open rows, including the button line's parallel run (met).

### The board checkpoint

The engineer was shown the board with the review results and every decision taken on the engineer's behalf, and accepted all of them (DC-279): among them the 0.52 mm ground join (FD-677), D102's copper, the not-fitted filter parts' rows, and the 0.3 mm gap. The checkpoint was recorded on the rebuilt board (DC-280). One more decision by the engineer accepted a single via, not two, on three small ground pieces of the stem (DC-282, FD-706). A consolidated verdict on the checkpoint board gave every constraint judged by review a verdict, each met or covered by a decision (DC-281).

## 7 Fabrication files

Making the order files found two silkscreen problems, both fixed with no change to the copper:
- Footprint outlines were drawn 0.12 mm wide, under JLCPCB's 0.15 mm minimum (FD-708); widened to 0.15 mm with the engineer's agreement (DC-283).
- After widening, the converter's pin-1 mark came too close to a neighbour's outline (FD-712); it is now drawn as a filled triangle with no outline (DC-284).

The checkpoint was recorded again on the board with only those silk widths changed (DC-285). The order files were then built twice with identical bytes, with DRC clean, every one of the 107 script-checked constraints passing and every review-judged constraint carrying its verdict. The Gerber files were read back and compared with the board in 12 checks (layers, outline, drills, copper to edge, track widths, gaps, the open vias in the back mask and the silk widths), all passing; each kind of check was first shown to fail on a planted fault (DC-287). One capacitor was out of stock at LCSC on the day (FD-713); it is bought from DigiKey if needed (DC-286). JLCPCB's own file check then loaded the order zip without error (DC-291). The order files and how to use them are in [bring-up.md](bring-up.md).

## 8 Still open

- **The bench.** The first star works and its heat guard tripped when tested, but no measurements are recorded yet. The checks are listed in [bring-up.md](bring-up.md): the socket's centre pin, the converter pad's solder joint, the heat guard's trip, the fuse's temperature (FD-641), the radio check, the thermistor's place (FD-671) and the programmer cable (FD-202).
- **Parts prices and stock** at order time (DC-286).
