#include "adc_manager.h"
#include "common.h"

static const char *TAG = "battery";

#define BAT_SAMPLES 16

static int percent_from_mv(int mv)
{
    const config_t *c = get_config_ptr();
    if (c->battery_max_mv <= c->battery_min_mv) return 0;
    if (mv <= c->battery_min_mv) return 0;
    if (mv >= c->battery_max_mv) return 100;
    return (mv - c->battery_min_mv) * 100 / (c->battery_max_mv - c->battery_min_mv);
}

void battery_measure(battery_state_t *out)
{
    memset(out, 0, sizeof(*out));
    out->charging = board_is_charging();

    int raw = 0, mv = 0;
    if (adc_manager_init_channel((adc_channel_t)CONFIG_BAT_ADC_CHANNEL) != ESP_OK ||
        adc_manager_read_mv((adc_channel_t)CONFIG_BAT_ADC_CHANNEL, BAT_SAMPLES, &raw, &mv) != ESP_OK) {
        ESP_LOGE(TAG, "ADC read failed");
        return;
    }
    out->mv = (int)((int64_t)mv * (CONFIG_BATTERY_DIVIDER_R1 + CONFIG_BATTERY_DIVIDER_R2) / CONFIG_BATTERY_DIVIDER_R2);
    out->percent = percent_from_mv(out->mv);
    ESP_LOGI(TAG, "raw=%d adc=%d mV battery=%d mV (%d %%)%s", raw, mv, out->mv, out->percent,
             out->charging ? " charging" : "");
}

void battery_publish(const battery_state_t *b)
{
    char payload[96];
    int len = snprintf(payload, sizeof(payload),
                       "{\"voltage\":%d.%03d,\"mv\":%d,\"percent\":%d,\"charging\":%s}",
                       b->mv / 1000, b->mv % 1000, b->mv, b->percent, b->charging ? "true" : "false");
    mqtt_publish("battery", payload, len);
}
