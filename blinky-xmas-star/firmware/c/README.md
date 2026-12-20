# Blinky Xmas Star firmware: C version

The C version of the star's firmware. What it does (the patterns, the button,
what it remembers), how to load it onto the star, and the browser previewer
are in the [firmware README](../README.md). This page covers building and
testing it. Run every command here from this folder, `firmware/c/`.

> **Running on the first star** since 2026-12-20, loaded with a J-Trace PRO
> (see the [firmware README](../README.md#flashing-over-swd)). It is also
> tested on a computer down to the register writes (see "Tests"); "What the
> tests cannot check" lists what only the bench can show.

## Build

You need `make`, a C compiler for the tests (the tests use the computer's
own `cc`; on a Mac, Apple's command line tools), Python 3 for the checks and
the previewer, and the Arm GNU Toolchain for the chip.

```sh
cd firmware/c
make test       # all tests on your computer (see "Tests")
make            # build/star.elf, build/star.hex, build/star.bin, then check-elf
make size       # flash and RAM use
make coverage   # line and branch coverage of the tests
make mutate     # plant faults on purpose and check the tests catch them
make preview    # build ../sim/preview.html, the visual previewer
```

Tell `make` where the toolchain is with `ARM_GNU` (its `bin` folder), for
example:

```sh
make ARM_GNU=/path/to/arm-gnu-toolchain-15.3.rel2-darwin-arm64-arm-none-eabi/bin
```

Without `ARM_GNU`, `make` uses `arm-none-eabi-gcc` from your `PATH`, and stops
with a clear message if it finds neither. Build output goes to `build/`
(ignored by git).

Last build: program 12,184 bytes of the 28 KB code area (the last 4 KB of
flash are kept for the remembered setting), 1,868 bytes of the 6 KB RAM
(the largest part is the 1,208-byte LED frame), leaving 4.2 KB for the stack;
the deepest call chain needs well under 0.5 KB (`-fstack-usage`).

### Toolchain to install

**Arm GNU Toolchain 15.3.rel2** (`arm-none-eabi`; `gcc --version` reports
15.3.1 20260627), released **2026-10-12**. The release date was checked from
Arm's own package and branch records on Arm's GitLab:
<https://gitlab.arm.com/api/v4/projects/tooling%2Fgnu-toolchains-for-arm/packages>.

For a Mac with Apple silicon the file is
`arm-gnu-toolchain-15.3.rel2-darwin-arm64-arm-none-eabi.tar.xz`, SHA-256

```text
f011e4832046155f06408dda6b252b21b139a8159c8529802227371f06656c60
```

To download and check it:

1. On that GitLab package page, open the 15.3.rel2 package and download the
   `.tar.xz` for your computer and the `.sha256asc` file beside it.
2. Check the download against it:
   `shasum -a 256 arm-gnu-toolchain-15.3.rel2-darwin-arm64-arm-none-eabi.tar.xz`
   must print the same value as the `.sha256asc` file (for the Mac file above,
   the value shown here). Other computers have their own file and checksum.
3. Unpack it anywhere and pass its `bin` folder as `ARM_GNU` (above).

Install exactly this version, not "latest", and turn off any automatic
updates.

## How it works (short)

- `src/portable/`: plain C, no hardware: patterns, colour maths, the frame
  encoder with gamma, brightness and the 25 % cap, the button timing, the
  flash record store and the overall behaviour. All tested on a computer.
- `src/target/`: the chip: start-up code, linker script, clocks (48 MHz from
  the internal oscillator), the LED data line (SPI at 6 MHz with DMA, one SPI
  byte per LED bit), the button interrupt, the watchdog and flash writing.
  Register addresses are written by hand from the reference manual, with the
  section and page beside each.
- 50 frames a second. No floating point anywhere in the firmware.
- **Watchdog**: about half a second (482 to 555 ms over the chip's oscillator
  range). The slowest thing the firmware does is wiping a flash page, at most
  40 ms, and it feeds the watchdog just before and after. If the program ever
  hangs, the chip restarts and comes back on the remembered setting.
- **Sleep pattern**: the LEDs get one all-off frame, the data line is held
  low, and the chip uses Sleep mode at a slow clock, waking every 100 ms only
  to feed the watchdog, and at once when the button is pressed. Deeper Stop
  mode was not used: the hardware watchdog keeps counting in Stop as
  delivered, this chip revision has three Stop-mode errata, and the 50 dark
  LEDs (which stay powered) draw about 25 mA anyway, so Stop would save only
  about 2 % more.

## Tests

Everything below runs on a computer, before anything is loaded onto a star,
with nothing to install beyond the compiler and Python 3 (standard library
only). `make test` runs the first four; each test program is built with
`-Wall -Wextra -Werror` and with AddressSanitizer and UndefinedBehavior
Sanitizer (`-fsanitize=address,undefined -fno-sanitize-recover=all`), so any
memory error or undefined behaviour stops the run.

**1. Unit tests** (`test/test_*.c`, the portable code):

- every byte of every frame at or below 63 of 255 (25 %), for all 23
  patterns at all 4 brightness levels, over thousands of frames;
- the LED bit timing against the SK6805 limits over the whole oscillator
  range;
- the same pattern gives exactly the same frames twice;
- every pattern swings from dark to bright: in 30 s, at least half the LEDs
  drop to 50 or below and reach 200 or more (of 255, brightest channel);
- the remembered setting byte holds all 23 patterns, and records written by
  the first (11-pattern) firmware read back unchanged;
- tap, 1 to 5 s holds, every 1 s boundary up to 20 s (1 ms either side), the
  20 s reset and its blinks, holding from sleep, the 5 s save rule;
- the flash store: blank and garbage memory, appending, full pages, and power
  lost at every byte of a write and part-way through a wipe.

**2. Register-level tests** (`test/test_regs.c`). The chip code in
`src/target/` is compiled unchanged for the computer, with its register
reads and writes sent to a model of the chip's peripherals
(`test/fake_hw.c`) instead of real hardware (the switch is in `regs.h`).
The model keeps an ordered log of every register write and plays the status
flags the code waits on. Each check names the reference-manual section and
page it comes from, and the expected values are typed in from the manual,
not copied from `regs.h`, so a wrong definition there fails. It checks:

- clock: the flash wait state is set before the clock goes to 48 MHz, and
  the final clock registers;
- pins: PA0 input with no pull, PA7 push-pull output at speed 01, driven low
  before it becomes an output, alternate function 0 only while a frame is
  sent; every other pin stays as reset leaves it; PA12 is never driven;
- SPI1 at PCLK/8 (6 MHz), master, transmit only; DMA channel 1 settings,
  DMAMUX request 17; the enable order (DMA, then TXDMAEN, then SPI) and the
  disable order, the SPI switched off only after BSY = 0 and TXE = 1, DMA
  flags cleared one by one, never with the global flag; the bytes that reach
  the line equal the encoded frame, at 6 Mbit/s, and the line stays low at
  least 1 ms between frames;
- the button interrupt on PA0, both edges, and the order of two edges that
  arrive while interrupts are held off;
- the watchdog keys in order (0xCCCC, 0x5555, prescaler, reload, 0xAAAA), a
  timeout of 482 ms at the fastest internal oscillator, and the debug freeze;
- SysTick at 1 kHz, and in sleep: 750 kHz clock, 100 ms wake-ups, watchdog
  fed, wake on a press, no lost or backward time;
- flash: unlock keys in order, the 64-bit program sequence, page erase of
  pages 14 and 15 only (any other page is refused), 700 saves through the
  real driver;
- every wait loop ends: with each awaited flag made to never arrive (busy
  flags stuck, no DMA completion, SysTick dead, clock never ready...), the
  code either gives up or the watchdog resets the chip; nothing hangs with the
  watchdog fed;
- the reset handler starts with the dummy SRAM read (errata ES0569 2.2.5).

**3. End-to-end tests** (`test/test_e2e.c`). The real `main()` runs on the
model with a simulated millisecond clock, each scenario in a fresh process
(like a power-on) with the flash kept between them: power on with a blank
flash, tap, 2.5 s hold, 20 s reset with its blinks, taps into sleep, hold
from sleep, then a power cut in the middle of a save, and a reboot; and a
second pair with both pages full and the power cut half-way through a page
wipe. Every frame that reaches the line is decoded back to LED colours and
compared, byte for byte, with the portable encoder's output for the frame
`main()` rendered (over 4,000 frames). The reboots must restore the last
setting that was fully written, with every earlier record intact.

**4. Soak run** (`test/soak.c`, `make soak SEED=n` to vary it). Seeded and
repeatable: 2 hours 20 minutes of simulated use with random taps, holds of
every length from 0 to 25 s, presses during sleep and presses 1 ms either
side of every 1 s mark; after every 20 ms tick the pattern number, the level
and every frame byte (at most 63) are checked, and the result of every press
is compared with a separate model of the button rules. Power is cut at
random moments, including in the middle of flash writes and wipes, about 330
times; after each, the star restarts from the simulated flash and must come
back on the last setting that was fully written, or on the default if none
was. Then 10 years at 20 presses a day: the most-worn flash page reaches 136
of its 10,000 rated wipes (1.4 %).

**5. Coverage** (`make coverage`, Apple's `llvm-cov` through `xcrun`;
skipped with a message if it is missing). Last run: 96.9 % of lines, 90.4 % of
branches, every function. The lines never run are defensive ones: the
store's "do not wipe the page with the newest record" guard (reached only if
writes keep failing), a sequence number running out after 16 million saves,
a full button queue, a frame running 20 ms late, and time going backwards.

**6. Mutation check** (`make mutate`). Seventeen known faults are planted
one at a time in a copy of the sources (under `build/`, so the real files are
never touched) and the tests must fail for each: for example the 25 % cap
removed, a store that can wipe its newest record, a wrong SPI prescaler, the
setting stored on a code page, a missing watchdog refresh in the main loop or
in sleep, the flash keys swapped, the clock raised before the wait state,
the SPI switched off while busy, the DMA flags cleared the forbidden way, the
dummy SRAM read removed. Last run: 17 caught, 0 survived.

**7. Target image checks** (`make` runs `check-elf`): the vector table at
0x0800 0000 (stack top, reset handler with the Thumb bit, SysTick and button
interrupt in their slots), the program ending below the two storage pages at
0x0800 7000, RAM within 6 KB with room for the stack, no floating-point or
unexpected library code, and the dummy SRAM read as the first instructions.

## What the tests cannot check

None of the tests above runs on the chip. They do not simulate, and so cannot
catch problems in:

- **real timing**: instruction and bus timing, how long the code really
  takes between register accesses, SPI and DMA timing on the wire beyond the
  nominal bit rate, interrupt latency;
- **clocks**: the internal oscillator's accuracy and drift, start-up times;
- **flash hardware**: real program and wipe times (the model uses the
  datasheet maxima), what a half-finished write really leaves in the cells;
- **the watchdog on the chip** (the model counts its timeout, but the real
  one runs from its own oscillator), Sleep-mode current;
- **analogue behaviour**: the LED data line's rise and fall times through the
  level shifter, noise, the button's real edges, supply dips;
- **silicon errata** beyond the workarounds that are coded and checked;
- colour, diffusion and how the patterns look on the real star.

Worth checking on the first board with an oscilloscope on PA7 or the
chain-end test pad TP801: bit timing, the line staying low between frames,
and no short high blip at the start or end of a frame.

A few chip facts are marked "from memory, not verified" in the code: the
Cortex-M0+ SysTick and NVIC register addresses (and so the model's copies of
them), that a pending interrupt ends WFI even with interrupts masked, and
that DMAMUX channel 0 feeds DMA channel 1. The J-Link command lines and
STM32CubeProgrammer option names in the [firmware README](../README.md) are
also from memory. Pattern colours
and speeds are chosen on paper; they may want tuning once you see them.
