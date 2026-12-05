# Blinky Xmas Star: documents

These pages describe the Blinky Xmas Star, a tree-topper star: a 125 mm hollow star with 50 addressable LEDs, 25 on each face, on a stem that holds a 12 V to 5 V buck converter, a 3.3 V regulator, an STM32C011 microcontroller, a power switch and a pattern button. It runs from a 12 V wall adapter (plug pack) and is for personal use. For what the project is and how it was made, start with the [README](../README.md).

**State: fabrication files made and checked, and JLCPCB's own file check passed (DC-291); not yet built or tested.** The board review is finished and the board was accepted at its checkpoint; the order files are in [../hardware/jlcpcb/](../hardware/jlcpcb/), for a black board with white printing and two solder stencils (DC-289, DC-291). Nothing has been built or measured. Every figure here is a calculation from datasheet values or a simulation with stand-in models, unless the page says otherwise.

Each page stands alone: it carries its tables, equations and results in full. Where a page names a file in `design/` or a script, that is the source, to rerun; you do not need it to read the page.

## Pages

| Page | What it holds |
|---|---|
| [calculations.md](calculations.md) | The calculations, one page each in [calculations/](calculations/): what is checked, the datasheet equations with their pages, the inputs and sources, the results at the worst-case corners, limits, margins, verdict, and what is left out. Start with the buck converter and the emissions estimate |
| [requirements.md](requirements.md) | The problem, what the board must do (FR-) and how well (QC-), and the questions settled on the way (TC-) |
| [architecture.md](architecture.md) | The circuit's blocks and how they connect, in words |
| [decisions.md](decisions.md) | The design decisions (DC-), each with its reason and status |
| [parts.md](parts.md) | Every part with its value, maker, ratings, supplier and price |
| [pins.md](pins.md) | Every used pin of the ICs and connectors: net, levels, limits, and its state in reset, boot, sleep and fault |
| [rails.md](rails.md) | The modules, the power rails, the nets between modules and the nets kept apart |
| [floorplan.md](floorplan.md) | Where groups of parts and the main nets go on the board |
| [board-rules.md](board-rules.md) | The board definition, the stack-up, the maker's capabilities, the design habits and every constraint (CN-) |
| [reviews.md](reviews.md) | The reviews, from the logical design to the board and its fabrication files: what each found and what changed |
| [bring-up.md](bring-up.md) | Ordering, soldering and first tests: the order files and JLCPCB options, the order to solder the two faces, the datasheets' soldering cautions, and the checks for the first board |
| [blinky-schematic.pdf](blinky-schematic.pdf) | The schematic as a PDF, with its notes, to read without KiCad |
| [findings.md](findings.md) | The findings (FD-) cited by the design files, and how each was closed |
| [datasheet-rows.csv](datasheet-rows.csv) | Every datasheet line the design is checked against (DS-), with document, page, wording and result |
| [buck-design.pdf](buck-design.pdf) | The buck converter's one-page design sheet, printable |
| [images/](images/) | Board renders and the simulation plots |
| [assets/](assets/) | The 34-second video of the star (MP4) and a still from it |

## ID prefixes

| Prefix | Meaning | Listed in |
|---|---|---|
| FR- | Functional requirement | [requirements.md](requirements.md) |
| QC- | Quality characteristic (cost, temperature, size, assembly, protection) | [requirements.md](requirements.md) |
| TC- | A question to confirm, open or settled | [requirements.md](requirements.md) |
| DC- | Decision | [decisions.md](decisions.md) |
| DS- | Datasheet row: one instruction or limit from a maker's document | [datasheet-rows.csv](datasheet-rows.csv) |
| CN- | Constraint the board is checked against | [board-rules.md](board-rules.md) |
| FD- | Finding from a review or a check | [findings.md](findings.md) |
| BR- | A work unit (a brief and its report) | internal; the records are not published |
| SP- | A sprint (a group of work units) | internal; the records are not published |
| ST- | A design stage of the method (for example ST11, the board review) | the stage is named where it is used |

## Sources

The generated pages (calculations, parts, pins, rails, floor plan, board rules, findings, datasheet rows) are written by `scripts/gen_docs.py` from the published design tables in `design/` and the saved calculation outputs in `design/calcs/`; `python3 scripts/gen_docs.py --check` says whether they are current. The other pages are written by hand from the project's records.
