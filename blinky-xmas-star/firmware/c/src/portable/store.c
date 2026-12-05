/*
 * store.c - log-structured setting store. See store.h for the design and
 * the RM0490 references.
 */
#include "store.h"

#define ERASED32 0xFFFFFFFFu
#define MAX_ATTEMPTS 4u

uint32_t store_crc32_word(uint32_t w)
{
    uint32_t crc = 0xFFFFFFFFu;
    uint32_t i;
    uint32_t bit;

    for (i = 0u; i < 4u; i++) {
        crc ^= (w >> (8u * i)) & 0xFFu;
        for (bit = 0u; bit < 8u; bit++) {
            crc = (crc & 1u) ? ((crc >> 1) ^ 0xEDB88320u) : (crc >> 1);
        }
    }
    return crc ^ 0xFFFFFFFFu;
}

static uint32_t slots_per_page(const store_t *s)
{
    return s->fl.page_size / STORE_RECORD_BYTES;
}

static uint32_t read32(const store_t *s, uint32_t off)
{
    const volatile uint8_t *p = s->fl.base + off;
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static uint32_t slot_offset(const store_t *s, uint32_t page, uint32_t slot)
{
    return page * s->fl.page_size + slot * STORE_RECORD_BYTES;
}

static bool slot_erased(const store_t *s, uint32_t page, uint32_t slot)
{
    uint32_t off = slot_offset(s, page, slot);
    return read32(s, off) == ERASED32 && read32(s, off + 4u) == ERASED32;
}

/* Decode a slot. Returns true if it holds a valid record. */
static bool slot_valid(const store_t *s, uint32_t page, uint32_t slot,
                       uint32_t *seq, uint8_t *payload)
{
    uint32_t off = slot_offset(s, page, slot);
    uint32_t w0 = read32(s, off);
    uint32_t w1 = read32(s, off + 4u);
    uint8_t pl = (uint8_t)(w0 & 0xFFu);
    uint32_t sq = w0 >> 8;

    if (w0 == ERASED32 || w1 == ERASED32) {
        return false;
    }
    if (w1 != store_crc32_word(w0)) {
        return false;
    }
    if (sq == 0u || sq > STORE_SEQ_MAX) {
        return false;
    }
    if (s->fl.payload_ok != 0 && !s->fl.payload_ok(pl)) {
        return false;
    }
    *seq = sq;
    *payload = pl;
    return true;
}

/* Index of the slot after the last non-erased slot of a page. */
static uint32_t first_free_slot(const store_t *s, uint32_t page)
{
    uint32_t n = slots_per_page(s);
    while (n > 0u && slot_erased(s, page, n - 1u)) {
        n--;
    }
    return n;
}

bool store_init(store_t *s, const store_flash_t *fl, uint8_t *payload)
{
    uint32_t page;
    uint32_t slot;

    s->fl = *fl;
    s->have = false;
    s->payload = 0u;
    s->seq = 0u;
    s->newest_page = -1;
    s->erase_count = 0u;

    for (page = 0u; page < STORE_PAGES; page++) {
        for (slot = 0u; slot < slots_per_page(s); slot++) {
            uint32_t sq;
            uint8_t pl;
            if (slot_valid(s, page, slot, &sq, &pl) && sq > s->seq) {
                s->seq = sq;
                s->payload = pl;
                s->have = true;
                s->newest_page = (int32_t)page;
            }
        }
    }

    s->fill_page = (s->newest_page >= 0) ? (uint32_t)s->newest_page : 0u;
    s->fill_slot = first_free_slot(s, s->fill_page);

    if (s->have) {
        *payload = s->payload;
    }
    return s->have;
}

bool store_save(store_t *s, uint8_t payload, bool force)
{
    uint32_t attempt;

    if (!force && s->have && s->payload == payload) {
        return true;
    }

    for (attempt = 0u; attempt < MAX_ATTEMPTS; attempt++) {
        uint32_t seq = s->seq + 1u;
        uint32_t w0;
        uint32_t w1;
        uint32_t off;
        uint32_t got_seq;
        uint8_t got_pl;

        /* The check word must never read as erased. */
        for (;;) {
            if (seq > STORE_SEQ_MAX) {
                return false;   /* > 16.7 million writes: never in practice */
            }
            w0 = (seq << 8) | payload;
            w1 = store_crc32_word(w0);
            if (w1 != ERASED32) {
                break;
            }
            seq++;
        }

        if (s->fill_slot >= slots_per_page(s)) {
            /* Page full: move to a page that does NOT hold the newest
             * valid record, erase it, and start at its first slot. */
            uint32_t target = 1u - s->fill_page;
            if (s->newest_page >= 0 && target == (uint32_t)s->newest_page) {
                target = 1u - target;
            }
            if (!s->fl.erase_page(s->fl.ctx, target)) {
                return false;
            }
            s->erase_count++;
            s->fill_page = target;
            s->fill_slot = 0u;
        }

        off = slot_offset(s, s->fill_page, s->fill_slot);
        s->fill_slot++;   /* the slot is used whatever happens next */

        if (!s->fl.program64(s->fl.ctx, off, w0, w1)) {
            continue;
        }
        if (!slot_valid(s, s->fill_page, s->fill_slot - 1u, &got_seq, &got_pl)
            || got_seq != seq || got_pl != payload) {
            continue;   /* read-back failed: use the next slot */
        }
        s->have = true;
        s->payload = payload;
        s->seq = seq;
        s->newest_page = (int32_t)s->fill_page;
        return true;
    }
    return false;
}
