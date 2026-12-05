/*
 * testlib.h - minimal host test helpers (no third-party framework).
 */
#ifndef TESTLIB_H
#define TESTLIB_H

#include <stdio.h>

extern unsigned g_checks;
extern unsigned g_failures;

#define CHECK(cond) do {                                                   \
        g_checks++;                                                        \
        if (!(cond)) {                                                     \
            g_failures++;                                                  \
            if (g_failures <= 50u) {                                       \
                printf("  FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);   \
            }                                                              \
        }                                                                  \
    } while (0)

#define CHECK_MSG(cond, ...) do {                                          \
        g_checks++;                                                        \
        if (!(cond)) {                                                     \
            g_failures++;                                                  \
            if (g_failures <= 50u) {                                       \
                printf("  FAIL %s:%d: %s: ", __FILE__, __LINE__, #cond);   \
                printf(__VA_ARGS__);                                       \
                printf("\n");                                              \
            }                                                              \
        }                                                                  \
    } while (0)

void test_section(const char *name);

/* Decode an encoded frame (WS_FRAME_BYTES long) back into GRB values.
 * Returns 0 if every byte is a valid code and every colour value is
 * <= max_value; otherwise a non-zero reason. decoded may be NULL.
 * Defined in test_encode.c. */
#include <stdint.h>
#include "color.h"
int frame_check(const uint8_t *buf, uint8_t max_value, rgb_t *decoded);
unsigned frame_max_value(const uint8_t *buf);

/* Suites. */
void suite_encode(void);
void suite_patterns(void);
void suite_button(void);
void suite_store(void);

#endif /* TESTLIB_H */
