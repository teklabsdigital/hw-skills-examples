# Blinky Xmas Star firmware: Rust version

**Planned, not started.** The working firmware is the [C version](../c/README.md).

The Rust version will do exactly what the C version does, on the same chip,
following the same [instructions](../instructions.md). What the firmware does
(the patterns, the button, what it remembers) is in the
[firmware README](../README.md).

## How it will be kept identical to the C version

The previewer's harness in [`../sim/`](../sim/) plays 95 button-and-timing
scenarios through the C code and records every LED frame, 20 ms apart. The
Rust version must produce the same frames, byte for byte, in every scenario.
That compares the two versions directly, without trusting either one's own
tests.

## The plan

- **The logic** (patterns, button timing, colour, the LED data encoding with
  its 25 % cap, the settings store) as a `no_std` library, tested on a
  computer with `cargo test`.
- **The chip code** (clocks, watchdog, SPI and DMA for the LED data, the
  button interrupt, flash writing, the low-power idle) written against the
  chip's registers, as the C version is, with as few crates as possible.
- **The same flash layout** for the remembered setting (the last two 2 KB
  pages), so either version can read a setting the other saved.
- **The same image checks** as the C version: vector table, flash and RAM
  limits, and no floating point.
- **Pinned versions**: the Rust toolchain in `rust-toolchain.toml`, every
  crate at an exact version, and `Cargo.lock` committed.

It is best started once the C version has run on a real star, so the Rust
version has a version known to work on the hardware to match.
