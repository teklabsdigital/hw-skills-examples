# Blinky Xmas Star: notes for AI assistants

This board was designed with hw-skills (https://github.com/teklabsdigital/hw-skills). The KiCad files are named `blinky`, short for the board's name.

- **What is here.** The KiCad project and the order files in `hardware/`, the firmware in `firmware/`, the makers' datasheets in `datasheets/`, the published documents in `docs/`, and the project's scripts in `scripts/`.
- **What is not here.** The folder `design/` holds only the tables the build reads and the calculation scripts with their saved outputs (`design/calcs/`). The project's working records (the decision log, the briefs and reports of each work unit, the status file) are not in this repository; `docs/decisions.md`, `docs/reviews.md` and `docs/findings.md` summarise them.
- **Start from** `README.md`, then `docs/README.md`.
- **To change the board**, install hw-skills and use its `hw-coordinator` skill, which plans the work and hands it to `hw-worker`. Not for firmware or application code.
- **The build** is `python3 hwskills/build.py`, run from this folder; `README.md` ("How to build") says which stages run from this repository and what each needs.
- **Do not edit by hand** the generated files: `hardware/*.kicad_sch`, `hardware/*.kicad_pcb`, the netlist, the bill of materials and the order files in `hardware/jlcpcb/` (the build writes them), or the generated pages of `docs/` (written by `scripts/gen_docs.py`). Change the generator script and rebuild.
- **Do not edit `hwskills/`**: it is a copy of the hw-skills scripts.
