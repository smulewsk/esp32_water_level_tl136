#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "tl136.h"
#include "common.h"

static const char *TAG = "level";

static const char *status_str(level_status_t s)
{
    switch (s) {
    case LEVEL_OK:          return "ok";
    case LEVEL_NO_SENSOR:   return "no_sensor";
    case LEVEL_OVERRANGE:   return "overrange";
    case LEVEL_LOW_BATTERY: return "low_battery";
    default:                return "adc_error";
    }
}

void level_measure(const battery_state_t *bat, level_raw_t *out)
{
    const config_t *c = get_config_ptr();
    memset(out, 0, sizeof(*out));

    if (!bat->charging && bat->mv > 0 && bat->mv < c->battery_cutoff_mv) {
        ESP_LOGW(TAG, "battery %d mV < cutoff %d mV, loop measurement skipped", bat->mv, c->battery_cutoff_mv);
        out->status = LEVEL_LOW_BATTERY;
        return;
    }

    if (tl136_init() != ESP_OK) {
        out->status = LEVEL_ADC_ERROR;
        return;
    }

    tl136_power(true);
    vTaskDelay(pdMS_TO_TICKS(c->warmup_ms));
    tl136_sample_t s;
    esp_err_t err = tl136_read(&s);
    tl136_power(false);

    if (err != ESP_OK) {
        out->status = LEVEL_ADC_ERROR;
        return;
    }
    out->raw = s.raw;
    out->shunt_mv = s.shunt_mv;
    out->current_ua = s.current_ua;

    if (s.current_ua < TL136_OPEN_LOOP_UA) {
        out->status = LEVEL_NO_SENSOR;
    } else if (s.current_ua > TL136_OVERRANGE_UA) {
        out->status = LEVEL_OVERRANGE;
    } else {
        out->status = LEVEL_OK;
    }
}

/* Derived values are computed at publish time, so configuration received
 * over MQTT in this cycle is already applied. */
void level_publish(const level_raw_t *m)
{
    const config_t *c = get_config_ptr();
    char payload[192];
    int len;

    if (m->status == LEVEL_OK || m->status == LEVEL_OVERRANGE) {
        int mm = tl136_current_to_mm(m->current_ua, c->sensor_range_mm) + c->sensor_offset_mm;
        if (mm < 0) mm = 0;
        int pct = c->tank_full_mm > 0 ? (int)((int64_t)mm * 100 / c->tank_full_mm) : 0;
        if (pct > 100) pct = 100;

        len = snprintf(payload, sizeof(payload),
                       "{\"mm\":%d,\"percent\":%d,\"ma\":%d.%02d,\"raw\":%d,\"status\":\"%s\"",
                       mm, pct, m->current_ua / 1000, (m->current_ua % 1000) / 10, m->raw,
                       status_str(m->status));
        if (c->tank_capacity_l > 0) {
            /* linear: valid for vertical-wall tanks (cuboid, vertical cylinder) */
            int liters = (int)((int64_t)c->tank_capacity_l * mm / c->tank_full_mm);
            if (liters > c->tank_capacity_l) liters = c->tank_capacity_l;
            len += snprintf(payload + len, sizeof(payload) - len, ",\"liters\":%d", liters);
        }
        len += snprintf(payload + len, sizeof(payload) - len, "}");
        ESP_LOGI(TAG, "level %d mm, %d %%", mm, pct);
    } else {
        len = snprintf(payload, sizeof(payload),
                       "{\"mm\":null,\"percent\":null,\"ma\":%d.%02d,\"raw\":%d,\"status\":\"%s\"}",
                       m->current_ua / 1000, (m->current_ua % 1000) / 10, m->raw, status_str(m->status));
    }
    mqtt_publish("level", payload, len);
}
