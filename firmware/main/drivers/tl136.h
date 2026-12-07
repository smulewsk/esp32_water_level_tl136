/*
 * TL-136 submersible hydrostatic level transmitter, 2-wire 4-20 mA.
 *
 * On the esp32c6_tl136 board the loop is powered from a 24 V MT3608 boost
 * converter that is switched on only for the measurement. The loop current
 * returns through a 100 ohm shunt to GND, so 4..20 mA appears as 0.4..2.0 V
 * on IO0 (ADC1_CH0).
 */
#pragma once

#include <stdbool.h>
#include "esp_err.h"

#define TL136_CURRENT_MIN_UA   4000
#define TL136_CURRENT_MAX_UA  20000
#define TL136_OPEN_LOOP_UA     3500   /* below: no sensor / broken wire  */
#define TL136_OVERRANGE_UA    21000   /* above: over range / short       */

typedef struct {
    int raw;          /* averaged ADC counts */
    int shunt_mv;     /* calibrated shunt voltage */
    int current_ua;   /* loop current */
} tl136_sample_t;

esp_err_t tl136_init(void);
void tl136_power(bool on);
esp_err_t tl136_read(tl136_sample_t *out);

/* Water column above the membrane for a given loop current, clamped to 0..range. */
int tl136_current_to_mm(int current_ua, int range_mm);
