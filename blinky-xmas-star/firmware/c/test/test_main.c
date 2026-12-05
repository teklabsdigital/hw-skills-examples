/*
 * test_main.c - host test runner. Build and run with `make test`.
 */
#include "testlib.h"

unsigned g_checks;
unsigned g_failures;

static unsigned s_section_fail_start;
static const char *s_section;

static void end_section(void)
{
    if (s_section != NULL) {
        printf("  %-62s %s\n", s_section,
               (g_failures == s_section_fail_start) ? "ok" : "FAILED");
    }
}

void test_section(const char *name)
{
    end_section();
    s_section = name;
    s_section_fail_start = g_failures;
}

int main(void)
{
    printf("Host tests (portable firmware logic)\n");
    suite_encode();
    suite_patterns();
    suite_button();
    suite_store();
    end_section();
    printf("\n%u checks, %u failures\n", g_checks, g_failures);
    if (g_failures != 0u) {
        printf("TESTS FAILED\n");
        return 1;
    }
    printf("ALL TESTS PASSED\n");
    return 0;
}
