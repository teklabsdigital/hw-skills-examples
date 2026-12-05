/*
 * store.h - remembered setting in flash, log-structured and safe against
 * power loss at any moment. Plain C11, no hardware access: the hardware
 * layer supplies a read view of the store pages and two functions,
 * program-one-double-word and erase-one-page. The host tests supply a
 * simulated flash with torn writes and torn erases.
 *
 * Flash rules used (RM0490 Rev 6, section 4):
 *   - page 2 Kbytes (4.2 p56); the C011 has 16 pages, 0x0800 0000 to
 *     0x0800 7FFF (Table 10 p57);
 *   - programming is one 64-bit double word at a time, at a double-word
 *     aligned address, only onto an erased double word (4.3.6 p62, PROGERR
 *     4.7.4 p80);
 *   - erased flash reads 0xFF (all ones), programming clears bits;
 *   - "The success of a data word programming operation and a page/bank
 *     erase operation is not guaranteed if aborted due to device reset or
 *     power loss" (4.3.4 p60): a torn write or erase can leave any bits.
 *
 * Layout: two pages used in turn. Each page holds 256 records of 8 bytes:
 *   word0 = (seq << 8) | payload      seq: 24-bit, 1..0xFFFFFE, rises by 1
 *   word1 = CRC-32 of word0 (the check value)
 * A record is valid only if word0 != 0xFFFFFFFF, word1 != 0xFFFFFFFF, the
 * CRC matches and the payload passes the caller's check.
 *
 * Boot: scan both pages, take the valid record with the highest seq. None
 * valid (blank or garbage) -> the caller's default.
 * Save: append to the next erased slot after the last used slot of the
 * page being filled. When it is full, erase the OTHER page and continue
 * there. The page holding the newest valid record is never erased, so a
 * power cut during any erase or write leaves either the old or the new
 * setting readable.
 */
#ifndef STORE_H
#define STORE_H

#include <stdbool.h>
#include <stdint.h>

#define STORE_PAGES        2u
#define STORE_RECORD_BYTES 8u
#define STORE_SEQ_MAX      0xFFFFFEu

typedef struct {
    const volatile uint8_t *base;  /* read view of the two pages, in order */
    uint32_t page_size;            /* bytes per page, a multiple of 8      */
    /* Program one double word at byte offset `off` from base. Returns
     * false on a reported error. */
    bool (*program64)(void *ctx, uint32_t off, uint32_t lo, uint32_t hi);
    /* Erase page 0 or 1 of the store. Returns false on a reported error. */
    bool (*erase_page)(void *ctx, uint32_t page);
    void *ctx;
    /* Payload check, so a record from another firmware version or a
     * corrupted one is never taken. */
    bool (*payload_ok)(uint8_t payload);
} store_flash_t;

typedef struct {
    store_flash_t fl;
    bool     have;          /* a valid record exists                  */
    uint8_t  payload;       /* payload of the newest valid record     */
    uint32_t seq;           /* its sequence number (0 if none)        */
    int32_t  newest_page;   /* page of the newest valid record, or -1 */
    uint32_t fill_page;     /* page being appended to                 */
    uint32_t fill_slot;     /* next slot to use on fill_page          */
    uint32_t erase_count;   /* for tests and statistics               */
} store_t;

/* Scan the store. Returns true and sets *payload if a valid record was
 * found; otherwise returns false and leaves *payload untouched. */
bool store_init(store_t *s, const store_flash_t *fl, uint8_t *payload);

/* Append a record. Skips the write if the payload equals the stored one,
 * unless `force` is true. Returns true when the payload is safely stored. */
bool store_save(store_t *s, uint8_t payload, bool force);

/* CRC-32 (IEEE, reflected, init and final xor 0xFFFFFFFF) of a 32-bit
 * word taken as 4 little-endian bytes. Exposed for the tests. */
uint32_t store_crc32_word(uint32_t w);

#endif /* STORE_H */
