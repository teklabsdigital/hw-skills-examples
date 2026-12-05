# Blinky Xmas Star firmware, C version (STM32C011F6P6). Run make in firmware/c/.
#
#   make test       all host tests: unit tests, register-level and end-to-end
#                   tests on the fake peripherals, and the seeded soak run,
#                   each built with AddressSanitizer + UBSan, -Werror
#   make soak SEED=n   the randomized soak run with another seed
#   make coverage   line and branch coverage of the host tests (llvm-cov)
#   make mutate     plant known faults, expect the tests to catch each one
#   make preview    build ../sim/preview.html, the visual previewer (shared)
#   make            build the target image (needs the Arm GNU Toolchain)
#   make size       show the target image size
#   make clean
#
# Build output goes to $(BUILD) (default: build/, git-ignored).

BUILD      ?= build
HOST_CC    ?= cc
PYTHON     ?= python3
SEED       ?= 20261204

# Arm GNU Toolchain 15.3.rel2 (see README). Pass its bin folder with
#   make ARM_GNU=/path/to/arm-gnu-toolchain-15.3.rel2-<host>-arm-none-eabi/bin
# If ARM_GNU is not set, arm-none-eabi-gcc is taken from PATH.
ifdef ARM_GNU
CROSS      ?= $(ARM_GNU)/arm-none-eabi-
else
CROSS      ?= arm-none-eabi-
endif
TARGET_CC   = $(CROSS)gcc
OBJCOPY     = $(CROSS)objcopy
SIZE        = $(CROSS)size
NM          = $(CROSS)nm
OBJDUMP     = $(CROSS)objdump

PORTABLE_DIR = src/portable
TARGET_DIR   = src/target
TEST_DIR     = test
SIM_DIR      = ../sim

PORTABLE_SRC = $(PORTABLE_DIR)/color.c \
               $(PORTABLE_DIR)/led_encode.c \
               $(PORTABLE_DIR)/patterns.c \
               $(PORTABLE_DIR)/button.c \
               $(PORTABLE_DIR)/store.c \
               $(PORTABLE_DIR)/app.c
PORTABLE_HDR = $(wildcard $(PORTABLE_DIR)/*.h)
TARGET_HDR   = $(wildcard $(TARGET_DIR)/*.h)

TARGET_SRC   = $(TARGET_DIR)/main.c \
               $(TARGET_DIR)/board.c \
               $(TARGET_DIR)/flash_store.c \
               $(TARGET_DIR)/libc_min.c
TARGET_ASM   = $(TARGET_DIR)/startup.s
LDSCRIPT     = $(TARGET_DIR)/stm32c011f6.ld

TEST_SRC     = $(TEST_DIR)/test_main.c \
               $(TEST_DIR)/test_encode.c \
               $(TEST_DIR)/test_patterns.c \
               $(TEST_DIR)/test_button.c \
               $(TEST_DIR)/test_store.c
# Register-level and end-to-end tests: src/target compiled for the host
# with -DHOST_REGTEST (register access goes to test/fake_hw.c).
REG_SRC      = $(TEST_DIR)/test_regs.c $(TEST_DIR)/test_e2e.c $(TEST_DIR)/fake_hw.c \
               $(TARGET_DIR)/board.c $(TARGET_DIR)/flash_store.c
REG_HDR      = $(TEST_DIR)/fake_hw.h $(TEST_DIR)/regtest.h $(TARGET_HDR)
# main.c runs as firmware_main(); its app_* calls go through recording
# wrappers in test_e2e.c that pass every call straight on.
E2E_RENAMES  = -Dmain=firmware_main -Dapp_init=e2e_app_init \
               -Dapp_button_edge=e2e_app_button_edge -Dapp_update=e2e_app_update \
               -Dapp_render=e2e_app_render

WARN = -Wall -Wextra -Werror -pedantic -Wshadow -Wstrict-prototypes \
       -Wmissing-prototypes -Wdouble-promotion -Wfloat-equal

# ---- host tests ------------------------------------------------------------
SAN          = -fsanitize=address,undefined -fno-sanitize-recover=all \
               -fno-omit-frame-pointer
HOST_CFLAGS  = -std=c11 $(WARN) -Wno-missing-prototypes -O1 -g -I$(PORTABLE_DIR)
REG_CFLAGS   = $(HOST_CFLAGS) -DHOST_REGTEST -I$(TARGET_DIR) -I$(TEST_DIR)
HOST_LDLIBS  = -lm

.PHONY: all test unit regtests soak coverage mutate preview size clean \
        check-nofloat check-elf check-toolchain

all: $(BUILD)/star.elf $(BUILD)/star.bin $(BUILD)/star.hex check-elf

test: check-nofloat unit regtests soak

unit: $(BUILD)/host_tests
	$(BUILD)/host_tests

regtests: $(BUILD)/regtests
	$(BUILD)/regtests

soak: $(BUILD)/soak
	$(BUILD)/soak $(SEED)

$(BUILD)/host_tests: $(PORTABLE_SRC) $(PORTABLE_HDR) $(TEST_SRC) $(TEST_DIR)/testlib.h
	@mkdir -p $(BUILD)
	$(HOST_CC) $(HOST_CFLAGS) $(SAN) $(PORTABLE_SRC) $(TEST_SRC) -o $@ $(HOST_LDLIBS)

$(BUILD)/regtests: $(PORTABLE_SRC) $(PORTABLE_HDR) $(REG_SRC) $(REG_HDR) $(TARGET_DIR)/main.c
	@mkdir -p $(BUILD)
	$(HOST_CC) $(REG_CFLAGS) $(SAN) $(E2E_RENAMES) -c $(TARGET_DIR)/main.c -o $(BUILD)/rt_main.o
	$(HOST_CC) $(REG_CFLAGS) $(SAN) $(PORTABLE_SRC) $(REG_SRC) $(BUILD)/rt_main.o -o $@ $(HOST_LDLIBS)

$(BUILD)/soak: $(PORTABLE_SRC) $(PORTABLE_HDR) $(TEST_DIR)/soak.c
	@mkdir -p $(BUILD)
	$(HOST_CC) $(HOST_CFLAGS) $(SAN) $(PORTABLE_SRC) $(TEST_DIR)/soak.c -o $@ $(HOST_LDLIBS)

# ---- coverage (Apple clang + llvm-cov via xcrun; skipped if not found) -----
COV_DIR    = $(BUILD)/cov
COV_FLAGS  = -fprofile-instr-generate -fcoverage-mapping
LLVM_COV  := $(shell xcrun --find llvm-cov 2>/dev/null)
LLVM_PROF := $(shell xcrun --find llvm-profdata 2>/dev/null)

coverage:
ifeq ($(strip $(LLVM_COV)$(LLVM_PROF)),)
	@echo "coverage: llvm-cov / llvm-profdata not found by xcrun; skipped"
else
	@rm -rf $(COV_DIR)
	@mkdir -p $(COV_DIR)
	$(HOST_CC) $(HOST_CFLAGS) $(COV_FLAGS) $(PORTABLE_SRC) $(TEST_SRC) -o $(COV_DIR)/host_tests $(HOST_LDLIBS)
	$(HOST_CC) $(REG_CFLAGS) $(COV_FLAGS) $(E2E_RENAMES) -c $(TARGET_DIR)/main.c -o $(COV_DIR)/rt_main.o
	$(HOST_CC) $(REG_CFLAGS) $(COV_FLAGS) $(PORTABLE_SRC) $(REG_SRC) $(COV_DIR)/rt_main.o -o $(COV_DIR)/regtests $(HOST_LDLIBS)
	$(HOST_CC) $(HOST_CFLAGS) $(COV_FLAGS) $(PORTABLE_SRC) $(TEST_DIR)/soak.c -o $(COV_DIR)/soak $(HOST_LDLIBS)
	LLVM_PROFILE_FILE=$(COV_DIR)/unit-%p.profraw $(COV_DIR)/host_tests > $(COV_DIR)/unit.log
	LLVM_PROFILE_FILE=$(COV_DIR)/reg-%p.profraw $(COV_DIR)/regtests > $(COV_DIR)/reg.log
	LLVM_PROFILE_FILE=$(COV_DIR)/soak-%p.profraw $(COV_DIR)/soak $(SEED) > $(COV_DIR)/soak.log
	$(LLVM_PROF) merge -sparse $(COV_DIR)/*.profraw -o $(COV_DIR)/all.profdata
	$(LLVM_COV) report $(COV_DIR)/host_tests -object $(COV_DIR)/regtests -object $(COV_DIR)/soak \
	    -instr-profile=$(COV_DIR)/all.profdata -show-branch-summary \
	    $(PORTABLE_SRC) $(TARGET_DIR)/board.c $(TARGET_DIR)/flash_store.c $(TARGET_DIR)/main.c
	$(LLVM_COV) show $(COV_DIR)/host_tests -object $(COV_DIR)/regtests -object $(COV_DIR)/soak \
	    -instr-profile=$(COV_DIR)/all.profdata -show-branches=count -format=text \
	    $(PORTABLE_SRC) $(TARGET_DIR)/board.c $(TARGET_DIR)/flash_store.c $(TARGET_DIR)/main.c \
	    > $(COV_DIR)/coverage.txt
	@echo "line-by-line listing: $(COV_DIR)/coverage.txt"
endif

# ---- mutation check ----------------------------------------------------------
mutate:
	$(PYTHON) $(TEST_DIR)/mutate.py --build $(BUILD)/mutate

# ---- visual previewer --------------------------------------------------------
preview: $(BUILD)/dump_frames
	$(PYTHON) $(SIM_DIR)/extract_leds.py ../../hardware/blinky.kicad_pcb ../instructions.md $(SIM_DIR)/led_positions.json
	$(BUILD)/dump_frames > $(BUILD)/frames.json
	$(PYTHON) $(SIM_DIR)/build_preview.py $(SIM_DIR)/led_positions.json $(BUILD)/frames.json \
	    $(SIM_DIR)/preview_port.js $(SIM_DIR)/preview.html
	$(PYTHON) $(SIM_DIR)/check_port.py $(BUILD)/frames.json $(SIM_DIR)/preview_port.js

$(BUILD)/dump_frames: $(PORTABLE_SRC) $(PORTABLE_HDR) $(SIM_DIR)/dump_frames.c
	@mkdir -p $(BUILD)
	$(HOST_CC) $(HOST_CFLAGS) $(SAN) $(PORTABLE_SRC) $(SIM_DIR)/dump_frames.c -o $@ $(HOST_LDLIBS)

# The firmware itself must not use floating point (Cortex-M0+, no FPU).
# The host tests may (they compare against the real gamma curve).
# The target link also fails if any soft-float helper is pulled in.
check-nofloat:
	@if grep -nwE 'float|double' $(PORTABLE_DIR)/*.[ch] $(TARGET_DIR)/*.[ch] \
	    | grep -viE 'double[- ]words?'; then \
	    echo "floating point found in firmware sources"; exit 1; \
	else echo "check-nofloat: no float or double in firmware sources"; fi

# ---- target ------------------------------------------------------------------
TARGET_CFLAGS = -mcpu=cortex-m0plus -mthumb -std=c11 $(WARN) -Os -g \
                -ffreestanding -fno-common -ffunction-sections -fdata-sections \
                -fno-tree-loop-distribute-patterns \
                -I$(PORTABLE_DIR) -I$(TARGET_DIR)
TARGET_LDFLAGS = -mcpu=cortex-m0plus -mthumb -nostdlib -nostartfiles \
                 -T $(LDSCRIPT) -Wl,--gc-sections -Wl,-Map=$(BUILD)/star.map
TARGET_OBJ = $(patsubst %.c,$(BUILD)/arm/%.o,$(PORTABLE_SRC) $(TARGET_SRC)) \
             $(patsubst %.s,$(BUILD)/arm/%.o,$(TARGET_ASM))

check-toolchain:
	@if ! command -v $(TARGET_CC) > /dev/null 2>&1; then \
	    echo "error: $(TARGET_CC) not found."; \
	    echo "  Install Arm GNU Toolchain 15.3.rel2 (see README) and either put its"; \
	    echo "  bin folder on PATH or run: make ARM_GNU=/path/to/its/bin"; \
	    exit 1; fi

$(BUILD)/arm/%.o: %.c $(PORTABLE_HDR) $(TARGET_HDR) | check-toolchain
	@mkdir -p $(dir $@)
	$(TARGET_CC) $(TARGET_CFLAGS) -c $< -o $@

$(BUILD)/arm/%.o: %.s | check-toolchain
	@mkdir -p $(dir $@)
	$(TARGET_CC) -mcpu=cortex-m0plus -mthumb -c $< -o $@

$(BUILD)/star.elf: $(TARGET_OBJ) $(LDSCRIPT)
	$(TARGET_CC) $(TARGET_LDFLAGS) $(TARGET_OBJ) -lgcc -o $@
	@if $(NM) $@ | grep -E '__aeabi_(f|d)[a-z0-9]+|__(add|sub|mul|div)(s|d)f3'; then \
	    echo "soft-float helpers linked: floating point crept in"; rm -f $@; exit 1; fi

$(BUILD)/star.bin: $(BUILD)/star.elf
	$(OBJCOPY) -O binary $< $@

$(BUILD)/star.hex: $(BUILD)/star.elf
	$(OBJCOPY) -O ihex $< $@

# Vector table, flash and RAM limits, library pull-in, the reset handler.
check-elf: $(BUILD)/star.elf $(BUILD)/star.bin
	$(PYTHON) $(TEST_DIR)/check_elf.py $(NM) $(BUILD)/star.elf $(BUILD)/star.bin \
	    $(BUILD)/star.map $(OBJDUMP)

size: $(BUILD)/star.elf
	$(SIZE) $<

clean:
	rm -rf $(BUILD)
