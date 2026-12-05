#!/usr/bin/env python3
"""check_elf.py - checks on the linked target image (Python 3 standard
library only).

    python3 test/check_elf.py NM ELF BIN MAP OBJDUMP

Checks:
  - vector table at 0x0800 0000: initial SP = top of the 6 KB SRAM, reset
    handler with the Thumb bit set, SysTick at offset 0x3C and EXTI0_1 at
    offset 0x54 pointing at their real handlers (RM0490 13.3 Table 56
    p259-261), every non-zero entry odd (Thumb);
  - the program (text, rodata, the .data load image) ends below the two
    storage pages at 0x0800 7000 (RM0490 4.3.1 Table 10 p57) and nothing is
    placed in them;
  - static RAM plus the 1 KB minimum stack fits in 6 KB (RM0490 2.3 Table 8
    p51);
  - nothing from libgcc except unsigned division, and no floating-point
    helper at all;
  - the reset handler's first two instructions are the dummy SRAM read
    (ldr from 0x2000 0000) of errata ES0569 2.2.5, in the built code.
"""
import re
import struct
import subprocess
import sys

FLASH_BASE = 0x08000000
STORE_BASE = 0x08007000
SRAM_BASE = 0x20000000
SRAM_SIZE = 6 * 1024
MIN_STACK = 1024
ALLOWED_LIBGCC = {"_udivsi3.o", "_dvmd_tls.o"}
FLOAT_HELPER = re.compile(r"__aeabi_[fd](add|sub|mul|div|cmp|2|neg)|__(add|sub|mul|div)[sd]f3|"
                          r"__(float|fix)[a-z]*[sd]f|__aeabi_[ui]2[fd]|__aeabi_[fd]2")


def main():
    nm, elf, binf, mapf, objdump = sys.argv[1:6]
    fails = []

    def check(cond, msg):
        print(("  ok    " if cond else "  FAIL  ") + msg)
        if not cond:
            fails.append(msg)

    syms = {}
    sizes = {}
    out = subprocess.run([nm, "-S", elf], capture_output=True, text=True, check=True).stdout
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 4:
            syms[parts[3]] = int(parts[0], 16)
            sizes[parts[3]] = int(parts[1], 16)
        elif len(parts) == 3:
            syms[parts[2]] = int(parts[0], 16)

    image = open(binf, "rb").read()
    vec = struct.unpack("<48I", image[:48 * 4])
    print("Vector table (from the .bin, which starts at 0x08000000):")
    check(syms.get("g_vector_table") == FLASH_BASE, "g_vector_table at 0x08000000")
    check(vec[0] == SRAM_BASE + SRAM_SIZE,
          f"initial SP 0x{vec[0]:08X} = top of 6 KB SRAM (0x{SRAM_BASE + SRAM_SIZE:08X})")
    check(vec[1] == syms["Reset_Handler"] | 1,
          f"reset vector 0x{vec[1]:08X} = Reset_Handler 0x{syms['Reset_Handler']:08X} | 1 (Thumb)")
    check(vec[0x3C // 4] == syms["SysTick_Handler"] | 1 and
          syms["SysTick_Handler"] != syms["Default_Handler"],
          f"offset 0x3C (SysTick) = SysTick_Handler 0x{vec[0x3C // 4]:08X}")
    check(vec[0x54 // 4] == syms["EXTI0_1_IRQHandler"] | 1 and
          syms["EXTI0_1_IRQHandler"] != syms["Default_Handler"],
          f"offset 0x54 (IRQ 5, EXTI0_1) = EXTI0_1_IRQHandler 0x{vec[0x54 // 4]:08X}")
    check(all(v == 0 or (v & 1) == 1 for v in vec[1:]), "every non-zero handler entry has the Thumb bit")

    print("Flash:")
    data_size = syms["_edata"] - syms["_sdata"]
    flash_end = syms["_sidata"] + data_size
    used = flash_end - FLASH_BASE
    check(flash_end <= STORE_BASE,
          f"program ends at 0x{flash_end:08X}, below the storage pages at 0x{STORE_BASE:08X}")
    in_store = [n for n, a in syms.items() if STORE_BASE <= a < STORE_BASE + 4096]
    check(not in_store, "no symbol placed in the storage pages " + (str(in_store) if in_store else ""))
    check(len(image) == used, f".bin is {len(image)} bytes = program size")
    print(f"        flash used: {used} bytes of 28672 for the program ({100.0 * used / 28672:.1f} %),"
          f" plus 4096 reserved for the setting")

    print("RAM:")
    ram = syms["_ebss"] - SRAM_BASE
    check(ram + MIN_STACK <= SRAM_SIZE,
          f"static RAM {ram} bytes + {MIN_STACK} minimum stack <= {SRAM_SIZE}")
    big = sorted(((sizes[n], n) for n in sizes if SRAM_BASE <= syms[n] < SRAM_BASE + SRAM_SIZE),
                 reverse=True)[:4]
    print(f"        RAM used: {ram} bytes static ({', '.join(f'{n} {s}' for s, n in big)}),"
          f" {SRAM_SIZE - ram} left for the stack")

    print("Library pull-in:")
    mapt = open(mapf).read()
    members = set(re.findall(r"libgcc\.a\(([^)]+)\)", mapt))
    check(members <= ALLOWED_LIBGCC, f"libgcc members only {sorted(members)} (unsigned divide)")
    check(not re.search(r"lib(c|m|nosys|g)\.a\(", mapt), "no libc / libm / libnosys members")
    fl = [n for n in syms if FLOAT_HELPER.search(n)]
    check(not fl, "no floating-point helper symbols " + (str(fl) if fl else ""))

    print("Reset handler (disassembled):")
    dis = subprocess.run([objdump, "-d", "--disassemble=Reset_Handler", elf],
                         capture_output=True, text=True, check=True).stdout
    ins = [ln.split("\t", 2)[2].strip() for ln in dis.splitlines()
           if re.match(r"^\s+[0-9a-f]+:\t", ln) and ln.count("\t") >= 2]
    lit = None
    m = re.match(r"ldr\s+r0, \[pc, #\d+\]\s+@ \(([0-9a-f]+)", ins[0]) if ins else None
    if m:
        a = int(m.group(1), 16) - FLASH_BASE
        lit = struct.unpack("<I", image[a:a + 4])[0]
    check(lit == SRAM_BASE and len(ins) > 1 and re.match(r"ldr\s+r1, \[r0(, #0)?\]", ins[1]),
          f"first instructions: '{ins[0] if ins else ''}' (literal "
          f"0x{lit if lit is not None else 0:08X}), '{ins[1] if len(ins) > 1 else ''}'")

    if fails:
        print(f"check-elf: {len(fails)} FAILED")
        return 1
    print("check-elf: all passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
