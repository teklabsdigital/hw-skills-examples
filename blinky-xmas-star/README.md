# Blinky Xmas Star

This is an open hardware design for a star that sits at the very top of a Christmas tree. The star is 125 mm across, with 50 small colour LEDs round its outline, 25 on each face, that light up in moving patterns. It runs from a 12 V wall adapter (plug pack). One button changes the pattern and a slide switch turns it off. The design files are called `blinky` for short.

It is one of the [hw-skills examples](../README.md). The whole board was designed with [hw-skills](https://github.com/teklabsdigital/hw-skills), AI skills for designing circuit boards in KiCad, a free program for drawing circuit boards. An AI assistant (Claude Code) did the detailed work, from reading the datasheets to drawing and checking the board, and an engineer directed it and made the decisions. The star is small, but it has the parts that often make boards go wrong: a switching power supply, input protection, a microcontroller and a fast data line to 50 LEDs. So it is a fair test of the method, and the results of every step are published here: the requirements, the calculations, a summary of the decisions, the reviews and the design files.

<img src="docs/images/render-angled.png" width="300" alt="The board, front, angled"> <a href="https://teklabsdigital.github.io/hw-skills-examples/blinky-xmas-star/docs/assets/blinky-xmas-star.mp4"><img src="docs/assets/blinky-xmas-star-video.jpg" width="300" alt="Still from the video: the star lit on top of a Christmas tree"></a>

**[▶ Watch the 34-second video](https://teklabsdigital.github.io/hw-skills-examples/blinky-xmas-star/docs/assets/blinky-xmas-star.mp4)**: one blinking LED, then the datasheets, schematic, board, firmware and factory files, and the finished star lit on a tree. The file is [docs/assets/blinky-xmas-star.mp4](docs/assets/blinky-xmas-star.mp4).

**[Try it in your browser](https://teklabsdigital.github.io/hw-skills-examples/blinky-xmas-star/firmware/sim/preview.html)**: see the star's light patterns, made by its own firmware code, and press its button. A tap moves to the next pattern; a hold steps the brightness, as the [firmware README](firmware/README.md#the-button) describes. If the page does not open, download [firmware/sim/preview.html](firmware/sim/preview.html) and open it in your browser.

> **Status: One star built and running (2026-12-20); the full bring-up checks are not yet recorded.**
>
> - An AI assistant drew this design. A human engineer directed it and made the key decisions.
> - The board review is finished and the engineer accepted the board. The files for the board maker are made, read back and checked against the board, and JLCPCB's file check took them without error; [docs/reviews.md](docs/reviews.md) says what the reviews found and what changed.
> - The first star is built. Its smoke test passed (the 5 V converter and the 3.3 V regulator work, with no unusual current draw), the firmware runs on all 50 LEDs, and the heat cut-out worked when tested. The other checks in [docs/bring-up.md](docs/bring-up.md) are not yet recorded, so most numbers in the design are still calculations from datasheet values; the 12 V input was simulated with a stand-in model of the power converter.
> - The firmware runs on the first star, and is also tested on a computer down to the register writes.
> - It is a one-off for personal use, not a product. Do not leave it running unattended on a tree until your own board has passed the checks in [docs/bring-up.md](docs/bring-up.md).

## How it works

In plain words, from the plug to the lights:

1. **Power in.** A 12 V wall adapter plugs into a round barrel socket at the foot of the stem. Three parts protect the board: a fuse that resets itself after a short, a diode that blocks an adapter wired the wrong way round, and a clamp that soaks up voltage spikes. The board survives a reversed plug or a 24 V adapter by mistake.
2. **12 V to 5 V.** A buck converter, a switching regulator that steps the voltage down without wasting much as heat, turns the 12 V into 5 V for the LEDs. The slide switch turns this converter off, which turns the star off.
3. **5 V to 3.3 V.** A small linear regulator makes 3.3 V from the 5 V for the microcontroller.
4. **The brain.** A microcontroller (a small, cheap processor, here an STM32C011) runs the light patterns. It sends the colour of every LED down one data wire. A buffer chip lifts that signal from 3.3 V to the 5 V the LEDs expect.
5. **The LEDs.** The 50 LEDs are "addressable": each has a tiny chip inside that takes its own colour from the data and passes the rest on to the next LED. The chain runs round the front of the star and then round the back.
6. **The button.** A tap moves to the next pattern; a hold changes the brightness. There are 22 patterns and a sleep pattern, and the star remembers the last one. Brightness is capped at 25 % of the LEDs' full power, which keeps the star cool. See all the patterns in your browser with the [previewer](https://teklabsdigital.github.io/hw-skills-examples/blinky-xmas-star/firmware/sim/preview.html), or download [firmware/sim/preview.html](firmware/sim/preview.html) and open it.
7. **The heat guard.** A heat sensor (a thermistor) on the star turns the 5 V off if the star gets too hot, at about 58 to 74 °C. It is a second guard, in case the brightness cap fails.
8. **Programming.** A small 10-pin socket takes a standard SWD programmer (SWD is the chip's two-wire programming port), such as a J-Link, to load the firmware.

The calculations behind each of these, with their sources, are in [docs/calculations.md](docs/calculations.md).

## How it was made

The design followed the [hw-skills](https://github.com/teklabsdigital/hw-skills) method, in its five steps: requirements, parts, schematic, board and fabrication files (see the [collection README](../README.md#the-method)).

**What the engineer decided.** The engineer set the goal in a few sentences (a fun board with dancing LEDs) and answered the AI's questions as they came up. The big choices were the engineer's: a star to hang on the tree, then reshaped as a tree topper with 25 LEDs on each face; a 12 V wall adapter instead of a battery; a microcontroller the engineer's own J-Link programmer supports; a heat guard as well as the brightness cap; solid 5 V and ground copper on the two faces of the star; filled copper shapes for the converter, as its maker's layout example shows; a clean board with no part labels printed; a black board with white printing; JLCPCB as the board maker; and publishing the datasheets with the design.

**What the AI did.** The engineer talked to one AI skill, hw-coordinator, which planned the work in short rounds and asked the questions. It handed each piece of work to a separate AI worker, following the hw-worker skill, with a written brief. The workers:

- read every part's datasheet and turned each instruction and limit in it into a numbered line the design is checked against;
- wrote and ran every calculation as a script, with its sources and worst cases;
- simulated the 12 V input: plugging in a live adapter, the LEDs switching on all at once, and start-up;
- wrote the Python scripts that draw the schematic and the board, and placed and routed the board with an automatic router;
- reviewed each stage against the requirements, the datasheets and the method's checklists, and wrote a report each time.

Where the AI decided a smaller point on the engineer's behalf, it logged the decision with its reason, for the engineer to see later. The AI's briefs, reports and conversations are working records and stay private; what they decided and found is summarised in the pages below.

**Where to see it.** Everything is in [docs/](docs/README.md):

- what the board must do: [docs/requirements.md](docs/requirements.md);
- a summary of the design decisions and their reasons: [docs/decisions.md](docs/decisions.md);
- every calculation, worked from the datasheet equation to the verdict: [docs/calculations.md](docs/calculations.md);
- every datasheet line the design is checked against: [docs/datasheet-rows.csv](docs/datasheet-rows.csv);
- the board rules and constraints: [docs/board-rules.md](docs/board-rules.md);
- the reviews and what they found: [docs/reviews.md](docs/reviews.md) and [docs/findings.md](docs/findings.md);
- the schematic, as a PDF to read without KiCad: [docs/blinky-schematic.pdf](docs/blinky-schematic.pdf);
- how to order, solder and first test a board: [docs/bring-up.md](docs/bring-up.md).

## Guide to the folders

| Folder | What is in it |
|---|---|
| [hardware/](hardware/) | The KiCad project: schematic, board, rules, project footprints and 3D models, the list of connections (netlist) and the bill of materials. Open `hardware/blinky.kicad_pro` in KiCad 10 to look at the design |
| [hardware/jlcpcb/](hardware/jlcpcb/) | The order files for the board maker, JLCPCB. Upload only `blinky_gerbers.zip`; the rest are notes, the assembly drawing, the parts list and the placement list for building it. [docs/bring-up.md](docs/bring-up.md) explains each one |
| [docs/](docs/README.md) | The documents, written to read on their own. Start with [docs/README.md](docs/README.md), which also explains the ID prefixes (FR-, DC-, DS- and so on) |
| [docs/calculations/](docs/calculations/) | One page per calculation: buck converter, emissions estimate, stack-up and copper, supplies, LEDs, heat, simulation |
| [firmware/](firmware/README.md) | The firmware for the star: the C version in `firmware/c/` with its tests, a planned Rust version in `firmware/rust/`, the browser previewer, and `firmware/instructions.md`, what the firmware must and can do with this hardware |
| [scripts/](scripts/) | The project's own scripts: the schematic and board generators, the generator of the docs pages, and the project's own board checks |
| [datasheets/](datasheets/README.md) | The makers' datasheets and notes used for the design, each with a text copy, and credits for every source, including those that may not be shared here |
| [hwskills/](hwskills/) | The scripts copied from hw-skills: the build, the checks and the KiCad helpers |
| [design/](design/) | Only the tables the build reads (parts, pins, constraints, rails and others) and the calculation scripts with their saved outputs in `design/calcs/`. The rest of the project's working records stay private |

## Main parts

From the bill of materials (`hardware/blinky_bom.csv`). The ratings are design figures, not measurements.

| Ref | Part | Role |
|---|---|---|
| J101 | XKB DC-044A-2.5A-2.0 | 12 V barrel socket, through-hole, at the stem's foot |
| F101, D101, D102 | Littelfuse 1812L075/33DR; SS34 Schottky diode; SMAJ24A TVS | Input protection: resettable fuse, reverse-polarity diode, surge clamp, in that order |
| U201, L201 | Diodes AP64200SP-13 with a Bourns SRP1038A-100M 10 uH inductor | Buck converter, 12 V to 5 V at up to about 1 A, switching at 500 kHz |
| TH201 | HNTC0805-104F4250FB 100 kOhm thermistor | Heat guard on the star's front, in the buck converter's on/off circuit |
| U401 | Holtek HT7333-A | 3.3 V regulator for the microcontroller |
| U901 | STMicroelectronics STM32C011F6P6 | Microcontroller (Arm Cortex-M0+), runs the patterns |
| U701 | Nexperia 74AHCT1G125GV | Lifts the LED data from 3.3 V to 5 V |
| D801 to D850 | OPSCO SK6805MICRO-J, each with a 100 nF capacitor | The LEDs, in one chain |
| SW601, SW602 | SHOU HAN MSK12C02; XKB TS-1187A-B-A-B | Power switch and pattern button |
| J501 | Amphenol 20021121-00010C4LF | SWD programming socket |
| FB101, C101 | 0 ohm link; not fitted | Room for an input filter (2.2 uH and 100 uF) if the radio check at bring-up asks for it |

The full table, with values, tolerances, ratings and prices, is [docs/parts.md](docs/parts.md). The parts cost about 12.5 to 13.2 USD per board at one-off prices (prices recorded 2 to 4 December 2026), the bare board not counted.

## The board

| Item | Value |
|---|---|
| Shape | A 125 mm five-pointed star, hollow, with a 10 mm frame, on a 30 mm wide stem; 193.4 mm tall and 118.6 mm wide as cut |
| Layers | 2. On the star the front is a solid 5 V copper layer and the back a solid ground layer. On the stem, parts on the front and ground on the back |
| Board build | JLCPCB standard 2-layer fibreglass (FR-4), 1.6 mm thick, 2 oz copper, gold (ENIG) finish, black solder mask, white silkscreen |
| Parts | All surface mount except the socket, soldered by hand; mostly 0805 size. LEDs and their capacitors on both faces of the star, everything else on the stem's front |
| Fixing | Two pairs of zip-tie slots on the stem for the tree's top branch, and a strain-relief slot beside the socket |
| Printing | No part labels. "10-12V DC", the centre-positive symbol and CENTRE + / SLEEVE - at the socket; pin 1 at the programming socket; the name and licence on the back |

| | |
|---|---|
| ![Front](docs/images/render-top.png) | ![Back](docs/images/render-bottom.png) |
| Front: the LEDs round the star, the parts on the stem | Back: the second ring of LEDs and the ground copper |
| ![Stem](docs/images/render-stem-angled.png) | ![Buck converter copper](docs/images/buck-zones-front.png) |
| The stem: socket at the foot, buck converter, microcontroller, button and switch | The buck converter's copper, shaped to its maker's layout example |

The board rules, the stack-up and every constraint the board is checked against are in [docs/board-rules.md](docs/board-rules.md); where each group of parts goes is in [docs/floorplan.md](docs/floorplan.md).

## Known limits, and what to check on the first board

The board review is finished; the checks it leaves for the first board are in [docs/bring-up.md](docs/bring-up.md), with the order options and the soldering cautions. In short:

- **One star built.** Its smoke test, the firmware and the heat cut-out work; the other checks in [docs/bring-up.md](docs/bring-up.md) are not yet recorded.
- **The power socket's centre pin.** The socket's drawing does not say clearly which pad is the centre pin. Four sources point to pad 4, which the board uses, but none is certain. Meter one socket before soldering ([DC-276](docs/decisions.md#the-power-sockets-centre-pin-dc-276)).
- **Heat.** At the 25 % brightness cap in a 40 °C room the star's hottest estimate is about 58 °C: over the 55 °C running ceiling, and at the heat guard's lowest trip point, so on a very hot day the star may switch itself off at normal brightness. This was accepted, with a bench check at bring-up ([DC-192](docs/decisions.md#hollow-star-heat-accepted-dc-192)). If the cap were lost (a firmware fault) at full white, the heat guard is what stops the star passing the LEDs' 80 °C rating. Bring-up test: warm TH201 with hot air and check that the 5 V turns off.
- **Radio noise.** No limit applies to a personal one-off, but the estimate shows the converter's switching noise on the power lead is well over the usual limit for household electronics around the AM radio band (that limit is used here only as a yardstick), and the radiated noise is over the line near 150 MHz in the worst case. Bring-up check: hold an AM radio near the lead and the stem; if it hisses, fit the input filter (FB101, C101). See [docs/calculations/emissions.md](docs/calculations/emissions.md).
- **Converter stability** cannot be confirmed from the equations its datasheet publishes. Check the 5 V with a sudden load change on the bench.
- **No over-voltage guard on 5 V.** A failed converter would put 12 V on the LEDs. Accepted.
- **A 24 V adapter** is survived, not supported: some parts run past 80 % of their rating in that case only.
- **Simulation** used a stand-in for the AP64200 (the maker's model could not be downloaded); the converter's output stage and control loop were not simulated.

## How to build

You do not need to build anything to look at the design: the KiCad files, the order files and the documents are all committed. To open the project you need **KiCad 10**: open `hardware/blinky.kicad_pro`. Do not save the schematic or the board in KiCad; the build writes them, and the next build overwrites them.

To run the build you need:

- **KiCad 10.0.x** (made with 10.0.8), with its command-line tool (`kicad-cli`) and its bundled Python with `pcbnew`;
- **Python 3** (made with 3.13), standard library only.

The commands below are run from this folder, `blinky-xmas-star/`. This rebuilds the schematic, runs KiCad's electrical rule check, and exports the netlist and the bill of materials; the files it writes come out byte for byte the same as the committed ones:

```sh
cd blinky-xmas-star
python3 hwskills/build.py sch erc netlist bom
```

If KiCad has saved the project file since (opening the project in KiCad can rewrite `hardware/blinky.kicad_pro` in another colour format), the build stops and lists what changed; put the committed file back with `git checkout hardware/blinky.kicad_pro` and run it again.

**The board** (`board` stage) is placed and routed again by the script, which needs the grid router [hw-gridrouter](https://github.com/teklabsdigital/hw-gridrouter) in a folder named `router/` in this folder (git ignores it), at commit fc4143f, the one the board was routed with. The router compiles its own C code the first time it is used, so you also need a C compiler (`cc`). Without the router the board stage fails, and the board file it has started is left in `hardware/blinky.kicad_pcb`; put the committed board back with `git checkout hardware/blinky.kicad_pcb`. A rebuilt board has not been compared with the committed one from a fresh copy of this repository.

The board stage takes `--waive DC-215`: the six bare test pads have no 3D model, and without this recorded decision the board check stops on that ([decision DC-215](docs/decisions.md#waiver-test-pads-have-no-3d-model-dc-215)).

```sh
git clone https://github.com/teklabsdigital/hw-gridrouter router
git -C router checkout fc4143f
python3 hwskills/build.py --waive DC-215 board
```

**The order files** (`fab` stage) cannot be made again from this repository: that stage reads the board checkpoint and the review verdicts from the project's private records, and the stack-up record cites the board maker's saved web page, which is not published. The order files the engineer accepted are committed in `hardware/jlcpcb/`.

The schematic generator is `scripts/gen_sch.py`, the board generator `scripts/gen_pcb.py`, and the project's own checks are in `scripts/checks/`. Only macOS has been used.

**The calculations** are in `design/calcs/` and need Python 3 alone. All 24 scripts there that have a saved output beside them (`<name>.py` and `<name>.txt`) were run on the final board, and each reproduces its saved output exactly when run from this folder:

```sh
python3 design/calcs/<name>.py
```

with these exceptions in how to run or compare them:

- `stackup.py` reads the board's copper from a geometry file: `python3 design/calcs/stackup.py --geometry design/calcs/stackup_geometry.json`. That file is written from the board by `stackup_geometry.py`, which needs KiCad's own Python (it imports `pcbnew`); on macOS `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 design/calcs/stackup_geometry.py hardware/blinky.kicad_pcb design/calcs/stackup_geometry.json` writes it again, byte for byte.
- `buck_design.py` also writes its own output file, `design/calcs/buck_design.txt` (give `--out FILE` to write elsewhere).
- `buck_design_test.py` reports on the error stream, so compare `python3 design/calcs/buck_design_test.py 2>&1`; its line `Ran 18 tests in …s` gives the run time, which differs from run to run.
- `stackup_test.py` skips one case under plain Python (`SKIP  geometry neck`); under KiCad's Python it runs that case too, and its output then differs from the saved one in that line.
- Where a saved output ends with a line `(exit N)`, that line records the script's exit code; the script itself does not print it (except `emissions.py`, which does). `buck_en.py` and `thermal_topper.py` exit 1 on purpose: they report limits that later decisions accepted, named on their pages in `docs/calculations/`.

The buck input simulation in `design/calcs/sim_buck/` is run by `sim_input.py`. Its `netlist`, `cout` and `filter` commands use Python alone and write `input.cir`, `cout.txt` and `filter.txt` again byte for byte; its scenario runs need the ngspice library that comes with KiCad and were not run again on the final board, whose input circuit as the simulation draws it is unchanged. The generated pages of `docs/` are written by `scripts/gen_docs.py`, which also reads two private tables (the full datasheet rows and findings), so it does not run from this repository.

## Firmware and toolchain

The firmware is in `firmware/`. Its [README](firmware/README.md) describes the patterns, the button, loading it over SWD and the previewer; the [C version's README](firmware/c/README.md) covers the build and the tests. A Rust version is planned in `firmware/rust/`. What the hardware needs from the firmware is in `firmware/instructions.md`.

It builds with the **Arm GNU Toolchain 15.3.rel2** (`arm-none-eabi-gcc`), pinned to that release. Tell `make` where it is with the `ARM_GNU` variable, or put its `bin` folder on `PATH`:

```sh
cd firmware/c
make test
make ARM_GNU=/path/to/arm-gnu-toolchain-15.3.rel2-<host>-arm-none-eabi/bin
```

`make test` runs the tests on your computer with its own C compiler; `make` builds `build/star.elf`, `.hex` and `.bin` for the chip.

## Licences and credits

This folder uses its own licences. Each file is covered by exactly one row of this table; the same table is at the top of each licence file.

| Files | Licence |
|---|---|
| `scripts/` (all of it); `design/calcs/**/*.py`; everything in `firmware/` except its `.md` files; the repository settings files `.gitignore`, `.gitattributes` and `firmware/c/.gitignore` | MIT ([LICENSE](LICENSE)) |
| `hardware/` except `hardware/jlcpcb/ORDER_NOTES.md`; the design tables `design/*.csv` and `design/build.json`; the simulation and calculation data in `design/calcs/` that are not `.py`, `.txt` or `.md` files (netlists, scenario and result tables, plots); `docs/images/` | CERN-OHL-P-2.0 ([LICENSE-HARDWARE](LICENSE-HARDWARE)). The board's back names this licence |
| `README.md`; `CLAUDE.md`; `docs/` except `docs/images/` (the pages, `docs/datasheet-rows.csv` and the PDFs); `firmware/**/*.md`; `datasheets/README.md`; `hardware/jlcpcb/ORDER_NOTES.md`; `design/calcs/**/*.txt` and `design/calcs/**/*.md` (the saved calculation outputs and notes) | CC BY 4.0 ([LICENSE-DOCS](LICENSE-DOCS)) |
| `hwskills/` | Apache-2.0 ([hwskills/LICENSE](hwskills/LICENSE), with [hwskills/NOTICE](hwskills/NOTICE)), as in hw-skills |
| `datasheets/` except its README | None of these licences: the makers' and publishers' documents, credited in [datasheets/README.md](datasheets/README.md); the Wikipedia excerpts there stay under Wikipedia's CC BY-SA |

The copyright holder is named in each licence file.

Credits: the design method and the scripts in `hwskills/` are [hw-skills](https://github.com/teklabsdigital/hw-skills) by Teklabs Digital. The router is [hw-gridrouter](https://github.com/teklabsdigital/hw-gridrouter). The schematic and board are made with [KiCad](https://www.kicad.org/).

## AI assistants

If you use an AI coding assistant on this project, point it at [CLAUDE.md](CLAUDE.md) first.
