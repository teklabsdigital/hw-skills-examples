# hw-skills examples

Circuit boards designed in KiCad (free circuit board software) with [hw-skills](https://github.com/teklabsdigital/hw-skills): AI skills that do the detailed design work while an engineer makes the decisions.

Each example is the public record of one board, from its requirements to the files a board maker needs.

<img src="blinky-xmas-star/docs/images/render-angled.png" width="300" alt="The Blinky Xmas Star, a star-shaped circuit board on a stem, seen at an angle">

**[Try the Blinky Xmas Star in your browser](https://teklabsdigital.github.io/hw-skills-examples/blinky-xmas-star/firmware/sim/preview.html)**: tap the button to change the pattern; hold it to change the brightness.

## The examples

| Board | What it is | Status |
|---|---|---|
| [Blinky Xmas Star](blinky-xmas-star/) | A Christmas tree star with 50 colour LEDs and one button, powered by a 12 V plug pack | One built and running; bring-up checks not yet all recorded |
| [OBD2 dongle](https://github.com/teklabsdigital/hw-obd2-dongle) | A Bluetooth adapter for a vehicle's diagnostic port (in its own repository) | Built, working and thoroughly bench-tested; works on a real vehicle |

Each board's folder has its own README. Start there.

## How it works

- **You talk to one skill, hw-coordinator.** It plans the work, asks you questions and logs every decision with its reason.
- **Workers do the detail.** Each task goes to an AI worker (the hw-worker skill) with a written brief. Workers read datasheets, draw the schematic, lay out the board and report back.
- **Checks are scripts.** They pass or fail, and they run again after every step.
- **You decide at each checkpoint.** The AI stops, shows the result, and waits for you to accept it or ask for changes.

The steps: requirements → parts → schematic → board → files for the board maker.

## Use it on your own board

1. Install hw-skills as [its README](https://github.com/teklabsdigital/hw-skills#install) says. It is a Claude Code plugin; the README also covers other AI tools.
2. Start a new session and run `/hw-skills:hw-coordinator`.
3. It checks for KiCad, a C compiler and [hw-gridrouter](https://github.com/teklabsdigital/hw-gridrouter), and asks before it installs anything.

## Licences

This README is under CC BY 4.0 ([LICENSE](LICENSE)). Each example has its own licence files. The copied hw-skills scripts (`hwskills/`) stay under Apache 2.0. The datasheets belong to their makers.
