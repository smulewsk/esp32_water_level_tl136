#pragma once

#include "esp_err.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"

/* Initialise ADC1 (once) and configure a channel at 12 dB attenuation. */
esp_err_t adc_manager_init_channel(adc_channel_t channel);

/* Average 'samples' readings and return the result in counts and millivolts
 * (curve-fitting calibration from eFuse when available). */
esp_err_t adc_manager_read_mv(adc_channel_t channel, int samples, int *raw_out, int *mv_out);
