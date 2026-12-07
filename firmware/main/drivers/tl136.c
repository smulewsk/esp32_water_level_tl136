#include "tl136.h"
#include "adc_manager.h"
#include "driver/gpio.h"
#include "esp_log.h"

static const char *TAG = "tl136";

#define PWR_ON  (CONFIG_TL136_POWER_ACTIVE_HIGH ? 1 : 0)
#define PWR_OFF (CONFIG_TL136_POWER_ACTIVE_HIGH ? 0 : 1)

esp_err_t tl136_init(void)
{
    /* the power pin itself is configured in board_init() */
    return adc_manager_init_channel((adc_channel_t)CONFIG_TL136_ADC_CHANNEL);
}

void tl136_power(bool on)
{
    ESP_LOGI(TAG, "loop supply %s", on ? "ON" : "OFF");
    gpio_set_level(CONFIG_TL136_POWER_GPIO, on ? PWR_ON : PWR_OFF);
}

esp_err_t tl136_read(tl136_sample_t *out)
{
    int raw = 0, mv = 0;
    esp_err_t err = adc_manager_read_mv((adc_channel_t)CONFIG_TL136_ADC_CHANNEL,
                                        CONFIG_TL136_SAMPLES, &raw, &mv);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "ADC read failed: %s", esp_err_to_name(err));
        return err;
    }
    out->raw = raw;
    out->shunt_mv = mv;
    out->current_ua = mv * 1000 / CONFIG_TL136_SHUNT_OHMS;
    ESP_LOGI(TAG, "raw=%d shunt=%d mV loop=%d uA", raw, mv, out->current_ua);
    return ESP_OK;
}

int tl136_current_to_mm(int current_ua, int range_mm)
{
    if (current_ua <= TL136_CURRENT_MIN_UA) return 0;
    if (current_ua >= TL136_CURRENT_MAX_UA) return range_mm;
    return (int)((int64_t)(current_ua - TL136_CURRENT_MIN_UA) * range_mm /
                 (TL136_CURRENT_MAX_UA - TL136_CURRENT_MIN_UA));
}
