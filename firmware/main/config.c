#include "nvs_flash.h"
#include "nvs.h"

#include "common.h"

static const char *TAG = "config";

#define NVS_NAMESPACE "storage"

static config_t s_cfg;

/* Integer parameters stored in NVS and exposed over MQTT as
 * <base>/config/<key>/set (command) and <base>/config/<key>/state (current value).
 * NVS keys are limited to 15 characters. */
typedef struct {
    const char *key;
    int *value;
    int def;
    int min;
    int max;
} int_param_t;

static const int_param_t s_params[] = {
    { "report_interval", &s_cfg.report_interval_s, CONFIG_REPORT_INTERVAL_S, 60,    7 * 24 * 3600 },
    { "retry_interval",  &s_cfg.retry_interval_s,  CONFIG_RETRY_INTERVAL_S,  30,    7 * 24 * 3600 },
    { "warmup_ms",       &s_cfg.warmup_ms,         CONFIG_TL136_WARMUP_MS,   100,   10000 },
    { "sensor_range_mm", &s_cfg.sensor_range_mm,   CONFIG_SENSOR_RANGE_MM,   100,   200000 },
    { "sensor_ofs_mm",   &s_cfg.sensor_offset_mm,  CONFIG_SENSOR_OFFSET_MM,  -5000, 20000 },
    { "tank_full_mm",    &s_cfg.tank_full_mm,      CONFIG_TANK_FULL_MM,      10,    200000 },
    { "tank_capacity_l", &s_cfg.tank_capacity_l,   CONFIG_TANK_CAPACITY_L,   0,     10000000 },
    { "battery_min_mv",  &s_cfg.battery_min_mv,    CONFIG_BATTERY_MIN_MV,    2500,  4500 },
    { "battery_max_mv",  &s_cfg.battery_max_mv,    CONFIG_BATTERY_MAX_MV,    2500,  4500 },
    { "bat_cutoff_mv",   &s_cfg.battery_cutoff_mv, CONFIG_BATTERY_CUTOFF_MV, 0,     4500 },
};
#define N_PARAMS (sizeof(s_params) / sizeof(s_params[0]))

static esp_err_t save_int_to_nvs(const char *key, int value)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(NVS_NAMESPACE, NVS_READWRITE, &h);
    if (err != ESP_OK) return err;
    err = nvs_set_i32(h, key, value);
    if (err == ESP_OK) err = nvs_commit(h);
    nvs_close(h);
    return err;
}

esp_err_t save_str_to_nvs(const char *key, const char *value)
{
    nvs_handle_t h;
    esp_err_t err = nvs_open(NVS_NAMESPACE, NVS_READWRITE, &h);
    if (err != ESP_OK) return err;
    err = nvs_set_str(h, key, value);
    if (err == ESP_OK) err = nvs_commit(h);
    nvs_close(h);
    return err;
}

static void load_str(nvs_handle_t h, bool open, const char *key, char *out, size_t out_len, const char *def)
{
    size_t len = out_len;
    if (open && nvs_get_str(h, key, out, &len) == ESP_OK && out[0] != '\0') {
        return;
    }
    strncpy(out, def, out_len - 1);
    out[out_len - 1] = '\0';
}

void config_init(void)
{
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    nvs_handle_t h;
    bool open = (nvs_open(NVS_NAMESPACE, NVS_READONLY, &h) == ESP_OK);

    for (size_t i = 0; i < N_PARAMS; i++) {
        int32_t v;
        if (open && nvs_get_i32(h, s_params[i].key, &v) == ESP_OK) {
            *s_params[i].value = (int)v;
        } else {
            *s_params[i].value = s_params[i].def;
        }
        ESP_LOGI(TAG, "%s = %d", s_params[i].key, *s_params[i].value);
    }

    load_str(h, open, "wifi_ssid",  s_cfg.wifi_ssid,  sizeof(s_cfg.wifi_ssid),  CONFIG_WIFI_SSID);
    load_str(h, open, "wifi_pass",  s_cfg.wifi_pass,  sizeof(s_cfg.wifi_pass),  CONFIG_WIFI_PASSWORD);
    load_str(h, open, "mqtt_uri",   s_cfg.mqtt_uri,   sizeof(s_cfg.mqtt_uri),   CONFIG_MQTT_URI);
    load_str(h, open, "mqtt_user",  s_cfg.mqtt_user,  sizeof(s_cfg.mqtt_user),  CONFIG_MQTT_USERNAME);
    load_str(h, open, "mqtt_pass",  s_cfg.mqtt_pass,  sizeof(s_cfg.mqtt_pass),  CONFIG_MQTT_PASSWORD);
    load_str(h, open, "mqtt_topic", s_cfg.mqtt_topic, sizeof(s_cfg.mqtt_topic), CONFIG_MQTT_TOPIC);

    if (open) nvs_close(h);
}

config_t *get_config_ptr(void)
{
    return &s_cfg;
}

void config_subscribe(void)
{
    char topic[64];
    for (size_t i = 0; i < N_PARAMS; i++) {
        snprintf(topic, sizeof(topic), "config/%s/set", s_params[i].key);
        mqtt_subscribe(topic);
    }
    mqtt_subscribe("config/ota_url/set");
}

void config_publish(void)
{
    char topic[64], payload[16];
    for (size_t i = 0; i < N_PARAMS; i++) {
        snprintf(topic, sizeof(topic), "config/%s/state", s_params[i].key);
        int len = snprintf(payload, sizeof(payload), "%d", *s_params[i].value);
        mqtt_publish_retained(topic, payload, len);
    }
}

bool config_set_from_mqtt(const char *key, const char *payload)
{
    if (strcmp(key, "ota_url") == 0) {
        /* executed later from the main task (ota_run_pending), not in the MQTT handler */
        ota_set_pending(payload);
        return true;
    }

    for (size_t i = 0; i < N_PARAMS; i++) {
        const int_param_t *p = &s_params[i];
        if (strcmp(key, p->key) != 0) continue;

        char *end = NULL;
        long v = strtol(payload, &end, 10);
        if (end == payload || v < p->min || v > p->max) {
            ESP_LOGW(TAG, "%s: rejected value '%s' (range %d..%d)", key, payload, p->min, p->max);
            return true;
        }
        if ((int)v != *p->value) {
            esp_err_t r = save_int_to_nvs(p->key, (int)v);
            if (r == ESP_OK) {
                *p->value = (int)v;
                ESP_LOGI(TAG, "%s set to %ld", key, v);
            } else {
                ESP_LOGE(TAG, "%s: NVS write failed: %s", key, esp_err_to_name(r));
            }
        }
        return true;
    }
    ESP_LOGW(TAG, "unknown config key: %s", key);
    return false;
}
