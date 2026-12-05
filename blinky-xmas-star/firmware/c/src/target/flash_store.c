/*
 * flash_store.c - program and erase for the two flash pages that hold the
 * remembered setting (pages 14 and 15, 0x0800 7000 - 0x0800 7FFF; RM0490
 * 4.3.1 Table 10 p57). The linker script keeps code out of these pages.
 *
 * Procedures: RM0490 4.3.4 p60 (unlock), 4.3.5 p61 (page erase), 4.3.6
 * p62-63 (standard programming, 64 bits at a time). Times: DS13866 Table
 * 42 p55: 64-bit program 125 us max, page erase 40 ms max. The CPU keeps
 * running from flash; reads stall until the operation ends (4.3.4 p60).
 *
 * Built and host-tested, not yet run on hardware: see board.c.
 */
#include "app.h"
#include "board.h"
#include "regs.h"
#include "store.h"

#define STORE_BASE        (FLASH_MEM_BASE + 14u * FLASH_PAGE_SIZE)  /* 0x0800 7000 */
#define STORE_FIRST_PAGE  14u
#define FLASH_GUARD       4000000u    /* > 40 ms at 48 MHz, with margin */

static bool flash_wait_idle(void)
{
    uint32_t guard = FLASH_GUARD;
    while ((REG_RD(FLASH_SR) & (FLASH_SR_BSY1 | FLASH_SR_CFGBSY)) != 0u) {
        if (--guard == 0u) {
            return false;
        }
    }
    return true;
}

static void flash_unlock(void)
{
    /* A wrong key sequence locks FLASH_CR until reset and raises a hard
     * fault (4.3.4 p61), so only send the keys when it is locked. */
    if ((REG_RD(FLASH_CR) & FLASH_CR_LOCK) != 0u) {
        REG_WR(FLASH_KEYR, FLASH_KEY1);
        REG_WR(FLASH_KEYR, FLASH_KEY2);
    }
}

static void flash_lock(void)
{
    REG_SET(FLASH_CR, FLASH_CR_LOCK);
}

static bool hw_program64(void *ctx, uint32_t off, uint32_t lo, uint32_t hi)
{
    bool ok;
    (void)ctx;

    if ((off & 7u) != 0u || off >= 2u * FLASH_PAGE_SIZE) {
        return false;
    }
    /* 4.3.6 steps 1-3: not busy, clear old error flags, CFGBSY clear. */
    if (!flash_wait_idle()) {
        return false;
    }
    flash_unlock();
    REG_WR(FLASH_SR, FLASH_SR_ERRORS | FLASH_SR_EOP);   /* rc_w1 */
    /* Step 4-5: PG, then two 32-bit writes to one double word. */
    REG_SET(FLASH_CR, FLASH_CR_PG);
    cpu_irq_disable();
    REG_WR(STORE_BASE + off, lo);
    REG_WR(STORE_BASE + off + 4u, hi);
    cpu_irq_enable();
    /* Step 6-9: wait, check, clear PG. (EOP is only set with EOPIE, 4.6
     * Table 25 p76, so success is judged by the error flags.) */
    ok = flash_wait_idle() && (REG_RD(FLASH_SR) & FLASH_SR_ERRORS) == 0u;
    REG_CLR(FLASH_CR, FLASH_CR_PG);
    flash_lock();
    return ok;
}

static bool hw_erase_page(void *ctx, uint32_t page)
{
    bool ok;
    uint32_t cr;
    (void)ctx;

    if (page > 1u) {
        return false;
    }
    /* The erase takes up to 40 ms (DS13866 Table 42 p55); the watchdog
     * timeout is at least 482 ms (board.c), and is refreshed either side. */
    board_watchdog_refresh();
    if (!flash_wait_idle()) {
        return false;
    }
    flash_unlock();
    REG_WR(FLASH_SR, FLASH_SR_ERRORS | FLASH_SR_EOP);
    /* 4.3.5 steps 4-6: PER and PNB, then STRT, then wait for CFGBSY. */
    cr = REG_RD(FLASH_CR) & ~(FLASH_CR_PNB_MASK | FLASH_CR_PG | FLASH_CR_MER1);
    REG_WR(FLASH_CR, cr | FLASH_CR_PER |
                     ((STORE_FIRST_PAGE + page) << FLASH_CR_PNB_SHIFT));
    REG_SET(FLASH_CR, FLASH_CR_STRT);
    ok = flash_wait_idle() && (REG_RD(FLASH_SR) & FLASH_SR_ERRORS) == 0u;
    REG_CLR(FLASH_CR, FLASH_CR_PER | FLASH_CR_PNB_MASK);
    flash_lock();
    board_watchdog_refresh();
    return ok;
}

static store_flash_t s_store_flash;

const store_flash_t *board_store_flash(void)
{
    s_store_flash.base = MEM_PTR(STORE_BASE);
    s_store_flash.page_size = FLASH_PAGE_SIZE;
    s_store_flash.program64 = hw_program64;
    s_store_flash.erase_page = hw_erase_page;
    s_store_flash.ctx = 0;
    s_store_flash.payload_ok = settings_payload_ok;
    return &s_store_flash;
}
