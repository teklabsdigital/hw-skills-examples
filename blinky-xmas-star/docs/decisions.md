# Decisions

This page summarises the design decisions behind the board. Each heading keeps its decision ID (DC-nnn), so a DC- ID cited in a script, a table, the schematic or another page can be looked up here. Each entry gives the decision in a sentence, the reason and its status.

The source is the project's decision log, which stays private because it is a working record. It quotes conversations and holds process entries. This page leaves out the process entries and who decided. Their IDs are listed once at the end, so no ID is left without an answer. Where a summary here and a figure in a published table disagree, the table is the newer source.

Status words: **in force**; **superseded by DC-nnn** (a later decision replaced it); **closed** (settled or answered, with the decision that did it); **open** (still waiting).

## Requirements and scope

### A fun board with dancing LEDs (DC-001)
The project started as a small board with moving LED patterns, first planned on a LiPo cell. Reason: the starting goal. Status: in force as the goal; the battery was ended by DC-060.

### Personal use, not sold (DC-004)
One board for the engineer's own use; no market scan and no sales standards. Reason: stated use. Status: in force.

### Tool versions pinned (DC-005)
Every tool and package uses an exact version released at least 30 days before use, with auto-update off. Reason: supply-chain risk. Status: in force.

### All SMD, hand assembly, 0805 by default (DC-010)
All parts are surface mount and hand assembled; nothing smaller than 0603, 0805 by default, exceptions only by decision. Reason: a hand-built board. Status: in force (exceptions: DC-131 for the LEDs).

### A microcontroller runs the patterns (DC-026)
A small microcontroller with firmware runs the light patterns. Reason: patterns can change later. Status: in force.

### Region of use: Australia (DC-027)
The board is used in Australia. Reason: sets the mains plug pack, the room temperature basis and the radio bands. Status: in force.

### Star shape (DC-047)
The board is a star for a Christmas tree. Reason: the engineer's wish. Status: closed (settled by DC-057, then reshaped by DC-173 and DC-174).

### Ground rules accepted for the first design (DC-057)
Derating at most 80 % of voltage rating and 50 % of power rating; microcontroller pins assigned from the datasheet; one schematic sheet in labelled blocks; 10 kOhm default pulls; solid ground copper on the back. Reason: the first proposals, accepted together. Status: in force, amended by DC-174 (both faces used) and DC-227 (back crossings).

### 12 V adaptor, no battery (DC-060)
The board runs from a 12 V adaptor; no battery and no charging. Reason: simpler and safer. Status: in force; it ended the battery and charging items.

### Arm Cortex-M over SWD (DC-062)
The microcontroller is an Arm Cortex-M part, programmed over SWD through a 10-pin 1.27 mm header. Reason: the engineer already has the programmer and cable. Status: in force.

### 12 V plug pack, addressable LEDs, input protection (DC-063)
A 12 V DC plug pack (1 A or more) into a 5.5 x 2.1 mm centre-positive barrel jack; USB-C dropped; addressable full-colour low-current LEDs at night brightness on a 5 V regulator; as many LEDs as fit; protection against a reversed or wrong adaptor. Reason: the simplified brief. Status: in force.

### Worker proposals for the supply and behaviour accepted (DC-067)
The board runs over a 12 V plug pack's output range and survives a 24 V or a reversed adaptor; a switching regulator for 12 V to 5 V; 0 to 40 °C ambient as the design basis; the adaptor not counted in the cost ceiling; plugging in with the switch on is a start-up; the test points of TC-035. Reason: each lies inside DC-063. Status: in force.

### Research basis (DC-068)
Prices at LCSC at one board's quantity, converted to AUD at a dated rate; night brightness taken as a 25 % firmware cap; the power switch on the buck enable pin; a 3.3 V microcontroller rail. Reason: the research needed fixed assumptions. Status: in force.

## Parts

### First part set chosen (DC-069)
The parts from the research's recommended set: barrel jack, polyfuse, reverse Schottky, TVS, AP64200 buck, LDO, LED buffer, microcontroller, SK6805MICRO-J LEDs and passives. Reason: inside the cost target and size ceiling. Status: in force, with later swaps (DC-111, DC-112, DC-117, DC-130, DC-193).

### 3.3 V microcontroller rail with a 5 V LED data buffer (DC-070)
The microcontroller runs at 3.3 V from an HT7333-A LDO, and a 74AHCT1G125 lifts the LED data to 5 V levels. Reason: 3.3 V is safe for any SWD probe. Status: in force.

### Power switch on the buck enable (DC-071)
A slide switch on the AP64200 enable pin turns the board off; the input protection stays live and draws microamps when off. Reason: a small switch, no switch in the 12 V path. Status: in force.

### First star size and LED count (DC-072)
A 100 mm star with 50 LEDs, five to an edge. Reason: as many as fit in the first size ceiling. Status: in force for the count of 50; the size grew (DC-134, DC-135) and the layout changed (DC-174, DC-175).

### Marked defaults while answers were awaited (DC-073)
Three points were drawn as marked defaults: IC supply pins judged against their operating range, the LED package exception, and the firmware brightness cap as the full-white guard. Reason: they needed the engineer's answer. Status: closed (answered by DC-131, DC-132 and the IC supply rule).

### Datasheets that are not the maker's latest copy (DC-075)
Datasheet rows taken from copies that could not be confirmed as the latest revision are marked "not confirmed latest". Reason: some makers refused automated download. Status: in force.

### Power switch wiring (DC-079)
Off pulls the AP64200 EN pin to ground; on leaves EN to its divider. Reason: the fewest parts. Status: in force.

### AP64200 exposed pad (DC-082)
Thermal vias in the exposed pad, as the datasheet land pattern shows; soldered by hot air. Reason: the pad is the heat path and ground. Status: in force.

### AP64200 EN pin rating read cautiously (DC-085)
The datasheet disagrees with itself on the EN rating; EN is never tied directly to VIN. Reason: the cautious reading costs nothing. Status: in force.

### First buck inductor rejected (DC-086)
The first inductor saturated below the AP64200's maximum current limit and its resistance was above the datasheet's limit, so a replacement was sought. Reason: datasheet limits. Status: in force (replacement in DC-117).

### First TVS rejected (DC-088)
The SMAJ28A clamped above the AP64200's input rating, so a lower TVS was sought. Reason: a protection part must protect the part behind it. Status: in force (replacement in DC-111).

### LDO datasheet pass method (DC-089)
How the HT7333-A datasheet rows were recorded (limits, pin rows, application circuits; third-party copy marked). Reason: consistency of the rows. Status: in force.

### LDO fed from 5 V; board self-powered while programming (DC-090)
The HT7333-A takes only the 5 V rail; its tab pad joins no other net; the board runs on its own adaptor while programming, and the programmer's target-voltage pin is a sense only. Reason: 12 V exceeds the LDO's ratings. Status: in force.

### PY32F003 pin-out variant (DC-092)
Settled the TSSOP-20 pin-out of the first microcontroller. Status: closed (the part was replaced, DC-130).

### LED data held low in reset (DC-094)
A pull-down on the buffer input keeps the LED data line low while the microcontroller is in reset. Reason: no stray data at power-up. Status: in force.

### SWDIO pull-up (DC-099)
SWDIO gets a board pull-up on the cautious reading of an inconsistent reference manual. Status: in force (kept for the STM32C011, DC-142).

### J-Link support for the first microcontroller (DC-100)
The first microcontroller was not on the programmer maker's supported list; a supported Cortex-M0+ was sought. Status: closed (DC-130).

### PY32F003 layout figures (DC-103)
Own figures for the first microcontroller's layout gaps. Status: closed (the part was replaced, DC-130).

### LED supply limit and buffered data (DC-106)
The LED supply limit is read cautiously as 5.5 V absolute maximum; the LED data is driven through the 5 V buffer because a 3.3 V output misses the LED's input-high threshold in the worst case. Status: in force.

### LED soldering and series resistors (DC-107)
Interim hand-assembly limits for the LEDs (the maker publishes no profile); the datasheet's series resistors on the data line are fitted. Status: in force.

### HT7333-A kept for 3.3 V (DC-109)
The LDO is kept; its short-circuit case was checked at the schematic stage. Status: in force.

### Input TVS: SMAJ24A (DC-111)
SMAJ24A replaces SMAJ28A: its clamp at full rated pulse (38.9 V) stays below the AP64200's 42 V rating, and it suits any 12 V adaptor and a regulated 24 V one. Status: in force.

### LED buffer in SOT-753 (DC-112)
74AHCT1G125GV (0.95 mm pitch) in place of the GW (0.65 mm). Reason: easier hand soldering. Status: in force.

### Jack footprint and TVS placement (DC-113)
The first jack footprint stayed not final until its pad mapping was settled. Status: superseded by DC-123.

### LDO single-point ground (DC-115)
The LDO's capacitors and ground pin meet at one top-layer point with vias to the back ground. Reason: meets the datasheet's single-point ground and the solid back ground together. Status: in force.

### Buck inductor: Bourns SRP1038A-100M (DC-117)
10 uH, 12 A saturation, 30 mOhm maximum, shielded. Reason: above the 4.5 A current limit and under 50 mOhm. Status: in force.

### Capacitance under DC bias (DC-118)
The buck capacitors were drawn at nominal value until the maker's DC-bias curves were saved. Status: closed (curves saved; effective values used in the calculations).

### Footprints made from the makers' drawings (DC-120)
The jack, inductor and buffer footprints are made or chosen from the makers' drawings and checked by script. Status: in force.

### Jack contacts 2 and 3 to return; SWD pin 7 open (DC-122)
Both jack return contacts join GND, so either reading of the drawing is safe; SWD header pin 7 is the key position and is left open. Status: in force.

### Input protection order (DC-123)
Jack, then the polyfuse, then the reverse diode, then the TVS ahead of the buck. Reason: a reversed adaptor is blocked before the TVS, and every surge into the TVS passes the fuse. Status: in force; replaces DC-113.

### Logical design choices (DC-124)
A divider and filter on the buck enable; a chain-end test pad; a reserved bulk capacitor position C101; not-fitted footprints for the buck's optional capacitors; a series resistor and filter on the button. Status: in force.

### Enable filter and input test point (DC-125)
The enable divider and filter on the long line to the switch; test point TP101 on the 12 V input after protection. Status: in force.

### How the logical review was run (DC-127)
The logical review gave the schematic-stage items results at the depth a logical design allows and marked the layout items "cannot tell" until the board existed; its heat estimate was kept as a working script, and it also looked at a 50 °C room, beyond the 0 to 40 °C basis. Status: in force.

### From the logical review (DC-128)
A strain-relief tie slot beside the jack; SWD header pins 7, 8 and 9 left for the cable check; a smaller inductor sought. Status: in force for the slot; other items settled later (DC-140, DC-149).

### Microcontroller: STM32C011F6P6 (DC-130)
The microcontroller is the STM32C011F6P6, a Cortex-M0+ that the engineer's J-Link supports. Status: in force; the PY32F003 rows are history.

### LED package exception and reflow (DC-131)
The LEDs' pads under the body are accepted for the 50 LED positions only, assembled in a reflow oven with hot-air rework. Status: in force.

### Heat guard: thermistor on the buck enable (DC-132)
A thermistor in the buck enable divider turns the 5 V rail off on a hot board; the firmware's 25 % brightness cap is the first guard. Status: in force.

### No over-voltage guard on 5 V (DC-133)
The risk is accepted that an open feedback resistor or a shorted buck switch puts the adaptor voltage on the 5 V rail and damages what is on it. Reason: the engineer's choice. Status: in force.

### The star made bigger (DC-134)
The 100 mm size ceiling is lifted; the 0805 LED capacitors and C101 are kept. Status: in force.

### Star size from the area needed (DC-135)
The smallest size, in 5 mm steps, that leaves 40 % of the free area for routing; about 125 mm. Status: in force (125 mm).

### Remaining proposals accepted (DC-136)
Two layers at 2 oz copper; an ESD diode on the button, none on the SWD header; regulated adaptors only in the build notes; and the other proposals of that batch. Status: in force.

### Thermistor as the whole low leg of the divider (DC-138)
The NTC is the whole low leg of the enable divider with about 178 kOhm above it; nominal trip about 66 °C at 12 V. Status: in force (band in DC-145).

### STM32C011F6P6 pin plan (DC-139)
LED data on PA7 (pin 14) with SPI1 MOSI as the first drive; the button on PA0 (pin 7); SWD on PA13 and PA14; NRST on pin 6; no crystal. Status: in force.

### No BOOT0 jumper (DC-140)
BOOT0 shares the SWCLK pin, so recovery is by the programmer connecting under reset through NRST. Status: in force.

### STM32C011F6P6 support parts (DC-142)
A 4.7 uF capacitor at VDD beside the 100 nF; no external NRST pull-up, NRST capacitor kept; SWDIO pull-up kept. Status: in force.

### Unused pins set by firmware (DC-143)
Firmware sets unused pins to analog at start-up, with no board ties. Status: closed (accepted, DC-160).

### Heat-guard trip band (DC-145)
The trip band is accepted at 59.4 to 73.0 °C worst case; the board must stay below 55 °C in normal running at 40 °C with the cap; the buck's loop is confirmed by a bench load-step check. Status: in force.

### Wrong 24 V adaptor rows (DC-146)
Three ratings that are tight only with a wrong 24 V adaptor are accepted for that case only. Status: closed (accepted, DC-160).

### STM32C011F6P6 footprint, moisture handling, SWD pins (DC-149)
KiCad's TSSOP-20 footprint kept; the part handled as moisture level 3; SWD header pin 9 grounded as the maker's hardware guide draws, pins 7 and 8 open. Status: in force.

### Thermistor footprint and bring-up test (DC-152)
KiCad's 0805 footprint; with soldering drift the trip band is about 58 to 74 °C; a bring-up test warms the thermistor with hot air and checks that 5 V turns off. Status: in force.

### Button ESD land and supply margins (DC-155)
The button ESD diode keeps the hand-soldering land; the 3.3 V margin is judged against the microcontroller's operating range. Status: in force.

### No ESD on the switch line; button debounce (DC-157)
No ESD part on the power switch line; the LDO's unpublished short-circuit current accepted. Status: in force, except the firmware debounce, replaced by DC-158.

### Button debounced in hardware only (DC-158)
The button's RC filter is sized to cover its bounce time; the firmware reads the line as it is. Status: in force.

### Pull on PA12 (DC-159)
A 10 kOhm resistor holds PA12 at the bootloader's idle level, so a blank part cannot be woken by noise. Status: in force.

### Batch of proposals accepted (DC-160)
Unused pins to analog by firmware; the wrong 24 V adaptor rows for that case only; solid back ground; two layers for the microcontroller. Status: in force.

### From the last schematic build (DC-162)
A 10 kOhm pull-down on PA11 for a silicon erratum; PA7 push-pull at speed setting 01; brown-out reset level 3; the independent watchdog on. Status: in force.

### Four datasheet rows put to the engineer (DC-163)
Four rows from the last schematic build were proposed to the engineer: the LED data pins' unpublished rating met (they stay between 0 V and the supply); the microcontroller's inputs with no supply met (the J-Link drives nothing without its voltage sense); a 1 uF capacitor beside clamp diodes not applying (the button's diode clamps to ground). Status: closed (accepted, DC-171).

### Button ESD diode kept (DC-164)
PESD5V0U1UA kept; in stock at LCSC; its clamp against the pin limit is met. Status: in force.

### How the schematic review was run (DC-165)
The schematic review set microcontroller pin 6 as not a control input in the pin table (the check cannot count its internal pull); left the superseded rows of the first microcontroller as history, so one power-up check keeps 5 failures on those rows; and worked the DC-bias and heat figures in working scripts. Status: in force.

### From the schematic review (DC-166)
More input capacitance at the buck; the buck's turn-on below 3.7 V accepted; the polyfuse at 83 to 88 % of its hold current on a warm board accepted; the AM band and a filter position on the 12 V lead noted. Status: in force (input capacitors finalised in DC-169).

### Schematic-review rows put to the engineer (DC-167)
Rows from the schematic review were proposed to the engineer: the 3.3 V regulator's output rating and reverse current met (the rails fall together); the fuse's 20 A maximum and current-rise rows met, with a bench short test; the 12 V input's surge basis taken as an adapter's hot-plug only (indoors, not sold), which settles the six SMAJ24A surge rows; the series resistor as ESD protection not applying; the thermistor's unpublished voltage rating accepted at 9.45 V worst case. Status: closed (accepted, DC-171).

### From the input simulation (DC-168)
C101 stays not fitted with its footprint kept; hot-plug peaks stay well under the buck's 42 V. Status: in force.

### From the fix-up build (DC-169)
Six 10 uF input capacitors, so the datasheet's 20 uF is met at 12.6 V outright; FB101 a 1206 0 ohm link with a bead as alternate; the 260 °C soldering limit in the build notes. Status: in force.

### C206 from LCSC (DC-170)
C206 (5.6 nF) is FH 0805B562K101NT from LCSC, so the order stays at one supplier. Status: in force.

### Schematic checkpoint passed (DC-171)
The schematic was accepted with the remaining rows as proposed. Status: in force.

## The tree-topper board

### Board maker and board sprint plan (DC-172)
JLCPCB as the board maker, with the board work planned in parallel steps. Status: in force (confirmed in DC-179).

### Tree-topper shape proposed (DC-173)
A star for the top of the tree with LEDs on both faces, a stem below for the parts and zip-tie slots. Status: closed (accepted, DC-174).

### Tree-topper accepted (DC-174)
25 LEDs per face, 50 in all; the star 125 mm; a stem about 30 mm wide carries every other part on its front; two pairs of zip-tie slots; the jack at the stem's foot pointing down; solid ground on the back of the stem; no hanging hole. Status: in force; amends DC-057.

### LED layout (DC-175)
Five LEDs per point, the back a mirror of the front; the data chain runs round the front (LED 1 to 25), then round the back (26 to 50). Status: in force.

### Electrical review of the new shape (DC-176)
The electrical design was reviewed again before the board rules. Status: closed (DC-181).

### Router set up (DC-177)
The published grid router at a fixed commit, built locally and tested; wide nets get a width minimum in the rule file. Status: in force.

### Board stack-up (DC-178)
JLCPCB standard two-layer 1.6 mm FR-4 at 2 oz outer copper; ENIG finish; green mask; cautious figures where the maker's pages disagree; the maker's page copies are not published. Status: in force; the mask colour replaced by DC-291 (black).

### Decide inside the requirements, keep it simple (DC-179)
Open points inside the requirements are decided and logged; nothing the objective does not need is added; JLCPCB confirmed. Status: in force.

### Fold-in accepted; cost (DC-180)
Parts at 12.49 USD (18.82 AUD) per board against the 25 AUD ceiling. Status: in force (figure as of 2026-12-03).

### Thermistor on the star (DC-181)
TH201 moves onto the star's front at its hottest point, so the heat guard sees the LEDs' heat; each back LED at least 5 mm along the outline from the front LED behind it. Status: in force.

### SWD header ESD (DC-182)
No ESD part on the SWD header, which is touched only when the board is fitted and unpowered. Status: closed (confirmed, DC-185).

### Tree-topper fold-in (DC-183)
The test pad on the buffer side of R702; the requirements rewritten for the tree-topper. Status: in force.

### Answers on ENIG, thermistor place and SWD ESD (DC-185)
ENIG confirmed; TH201 where the board radiates most heat; no ESD on the SWD header. Status: in force.

### Small open rows settled (DC-186)
Hand-soldering lands kept for the STM32C011 and the ESD diode; wave-soldering rows do not apply; similar small rows closed. Status: in force.

### Board rules and physical definition (DC-187)
The stack-up, 123 first constraints, the star and the 30 x 95 mm stem with its slots. Status: in force, extended by later constraint rounds.

### Hollow star (DC-188)
A star-shaped cutout leaves a frame of even width; the outline, LEDs, stem and jack are unchanged. Status: in force.

### How the hollow star is drawn (DC-189)
Frame 10 mm; cutout corners rounded 1.0 mm; star tips rounded 1.5 mm. Status: in force.

### Hollow-star heat (DC-190)
At the 25 % cap in a 40 °C room the hottest corner reaches about 58.5 °C. Status: closed (DC-192).

### Hollow-star heat accepted (DC-192)
The 58.5 °C corner is accepted with a bench check at bring-up; the cap stays 25 %, the frame 10 mm. Status: in force.

### Through-hole jack (DC-193)
J101 becomes a through-hole jack so the lead's pull is held by plated holes. Status: in force.

### XKB DC-044A-2.5A-2.0 (DC-194)
The through-hole jack: same 5.5 x 2.1 mm plug, 30 V, 3 A, five plated holes. Status: in force.

### Outline and LED positions approved (DC-197)
The hollow star, the stem, the slots and the jack placement as drawn. Status: in force.

### Constraint sufficiency review (DC-198)
132 constraints, 125 whole and 7 partial; the jack's ground pins keep thermal-relief spokes for hand soldering. Status: in force.

### What fills the star's frame (DC-199)
Put as a question: what fills the frame inside the +5V rings. Status: closed (DC-200, then DC-201).

### +5V copper in the frame (DC-200)
The frame filled with +5V copper on both faces. Status: superseded by DC-201.

### One net per layer on the star (DC-201)
On the star the front copper is a solid +5V plane and the back a solid GND plane; each LED and capacitor takes one via to the other plane. Reason: lower drop, better heat spread, solid ground. Status: in force; replaces DC-200.

### Emissions estimate (DC-202)
A deterministic script estimates radiated and conducted emissions as a one-page yardstick; no limit is a requirement. Status: in force.

### Emissions from data on hand (DC-203)
No test gear bought; the calibration section stays empty until bench measurements. Status: in force.

### Bypass capacitor habit (DC-204)
Each bypass capacitor is assigned to a named IC power pin, placed beside it and joined by a direct same-layer track with no via between; the supply enters at the capacitor. Status: in force.

### Floor plan proposed (DC-205)
Seven zones, nine channels and the keep-outs. Status: closed (accepted, DC-209).

### Planes and bypass habit on the star (DC-206)
How DC-201 and DC-204 combine at each LED. Status: closed (DC-210).

### Emissions estimate accepted (DC-207)
Lowest typical radiated margin 4 dB; the clearest issue is conducted 500 kHz ripple on the lead. Status: in force.

### Input filter question (DC-208)
Whether to fit an LC filter on the 12 V lead now. Status: closed (DC-210).

### Floor plan accepted (DC-209)
Placement may start on the accepted floor plan. Status: in force.

### Filter at bring-up; LED supply through the capacitor (DC-210)
The 0 ohm link stays in FB101 and the LC filter is decided at the bring-up AM check; each front LED's supply reaches the plane only through its capacitor. Status: in force.

### Constraints rewritten (DC-211)
144 constraints after the planes and bypass changes. Status: in force.

### Input filter option parts (DC-212)
For the bring-up AM check: a 2.2 uH 1206 inductor for FB101 and a 100 uF 50 V capacitor for C101, both not fitted. Status: in force.

### Filter option protection points (DC-213)
The option inductor's rating against the fuse. Status: closed (DC-224).

### Independent sufficiency read (DC-214)
26 whole, 8 partial; no-fill areas over each front LED's supply pad and track build DC-210 as written. Status: in force.

### Waiver: test pads have no 3D model (DC-215)
Bare copper test pads have no body to model. Status: in force.

### Buck input capacitors per Figure 34 (DC-216)
C201, C202 and C205 placed as the AP64200 Figure 34 draws them before routing. Status: in force.

### Placement hand-back accepted (DC-217)
Two 3D stand-in models kept; airwire crossings judged on the routed board. Status: in force.

### Placement checkpoint passed (DC-218)
Routing starts after the buck capacitor moves. Status: in force.

### Labels placed for silkscreen (DC-219)
Designators placed by the generator. Status: amended by DC-258 (no designators printed).

### Constraint additions (DC-220)
Rows added and a project check (through_cap.py) listed in the build. Status: in force.

### CN-013 and CN-014 to Figure 34 (DC-221)
C201's +VIN pad within 2.0 mm of U201 pin 2, as Figure 34 draws. Status: in force.

### The stem's one crossing (DC-222)
How +VIN and the +5V trunk cross on the stem. Status: closed (DC-223).

### One +VIN hop on the back (DC-223)
The crossing is one short +VIN hop on B.Cu, clear of the grip band and the hot and output loops. Status: in force.

### Filter option accepted (DC-224)
The option inductor is kept; FB101 stays 1206. Status: in force.

### Grounding rows over own figures (DC-225)
At U401 the datasheet's single ground point wins over an own-figure via rule; the stem's front ground fill and the router's limits handled. Status: in force.

### Back copper rule proposed (DC-226)
A bounded rule for back-side crossings. Status: closed (DC-227).

### Bounded back crossings on the stem (DC-227)
The stem's back is GND except short crossings where one-layer routing dead-ends: each under 10 mm, none under the hot loop, the switch node or L201, none in the grip bands, GND stitched beside, each listed. Status: in force.

### First routed board accepted (DC-228)
DRC 0 violations; hot loop 6.3 mm2, output loop 15.2 mm2; a finishing unit follows. Status: in force, as amended by DC-229 and DC-230.

### Star planes kept whole (DC-229)
Both star planes stay whole with no neck under 2.0 mm; the data chain crosses where it must. Status: in force, count corrected by DC-230.

### Plane clearance and crossing count (DC-230)
The star planes' zone clearance set explicitly; the crossing count corrected. Status: in force.

### Routed board run 3 accepted (DC-231)
DRC clean; a capacitor-edge check fault noted. Status: in force.

### Converter copper as zones (DC-232)
Every switching converter's power nodes are filled zones shaped to the maker's layout example, not tracks. Status: in force (with DC-234, DC-235).

### Fillets read from the figure (DC-233)
The corner style follows the datasheet figure. Status: refined by DC-234.

### Chamfered corners per Figure 34 (DC-234)
Figure 34's zones have 45 degree chamfers, so the buck zones use chamfer corner smoothing. Status: in force.

### Every buck node a zone (DC-235)
Besides +VIN, SW, +5V and GND, the small nodes Figure 34 draws (BST, COMP, FB) are zones too. Status: in force.

### Figure 34 copper areas carried (DC-236)
The copper-shape parts of Figure 34 became constraints. Status: in force.

### AP64200 layout items 1 to 9 (DC-237)
Each layout item checked against the board. Status: closed (DC-244).

### Buck parts checked against the datasheet equations (DC-238)
A one-page check of the buck parts against the AP64200 equations (see [calculations/buck-design.md](calculations/buck-design.md)). Status: in force.

### Optimal parameters in one report (DC-239)
Complex parts' tuning formulas collected into one plain report. Status: in force (board-wide report to come).

### Firmware: ten patterns, a sleep pattern, remembered choice (DC-240)
Ten Christmas-theme patterns and one sleep pattern; each press steps on; the last choice is remembered across power-off. This changes FR-04's "first pattern at each switch-on". Status: in force.

### Tap and hold on the button (DC-241)
A tap steps the pattern; a hold steps brightness (Low 3, Medium 6, High 12, Max 25 % of full); a 20 s hold resets to pattern 1 at Max. The 25 % cap stays the ceiling. Status: in force.

### Buck design sheet accepted (DC-242)
The datasheet's Eq. 12 and Eq. 17 disagree; Eq. 17 is used because it reproduces the datasheet's own example. Status: closed (confirmed, DC-244).

### Buck zones accepted; C204 to move (DC-243)
Eleven chamfered zones per Figure 34; two limits raised; the SW zone area becomes a project check (zone_area.py, at most 21 mm2). Status: in force.

### Buck recommendations accepted (DC-244)
No VIN copper on the back; the buck design sheet confirmed with every part kept; C204 moves beside C203. Status: in force.

### Firmware confidence from tests (DC-245)
Host tests, a visual previewer and, on the first board, a logic analyser on the LED data and SWD debugging; no emulator. Status: in force.

### Target toolchain install approved (DC-246)
An exact Arm GNU Toolchain release at least 30 days old, checksum verified, no updater. Status: in force.

### Toolchain installed (DC-247)
Arm GNU Toolchain 15.3.rel2, arm-none-eabi, released 2026-10-12. Status: in force.

### Publish the design records that help others (DC-248)
Audit the design records and propose which belong in docs/. Status: open (answered in part by DC-253 and this docs/ folder).

### C204 at Figure 34's spot (DC-249)
C204 moves to Figure 34's place right of C205; CN-016's limit becomes 3.5 mm for C204 only. Status: in force.

### Feedback sense from L201.2 (DC-250)
The divider's +5V sense takes off at the inductor's 5 V pad, a stated departure from Figure 34; the sense may drop to the back through vias where the top cannot carry it. Status: in force.

## Publishing and the board's markings

### Routed board crossings judged with planes set aside (DC-252)
Airwire crossings on the stem are counted with the plane and trunk nets set aside. Status: in force.

### Publishing model and licences (DC-253)
The build-input tables published in place, a docs/ set of pages, the rest of design/ private; three licences: MIT for code, CERN-OHL-P-2.0 for hardware, CC BY 4.0 for documents. Status: in force; amends DC-030.

### Datasheets published with a notice; licence on the board (DC-254)
The datasheet PDFs and text extracts are published with a notice that they are the makers' property; the back silkscreen carries the hardware licence and copyright. Status: in force; supersedes DC-012 for publishing.

### No URL on the board (DC-255)
The back silkscreen licence block is two lines only. Status: in force.

### Silkscreen in Arial (DC-256)
Silkscreen text is set in Arial, sized so its thinnest stroke meets the maker's minimum line width. Status: in force.

### Silk details (DC-257)
Arial Bold; text heights; a label may sit on a neighbour's courtyard margin, never on its body or pads. Status: in force.

### No designators on silk (DC-258)
No reference designator is printed; designators stay on the fabrication layer for the assembly drawing. Status: in force.

### Labels only at the header and the plug (DC-259)
Besides the board name and licence block, only the programming header's pin 1 mark and the power plug's label are printed. Status: in force, plug label refined by DC-260.

### Plug label: range and polarity (DC-260)
J101's label gives the input range in volts DC and the centre-positive polarity symbol with "CENTRE +" and "SLEEVE -". The range is the one the board is shown to run over, not the survive range. Status: in force.

### Waiver of the stem crossing count (DC-261)
A board check that cannot set the plane nets aside is waived; counted by hand with them set aside, 1 crossing against a limit of 7. Status: renewed by DC-278 after the rebuilds (the count unchanged); the constraint is now judged by review (DC-281).

### Silkscreen as built (DC-265)
Silk text heights 1.2 mm on the front and 1.7 mm on the back replace DC-257's 1.0 and 1.5 mm: measured on the glyphs, Arial Bold has a 0.191 mm stroke at 1.2 mm and 0.159 mm at 1.7 mm, over the maker's 0.15 mm, and KiCad's DRC passes every glyph. The copyright line wraps to two centred lines on the back, its wording unchanged. J101's range reads "10-12V DC": the low bound 10 V is where the heat guard's coolest trip reaches the 55 °C running ceiling (DC-145) at 9.75 V; the high bound 12 V is set by the power switch's 12 V rating at 80 % (DC-057) on a 0 °C board. "CENTRE +" and "SLEEVE -" sit beside J101's mouth, the polarity symbol under the range. The rule is constraint CN-123 in [board-rules.md](board-rules.md). Status: in force.

## Board review, checkpoint and fabrication

### Stack-up analysis accepted; a second 12 V via planned (DC-266)
The stack-up analysis found every item inside its limit: the warmest power path 3.5 °C against 10 °C, the far LED at 4.78 V or more. The one 0.3 mm via on the 12 V supply was at its margin (8.45 °C at the worst corner); it was accepted, with a second via to be added on the next rebuild. Status: in force; the via was added by the rebuild of DC-272. Those figures are for the board of that time: on the final board the converter's ground zone is the warmest item, 8.5 °C against 10 °C, at the margin ([calculations/stackup.md](calculations/stackup.md)).

### Fixes from the board reviews (DC-272)
One rebuild for what the full and blind reviews found: a 100 nF capacitor C214 at the converter's input pin, as the maker's evaluation board has; C209 moved to the enable pin; C210 to C213 and FB101 turned across the stem (CN-114); 5 x 5 mm copper round D101; a second 12 V via; the converter's exposed-pad vias open on the back so a hand build can feed solder from below, with a continuity check at assembly. The output capacitors C203 and C204 were to move to the inductor only if the output loop did not grow; it grew, so they stayed. The fuse and diode temperatures are read at the bench; F101 moves on a later revision if above 60 °C. Reason: each is the maker's own example or an ordinary part of a converter input; about 0.01 USD. Status: in force.

### Two board checks waived on known tool limits (DC-273)
Two board checks fail on tool misreads already explained in their constraints (turned courtyards read wrongly; a needed detour on the LED chain's last track). They are waived for the fabrication script with those reasons. Status: in force; the constraints are now judged by review (DC-281).

### The second rebuild (DC-274)
The ground join from the input capacitors to the converter's pad, a 0.26 mm neck, is widened; C214 takes C201's place at the input pin with C201 moved up; C209 goes to the enable pin with the 3.3 V track moved. Status: in force.

### The power socket's centre pin (DC-276)
Pad 4 of J101 is the plug's centre pin, about 90 % sure from four sources: the maker's drawing, the supplier's footprint and symbol, another maker's drawing of the same socket with the centre pin labelled, and photos. The board is unchanged; one socket is metered before soldering. Status: in force.

### Second rebuild accepted (DC-277)
The input loop is 3.72 mm2 (was 6.30) through the pad centres; C209 is 2.7 mm from the enable pin (was 10.3). The ground join is 0.52 mm, short of a pad's width; the maker's own layout would need a via the design's habits rule out, so the 0.52 mm join, with the pad's 12 vias and the capacitors' ground vias to the back plane, went to the engineer. Status: in force; accepted by the engineer (DC-279).

### Crossing waiver renewed; the 12 V to 3.3 V gap (DC-278)
The crossing count of DC-261 is unchanged after the rebuilds, so the waiver is renewed. The 12 V copper is 0.161 mm from the 3.3 V track, inside the maker's spacing; widening it to 0.3 mm was offered to the engineer. Status: in force; widened by DC-279.

### Board checkpoint (DC-279)
The engineer accepted the board and every decision taken on the engineer's behalf: the 0.52 mm converter ground join; D102's copper row does not apply (it conducts only in a surge); the not-fitted filter parts' rows do not apply while they are not fitted; no ESD parts on the programming socket; the hollow star's heat with a bench check; the LED supply copper; the input filter decided at the bring-up radio check; the option inductor's rating. And one change: the gap between the 12 V and 3.3 V copper widened to at least 0.3 mm (constraint CN-168). Status: in force.

### Checkpoint recorded (DC-280)
The checkpoint is recorded on the rebuilt board, whose only change is the 0.3 mm gap. The enable line stays 0.161 mm from the 12 V copper: a bridge there could only hold the converter on, with no damage path. Status: in force; re-recorded by DC-285.

### Review verdicts for the fabrication script (DC-281)
Three constraints whose script checks fail on known tool limits (DC-231, DC-273, DC-278) are judged by a reviewer instead, each verdict naming its decision. One consolidated verdict list covers every review-judged constraint of the checkpoint board. The order folder is `hardware/jlcpcb/`, for hand assembly of five boards. Status: in force.

### One via on three small ground pieces (DC-282)
Three small front ground pieces on the stem have one via each to the back plane, not the two the habit asks; none floats. Accepted by the engineer, no board change. Status: in force.

### Silkscreen lines widened to 0.15 mm (DC-283)
Footprint outlines and pin-1 marks, drawn 0.12 mm wide by KiCad's library, are widened to JLCPCB's 0.15 mm minimum. The engineer agreed the checkpoint in advance, if board compare shows only silk widths changed. Status: in force.

### The converter's pin-1 mark (DC-284)
After the widening, U201's pin-1 triangle came within 0.125 mm of C205's outline. It is drawn as a filled triangle with no outline, which leaves 0.200 mm and a clean design-rule check with nothing accepted. Status: in force.

### Checkpoint on the final board (DC-285)
The checkpoint is recorded on the board with the silk widths changed, after board compare showed only those changes and the design-rule check was clean. Status: in force.

### A capacitor out of stock (DC-286)
The 10 uF capacitor CL31B106KBHNNNE (LCSC C89632, 8 per board) showed 0 stock at LCSC; it stays in the design and is bought from DigiKey, the second supplier, if LCSC has not restocked. LCSC refused automated reads, so prices and stock are checked by the engineer at order time. Status: in force.

### Order files accepted (DC-287)
The order files for the checkpoint board are made: `hardware/jlcpcb/blinky_gerbers.zip` and its companions, built twice with identical bytes, read back and compared with the board. They went through JLCPCB's own file check, which loaded the zip without error (DC-291). Status: in force.

### Two solder stencils (DC-289)
Two solder-paste stencils are ordered from JLCPCB with the boards, one for each face (top and bottom); the paste layers are in the order zip. Status: in force.

### Black solder mask; JLCPCB's file check passed (DC-291)
The solder mask is black with white silkscreen, chosen by the engineer at order time; it replaces the green of DC-178 for the order. JLCPCB's own file check loaded the order zip without error. The order files do not change: the Gerbers and ORDER_NOTES.md carry no mask colour. Status: in force.

## Repository

### Third-party PDFs not committed (DC-012)
Saved makers' documents were kept out of git. Status: superseded by DC-254 for publishing.

### design/ kept private (DC-030)
The design records are not published. Status: amended by DC-253 (the build-input tables are published).

### Public pages stand alone (DC-262)
Each page in docs/ carries its content in full, so a reader never has to open design/ or run a script: calculation results with their equations, inputs, corners, limits and verdicts; the tables written out; figures as images. The data-heavy pages are generated from their sources by scripts/gen_docs.py, which can check that they are current; the prose pages are written by hand. Links into design/ appear only as "source, to rerun". Status: in force.

### A stack-up analysis (DC-264)
A calculation of the stack-up as ordered is added: the current capacity and temperature rise of every power path as routed (limit a 10 °C rise at the worst-case current), via currents, signal impedance and critical length, voltage spacing, and the star's plane-pair capacitance. Its page is [calculations/stackup.md](calculations/stackup.md). Status: in force; the analysis is written (DC-266).

## Process, not published

These IDs are process entries (settings, models, prompts, commits, tool runs, work-unit acceptances, questions put and answered) or entries no public file cites. They are not summarised here.

DC-002 DC-003 DC-006 DC-007 DC-008 DC-009 DC-011 DC-013 DC-014 DC-015 DC-016 DC-017 DC-018 DC-019 DC-020 DC-021 DC-022 DC-023 DC-024 DC-025 DC-028 DC-029 DC-031 DC-032 DC-033 DC-034 DC-035 DC-036 DC-037 DC-038 DC-039 DC-040 DC-041 DC-042 DC-043 DC-044 DC-045 DC-046 DC-048 DC-049 DC-050 DC-051 DC-052 DC-053 DC-054 DC-055 DC-056 DC-058 DC-059 DC-061 DC-064 DC-065 DC-066 DC-074 DC-076 DC-077 DC-078 DC-080 DC-081 DC-083 DC-084 DC-087 DC-091 DC-093 DC-095 DC-096 DC-097 DC-098 DC-101 DC-102 DC-104 DC-105 DC-108 DC-110 DC-114 DC-116 DC-119 DC-121 DC-126 DC-129 DC-137 DC-141 DC-144 DC-147 DC-148 DC-150 DC-151 DC-153 DC-154 DC-156 DC-161 DC-184 DC-191 DC-195 DC-196 DC-251 DC-263 DC-267 DC-268 DC-269 DC-270 DC-271 DC-275 DC-288 DC-290 DC-292
