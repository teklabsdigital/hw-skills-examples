#!/usr/bin/env python3
"""mutate.py - mutation check: plant known faults one at a time and make
sure the tests catch each one (Python 3 standard library only).

    python3 test/mutate.py [--build DIR] [--only N]

Each fault is applied to a fresh copy of the firmware sources under the
build folder (default build/mutate), and the host tests (unit, register-
level and end-to-end, soak) run on that copy. A fault the tests do not
catch "survives" and the run fails. The real sources are never modified,
so there is nothing to restore, even if the run is interrupted.
"""
import argparse
import os
import shutil
import subprocess
import sys

FW = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (name, file, [(old, new), ...])
MUTANTS = [
    # ---- portable logic ----------------------------------------------------
    ("cap clamp removed and Max raised to 70", "src/portable/led_encode.c",
     [("{ 8u, 15u, 31u, 63u }", "{ 8u, 15u, 31u, 70u }"),
      ("if (v > LED_CAP_MAX) {\n        v = LED_CAP_MAX;\n    }", "")]),
    ("store may erase the page with the newest record", "src/portable/store.c",
     [("uint32_t target = 1u - s->fill_page;", "uint32_t target = s->fill_page;"),
      ("target = 1u - target;", "(void)0;")]),
    ("tap accepted up to 2 s", "src/portable/button.c",
     [("!b->reset_fired && b->steps == 0u && held < HOLD_STEP_MS",
       "!b->reset_fired && held < 2u * HOLD_STEP_MS")]),
    ("no CRC check when reading a record", "src/portable/store.c",
     [("if (w1 != store_crc32_word(w0)) {\n        return false;\n    }", "")]),
    ("1 code with 4 high bits (0xF0)", "src/portable/led_encode.h",
     [("#define WS_BYTE_ONE             0xF8u", "#define WS_BYTE_ONE             0xF0u")]),
    ("20 s reset keeps the brightness", "src/portable/app.c",
     [("a->cur = settings_default();", "a->cur.pattern = 0u;")]),
    ("pattern random seed changes between runs", "src/portable/patterns.c",
     [("ctx->rng = 0x9E3779B9u ^", "static uint32_t salt; salt++; ctx->rng = salt ^ 0x9E3779B9u ^")]),
    # ---- register level ----------------------------------------------------
    ("SPI prescaler /16 instead of /8", "src/target/regs.h",
     [("#define SPI_CR1_BR_DIV8         (2u << 3)", "#define SPI_CR1_BR_DIV8         (3u << 3)")]),
    ("store on flash page 13 (a code page)", "src/target/flash_store.c",
     [("#define STORE_FIRST_PAGE  14u", "#define STORE_FIRST_PAGE  13u")]),
    ("no watchdog refresh in the main loop", "src/target/main.c",
     [("        board_watchdog_refresh();\n", "")]),
    ("no watchdog refresh in the sleep idle loop", "src/target/board.c",
     [("    for (;;) {\n        board_watchdog_refresh();\n", "    for (;;) {\n")]),
    ("DMAMUX request 16 instead of 17", "src/target/regs.h",
     [("#define DMAMUX_REQ_SPI1_TX      17u", "#define DMAMUX_REQ_SPI1_TX      16u")]),
    ("flash keys in the wrong order", "src/target/flash_store.c",
     [("REG_WR(FLASH_KEYR, FLASH_KEY1);\n        REG_WR(FLASH_KEYR, FLASH_KEY2);",
       "REG_WR(FLASH_KEYR, FLASH_KEY2);\n        REG_WR(FLASH_KEYR, FLASH_KEY1);")]),
    ("clock raised with 0 flash wait states", "src/target/regs.h",
     [("#define FLASH_ACR_LATENCY_1WS   (1u << 0)", "#define FLASH_ACR_LATENCY_1WS   (0u << 0)")]),
    ("SPI disabled without waiting for BSY = 0 and TXE = 1", "src/target/board.c",
     [("(REG_RD(SPI1_SR) & SPI_SR_BSY) != 0u || (REG_RD(SPI1_SR) & SPI_SR_TXE) == 0u", "0u")]),
    ("DMA flags cleared with CGIF", "src/target/regs.h",
     [("#define DMA_IFCR_CTCIF1         (1u << 1)", "#define DMA_IFCR_CTCIF1         (3u << 0)")]),
    ("no dummy SRAM read after reset", "src/target/startup.s",
     [("    ldr  r1, [r0]\n", "")]),
]

COPY_ITEMS = ["Makefile", "src", "test"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default=os.path.join(FW, "build", "mutate"))
    ap.add_argument("--only", type=int, default=0, help="run only mutant N (1-based)")
    args = ap.parse_args()
    work = os.path.abspath(args.build)
    survived = 0
    broken = 0
    print(f"Mutation check: {len(MUTANTS)} planted faults, each must make the tests fail")
    for n, (name, rel, subs) in enumerate(MUTANTS, 1):
        if args.only and n != args.only:
            continue
        if os.path.exists(work):
            shutil.rmtree(work)
        os.makedirs(work)
        for item in COPY_ITEMS:
            src = os.path.join(FW, item)
            if os.path.isdir(src):
                shutil.copytree(src, os.path.join(work, item))
            else:
                shutil.copy2(src, os.path.join(work, item))
        path = os.path.join(work, rel)
        text = open(path).read()
        missing = [a for a, _ in subs if a not in text]
        if missing:
            print(f"  [{n:2}] BROKEN   {name}: text to change not found: {missing[0]!r}")
            broken += 1
            continue
        for a, b in subs:
            text = text.replace(a, b)
        open(path, "w").write(text)
        r = subprocess.run(["make", "-C", work, "test", "BUILD=" + os.path.join(work, "build")],
                           capture_output=True, text=True)
        out = r.stdout + r.stderr
        caught_by = []
        for line in out.splitlines():
            s = line.strip()
            if ("FAILED" in s or s.startswith("FAIL")) and "TESTS" not in s and len(caught_by) < 2:
                caught_by.append(s[:90])
            elif ("error:" in s or "runtime error" in s) and len(caught_by) < 2:
                caught_by.append(s[:90])
        killed = r.returncode != 0
        if not killed:
            survived += 1
        print(f"  [{n:2}] {'caught  ' if killed else 'SURVIVED'} {name}")
        for c in caught_by:
            print(f"         {c}")
    shutil.rmtree(work, ignore_errors=True)
    print(f"mutate: {len(MUTANTS) - survived - broken} caught, {survived} survived, {broken} broken")
    return 0 if survived == 0 and broken == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
