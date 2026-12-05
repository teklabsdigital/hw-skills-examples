# Requirements

This page lists what the board must do (FR- items) and how well (QC- items), with the open and settled questions (TC- items). It is taken from the project's requirements record, with the conversation quotes and the draft history left out. Each item keeps its ID, so citations in the scripts, tables and schematic resolve here. Decisions named below are in [decisions.md](decisions.md).

## The problem

A star-shaped board to sit at the very top of a Christmas tree, indoors in Australia. Its LEDs move in patterns ("dance") and are meant to be seen at night, so they need not be bright. It runs from a 12 V plug pack, with a power switch and one button to change the pattern. One board is built by hand for the engineer's own use; it is not sold. The parts should cost under about 25 AUD, and the board should protect itself against a wrong or reversed adaptor and a short.

How it is used: tie the star's stem to the tree's top branch, plug in the 12 V adaptor, switch on, watch the LEDs at night, and press the button for the next pattern.

## Functional requirements

Priority is "must have" or "wanted". Withdrawn items keep their IDs.

- **FR-01** Lights addressable full-colour low-current LEDs at night brightness, that change over time in patterns ("dancing"); as many LEDs as fit on the star (QC-05), the number bounded by the 12 V adaptor's rated current (FR-02) and the cost ceiling (QC-01); the LEDs run from a 5 V regulator on the board. Must have. Decisions: DC-063, DC-072, DC-106, DC-174 (25 LEDs on each face, 50 in all), DC-175 (the chain runs round the front outline, then the back).
- **FR-02** Runs from a 12 V DC plug pack adaptor rated 1 A or more, plugged into a 5.5 x 2.1 mm centre-positive barrel jack on the board; no battery and no charging. Must have. Decisions: DC-060, DC-063, DC-193 and DC-194 (a through-hole jack, the same plug).
- **FR-03** Withdrawn (DC-060): recharge a cell from USB-C.
- **FR-04** Shows at least 4 distinct patterns (chase, bounce, random sparkle, breathing fade), run by a small microcontroller, starting from the first pattern at each switch-on; the patterns can be changed later by loading new firmware. Wanted. Decisions: DC-026, DC-062, DC-139. Changed by DC-240: the firmware has ten patterns and a sleep pattern and remembers the last one chosen, so it does not always start from the first.
- **FR-05** A power switch turns the board fully off while the adaptor stays plugged in. Wanted. Decisions: DC-063, DC-071, DC-079 (the switch pulls the buck's enable pin low; the input protection stays live and draws microamps).
- **FR-06** One button steps to the next pattern. Wanted. Decisions: DC-158 (debounced in hardware only), DC-164 (ESD diode kept), DC-241 (a tap steps the pattern; a hold steps the brightness).
- **FR-07** Withdrawn (DC-060): a charge light.
- **FR-08** Withdrawn (DC-060): cell over-discharge limit.
- **FR-09** Firmware can be loaded into the assembled board over SWD through a 10-pin 1.27 mm pitch debug header, which takes the engineer's own programmer cable. Wanted. Decisions: DC-062, DC-090, DC-139, DC-140, DC-142, DC-149, DC-159.

## Quality characteristics

- **QC-01** Cost: parts under about 25 AUD per board, the bare board not counted. Wanted. The adaptor is not counted (TC-031). Parts were 12.49 USD (18.82 AUD) per board on 2026-12-03 (DC-180); the bare board is made by JLCPCB, outside this ceiling.
- **QC-02** Operating and storage ambient: indoor, at room temperature. Must have. Design basis 0 to 40 °C (TC-030, DC-067). Decisions: DC-181 (the heat-guard thermistor on the star), DC-192 (the 25 % brightness cap and the 10 mm frame, with a bench check at bring-up), DC-201 (solid planes on the star).
- **QC-03** Withdrawn (DC-060): run time on one charge.
- **QC-04** Withdrawn (DC-060): charge time.
- **QC-05** Board shape and size: a tree-topper for the very top of the engineer's Christmas tree. A 125 mm star, hollow, with a star-shaped cutout from its middle leaving a frame of even width (DC-188), carries the LEDs on both faces, 25 on each face round its outline, each LED's 100 nF capacitor on its own face. Below the star, a stem about 30 mm wide, its length set by the parts' area, carries every other part on its front, except the heat-guard thermistor, which sits on the star's front (DC-181). The stem has two pairs of zip-tie slots for ties up to 4.8 mm, to fix it to the tree's top branch; the 12 V jack sits at the stem's bottom end pointing down, with a strain-relief tie slot beside it. There is no hanging hole. Wanted. Decisions: DC-134, DC-135, DC-172, DC-174, DC-175, DC-188, DC-189, DC-193, DC-194, DC-197, DC-201.
- **QC-06** Assembly: all SMD, hand assembly; no package below 0603; 0805 by default; exceptions only by decision with their scope. Must have. Decisions: DC-010, DC-112, DC-131 (the LED package exception). The jack is through-hole by DC-193.
- **QC-07** Use: personal use, not sold; no market scan. Must have (DC-004).
- **QC-08** Protection against cost: the board is protected first, cost comes second; the board protects itself against a reversed or wrong adaptor at its input: reverse polarity, a resettable fuse against over-current and a short, and over-voltage. Wanted. Decisions: DC-111 (TVS), DC-123 (order: jack, fuse, reverse diode, TVS), DC-132 and DC-138 (the heat guard), DC-133 (no over-voltage guard on 5 V: an accepted risk), DC-136 (regulated adaptors only), DC-145 and DC-152 (the trip band), DC-146 and DC-160 (the wrong 24 V adaptor case), DC-168, DC-169, DC-185, DC-210, DC-212.

## Environment, in short

- Supplies: the 12 V plug pack; misuse cases a reversed adaptor, a lower-voltage adaptor (5 V or 9 V), a 24 V adaptor, plugging in or out while on, and a short on the board.
- Temperature: indoor room, 0 to 40 °C basis; the board sits among the tree's top branches.
- No enclosure, no radio, nothing measured. The switching regulator is a noise source near home radio and TV; see [the emissions estimate](calculations/emissions.md).
- Standards: none named; not sold.

## Behaviour

- Off: the switch is off with the adaptor in; the LEDs are dark; the board draws 62 to 143 uA through the enable divider.
- Start-up: switch on (or plug in with the switch on); +5V rises, then +3V3; the LED data line is held low through reset; the LEDs start the current pattern.
- Running: a tap steps the pattern; a hold steps the brightness (DC-241).
- Power lost or unplugged while running: the LEDs go dark and nothing is damaged.
- Faults: a reversed adaptor is blocked by D101; a surge is clamped by D102 below the buck's 42 V; a short on +VIN trips F101; a short on +5V makes the buck hiccup; a hot board turns +5V off through TH201; too high a +5V is not guarded (DC-133).

## Test points

TP101 on +VIN, TP102 on ground, TP201 on +5V, TP401 on +3V3, TP701 on the LED data at the buffer output (the U701 side of R702), TP801 at the end of the LED chain. The SWD header is used for programming. There is no production test (one board, personal use). A bring-up test warms TH201 with hot air and checks that +5V turns off (DC-152).

## To confirm

The open and settled questions. "Answered" and "withdrawn" items keep their IDs so citations resolve.

| ID | State | Question | Outcome |
|---|---|---|---|
| TC-001 | withdrawn (DC-060) | Charging from USB-C | ended by the 12 V design |
| TC-002 | answered (DC-026) | Patterns by a microcontroller | yes, an Arm Cortex-M (DC-062) |
| TC-003 | answered | A power switch and one pattern button | both kept |
| TC-004 | answered (DC-027) | Region of use | Australia |
| TC-005 | withdrawn (DC-060) | Battery type | ended |
| TC-006 | withdrawn (DC-060) | Battery capacity | ended |
| TC-007 | withdrawn (DC-060) | Battery connector | ended; the input is the barrel jack |
| TC-008 | withdrawn (DC-060) | Run time per charge | ended |
| TC-009 | withdrawn (DC-060) | Charge time | ended |
| TC-010 | answered (DC-063) | Which LEDs | addressable full-colour, low current, as many as fit |
| TC-011 | answered | Pattern style | at least 4 patterns; since changed by DC-240 |
| TC-012 | answered (DC-063) | Size and shape | a star; since the 125 mm tree-topper (DC-174) |
| TC-013 | answered | Temperature | indoor room temperature |
| TC-014 | answered | Budget | parts under about 25 AUD |
| TC-015 | withdrawn (DC-060) | Low battery | ended |
| TC-016 | answered (DC-062) | Loading firmware | SWD, 10-pin 1.27 mm header |
| TC-017 | answered | Priorities | FR-01, FR-02, QC-02, QC-06, QC-07 must have; the rest wanted |
| TC-018 | answered | Protection before cost | yes |
| TC-019 | answered (DC-063) | Misuse cases | reverse polarity, a resettable fuse, over-voltage |
| TC-020 | withdrawn (DC-060) | Use while charging | ended |
| TC-021 | withdrawn (DC-060) | First test point list | replaced by TC-035 |
| TC-022 | withdrawn (DC-060) | Cell leads shorted | ended |
| TC-023 | withdrawn (DC-060) | Which cell sets the limits | ended |
| TC-024 | withdrawn (DC-060) | Cell temperature | ended |
| TC-025 | withdrawn (DC-060) | USB-C with no cell | ended |
| TC-026 | withdrawn (DC-060) | Wrong source on the cell header | ended |
| TC-027 | open | The adaptor itself: 5.5 x 2.1 mm centre-positive plug, 12 V, 1 A or more? | designed to these figures; read the adaptor's label before use |
| TC-028 | answered (DC-067) | Supply range | runs over a 12 V plug pack's range; survives a 24 V or reversed adaptor |
| TC-029 | answered (DC-067) | Switching or linear 5 V regulator | switching (the AP64200 buck) |
| TC-030 | answered (DC-067) | Room temperature as a figure | 0 to 40 °C ambient (a design figure, not from a source) |
| TC-031 | answered (DC-067) | Does the adaptor count in the cost | no |
| TC-032 | answered (DC-067) | Plug-in with the switch on; unplugging; adaptors below 12 V | a start-up; no damage; need not run below 12 V, no damage |
| TC-033 | answered (DC-067) | Hanging hole and jack place | no hole on the tree-topper; jack at the stem's foot (DC-174) |
| TC-034 | answered (DC-067) | Rails | 12 V in, 5 V for the LEDs, 3.3 V for the microcontroller |
| TC-035 | answered (DC-067) | Test points | as listed above |
