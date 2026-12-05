# Blinky Xmas Star firmware

Firmware for the Blinky Xmas Star: 50 LEDs round the front and back of the
star, one button, an STM32C011F6P6 microcontroller. What the hardware needs
from the firmware is `instructions.md` in this folder; every version follows it.

| Folder | What it is |
|---|---|
| [c/](c/README.md) | The C version: the code, its tests, and how to build it |
| [rust/](rust/README.md) | A Rust version, planned. It must behave exactly like the C version |
| [sim/](sim/) | The browser previewer, and the check that compares the previewer's copy of the button logic with the C code |
| `instructions.md` | What the firmware must and can do with this hardware |

> **Not yet tried on a real star.** The C version builds for the chip with
> the Arm GNU Toolchain, and it is tested on a computer down to the register
> writes (see the [C README](c/README.md#tests)), but it **has not run on
> hardware**. See "What the tests cannot check" there before you trust it.

## The patterns

A tap on the button moves to the next pattern; after the last it wraps to the
first.

1. **Candlelight**: warm white, each LED flickering gently on its own.
2. **Candy cane**: red and white stripes turning slowly round the outline.
3. **Starburst**: one tip flashes bright gold and the light runs down both
   arms and fades; the five tips take turns.
4. **Holly and berries**: deep green, with red "berries" popping on at random
   and fading out.
5. **Snowfall**: cool blue, with white sparkles that appear and melt away.
6. **Five-point carousel**: each point its own colour (red, green, gold,
   blue, white), the colours stepping round the points once a second.
7. **Aurora**: slow green, teal and violet waves sweeping round the star.
8. **Comet**: a gold comet with a fading tail circling the outline; the front
   and the back turn the same way for whoever is looking.
9. **Classic bulbs**: old-style coloured bulbs (red, green, blue, orange,
   white in a repeating order), each fading in and out at its own pace.
10. **Gold shimmer**: a soft gold glow with brighter glints travelling round.
11. **Sleep**: all LEDs off, and the chip in a low-power wait.

In the C version, each pattern is one function in
`c/src/portable/patterns.c`, with a one-line
description above it; to swap one, replace the function and its entry in the
table at the bottom of that file.

## The button

- **Tap** (let go within 1 second): next pattern. A tap acts **when you let
  go**, not when you press, so the star can tell a tap from a hold.
- **Hold** (1 second or more): brightness. While you hold, the brightness
  steps once a second, starting at 1 second, round Low, Medium, High, Max,
  Low and so on. The pattern keeps running so you can see the change; let go
  at the level you want.
  Levels: Max 25 %, High 12 %, Medium 6 %, Low 3 % of the LEDs' full drive.
  Max is the default. Nothing can ever go above 25 %: that cap is applied to
  every frame, last, in one place (in C, `c/src/portable/led_encode.c`).
- **Hold from sleep**: after 1 second the star wakes to pattern 1 at the
  remembered brightness; keep holding and the brightness steps as above.
- **Hold for 20 seconds**: full reset. Pattern 1 at Max, saved at once, and
  three slow white blinks (at Low) to confirm. Letting go afterwards does
  nothing. Brightness steps made during that hold are thrown away.

## It remembers

The star remembers its pattern and brightness when switched off, or when its
heat cut-out trips. It saves only after the setting has been left alone for
about 5 seconds, so flicking through patterns does not wear the memory.

**If you leave it on Sleep, it starts dark next time.** Tap the button (or
hold it for 1 second) to wake it.

How long the memory lasts: the setting is kept in the last two 2 KB pages of
the chip's flash, 256 small records per page, each page wiped only when the
other is full. The flash is rated for at least 10,000 wipes (datasheet
DS13866, Table 43, page 56), so the star can save about 5.1 million times.
At 20 changes a day that is about **700 years**. Data is kept at least 15 to
30 years depending on temperature (same table). A power cut in the middle of
a save leaves the previous setting; it cannot leave the star unusable. If the
memory is blank or unreadable the star starts on pattern 1 at Max.

## Flashing over SWD

The commands below load the C version's `build/star.hex`; run them from
`c/`, after building it there (see the [C README](c/README.md#build)).

The board has a 10-pin SWD header (SWDIO on PA13, SWCLK on PA14, NRST).
Use a SEGGER J-Link or an ST-LINK with a 10-pin Cortex debug cable, and
connect **under reset**.

With a J-Link (J-Link Commander; device name `STM32C011F6` from SEGGER's
device list):

```text
JLinkExe -device STM32C011F6 -if SWD -speed 1000 -autoconnect 1
J-Link> r
J-Link> w4 0x4002103C 0x08000000     (debug clock on, RCC_APBENR1 DBGEN)
J-Link> w4 0x40015808 0x00001000     (freeze the watchdog while halted)
J-Link> loadfile build/star.hex
J-Link> r
J-Link> g
J-Link> q
```

With an ST-LINK (STM32CubeProgrammer command line):

```text
STM32_Programmer_CLI -c port=SWD mode=UR -w build/star.hex -v -rst
```

(These command lines are from memory and not checked.) The two `w4` lines stop the hardware watchdog from resetting the chip while
the debugger has it halted (once the option bytes below are set, the
watchdog runs from power-on). The firmware sets the same bit itself each
time it starts. **After the first programming of a new chip, switch the
power off and on** so it boots the new firmware.

## Option bytes (set once per board)

Program option bytes only with a steady supply, connected under reset.
Do it after the firmware is in and has been seen to run. Set:

| Setting | Value | Bits in FLASH_OPTR (RM0490 4.7.6 p83-85) |
|---|---|---|
| Brown-out reset | on, level 3 | BOR_EN = 1, BORR_LEV = 10, BORF_LEV = 10 |
| Watchdog | hardware | IWDG_SW = 0 |
| Boot | **leave as delivered** | nBOOT_SEL stays 1 |
| Read protection | **never Level 2** | RDP must never be 0xCC: it locks the chip for good |

With STM32CubeProgrammer, for example:

```text
STM32_Programmer_CLI -c port=SWD mode=UR -ob BOR_EN=1 BORR_LEV=2 BORF_LEV=2 IWDG_SW=0
```

(The option names in that command are from memory and not checked; compare
them with the tool's `-ob displ` listing before writing.) Power-cycle after
writing. Leave IWDG_STOP and IWDG_STDBY as delivered.

## The visual previewer

**[Try it in your browser](https://teklabsdigital.github.io/hw-skills-examples/blinky-xmas-star/firmware/sim/preview.html)**:
see the star's patterns and press its button. A tap moves to the next
pattern; a hold steps the brightness, as described under "The button" above.
If that page does not open, download `sim/preview.html` and open it in your
browser.

`make preview`, run in `c/`, writes `sim/preview.html`, one file that opens in any web
browser with no network and no add-ons:

- the star outline and the front LEDs (1 to 25) at their real positions, read
  from `hardware/blinky.kicad_pcb` by `sim/extract_leds.py` (into
  `sim/led_positions.json`); the back (LEDs 26 to 50) is not drawn, and the
  page's "How this preview works" notes say how it relates to the front;
- the chain order is traced through the board's LED data nets, from the net
  `/LED_DIN` into each LED's data-in pad and out of its data-out pad into the
  next, and cross-checked: it equals the D801 to D850 order, LEDs 1 to 25 are
  on the front, LED 25 + q sits behind front LED 26 - q, and the third LED of
  each five is at a tip;
- the frames are made by the C version's real pattern and encoder code
  (`sim/dump_frames.c`): 10 s of each pattern at each brightness, exactly the
  values sent to the LEDs (after the cap); shown scaled up so they can be
  seen, or "as capped" at their true level;
- a fake button with the board's behaviour (tap, holds, 20 s reset, wake from
  sleep). It runs a JavaScript port of `button.c` and `app.c`, which
  `sim/check_port.py` compares tick by tick with the C code itself in 95
  scenarios (using the JavaScript engine built into macOS); `make preview`
  fails if they ever differ.
