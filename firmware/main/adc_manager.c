#include "adc_manager.h"
#include "esp_log.h"
#include "esp_adc/adc_cali_scheme.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "adc";

#define ADC_MAX_CHANNELS 8

static adc_oneshot_unit_handle_t s_adc = NULL;
static adc_cali_handle_t s_cali[ADC_MAX_CHANNELS];

esp_err_t adc_manager_init_channel(adc_channel_t channel)
{
    if (channel < 0 || channel >= ADC_MAX_CHANNELS) return ESP_ERR_INVALID_ARG;

    if (s_adc == NULL) {
        adc_oneshot_unit_init_cfg_t init_cfg = { .unit_id = ADC_UNIT_1 };
        esp_err_t err = adc_oneshot_new_unit(&init_cfg, &s_adc);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "adc_oneshot_new_unit: %s", esp_err_to_name(err));
            return err;
        }
    }

    adc_oneshot_chan_cfg_t chan_cfg = {
        .atten = ADC_ATTEN_DB_12,
        .bitwidth = ADC_BITWIDTH_DEFAULT,
    };
    esp_err_t err = adc_oneshot_config_channel(s_adc, channel, &chan_cfg);
    if (err != ESP_OK) return err;

    if (s_cali[channel] == NULL) {
        adc_cali_curve_fitting_config_t cali_cfg = {
            .unit_id = ADC_UNIT_1,
            .chan = channel,
            .atten = ADC_ATTEN_DB_12,
            .bitwidth = ADC_BITWIDTH_DEFAULT,
        };
        if (adc_cali_create_scheme_curve_fitting(&cali_cfg, &s_cali[channel]) != ESP_OK) {
            ESP_LOGW(TAG, "no calibration for channel %d", channel);
            s_cali[channel] = NULL;
        }
    }
    return ESP_OK;
}

esp_err_t adc_manager_read_mv(adc_channel_t channel, int samples, int *raw_out, int *mv_out)
{
    if (s_adc == NULL || samples <= 0) return ESP_ERR_INVALID_STATE;

    long sum = 0;
    for (int i = 0; i < samples; i++) {
        int v = 0;
        esp_err_t err = adc_oneshot_read(s_adc, channel, &v);
        if (err != ESP_OK) return err;
        sum += v;
        if ((i & 7) == 7) vTaskDelay(1);
    }
    int raw = (int)(sum / samples);

    int mv = 0;
    if (s_cali[channel] == NULL || adc_cali_raw_to_voltage(s_cali[channel], raw, &mv) != ESP_OK) {
        mv = raw * 3300 / 4095;     /* rough fallback */
    }
    if (raw_out) *raw_out = raw;
    if (mv_out) *mv_out = mv;
    return ESP_OK;
}
