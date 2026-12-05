/*
 * regtest.h - shared helpers for the register-level and end-to-end tests.
 * Each test case runs in its own forked process, so the firmware's static
 * variables start from zero every time, as after a real reset.
 */
#ifndef REGTEST_H
#define REGTEST_H

#include <stdio.h>
#include "fake_hw.h"

extern unsigned rt_fail;
extern unsigned rt_pass;

#define RT_CHECK(cond, ...) do {                                             \
        if (cond) {                                                          \
            rt_pass++;                                                       \
        } else {                                                             \
            rt_fail++;                                                       \
            printf("    FAIL %s:%d: %s\n      ", __FILE__, __LINE__, #cond);  \
            printf(__VA_ARGS__);                                             \
            printf("\n");                                                    \
        }                                                                    \
    } while (0)

/* Every case ends with this: no rule violation seen by the model. */
#define RT_NO_MODEL_ERRORS() do {                                            \
        RT_CHECK(hw_error_count() == 0u, "%u model errors", hw_error_count()); \
        if (hw_error_count() != 0u) {                                        \
            hw_errors_print();                                               \
        }                                                                    \
    } while (0)

typedef struct {
    const char *name;
    void (*fn)(void);
} rt_case_t;

/* Power on with a blank (or kept) flash and run board_init(). */
void rt_boot(bool keep_flash);

extern const rt_case_t rt_e2e_cases[];
extern const unsigned rt_e2e_count;
void rt_e2e_setup(void);

#endif /* REGTEST_H */
