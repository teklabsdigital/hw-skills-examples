/*
 * led_encode.c - final frame encoder: gamma, brightness level, 25 percent
 * cap, and the SPI bit coding. This is the single choke point for the cap.
 */
#include "led_encode.h"

/* gamma16[x] = round(65535 * (x / 255) ^ 2.2): perceptual level to linear
 * LED drive, 16-bit so that dim fades keep their resolution. */
static const uint16_t k_gamma16[256] = {
        0u,     0u,     2u,     4u,     7u,    11u,    17u,    24u,
       32u,    42u,    53u,    65u,    79u,    94u,   111u,   129u,
      148u,   169u,   192u,   216u,   242u,   270u,   299u,   330u,
      362u,   396u,   432u,   469u,   508u,   549u,   591u,   635u,
      681u,   729u,   779u,   830u,   883u,   938u,   995u,  1053u,
     1113u,  1175u,  1239u,  1305u,  1373u,  1443u,  1514u,  1587u,
     1663u,  1740u,  1819u,  1900u,  1983u,  2068u,  2155u,  2243u,
     2334u,  2427u,  2521u,  2618u,  2717u,  2817u,  2920u,  3024u,
     3131u,  3240u,  3350u,  3463u,  3578u,  3694u,  3813u,  3934u,
     4057u,  4182u,  4309u,  4438u,  4570u,  4703u,  4838u,  4976u,
     5115u,  5257u,  5401u,  5547u,  5695u,  5845u,  5998u,  6152u,
     6309u,  6468u,  6629u,  6792u,  6957u,  7124u,  7294u,  7466u,
     7640u,  7816u,  7994u,  8175u,  8358u,  8543u,  8730u,  8919u,
     9111u,  9305u,  9501u,  9699u,  9900u, 10102u, 10307u, 10515u,
    10724u, 10936u, 11150u, 11366u, 11585u, 11806u, 12029u, 12254u,
    12482u, 12712u, 12944u, 13179u, 13416u, 13655u, 13896u, 14140u,
    14386u, 14635u, 14885u, 15138u, 15394u, 15652u, 15912u, 16174u,
    16439u, 16706u, 16975u, 17247u, 17521u, 17798u, 18077u, 18358u,
    18642u, 18928u, 19216u, 19507u, 19800u, 20095u, 20393u, 20694u,
    20996u, 21301u, 21609u, 21919u, 22231u, 22546u, 22863u, 23182u,
    23504u, 23829u, 24156u, 24485u, 24817u, 25151u, 25487u, 25826u,
    26168u, 26512u, 26858u, 27207u, 27558u, 27912u, 28268u, 28627u,
    28988u, 29351u, 29717u, 30086u, 30457u, 30830u, 31206u, 31585u,
    31966u, 32349u, 32735u, 33124u, 33514u, 33908u, 34304u, 34702u,
    35103u, 35507u, 35913u, 36321u, 36732u, 37146u, 37562u, 37981u,
    38402u, 38825u, 39252u, 39680u, 40112u, 40546u, 40982u, 41421u,
    41862u, 42306u, 42753u, 43202u, 43654u, 44108u, 44565u, 45025u,
    45487u, 45951u, 46418u, 46888u, 47360u, 47835u, 48313u, 48793u,
    49275u, 49761u, 50249u, 50739u, 51232u, 51728u, 52226u, 52727u,
    53230u, 53736u, 54245u, 54756u, 55270u, 55787u, 56306u, 56828u,
    57352u, 57879u, 58409u, 58941u, 59476u, 60014u, 60554u, 61097u,
    61642u, 62190u, 62741u, 63295u, 63851u, 64410u, 64971u, 65535u,
};

/* Output ceiling per level, as a value of 255:
 * Low 3 % -> 8, Medium 6 % -> 15, High 12 % -> 31, Max 25 % -> 63. */
static const uint8_t k_level_max[BRIGHT_COUNT] = { 8u, 15u, 31u, 63u };

uint8_t led_level_max(uint8_t level)
{
    if (level >= BRIGHT_COUNT) {
        level = BRIGHT_MAX;
    }
    return k_level_max[level];
}

uint8_t led_output_value(uint8_t perceptual, uint8_t level)
{
    uint32_t v = ((uint32_t)k_gamma16[perceptual] * led_level_max(level)
                  + 32768u) >> 16;

    /* THE CAP. Whatever the table or the level says, nothing above 63. */
    if (v > LED_CAP_MAX) {
        v = LED_CAP_MAX;
    }
    return (uint8_t)v;
}

static uint8_t *encode_byte(uint8_t value, uint8_t *out)
{
    uint8_t mask;

    for (mask = 0x80u; mask != 0u; mask = (uint8_t)(mask >> 1)) {
        *out++ = (uint8_t)((value & mask) ? WS_BYTE_ONE : WS_BYTE_ZERO);
    }
    return out;
}

void led_encode_frame(const rgb_t leds[NUM_LEDS], uint8_t level,
                      uint8_t out[WS_FRAME_BYTES])
{
    uint32_t i;
    uint8_t *p = out;

    for (i = 0u; i < WS_PREFIX_BYTES; i++) {
        *p++ = 0u;
    }
    for (i = 0u; i < NUM_LEDS; i++) {
        /* SK6805 order: green, red, blue, high bit first. */
        p = encode_byte(led_output_value(leds[i].g, level), p);
        p = encode_byte(led_output_value(leds[i].r, level), p);
        p = encode_byte(led_output_value(leds[i].b, level), p);
    }
}
