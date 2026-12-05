/*
 * test_store.c - the flash store on a simulated two-page flash that obeys
 * the STM32C0 rules (program only erased double words, programming only
 * clears bits, erase sets all ones) and can lose power part-way through a
 * program or an erase.
 */
#include <string.h>
#include "testlib.h"
#include "app.h"
#include "led_encode.h"
#include "store.h"

#define PAGE 2048u                      /* RM0490 4.2 p56: 2 Kbyte pages */
#define SLOTS (PAGE / STORE_RECORD_BYTES)

static uint8_t g_mem[STORE_PAGES * PAGE];
static int g_tear_program = -1;   /* bytes written before power is lost */
static int g_tear_erase = -1;     /* bytes erased before power is lost  */
static uint8_t g_tear_mask;       /* extra bits left set in the torn byte */
static unsigned g_power_lost;
static unsigned g_erases[STORE_PAGES];
static uint32_t g_noise = 0x1234567u;

static uint8_t noise8(void)
{
    g_noise ^= g_noise << 13;
    g_noise ^= g_noise >> 17;
    g_noise ^= g_noise << 5;
    return (uint8_t)g_noise;
}

static bool sim_program64(void *ctx, uint32_t off, uint32_t lo, uint32_t hi)
{
    uint8_t bytes[8];
    uint32_t i;
    uint32_t n = 8u;
    (void)ctx;

    if ((off % 8u) != 0u || off + 8u > sizeof g_mem) {
        return false;                               /* PGAERR */
    }
    for (i = 0u; i < 8u; i++) {
        if (g_mem[off + i] != 0xFFu) {
            return false;                           /* PROGERR */
        }
    }
    for (i = 0u; i < 4u; i++) {
        bytes[i] = (uint8_t)(lo >> (8u * i));
        bytes[4u + i] = (uint8_t)(hi >> (8u * i));
    }
    if (g_tear_program >= 0) {
        n = (uint32_t)g_tear_program;
    }
    for (i = 0u; i < n && i < 8u; i++) {
        g_mem[off + i] &= bytes[i];
    }
    if (g_tear_program >= 0) {
        if (n < 8u) {
            /* The byte being written when power went: only some of its
             * zero bits made it. */
            g_mem[off + n] &= (uint8_t)(bytes[n] | g_tear_mask);
        }
        g_tear_program = -1;
        g_power_lost++;
        return false;
    }
    return true;
}

static bool sim_erase(void *ctx, uint32_t page)
{
    uint32_t i;
    uint8_t *p = &g_mem[page * PAGE];
    (void)ctx;

    g_erases[page]++;
    if (g_tear_erase >= 0) {
        for (i = 0u; i < PAGE; i++) {
            if (i < (uint32_t)g_tear_erase) {
                p[i] = 0xFFu;
            } else {
                p[i] |= noise8() & noise8();    /* partly erased: some bits */
            }
        }
        g_tear_erase = -1;
        g_power_lost++;
        return false;
    }
    memset(p, 0xFF, PAGE);
    return true;
}

static store_flash_t sim_flash(void)
{
    store_flash_t fl;
    fl.base = g_mem;
    fl.page_size = PAGE;
    fl.program64 = sim_program64;
    fl.erase_page = sim_erase;
    fl.ctx = NULL;
    fl.payload_ok = settings_payload_ok;
    return fl;
}

static void sim_blank(void)
{
    memset(g_mem, 0xFF, sizeof g_mem);
    g_erases[0] = 0u;
    g_erases[1] = 0u;
    g_tear_program = -1;
    g_tear_erase = -1;
    g_power_lost = 0u;
}

/* Reboot: a fresh store_init from what is in "flash". Returns the payload
 * found, or -1 for none (the caller then uses pattern 1). */
static int reboot(store_t *s)
{
    store_flash_t fl = sim_flash();
    uint8_t pl = 0u;
    if (store_init(s, &fl, &pl)) {
        return pl;
    }
    return -1;
}

/* The n-th test payload: walks through all 44 valid settings. */
static uint8_t payload_n(uint32_t n)
{
    settings_t s;
    s.pattern = (uint8_t)(n % PATTERN_COUNT);
    s.level = (uint8_t)((n / PATTERN_COUNT) % BRIGHT_COUNT);
    return settings_pack(s);
}

/* ---- tests ----------------------------------------------------------- */

static void test_crc(void)
{
    test_section("Store: CRC-32 reference values");
    CHECK(store_crc32_word(0x00000000u) == 0x2144DF1Cu);
    CHECK(store_crc32_word(0xFFFFFFFFu) == 0xFFFFFFFFu);  /* why 0xFFFF... is rejected */
}

static void test_blank_and_invalid(void)
{
    store_t s;
    store_flash_t fl;
    uint32_t i;
    uint32_t w0;
    uint32_t w1;
    settings_t st;

    test_section("Store: blank or garbage store gives none (pattern 1)");
    sim_blank();
    CHECK(reboot(&s) == -1);

    /* What main.c does with "none". */
    st = settings_default();
    CHECK(st.pattern == 0u && st.level == BRIGHT_MAX);

    /* Garbage everywhere: nothing valid, and saving still works. */
    for (i = 0u; i < sizeof g_mem; i++) {
        g_mem[i] = noise8();
    }
    CHECK(reboot(&s) == -1);
    CHECK(store_save(&s, payload_n(7u), false));
    CHECK(reboot(&s) == payload_n(7u));

    /* A record with a correct CRC but an impossible payload is ignored. */
    sim_blank();
    w0 = (5u << 8) | 0x0Cu;              /* pattern 13: does not exist */
    w1 = store_crc32_word(w0);
    fl = sim_flash();
    CHECK(fl.program64(NULL, 0u, w0, w1));
    CHECK(reboot(&s) == -1);
}

static void test_append_and_skip(void)
{
    store_t s;
    uint32_t i;
    int ok = 1;

    test_section("Store: append records, latest wins, equal value not rewritten");
    sim_blank();
    (void)reboot(&s);
    for (i = 0u; i < 20u; i++) {
        CHECK(store_save(&s, payload_n(i), false));
        if (reboot(&s) != payload_n(i)) {
            ok = 0;
        }
    }
    CHECK(ok);
    CHECK(s.fill_slot == 20u && s.fill_page == 0u);
    CHECK(store_save(&s, payload_n(19u), false));       /* same: no write */
    CHECK(s.fill_slot == 20u);
    CHECK(store_save(&s, payload_n(19u), true));        /* forced: written */
    CHECK(s.fill_slot == 21u);
    CHECK(reboot(&s) == payload_n(19u));
}

static void test_page_full(void)
{
    store_t s;
    uint32_t i;
    int ok = 1;

    test_section("Store: page full -> erase the other page, alternate, 3000 saves");
    sim_blank();
    (void)reboot(&s);
    for (i = 0u; i < 3000u; i++) {
        if (!store_save(&s, payload_n(i + 1u), false)) {
            ok = 0;
        }
        if ((i % 61u) == 0u || i == SLOTS - 1u || i == SLOTS || i == 2u * SLOTS) {
            if (reboot(&s) != payload_n(i + 1u)) {
                ok = 0;
            }
        }
    }
    CHECK(ok);
    CHECK(reboot(&s) == payload_n(3000u));
    /* 3000 records, 256 per page: pages erased in turn, about 11 times. */
    CHECK_MSG(g_erases[0] + g_erases[1] == 3000u / SLOTS, "erases %u + %u",
              g_erases[0], g_erases[1]);
    CHECK(g_erases[0] >= 5u && g_erases[1] >= 5u);
}

/* Bring the store to a known state with `n` saves; returns the last
 * payload written (or -1 for none). */
static int prepare(store_t *s, uint32_t n)
{
    uint32_t i;
    sim_blank();
    (void)reboot(s);
    for (i = 0u; i < n; i++) {
        (void)store_save(s, payload_n(i), false);
    }
    return (n == 0u) ? -1 : (int)payload_n(n - 1u);
}

static void test_torn_write(void)
{
    /* Interesting places: blank store, mid-page, the last slot of page 0,
     * the first slot of page 1 (just after an erase), page 1 full (the
     * next save erases page 0, which still holds older records). */
    static const uint32_t states[] = { 0u, 10u, SLOTS - 1u, SLOTS, 2u * SLOTS - 1u,
                                       2u * SLOTS, 3u * SLOTS + 17u };
    static const uint8_t masks[] = { 0x00u, 0xFFu, 0x5Au, 0x81u };
    uint32_t si;
    uint32_t k;
    uint32_t mi;
    unsigned cases = 0u;
    unsigned bad = 0u;

    test_section("Store: power lost at every byte of a write -> old or new value");
    for (si = 0u; si < sizeof states / sizeof states[0]; si++) {
        for (k = 0u; k < 8u; k++) {
            for (mi = 0u; mi < sizeof masks; mi++) {
                store_t s;
                int old = prepare(&s, states[si]);
                uint8_t neu = payload_n(states[si] + 5u);
                uint8_t after = payload_n(states[si] + 9u);
                int got;
                uint32_t j;

                g_tear_program = (int)k;
                g_tear_mask = masks[mi];
                (void)store_save(&s, neu, false);   /* power lost here */
                got = reboot(&s);
                if (got != old && got != (int)neu) {
                    bad++;
                }
                /* The star keeps working: later saves land and survive. */
                if (!store_save(&s, after, false) || reboot(&s) != after) {
                    bad++;
                }
                for (j = 0u; j < 300u; j++) {
                    (void)store_save(&s, payload_n(j * 7u + 1u), false);
                }
                if (reboot(&s) != payload_n(299u * 7u + 1u)) {
                    bad++;
                }
                cases++;
            }
        }
    }
    CHECK_MSG(bad == 0u, "%u bad of %u torn-write cases", bad, cases);
}

static void test_torn_erase(void)
{
    /* States where the next save must erase: page 0 full (erase page 1,
     * blank), and page 1 full (erase page 0, which holds older records). */
    static const uint32_t states[] = { SLOTS, 2u * SLOTS, 5u * SLOTS };
    static const int offsets[] = { 0, 1, 8, 9, 512, 1024, 2040, 2047 };
    uint32_t si;
    uint32_t oi;
    unsigned cases = 0u;
    unsigned bad = 0u;

    test_section("Store: power lost part-way through a page erase -> old value");
    for (si = 0u; si < sizeof states / sizeof states[0]; si++) {
        for (oi = 0u; oi < sizeof offsets / sizeof offsets[0]; oi++) {
            store_t s;
            int old = prepare(&s, states[si]);
            uint8_t neu = payload_n(states[si] + 3u);

            g_tear_erase = offsets[oi];
            CHECK(!store_save(&s, neu, false));
            if (reboot(&s) != old) {
                bad++;
            }
            /* Next boot's save finishes the job. */
            if (!store_save(&s, neu, false) || reboot(&s) != (int)neu) {
                bad++;
            }
            cases++;
        }
    }
    CHECK_MSG(bad == 0u, "%u bad of %u torn-erase cases", bad, cases);
}

static void test_endurance_numbers(void)
{
    /* README figure: 2 pages x 256 records, each page erased once per 512
     * saves; 10 kcycles endurance (datasheet DS13866 Table 43 p56). */
    unsigned long saves_lifetime = 10000ul * 2ul * SLOTS;
    unsigned long days = saves_lifetime / 20ul;

    test_section("Store: endurance arithmetic used in the README");
    CHECK(SLOTS == 256u);
    CHECK(saves_lifetime == 5120000ul);
    CHECK(days / 365ul == 701ul);
}

void suite_store(void)
{
    test_crc();
    test_blank_and_invalid();
    test_append_and_skip();
    test_page_full();
    test_torn_write();
    test_torn_erase();
    test_endurance_numbers();
}
